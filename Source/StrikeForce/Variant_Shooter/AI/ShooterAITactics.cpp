// Copyright Epic Games, Inc. All Rights Reserved.

/**
 *  Lot 17: tactical brain of the bots (AShooterAIController). Split from ShooterAIController.cpp for readability.
 *
 *  Perception: a bot only knows what it sees or hears.
 *  - Sight: an enemy in its field of view (difficulty) and in line of sight (head or chest) raises its awareness, faster up
 *    close, in the middle of the view, when the enemy moves or shoots, slower when half hidden. At 1 the enemy is spotted
 *    and can be targeted; the first shot still waits for the reaction time of the difficulty (AShooterNPC). Out of view,
 *    the bot remembers the last place it saw the enemy for the memory of the difficulty, then forgets it.
 *  - Hearing: a gunshot within earshot gives the place of the shooter with an error that grows with the distance.
 *  - A shot received gives the direction of the shooter (with an error), like a player hit from the side.
 *  - Callouts: an ally fighting nearby shares where its enemy is (support, coordinated pressure).
 *  No sight through walls, no knowledge of positions out of these senses.
 *
 *  Decisions (at the pace of the difficulty): engage from a good position and move after a while (reposition), take cover
 *  to reload or when hurt (retreat), investigate a sound or a lost enemy, flank a known enemy (more often when an ally
 *  already engages it), go and support an ally in a fight, roam the map through roam points the other bots don't take.
 *  Positions are sampled on the navigation and scored: distance band of the weapon, line of sight or cover, exposure to the
 *  known enemies, crowding of the allies.
 */

#include "ShooterAIController.h"
#include "ShooterNPC.h"
#include "ShooterCharacter.h"
#include "ShooterWeapon.h"
#include "ShooterGameState.h"
#include "Components/StateTreeAIComponent.h"
#include "Navigation/PathFollowingComponent.h"
#include "ShooterFlag.h"
#include "ShooterWeather.h"
#include "ShooterGameState.h"
#include "ShooterSquadSubsystem.h"
#include "NavigationSystem.h"
#include "Engine/TargetPoint.h"
#include "GameFramework/PlayerStart.h"
#include "NavigationPath.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "StrikeForce.h"

namespace ShooterTactics
{
	constexpr float BrainInterval = 0.1f;

	/** Eye height of a standing combatant above its actor location */
	constexpr float EyeHeight = 60.0f;

	/** Lot 20: tag of the roam and cover points of the upper floors */
	const FName HighPointTag(TEXT("BotHigh"));

	/** Lot 20: switch of the behaviors of this lot, to measure a match with and without them */
	TAutoConsoleVariable<int32> CVarCoverAndWatch(TEXT("sf.Bots.CoverAndWatch"), 1,
		TEXT("1: the bots take a firing position behind a low cover when they meet an enemy, duck behind it when hit, watch from the windows of the upper floors, and fill the side lanes first. 0: as before Lot 20, for comparisons."),
		ECVF_Cheat);

	bool UseCoverAndWatch()
	{
		return CVarCoverAndWatch.GetValueOnGameThread() != 0;
	}

	const AShooterWeapon* GetWeaponOf(const AActor* Actor)
	{
		if (const AShooterCharacter* Character = Cast<AShooterCharacter>(Actor))
		{
			return Character->GetCurrentWeapon();
		}
		if (const AShooterNPC* NPC = Cast<AShooterNPC>(Actor))
		{
			return NPC->GetWeapon();
		}
		return nullptr;
	}

	/** Head and chest of a combatant (bones of its mannequin, else above its capsule) */
	void GetBodyPoints(const AActor* Actor, FVector& OutHead, FVector& OutChest)
	{
		const ACharacter* Character = Cast<ACharacter>(Actor);
		const USkeletalMeshComponent* Body = Character ? Character->GetMesh() : nullptr;
		OutHead = Actor->GetActorLocation() + FVector(0.0f, 0.0f, 65.0f);
		OutChest = Actor->GetActorLocation() + FVector(0.0f, 0.0f, 30.0f);

		if (Body && Body->DoesSocketExist(FName("head")))
		{
			OutHead = Body->GetSocketLocation(FName("head"));
			OutChest = Body->GetSocketLocation(FName("spine_04"));
		}
	}

	/** Lot 18: what the level gives the brain once: the axis between the two team bases, the extent of the roam points
	 *  across it (three lanes), and the cover points placed by the map builder */
	struct FLevelCache
	{
		TWeakObjectPtr<UWorld> World;
		bool bHasBases = false;
		FVector Middle = FVector::ZeroVector;
		FVector Across = FVector::RightVector;
		float AcrossMin = 0.0f;
		float AcrossMax = 0.0f;
		TArray<FVector> CoverPoints;

		/** Lot 20: the two limits between the three lanes, across the axis, when the map gives them (target points
		 *  tagged BotLaneBoundary); otherwise the lanes are the thirds of the extent of the roam points */
		TArray<float> LaneBounds;
	};

	FLevelCache& GetLevelCache(UWorld* World)
	{
		static FLevelCache Cache;

		if (Cache.World.Get() == World)
		{
			return Cache;
		}

		Cache = FLevelCache();
		Cache.World = World;

		FVector Sum[2] = { FVector::ZeroVector, FVector::ZeroVector };
		int32 Count[2] = { 0, 0 };
		for (TActorIterator<APlayerStart> It(World); It; ++It)
		{
			if (It->Tags.Contains(FName("SF_DynamicSpawn")))
			{
				continue;
			}
			for (int32 Team = 0; Team < 2; ++Team)
			{
				if (It->PlayerStartTag == FName(Team == 0 ? TEXT("Team0") : TEXT("Team1")))
				{
					Sum[Team] += It->GetActorLocation();
					++Count[Team];
				}
			}
		}

		if (Count[0] > 0 && Count[1] > 0)
		{
			const FVector Base0 = Sum[0] / Count[0];
			const FVector Base1 = Sum[1] / Count[1];
			const FVector Axis = (Base1 - Base0).GetSafeNormal2D();
			Cache.Middle = (Base0 + Base1) * 0.5f;
			Cache.Across = FVector(-Axis.Y, Axis.X, 0.0);
			Cache.AcrossMin = TNumericLimits<float>::Max();
			Cache.AcrossMax = -TNumericLimits<float>::Max();
		}

		for (TActorIterator<ATargetPoint> It(World); It; ++It)
		{
			if (It->ActorHasTag(FName("BotCover")))
			{
				Cache.CoverPoints.Add(It->GetActorLocation());
			}
			if (Count[0] > 0 && Count[1] > 0 && It->ActorHasTag(FName("BotLaneBoundary")))
			{
				Cache.LaneBounds.Add(static_cast<float>(FVector::DotProduct(It->GetActorLocation() - Cache.Middle, Cache.Across)));
			}
			if (Count[0] > 0 && Count[1] > 0 && (It->ActorHasTag(FName("BotRoamPoint")) || It->ActorHasTag(FName("BotCover"))))
			{
				const float Across = static_cast<float>(FVector::DotProduct(It->GetActorLocation() - Cache.Middle, Cache.Across));
				Cache.AcrossMin = FMath::Min(Cache.AcrossMin, Across);
				Cache.AcrossMax = FMath::Max(Cache.AcrossMax, Across);
			}
		}

		Cache.bHasBases = Count[0] > 0 && Count[1] > 0 && Cache.AcrossMax - Cache.AcrossMin > 1500.0f;
		Cache.LaneBounds.Sort();
		if (Cache.LaneBounds.Num() != 2)
		{
			Cache.LaneBounds.Reset();
		}
		return Cache;
	}
}

int32 AShooterAIController::GetLaneOf(const FVector& Point) const
{
	return LaneOfPoint(GetWorld(), Point);
}

FString AShooterAIController::GetSquadRoleName() const
{
	static const TCHAR* Names[] = { TEXT("Assault"), TEXT("Support"), TEXT("Flank"), TEXT("Defense") };
	const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this);
	const FShooterSquadOrder* Order = Squad ? Squad->GetOrder(this) : nullptr;
	return Order ? Names[static_cast<int32>(Order->Role)] : TEXT("");
}

int32 AShooterAIController::LaneOfPoint(UWorld* World, const FVector& Point)
{
	const ShooterTactics::FLevelCache& Level = ShooterTactics::GetLevelCache(World);
	if (!Level.bHasBases)
	{
		return INDEX_NONE;
	}

	const float Across = static_cast<float>(FVector::DotProduct(Point - Level.Middle, Level.Across));
	if (Level.LaneBounds.Num() == 2)
	{
		return Across < Level.LaneBounds[0] ? 0 : (Across < Level.LaneBounds[1] ? 1 : 2);
	}
	return FMath::Clamp(FMath::FloorToInt(3.0f * (Across - Level.AcrossMin) / (Level.AcrossMax - Level.AcrossMin)), 0, 2);
}

bool AShooterAIController::IsWorthLeavingLaneFor(const FShooterThreatInfo& Threat) const
{
	const APawn* Bot = GetPawn();
	if (LaneIndex < 0 || !Bot)
	{
		return true;
	}

	// its own lane, or close: always
	if (GetLaneOf(Threat.LastKnown) == LaneIndex || FVector::DistSquared2D(Threat.LastKnown, Bot->GetActorLocation()) < FMath::Square(LaneLeashDistance))
	{
		return true;
	}

	// seen by the bot itself, or shooting at it, in the last seconds: its fight
	const double Now = GetWorld()->GetTimeSeconds();
	return Now - Threat.LastSeen < 3.0 || Now - Threat.LastHurtMe < 3.0;
}

FVector AShooterAIController::PredictThreatLocation(const FShooterThreatInfo& Threat) const
{
	const AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());
	const float Predict = NPC ? NPC->GetDifficulty().PredictLostTarget : 0.0f;

	if (Predict <= 0.0f || Threat.bVisible)
	{
		return Threat.LastKnown;
	}

	// where it was going: its last velocity over the time since the sight (2 s at most), on the navigation
	const float Age = FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - Threat.LastSeen), 0.0f, 2.0f);
	const FVector Guess = Threat.LastKnown + Threat.LastVelocity * FVector(1.0, 1.0, 0.0) * Age * Predict;

	if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		FNavLocation OnNav;
		if (NavSystem->ProjectPointToNavigation(Guess, OnNav, FVector(200.0f, 200.0f, 300.0f)))
		{
			return OnNav.Location;
		}
	}

	return Threat.LastKnown;
}

float AShooterAIController::GetHealthRatioOf(const AActor* Actor)
{
	if (const AShooterNPC* NPC = Cast<AShooterNPC>(Actor))
	{
		return NPC->GetHealthRatio();
	}
	if (const AShooterCharacter* Character = Cast<AShooterCharacter>(Actor))
	{
		return Character->GetMaxHP() > 0.0f ? FMath::Clamp(Character->GetCurrentHP() / Character->GetMaxHP(), 0.0f, 1.0f) : 1.0f;
	}
	return 1.0f;
}

void AShooterAIController::NotifyTeammateDown(AActor* Victim, AActor* Killer)
{
	UWorld* World = Victim ? Victim->GetWorld() : nullptr;

	if (!World || !Killer || Killer == Victim)
	{
		return;
	}

	const double Now = World->GetTimeSeconds();

	for (TActorIterator<AShooterAIController> It(World); It; ++It)
	{
		AShooterAIController* Ally = *It;
		AShooterNPC* NPC = Cast<AShooterNPC>(Ally->GetPawn());

		if (!NPC || NPC->IsDead() || NPC == Victim || !ShooterTeams::AreTeammates(NPC, Victim) || !Ally->bUseTacticalBrain || !Ally->IsHostileActor(Killer))
		{
			continue;
		}

		const float ToVictim = static_cast<float>(FVector::Dist(NPC->GetActorLocation(), Victim->GetActorLocation()));
		if (ToVictim > 3500.0f)
		{
			continue;
		}

		// the shots were heard: the place of the shooter, with the hearing error of the difficulty
		const FShooterBotDifficultyParams& Difficulty = NPC->GetDifficulty();
		FShooterThreatInfo& Threat = Ally->FindOrAddThreat(Killer);
		if (!Threat.bVisible)
		{
			const float Error = Difficulty.HearingError * static_cast<float>(FVector::Dist(Killer->GetActorLocation(), NPC->GetActorLocation())) / 1000.0f;
			Threat.LastKnown = Killer->GetActorLocation() + FVector(FMath::FRandRange(-Error, Error), FMath::FRandRange(-Error, Error), 0.0f);
			Threat.LastHeard = Now;
			Threat.Awareness = FMath::Max(Threat.Awareness, 0.5f);
		}

		// trade: from another angle than the one that just lost a man, unless already in a fight
		const bool bFighting = Ally->TargetEnemy && Ally->FindThreat(Ally->TargetEnemy) && Ally->FindThreat(Ally->TargetEnemy)->bVisible;
		if (!bFighting && Now - Ally->LastTradeTime > 6.0 && FMath::FRand() < Difficulty.TradeChance)
		{
			FVector Flank;
			if (Ally->FindFlankPoint(Threat.LastKnown, Flank))
			{
				Ally->LastTradeTime = Now;
				++Ally->Trades;
				Ally->MoveForIntent(EShooterBotIntent::Trade, Flank, 80.0f);
			}
		}
	}
}

void AShooterAIController::BeginPlay()
{
	Super::BeginPlay();

	WeatherSightScale = AShooterWeather::GetBotSightScale(this);

	if (bUseTacticalBrain && StateTreeAI && StateTreeAI->IsRunning())
	{
		StateTreeAI->StopLogic(TEXT("Lot 17 tactical brain"));
	}
}

FString AShooterAIController::GetIntentName() const
{
	// Lot 20: a bot watching from a window of an upper floor. Lot 24: the guard of a flag from such a window too
	if (IsWatchingFromHighPoint() || (bHighGuardHeld && Intent == EShooterBotIntent::Defend))
	{
		return TEXT("Watch");
	}

	return StaticEnum<EShooterBotIntent>()->GetNameStringByValue(static_cast<int64>(Intent));
}

bool AShooterAIController::IsWatchingFromHighPoint() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() < RoamHoldUntil;
}

float AShooterAIController::GetAwarenessOf(const AActor* Actor) const
{
	const FShooterThreatInfo* Threat = FindThreat(Actor);
	return Threat ? Threat->Awareness : 0.0f;
}

bool AShooterAIController::KnowsAbout(const AActor* Actor) const
{
	const FShooterThreatInfo* Threat = FindThreat(Actor);
	return Threat && Threat->bSpotted;
}

FShooterThreatInfo& AShooterAIController::FindOrAddThreat(AActor* Actor)
{
	for (FShooterThreatInfo& Threat : Threats)
	{
		if (Threat.Actor.Get() == Actor)
		{
			return Threat;
		}
	}

	FShooterThreatInfo& Threat = Threats.AddDefaulted_GetRef();
	Threat.Actor = Actor;
	Threat.LastKnown = Actor ? Actor->GetActorLocation() : FVector::ZeroVector;
	return Threat;
}

const FShooterThreatInfo* AShooterAIController::FindThreat(const AActor* Actor) const
{
	return Threats.FindByPredicate([Actor](const FShooterThreatInfo& Threat) { return Threat.Actor.Get() == Actor; });
}

bool AShooterAIController::CanSeePoint(const FVector& Point, const AActor* Target) const
{
	const APawn* Bot = GetPawn();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterBotSight), false, Bot);
	Params.AddIgnoredActor(Target);

	// the weapons of both are attached actors
	TArray<AActor*> Attached;
	Bot->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);
	if (Target)
	{
		Attached.Reset();
		Target->GetAttachedActors(Attached);
		Params.AddIgnoredActors(Attached);
	}

	return !GetWorld()->LineTraceTestByChannel(Bot->GetPawnViewLocation(), Point, ECC_Visibility, Params);
}

void AShooterAIController::BrainTick()
{
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());

	if (!NPC || NPC->IsDead())
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const float DeltaTime = FMath::Clamp(static_cast<float>(Now - LastBrainTime), 0.0f, 0.5f);
	LastBrainTime = Now;

	UpdatePerception(DeltaTime);
	UpdateTarget();

	if (NPC->IsCoverCrouching())
	{
		TimeCrouched += DeltaTime;
	}

	// Lot 22: an air strike just announced: the bot weighs it as soon as it can react, not at its next usual decision
	// (up to 1.1 s later in Normal, out of the 2.6 s of warning)
	if (const UShooterSquadSubsystem* DangerSquad = UShooterSquadSubsystem::Get(this); DangerSquad && DangerSquad->GetDangerCount() != SeenDangerCount)
	{
		SeenDangerCount = DangerSquad->GetDangerCount();
		NextDecisionTime = FMath::Min(NextDecisionTime, Now + NPC->GetDifficulty().ReactionTime);
	}

	// Lot 24: out of the way of a human player of the team before anything else (an air strike excepted)
	if (MakeWayForPlayer(Now))
	{
		return;
	}

	if (Now >= NextDecisionTime)
	{
		const float Interval = NPC->GetDifficulty().DecisionInterval;
		NextDecisionTime = Now + Interval * FMath::FRandRange(0.75f, 1.25f);
		Decide();
	}
}

void AShooterAIController::UpdatePerception(float DeltaTime)
{
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());
	UWorld* World = GetWorld();
	const double Now = World->GetTimeSeconds();
	const FShooterBotDifficultyParams& Difficulty = NPC->GetDifficulty();

	const FVector Eye = NPC->GetPawnViewLocation();
	const FVector ViewDirection = NPC->GetViewRotation().Vector();
	const float HalfAngleCos = FMath::Cos(FMath::DegreesToRadians(Difficulty.SightHalfAngle));
	bool bSeenByThreat = false;

	for (TActorIterator<APawn> It(World); It; ++It)
	{
		APawn* Other = *It;

		if (Other == NPC || !ShooterTeams::IsActorAlive(Other) || !IsHostileActor(Other))
		{
			continue;
		}

		const FVector ToOther = Other->GetActorLocation() - Eye;
		const float Distance = static_cast<float>(ToOther.Size());

		// hearing: a gunshot within earshot (through walls): the place of the shooter, with an error
		if (const AShooterWeapon* OtherWeapon = ShooterTactics::GetWeaponOf(Other))
		{
			if (OtherWeapon->GetTimeSinceLastShot() < ShooterTactics::BrainInterval * 1.5f && Distance < GunshotHearingRange)
			{
				FShooterThreatInfo& Heard = FindOrAddThreat(Other);
				if (!Heard.bVisible)
				{
					const float Error = Difficulty.HearingError * Distance / 1000.0f;
					Heard.LastKnown = Other->GetActorLocation() + FVector(FMath::FRandRange(-Error, Error), FMath::FRandRange(-Error, Error), 0.0f);
					Heard.LastHeard = Now;
					Heard.Awareness = FMath::Max(Heard.Awareness, 0.35f);
					LastHostilePerceptionTime = Now;
				}
			}
		}

		// sight: range, field of view, then the line of sight to the head and the chest
		bool bHead = false;
		bool bChest = false;

		if (Distance < SightRange * WeatherSightScale && FVector::DotProduct(ToOther.GetSafeNormal(), ViewDirection) >= HalfAngleCos)
		{
			FVector Head, Chest;
			ShooterTactics::GetBodyPoints(Other, Head, Chest);
			bHead = CanSeePoint(Head, Other);
			bChest = CanSeePoint(Chest, Other);
		}

		FShooterThreatInfo* Threat = const_cast<FShooterThreatInfo*>(FindThreat(Other));

		if (bHead || bChest)
		{
			Threat = &FindOrAddThreat(Other);

			// Lot 18: the first frame in view of an enemy not spotted yet (it may have been heard before: the Lot 17 test
			// on the awareness left FirstSeen unset, and the mean spotting time was meaningless)
			if (!Threat->bVisible && !Threat->bSpotted)
			{
				Threat->FirstSeen = Now;
			}

			// how fast it is spotted: distance, place in the view, how much of it shows, movement and shots
			const float DistanceFactor = 1.0f / (1.0f + FMath::Square(Distance / FMath::Max(Difficulty.SpotHalfDistance, 100.0f)));
			const float Center = FMath::Clamp(FVector::DotProduct(ToOther.GetSafeNormal(), ViewDirection), 0.0f, 1.0f);
			const float ViewFactor = FMath::Lerp(0.35f, 1.0f, FMath::Clamp((Center - HalfAngleCos) / FMath::Max(1.0f - HalfAngleCos, 0.01f), 0.0f, 1.0f));
			const float ExposureFactor = (bHead && bChest) ? 1.0f : 0.55f;
			float MotionFactor = Other->GetVelocity().Size2D() > 250.0f ? 1.35f : 1.0f;
			if (const AShooterWeapon* OtherWeapon = ShooterTactics::GetWeaponOf(Other); OtherWeapon && OtherWeapon->GetTimeSinceLastShot() < 0.6f)
			{
				MotionFactor *= 1.6f;
			}
			// an enemy already known (heard, hurt by it) is found faster where it is expected
			const float Prior = 1.0f + Threat->Awareness;

			// Lot 22: the weather of the map (night, rain) slows the spotting; MotionFactor still gives a shooter away. The team
			// that trails spots a little faster, the team that leads a little slower (UShooterSquadSubsystem::GetReflexScale)
			const UShooterSquadSubsystem* SpotSquad = UShooterSquadSubsystem::Get(this);
			const float Reflex = SpotSquad ? SpotSquad->GetReflexScale(static_cast<int32>(NPC->GetTeamByte())) : 1.0f;
			Threat->Awareness = FMath::Min(1.0f, Threat->Awareness + DeltaTime * Difficulty.SpotRate * WeatherSightScale / FMath::Max(Reflex, 0.1f)
				* DistanceFactor * ViewFactor * ExposureFactor * MotionFactor * Prior);
			Threat->bVisible = true;
			Threat->LastKnown = Other->GetActorLocation();
			Threat->LastSeen = Now;
			Threat->LastVelocity = Other->GetVelocity();

			if (!Threat->bSpotted && Threat->Awareness >= 1.0f)
			{
				Threat->bSpotted = true;
				++SpotCount;
				SpotTimeSum += Now - Threat->FirstSeen;
			}

			if (Threat->bSpotted)
			{
				LastHostilePerceptionTime = Now;
			}

			// Lot 22: an enemy spotted is told to the team, once a second while it stays in view
			if (Threat->bSpotted && Now - Threat->LastReported > 1.0)
			{
				Threat->LastReported = Now;

				if (UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this))
				{
					Squad->Report(Other, Other->GetActorLocation(), NPC);
				}
			}
		}
		else if (Threat)
		{
			Threat->bVisible = false;
		}

		// is this bot seen by a known threat (out of sight time: cover)
		if (Threat && (Threat->bSpotted || Now - Threat->LastHeard < Difficulty.MemoryDuration))
		{
			FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterBotExposed), false, NPC);
			Params.AddIgnoredActor(Other);
			if (!World->LineTraceTestByChannel(Other->GetPawnViewLocation(), NPC->GetActorLocation() + FVector(0.0f, 0.0f, 30.0f), ECC_Visibility, Params))
			{
				bSeenByThreat = true;
			}
		}
	}

	// memory: an enemy out of view fades after the memory of the difficulty
	bool bAnyThreat = false;
	for (int32 Index = Threats.Num() - 1; Index >= 0; --Index)
	{
		FShooterThreatInfo& Threat = Threats[Index];
		AActor* Actor = Threat.Actor.Get();

		if (!Actor || !ShooterTeams::IsActorAlive(Actor))
		{
			Threats.RemoveAt(Index);
			continue;
		}

		if (Threat.bVisible)
		{
			bAnyThreat = true;
			continue;
		}

		const double LastInfo = FMath::Max(Threat.LastSeen, FMath::Max(Threat.LastHeard, Threat.LastHurtMe));
		if (Now - LastInfo > Difficulty.MemoryDuration)
		{
			Threat.Awareness -= DeltaTime * 0.5f;
			if (Threat.Awareness <= 0.0f)
			{
				Threats.RemoveAt(Index);
				continue;
			}
		}
		else if (!Threat.bSpotted)
		{
			// a glimpse fades if it is not confirmed
			Threat.Awareness = FMath::Max(0.0f, Threat.Awareness - DeltaTime * 0.15f);
		}

		bAnyThreat = true;
	}

	if (bAnyThreat)
	{
		TimeWithThreat += DeltaTime;
		if (!bSeenByThreat)
		{
			TimeOutOfSight += DeltaTime;
		}
	}

	// Lot 22: what the allies nearby said. An enemy one of them sees is known to this bot half a second later, at the place
	// it was seen: somewhere to check or to watch, never a target through a wall. (Before, a bot only learned of the enemy
	// of an ally by chance, a few times a minute.)
	if (const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this))
	{
		for (const FShooterSquadReport& Report : Squad->GetReports(static_cast<int32>(NPC->GetTeamByte())))
		{
			AActor* Enemy = Report.Enemy.Get();
			const APawn* Reporter = Report.Reporter.Get();

			if (!Enemy || !Reporter || Reporter == NPC || Report.Time <= LastCalloutRead || Now - Report.Time < 0.5 || !ShooterTeams::AreTeammates(Reporter, NPC)
				|| FVector::DistSquared(Reporter->GetActorLocation(), NPC->GetActorLocation()) > FMath::Square(CalloutRange))
			{
				continue;
			}

			FShooterThreatInfo& Shared = FindOrAddThreat(Enemy);

			if (!Shared.bVisible)
			{
				Shared.LastKnown = Report.Location;
				Shared.LastHeard = Now;
				Shared.Awareness = FMath::Max(Shared.Awareness, 0.6f);
				++CalloutsHeard;
			}
		}

		LastCalloutRead = Now - 0.5;
	}
}

void AShooterAIController::UpdateTarget()
{
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());
	const double Now = GetWorld()->GetTimeSeconds();

	// the best spotted enemy in view: close, hurting the bot, already targeted (no flickering between two)
	AActor* Best = nullptr;
	float BestScore = -1.0f;

	for (const FShooterThreatInfo& Threat : Threats)
	{
		AActor* Actor = Threat.Actor.Get();
		if (!Actor || !Threat.bSpotted || !Threat.bVisible)
		{
			continue;
		}

		const float Distance = static_cast<float>(FVector::Dist(Actor->GetActorLocation(), NPC->GetActorLocation()));
		float Score = 1000.0f / (Distance + 200.0f);
		Score *= (Now - Threat.LastHurtMe < 3.0) ? 2.0f : 1.0f;
		Score *= (Actor == TargetEnemy) ? 1.6f : 1.0f;

		if (Score > BestScore)
		{
			BestScore = Score;
			Best = Actor;
		}
	}

	if (Best)
	{
		if (Best != TargetEnemy)
		{
			if (TargetEnemy)
			{
				++TargetSwitches;
			}
			TargetEnemy = Best;
			FiringSince = Now;
			FiringPosition = NPC->GetActorLocation();
		}

		LastTargetSeenTime = Now;
		bPreAiming = false;
		SetFocus(Best, EAIFocusPriority::Gameplay);
		NPC->StartShooting(Best);
		return;
	}

	// Lot 22: a burst of suppressive fire is going on, at the place the enemy went behind
	if (Now < SuppressUntil)
	{
		return;
	}

	// no enemy in view: no shot at walls. The last target stays known for a while: pre-aim its last place, or look ahead
	if (TargetEnemy)
	{
		NPC->StopShooting();
		const FShooterThreatInfo* Lost = FindThreat(TargetEnemy);

		// Lot 22: the enemy just went behind something: a burst at the place keeps it there while the allies move. The
		// support of the team does it every time, the others one time out of three. Automatic weapons, at fighting range
		if (Lost && Now - Lost->LastSeen < 1.2 && Now - LastSuppressTime > 5.0 && Intent != EShooterBotIntent::Retreat && Intent != EShooterBotIntent::TakeCover)
		{
			const AShooterWeapon* Weapon = NPC->GetWeapon();
			const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this);
			const FShooterSquadOrder* Order = Squad ? Squad->GetOrder(this) : nullptr;
			const float Distance = static_cast<float>(FVector::Dist(Lost->LastKnown, NPC->GetActorLocation()));
			LastSuppressTime = Now;

			if (Weapon && Weapon->IsFullAuto() && !Weapon->IsReloading() && Weapon->GetBulletCount() * 5 > Weapon->GetMagazineSize() * 2 && Distance > 600.0f && Distance < 4500.0f
				&& NPC->GetHealthRatio() > 0.4f && ((Order && Order->Role == EShooterSquadRole::Support) || FMath::FRand() < 0.33f))
			{
				SuppressUntil = Now + FMath::FRandRange(0.7f, 1.3f);
				++Suppressions;
				bPreAiming = true;
				SetFocalPoint(Lost->LastKnown + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight * 0.5f), EAIFocusPriority::Gameplay);
				NPC->SuppressFire(static_cast<float>(SuppressUntil - Now));
				return;
			}
		}

		if (!Lost)
		{
			TargetEnemy = nullptr;
			ClearFocus(EAIFocusPriority::Gameplay);
			return;
		}

		if (!bPreAiming)
		{
			bPreAiming = true;
			if (FMath::FRand() < NPC->GetDifficulty().PreAimChance)
			{
				SetFocalPoint(Lost->LastKnown + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
			}
			else
			{
				ClearFocus(EAIFocusPriority::Gameplay);
			}
		}

		if (Now - LastTargetSeenTime > NPC->GetDifficulty().MemoryDuration)
		{
			TargetEnemy = nullptr;
			bPreAiming = false;
			ClearFocus(EAIFocusPriority::Gameplay);
		}
	}
}

const FShooterThreatInfo* AShooterAIController::GetBestKnownThreat() const
{
	const APawn* Bot = GetPawn();
	const FShooterThreatInfo* Best = nullptr;
	float BestScore = -1.0f;
	const double Now = GetWorld()->GetTimeSeconds();

	for (const FShooterThreatInfo& Threat : Threats)
	{
		if (!Threat.Actor.IsValid() || Threat.Awareness < 0.3f)
		{
			continue;
		}

		// Lot 20: a bot keeps to its lane: it does not cross the map for an enemy it only heard about
		if (!IsWorthLeavingLaneFor(Threat))
		{
			continue;
		}

		const double Freshness = Now - FMath::Max(Threat.LastSeen, FMath::Max(Threat.LastHeard, Threat.LastHurtMe));
		const float Score = Threat.Awareness * 1000.0f / (static_cast<float>(FVector::Dist(Threat.LastKnown, Bot->GetActorLocation())) + 300.0f) / (1.0f + static_cast<float>(Freshness) * 0.3f);

		if (Score > BestScore)
		{
			BestScore = Score;
			Best = &Threat;
		}
	}

	return Best;
}

FVector2D AShooterAIController::GetPreferredRange() const
{
	// Lot 24: the weapon decides first: a shotgun fights close whatever the role, a machine gun from afar
	if (const AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn()))
	{
		if (const AShooterWeapon* HeldWeapon = NPC->GetWeapon())
		{
			const FVector2D WeaponRange = HeldWeapon->GetBotPreferredRange();

			if (WeaponRange.Y > WeaponRange.X && WeaponRange.Y > 0.0f)
			{
				return WeaponRange;
			}
		}
	}

	switch (Role)
	{
	case EShooterBotRole::Rusher: return FVector2D(500.0f, 1600.0f);
	case EShooterBotRole::Anchor: return FVector2D(2500.0f, 6000.0f);
	default: return FVector2D(1200.0f, 3200.0f);
	}
}

float AShooterAIController::GetCrowding(const FVector& Point) const
{
	float Crowding = 0.0f;

	for (TActorIterator<AShooterAIController> It(GetWorld()); It; ++It)
	{
		const AShooterAIController* Other = *It;
		if (Other == this || !Other->GetPawn())
		{
			continue;
		}

		// where the other bot goes, and where it stands
		if (Other->bHasIntentGoal && FVector::DistSquared(Other->IntentGoal, Point) < FMath::Square(900.0f))
		{
			Crowding += 1.0f;
		}
		if (FVector::DistSquared(Other->GetPawn()->GetActorLocation(), Point) < FMath::Square(500.0f))
		{
			Crowding += 0.5f;
		}
	}

	return Crowding;
}

bool AShooterAIController::FindTacticalPoint(const FVector& Center, float MinRadius, float MaxRadius, const FVector& ThreatLocation, bool bWantLineOfSight, bool bWantCover, FVector& OutPoint,
	bool* bOutLowCover) const
{
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	const AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());

	if (!NavSystem || !NPC)
	{
		return false;
	}

	const FVector2D Range = GetPreferredRange();
	const float Exposure = NPC->GetDifficulty().ExposureAvoidance;
	const FVector ThreatEye = ThreatLocation + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterTacticalPoint), false, NPC);

	float BestScore = -TNumericLimits<float>::Max();
	float BestCoverScore = -TNumericLimits<float>::Max();
	FVector BestCover = FVector::ZeroVector;
	bool bFound = false;
	bool bBestIsLow = false;
	bool bBestCoverIsLow = false;
	bLastPickWasCoverPoint = false;

	// Lot 18: the cover points of the level (low walls, crates, windows of the buildings) are candidates too, with a small
	// bonus: the map builder placed them where a combatant fights well
	TArray<FVector, TInlineAllocator<8>> CoverCandidates;
	for (const FVector& Cover : ShooterTactics::GetLevelCache(World).CoverPoints)
	{
		if (FVector::DistSquared2D(Cover, Center) < FMath::Square(MaxRadius) && FMath::Abs(Cover.Z - Center.Z) < 600.0f && CoverCandidates.Num() < 8)
		{
			CoverCandidates.Add(Cover);
		}
	}

	const int32 RandomSamples = 12;
	for (int32 Sample = 0; Sample < RandomSamples + CoverCandidates.Num(); ++Sample)
	{
		FNavLocation NavPoint;
		const bool bCoverPoint = Sample >= RandomSamples;
		if (bCoverPoint)
		{
			if (!NavSystem->ProjectPointToNavigation(CoverCandidates[Sample - RandomSamples], NavPoint, FVector(80.0f, 80.0f, 150.0f)))
			{
				continue;
			}
		}
		else if (!NavSystem->GetRandomReachablePointInRadius(Center, MaxRadius, NavPoint))
		{
			continue;
		}

		const FVector Point = NavPoint.Location;
		if (FVector::DistSquared2D(Point, Center) < FMath::Square(MinRadius))
		{
			continue;
		}

		float Score = 0.0f;
		const float ToThreat = static_cast<float>(FVector::Dist(Point, ThreatLocation));

		// the distance band of the weapon
		if (ToThreat < Range.X)
		{
			Score -= (Range.X - ToThreat) / 300.0f;
		}
		else if (ToThreat > Range.Y)
		{
			Score -= (ToThreat - Range.Y) / 600.0f;
		}

		// line of sight from the threat to a standing and to a crouched combatant there
		const bool bSeesHead = !World->LineTraceTestByChannel(ThreatEye, Point + FVector(0.0f, 0.0f, 150.0f), ECC_Visibility, Params);
		const bool bSeesLow = !World->LineTraceTestByChannel(ThreatEye, Point + FVector(0.0f, 0.0f, 70.0f), ECC_Visibility, Params);

		if (bWantLineOfSight)
		{
			// a firing position: it sees the threat; best with a low cover to duck behind
			Score += bSeesHead ? 3.0f : -4.0f;
			Score += (bSeesHead && !bSeesLow) ? 2.0f : 0.0f;
			Score -= (bSeesLow ? 1.0f : 0.0f) * Exposure * 2.0f;
		}

		if (bWantCover)
		{
			Score += !bSeesHead ? 4.0f : (!bSeesLow ? 1.0f : -3.0f);
		}

		// the allies go elsewhere, and a short walk is better
		Score -= GetCrowding(Point) * 1.5f;
		Score -= static_cast<float>(FVector::Dist(Point, NPC->GetActorLocation())) / 2500.0f;
		Score += FMath::FRandRange(0.0f, 0.6f);
		Score += bCoverPoint ? 0.8f : 0.0f;

		if (bCoverPoint)
		{
			if (Score > BestCoverScore)
			{
				BestCoverScore = Score;
				BestCover = Point;
				bBestCoverIsLow = bSeesHead && !bSeesLow;
			}
		}
		else if (Score > BestScore)
		{
			BestScore = Score;
			OutPoint = Point;
			bFound = true;
			bBestIsLow = bSeesHead && !bSeesLow;
		}
	}

	// the best cover point of the level wins if it beats the sampled points and is reachable on foot (an upper floor, a
	// deck): one path query at most per call (the frame rate dropped with one query per candidate)
	if (BestCoverScore > BestScore)
	{
		const UNavigationPath* Path = NavSystem->FindPathToLocationSynchronously(World, NPC->GetActorLocation(), BestCover);
		if (Path && Path->IsValid() && !Path->IsPartial())
		{
			OutPoint = BestCover;
			bFound = true;
			bLastPickWasCoverPoint = true;
			bBestIsLow = bBestCoverIsLow;
		}
	}

	if (bOutLowCover)
	{
		*bOutLowCover = bFound && bBestIsLow;
	}

	return bFound;
}

bool AShooterAIController::FindFlankPoint(const FVector& ThreatLocation, FVector& OutPoint) const
{
	const APawn* Bot = GetPawn();
	const FVector Approach = (ThreatLocation - Bot->GetActorLocation()).GetSafeNormal2D();
	const FVector Side = FVector::CrossProduct(Approach, FVector::UpVector) * (FMath::RandBool() ? 1.0f : -1.0f);

	// a point at the side of the threat, a little past it: it attacks from another angle
	const float Distance = FMath::FRandRange(900.0f, 1600.0f);
	const FVector Wanted = ThreatLocation + Side * Distance - Approach * 300.0f;

	if (FindTacticalPoint(Wanted, 0.0f, 700.0f, ThreatLocation, true, false, OutPoint))
	{
		// a real flank: the angle on the threat differs from the current one by at least 45 degrees
		const FVector NewDirection = (ThreatLocation - OutPoint).GetSafeNormal2D();
		return FVector::DotProduct(NewDirection, Approach) < 0.71f;
	}

	return false;
}

bool AShooterAIController::IsFightingNear(const FVector& Location, float Radius, FVector& OutThreatLocation) const
{
	for (TActorIterator<AShooterAIController> It(GetWorld()); It; ++It)
	{
		const AShooterAIController* Ally = *It;
		if (Ally == this || !Ally->GetPawn() || !GetPawn() || !ShooterTeams::AreTeammates(Ally->GetPawn(), GetPawn()))
		{
			continue;
		}

		const AActor* AllyTarget = Ally->GetCurrentTarget();
		if (AllyTarget && FVector::DistSquared(Ally->GetPawn()->GetActorLocation(), Location) < FMath::Square(Radius))
		{
			OutThreatLocation = AllyTarget->GetActorLocation();
			return true;
		}
	}

	return false;
}

bool AShooterAIController::PickRoamPoint(FVector& OutPoint)
{
	const APawn* Bot = GetPawn();
	TArray<TPair<float, AActor*>> Scored;
	const AShooterNPC* RoamNPC = Cast<AShooterNPC>(Bot);
	const float LaneDiscipline = RoamNPC ? RoamNPC->GetDifficulty().LaneDiscipline : 0.0f;

	// Lot 22: an order of the team to stay on its half (the defense). The axis goes from the base of team 0 to the other one
	const UShooterSquadSubsystem* RoamSquad = UShooterSquadSubsystem::Get(this);
	const FShooterSquadOrder* RoamOrder = RoamSquad ? RoamSquad->GetOrder(this) : nullptr;
	const bool bOwnHalf = RoamOrder && RoamOrder->bOwnHalf;
	const ShooterTactics::FLevelCache& RoamLevel = ShooterTactics::GetLevelCache(GetWorld());
	const FVector RoamAxis(RoamLevel.Across.Y, -RoamLevel.Across.X, 0.0);
	const double OwnSide = (RoamNPC && RoamNPC->GetTeamByte() == 0) ? -1.0 : 1.0;

	for (TActorIterator<ATargetPoint> It(GetWorld()); It; ++It)
	{
		if (!It->ActorHasTag(RoamPointTag))
		{
			continue;
		}

		const float Distance = static_cast<float>(FVector::Dist(It->GetActorLocation(), Bot->GetActorLocation()));
		if (Distance < RoamPointReachedDistance * 2.0f)
		{
			continue;
		}

		// Lot 22: the defense of the team patrols its own half of the map
		if (bOwnHalf && RoamLevel.bHasBases && FVector::DotProduct(It->GetActorLocation() - RoamLevel.Middle, RoamAxis) * OwnSide < -250.0)
		{
			continue;
		}

		// far enough to travel, not where the allies go, not visited lately
		float Score = FMath::Min(Distance, 6000.0f) / 2000.0f - GetCrowding(It->GetActorLocation()) * 2.0f + FMath::FRandRange(0.0f, 1.5f);
		if (RecentRoamPoints.Contains(*It))
		{
			Score -= 3.0f;
		}

		// Lot 18: the team spreads over the three lanes: a bot keeps to its own (difficulty), the others still happen
		if (LaneIndex >= 0 && LaneDiscipline > 0.0f)
		{
			const int32 PointLane = GetLaneOf(It->GetActorLocation());
			if (PointLane >= 0)
			{
				// Lot 20: the lane weighs more than the distance (up to 3) and the chance (up to 1.5): with the Lot 18
				// weights the three lanes of R4 held 5, 70 and 25 % of the bots
				Score += (PointLane == LaneIndex ? 3.5f : -2.0f) * (0.5f + 0.5f * LaneDiscipline);
			}
		}

		// Lot 20: an upper floor is a place to watch from: the marksmen look for it, the others go up now and then
		// (the bots stayed on the ground: 0.3 % of their time upstairs over a 300 s match). Lot 24: 1.5 for the others
		// (0.9 before): on Dockside and Varnovo, where the bots fight most of the time, they spent 1.2 to 3 % of it upstairs
		if (ShooterTactics::UseCoverAndWatch() && It->ActorHasTag(ShooterTactics::HighPointTag))
		{
			Score += (Role == EShooterBotRole::Anchor) ? 3.0f : 1.5f;
		}
		Scored.Emplace(Score, *It);
	}

	if (!Scored.IsEmpty())
	{
		Scored.Sort([](const TPair<float, AActor*>& A, const TPair<float, AActor*>& B) { return A.Key > B.Key; });
		AActor* Chosen = Scored[0].Value;
		RecentRoamPoints.Insert(Chosen, 0);
		RecentRoamPoints.SetNum(FMath::Min(RecentRoamPoints.Num(), 4));
		CurrentRoamPoint = Chosen;

		OutPoint = Chosen->GetActorLocation();
		bHeldRoamPoint = false;
		bHasHighWatchPoint = false;

		// Lot 20: on an upper floor the bot goes to a window of that floor (a cover point of the level at the same height)
		// and will look out through it
		if (ShooterTactics::UseCoverAndWatch() && Chosen->ActorHasTag(ShooterTactics::HighPointTag))
		{
			TArray<FVector, TInlineAllocator<8>> Windows;
			for (const FVector& Cover : ShooterTactics::GetLevelCache(GetWorld()).CoverPoints)
			{
				if (FMath::Abs(Cover.Z - OutPoint.Z) < 150.0f && FVector::DistSquared2D(Cover, OutPoint) < FMath::Square(900.0f) && GetCrowding(Cover) < 1.0f)
				{
					Windows.Add(Cover);
				}
			}

			if (!Windows.IsEmpty())
			{
				const FVector Window = Windows[FMath::RandRange(0, Windows.Num() - 1)];
				HighWatchPoint = Window + (Window - OutPoint).GetSafeNormal2D() * 3000.0f;
				bHasHighWatchPoint = true;
				OutPoint = Window;
				return true;
			}
		}

		if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
		{
			FNavLocation NavLocation;
			if (NavSystem->GetRandomReachablePointInRadius(OutPoint, RoamPointRandomRadius, NavLocation))
			{
				OutPoint = NavLocation.Location;
			}
		}
		return true;
	}

	// a level without roam points: anywhere reachable, preferably away
	if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		for (int32 Attempt = 0; Attempt < 8; ++Attempt)
		{
			FNavLocation NavLocation;
			if (NavSystem->GetRandomReachablePointInRadius(Bot->GetActorLocation(), 5000.0f, NavLocation)
				&& FVector::DistSquared(NavLocation.Location, Bot->GetActorLocation()) > FMath::Square(1500.0f) && GetCrowding(NavLocation.Location) < 1.0f)
			{
				OutPoint = NavLocation.Location;
				return true;
			}
		}
	}

	return false;
}

bool AShooterAIController::IsTakingFlag() const
{
	const AShooterGameState* GameState = GetWorld() ? GetWorld()->GetGameState<AShooterGameState>() : nullptr;
	const AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());

	if (!GameState || !NPC || !GameState->IsDomination())
	{
		return false;
	}

	const AShooterFlag* Flag = GameState->GetFlagAt(NPC);
	return Flag && Flag->GetOwnerTeam() != static_cast<int32>(NPC->GetTeamByte());
}

void AShooterAIController::NotifyObjectiveChanged(UWorld* World)
{
	for (TActorIterator<AShooterAIController> It(World); It; ++It)
	{
		It->NextObjectiveChoice = 0.0;
	}
}

bool AShooterAIController::DecideObjective(double Now, const FVector& Here, bool bMoving)
{
	const AShooterGameState* GameState = GetWorld()->GetGameState<AShooterGameState>();
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());

	if (!GameState || !NPC || !GameState->IsDomination() || GameState->GetFlags().IsEmpty())
	{
		return false;
	}

	const int32 MyTeam = static_cast<int32>(NPC->GetTeamByte());
	const int32 OtherTeam = 1 - MyTeam;
	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());

	// standing on a flag its team does not hold: it stays until the flag is taken, looking toward the other base
	if (AShooterFlag* HereFlag = GameState->GetFlagAt(NPC); HereFlag && HereFlag->GetOwnerTeam() != MyTeam)
	{
		if (ObjectiveFlag.Get() != HereFlag || Intent != EShooterBotIntent::Capture)
		{
			++ObjectiveHolds;
		}

		ObjectiveFlag = HereFlag;
		ObjectiveHoldUntil = Now + 2.0;

		// still walking to its place in the zone: let it arrive
		if (bMoving && Intent == EShooterBotIntent::Capture)
		{
			return true;
		}

		if (bMoving)
		{
			StopMovement();
		}

		Intent = EShooterBotIntent::Capture;

		if (!bPreAiming)
		{
			const ShooterTactics::FLevelCache& Cache = ShooterTactics::GetLevelCache(GetWorld());
			const FVector Axis(Cache.Across.Y, -Cache.Across.X, 0.0);
			const FVector Outward = Cache.bHasBases ? Axis * (MyTeam == 0 ? 1.0f : -1.0f) : (Here - HereFlag->GetActorLocation()).GetSafeNormal2D();
			SetFocalPoint(Here + Outward * 2500.0f + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
		}

		return true;
	}

	// on its way to the flag it chose, and the flag is still to take (or still to defend): go on
	const AShooterFlag* Current = ObjectiveFlag.Get();
	const bool bCurrentToTake = Current && Current->GetOwnerTeam() != MyTeam;

	if (Current && bMoving && Now < NextObjectiveChoice
		&& ((Intent == EShooterBotIntent::Capture && bCurrentToTake) || (Intent == EShooterBotIntent::Defend && !bCurrentToTake)))
	{
		return true;
	}

	// Lot 24: the guard from an upper floor, arrived at its window: it watches the flag and beyond from there 10 to 16 s
	if (bHighGuard && Intent == EShooterBotIntent::Defend && Current && !bCurrentToTake && !bMoving)
	{
		const float GuardFeetZ = static_cast<float>(Here.Z) - NPC->GetSimpleCollisionHalfHeight();

		if (!bHighGuardHeld && FMath::Abs(static_cast<float>(IntentGoal.Z) - GuardFeetZ) < 180.0f && FVector::DistSquared2D(IntentGoal, Here) < FMath::Square(200.0f))
		{
			bHighGuardHeld = true;
			++HighHolds;
			ObjectiveHoldUntil = Now + FMath::FRandRange(10.0f, 16.0f);
			NextObjectiveChoice = ObjectiveHoldUntil;
			SetFocalPoint(HighGuardWatch + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
			bPreAiming = true;
			return true;
		}

		if (bHighGuardHeld && Now < ObjectiveHoldUntil)
		{
			return true;
		}
	}

	// guarding a flag of its team: it holds its place for a while
	if (Intent == EShooterBotIntent::Defend && !bMoving && Now < ObjectiveHoldUntil && Current && !bCurrentToTake && !bHighGuard)
	{
		return true;
	}

	// the watch from the window is over: the bot looks where it goes again
	if (bHighGuardHeld)
	{
		ClearFocus(EAIFocusPriority::Gameplay);
		bPreAiming = false;
	}

	bHighGuard = false;
	bHighGuardHeld = false;

	// which flag: the ones to take first, near, in its lane, where few allies already go; a flag of the team under attack
	// before all. A flag held and quiet is worth a guard now and then
	AShooterFlag* Best = nullptr;
	float BestScore = -1000.0f;
	bool bBestToTake = false;
	bool bBestThreatened = false;
	const float LaneDiscipline = NPC->GetDifficulty().LaneDiscipline;

	for (AShooterFlag* Flag : GameState->GetFlags())
	{
		if (!Flag)
		{
			continue;
		}

		const bool bOwned = Flag->GetOwnerTeam() == MyTeam;
		const bool bThreatened = bOwned && (Flag->GetCapturingTeam() == OtherTeam || Flag->GetTeamCount(OtherTeam) > 0);
		const float Distance = static_cast<float>(FVector::Dist2D(Flag->GetActorLocation(), Here));
		float Score = bOwned ? (bThreatened ? 3.6f : 0.6f) : (Flag->GetOwnerTeam() == INDEX_NONE ? 3.0f : 2.8f);
		Score -= FMath::Min(Distance, 9000.0f) / 3000.0f;

		if (LaneIndex >= 0 && GetLaneOf(Flag->GetActorLocation()) == LaneIndex)
		{
			Score += 1.2f * (0.5f + 0.5f * LaneDiscipline);
		}

		// the allies already on this flag or going to it
		int32 Allies = 0;
		for (TActorIterator<AShooterAIController> It(GetWorld()); It; ++It)
		{
			if (*It != this && It->ObjectiveFlag.Get() == Flag && It->GetPawn() && ShooterTeams::AreTeammates(It->GetPawn(), NPC)
				&& (It->Intent == EShooterBotIntent::Capture || It->Intent == EShooterBotIntent::Defend))
			{
				++Allies;
			}
		}

		Score -= Allies * (bOwned && !bThreatened ? 1.5f : 0.7f);
		Score += FMath::FRandRange(0.0f, 0.6f);

		if (Score > BestScore)
		{
			BestScore = Score;
			Best = Flag;
			bBestToTake = !bOwned;
			bBestThreatened = bThreatened;
		}
	}

	// Lot 22: the order of the team comes before the bot's own choice: the flag to take together, the flag to keep, the
	// flag to go back on
	const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this);
	const FShooterSquadOrder* Order = Squad ? Squad->GetOrder(this) : nullptr;
	bool bOrderedGuard = false;

	if (AShooterFlag* Ordered = (Order && Order->Task != EShooterSquadTask::None) ? Order->Flag.Get() : nullptr)
	{
		const bool bOwned = Ordered->GetOwnerTeam() == MyTeam;
		Best = Ordered;
		bBestToTake = !bOwned;
		bBestThreatened = bOwned && (Order->Task == EShooterSquadTask::Retake || Ordered->GetCapturingTeam() == OtherTeam || Ordered->GetTeamCount(OtherTeam) > 0);
		bOrderedGuard = bOwned && !bBestThreatened;
		++OrderedMoves;

		// Lot 22: the attack on a held flag goes in together. Until the team says go, the bot stops short of the flag, on
		// the side it comes from, at a place that keeps it out of the sight of the flag when there is one, and looks again
		// a moment later. A bot already on the flag fights on
		if (Order->bWait && bBestToTake && Order->Task == EShooterSquadTask::Attack)
		{
			const FVector FlagLocation = Ordered->GetActorLocation();
			const float ToFlag = static_cast<float>(FVector::Dist2D(FlagLocation, Here));

			if (ToFlag > 1500.0f)
			{
				const FVector Rally = FlagLocation + (Here - FlagLocation).GetSafeNormal2D() * FMath::Min(ToFlag, 2400.0f);
				FVector Post = Rally;
				FNavLocation OnNav;

				if (ToFlag < 3000.0f)
				{
					// arrived: a cover against the flag near here
					FindTacticalPoint(Rally, 0.0f, 700.0f, FlagLocation, false, true, Post);
					++WaveWaits;
				}
				else if (NavSystem && NavSystem->ProjectPointToNavigation(Rally, OnNav, FVector(400.0f, 400.0f, 500.0f)))
				{
					Post = OnNav.Location;
				}

				ObjectiveFlag = Ordered;
				NextObjectiveChoice = Now + 1.5;
				MoveForIntent(EShooterBotIntent::Capture, Post, 120.0f);
				return true;
			}
		}

		// the flank goes around first: a point on the side of the flag, then the flag
		if (Order->Role == EShooterSquadRole::Flank && bBestToTake && FlankStepFlag.Get() != Ordered
			&& FVector::DistSquared2D(Ordered->GetActorLocation(), Here) > FMath::Square(2200.0f))
		{
			FVector Around;
			FlankStepFlag = Ordered;

			if (FindFlankPoint(Ordered->GetActorLocation(), Around))
			{
				ObjectiveFlag = Ordered;
				NextObjectiveChoice = Now + 7.0;
				++Flanks;
				MoveForIntent(EShooterBotIntent::Capture, Around, 150.0f);
				return true;
			}
		}
	}

	if (!Best)
	{
		return false;
	}

	NextObjectiveChoice = Now + 6.0;

	if (bBestToTake || bBestThreatened)
	{
		// a place in the zone, not all on the pole
		FVector Goal = Best->GetActorLocation();
		FNavLocation Place;

		for (int32 Try = 0; Try < 4 && NavSystem; ++Try)
		{
			if (NavSystem->GetRandomReachablePointInRadius(Best->GetActorLocation(), Best->GetZoneRadius() * 0.6f, Place)
				&& Best->IsLocationInZone(Place.Location + FVector(0.0f, 0.0f, NPC->GetSimpleCollisionHalfHeight())))
			{
				Goal = Place.Location;
				break;
			}
		}

		ObjectiveFlag = Best;
		++ObjectiveMoves;
		ClearFocus(EAIFocusPriority::Gameplay);
		bPreAiming = false;
		MoveForIntent(bBestToTake ? EShooterBotIntent::Capture : EShooterBotIntent::Defend, Goal, 50.0f);

		if (!bBestToTake)
		{
			ObjectiveHoldUntil = Now + FMath::FRandRange(6.0f, 10.0f);
		}

		return true;
	}

	// every flag worth more is the team's and quiet: guard the best one for a while, a time out of two, else patrol.
	// Lot 22: always when the team ordered the guard
	if (bOrderedGuard || FMath::FRand() < 0.5f)
	{
		// Lot 24: a time out of two from an upper floor that overlooks the flag, when there is one (R4: the floor of the
		// command post above flag C; the bots spent 1.8 to 3.9 % of a Domination match upstairs, the flags kept them down)
		FVector Window, Watch;
		if (FMath::FRand() < 0.5f && FindHighGuardPost(Best, Here, Window, Watch))
		{
			ObjectiveFlag = Best;
			HighGuardWatch = Watch;
			bHighGuard = true;
			bHighGuardHeld = false;
			// the way up may be long: no new choice before the bot is there
			NextObjectiveChoice = Now + 25.0;
			ObjectiveHoldUntil = Now + 25.0;
			++ObjectiveMoves;
			++HighGuards;
			ClearFocus(EAIFocusPriority::Gameplay);
			bPreAiming = false;
			MoveForIntent(EShooterBotIntent::Defend, Window, 60.0f);
			return true;
		}

		FVector Post = Best->GetActorLocation();
		const ShooterTactics::FLevelCache& Cache = ShooterTactics::GetLevelCache(GetWorld());
		const FVector Axis(Cache.Across.Y, -Cache.Across.X, 0.0);
		const FVector Front = Best->GetActorLocation() + Axis * (MyTeam == 0 ? 1.0f : -1.0f) * 600.0f;

		if (FindTacticalPoint(Front, 0.0f, 800.0f, Front + Axis * (MyTeam == 0 ? 1.0f : -1.0f) * 2500.0f, true, false, Post))
		{
			ObjectiveFlag = Best;
			ObjectiveHoldUntil = Now + FMath::FRandRange(6.0f, 10.0f);
			++ObjectiveMoves;
			MoveForIntent(EShooterBotIntent::Defend, Post, 80.0f);
			return true;
		}
	}

	// patrol until the next choice: the roam points, as in the other modes
	ObjectiveFlag = nullptr;
	return false;
}

bool AShooterAIController::FindHighGuardPost(const AShooterFlag* Flag, const FVector& Here, FVector& OutWindow, FVector& OutWatch) const
{
	UWorld* World = GetWorld();
	if (!Flag || !World || !ShooterTactics::UseCoverAndWatch())
	{
		return false;
	}

	const FVector FlagLocation = Flag->GetActorLocation();
	const ShooterTactics::FLevelCache& Cache = ShooterTactics::GetLevelCache(World);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterHighGuard), false, GetPawn());
	float BestScore = -1.0e9f;
	bool bFound = false;

	for (TActorIterator<ATargetPoint> It(World); It; ++It)
	{
		// an upper floor near the flag: a high point within 30 m of it, at least 2 m above it
		if (!It->ActorHasTag(ShooterTactics::HighPointTag))
		{
			continue;
		}

		const FVector High = It->GetActorLocation();
		if (FVector::DistSquared2D(High, FlagLocation) > FMath::Square(3000.0f) || High.Z - FlagLocation.Z < 200.0f)
		{
			continue;
		}

		// its windows (cover points of the same floor) from which a standing bot sees the flag, free of allies
		for (const FVector& Cover : Cache.CoverPoints)
		{
			if (FMath::Abs(Cover.Z - High.Z) > 150.0f || FVector::DistSquared2D(Cover, High) > FMath::Square(900.0f) || GetCrowding(Cover) >= 1.0f)
			{
				continue;
			}

			if (World->LineTraceTestByChannel(Cover + FVector(0.0f, 0.0f, 150.0f), FlagLocation + FVector(0.0f, 0.0f, 100.0f), ECC_Visibility, Params))
			{
				continue;
			}

			// the nearest to the bot, a little chance
			const float Score = -static_cast<float>(FVector::Dist(Cover, Here)) / 1000.0f + FMath::FRandRange(0.0f, 1.0f);
			if (Score > BestScore)
			{
				BestScore = Score;
				OutWindow = Cover;
				// the flag and beyond: where the enemy comes from
				OutWatch = FlagLocation + (FlagLocation - Cover).GetSafeNormal2D() * 1500.0f;
				bFound = true;
			}
		}
	}

	return bFound;
}

bool AShooterAIController::IsFollowingPath() const
{
	return GetPathFollowingComponent() && GetPathFollowingComponent()->GetStatus() == EPathFollowingStatus::Moving;
}

void AShooterAIController::MoveForIntent(EShooterBotIntent NewIntent, const FVector& Goal, float Acceptance)
{
	// Lot 24: never into the zone of an air strike about to fall, but to get out of one. Out of it, a bot went back in to
	// reach the range of its weapon (the shotgun fights from 3 to 11 m) and stood in the zone at the first blast
	if (NewIntent != EShooterBotIntent::Retreat)
	{
		const UShooterSquadSubsystem* DangerSquad = UShooterSquadSubsystem::Get(this);
		const APawn* Mover = GetPawn();
		const AShooterNPC* MoverNPC = Cast<AShooterNPC>(Mover);
		FVector DangerCenter;
		float DangerRadius = 0.0f;

		if (DangerSquad && MoverNPC && DangerSquad->GetDanger(Goal, static_cast<int32>(MoverNPC->GetTeamByte()), DangerCenter, DangerRadius)
			&& !DangerSquad->GetDanger(Mover->GetActorLocation(), static_cast<int32>(MoverNPC->GetTeamByte()), DangerCenter, DangerRadius))
		{
			return;
		}
	}

	if (NewIntent != Intent)
	{
		IntentStartTime = GetWorld()->GetTimeSeconds();
	}

	Intent = NewIntent;
	IntentGoal = Goal;
	bHasIntentGoal = true;
	if (bLastPickWasCoverPoint)
	{
		++CoverPointPicks;
		bLastPickWasCoverPoint = false;
	}
	MoveToLocation(Goal, Acceptance, true, true, true, true);
}

void AShooterAIController::AssignLane()
{
	// the lane with the fewest bots of the team (ties: at random): the team spreads over the map
	int32 Counts[3] = { 0, 0, 0 };
	for (TActorIterator<AShooterAIController> It(GetWorld()); It; ++It)
	{
		if (*It != this && It->LaneIndex >= 0 && It->GetPawn() && GetPawn() && ShooterTeams::AreTeammates(It->GetPawn(), GetPawn()))
		{
			++Counts[It->LaneIndex];
		}
	}

	// Lot 20: at equal numbers the two side lanes fill before the middle one (five bots: two, one, two). The middle is the
	// shortest way between the bases and every fight drifts to it: it held more than half of the bots with two of five
	const float Load[3] = { static_cast<float>(Counts[0]), Counts[1] + (ShooterTactics::UseCoverAndWatch() ? 0.5f : 0.0f), static_cast<float>(Counts[2]) };
	const float Fewest = FMath::Min3(Load[0], Load[1], Load[2]);
	TArray<int32, TInlineAllocator<3>> Choices;
	for (int32 Lane = 0; Lane < 3; ++Lane)
	{
		if (Load[Lane] == Fewest)
		{
			Choices.Add(Lane);
		}
	}

	// Lot 20: among the least crowded lanes, the nearest to where the bot stands (it just spawned): it does not start
	// its life by crossing the base toward the far lane, through the fights of the others
	const int32 Here = GetPawn() ? GetLaneOf(GetPawn()->GetActorLocation()) : INDEX_NONE;
	if (Here >= 0)
	{
		int32 Nearest = 3;
		for (const int32 Lane : Choices)
		{
			Nearest = FMath::Min(Nearest, FMath::Abs(Lane - Here));
		}
		Choices.RemoveAll([Here, Nearest](int32 Lane) { return FMath::Abs(Lane - Here) != Nearest; });
	}
	LaneIndex = Choices[FMath::RandRange(0, Choices.Num() - 1)];
}

void AShooterAIController::Decide()
{
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());
	UWorld* World = GetWorld();
	const double Now = World->GetTimeSeconds();
	const FShooterBotDifficultyParams& Difficulty = NPC->GetDifficulty();
	const FVector Here = NPC->GetActorLocation();
	bool bMoving = GetPathFollowingComponent() && GetPathFollowingComponent()->GetStatus() == EPathFollowingStatus::Moving;
	const AShooterWeapon* Weapon = NPC->GetWeapon();
	const bool bReloading = Weapon && Weapon->IsReloading();
	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);

	if (LaneIndex < 0)
	{
		AssignLane();
	}

	// Lot 22: the team gives a role and an order. In team deathmatch the order names the lane: the push, the flank, the guard
	const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this);
	const FShooterSquadOrder* Order = Squad ? Squad->GetOrder(this) : nullptr;

	if (Order && Order->Lane != INDEX_NONE)
	{
		LaneIndex = Order->Lane;
	}

	// Lot 22: a place about to blow up (an air strike called on it): out of it, whatever else was going on, ducking
	// behind a cover included. Toward the nearest way out of every zone of the strike (its five zones overlap along its
	// line: going away from the middle of one could lead into the next)
	FVector DangerCenter;
	float DangerRadius = 0.0f;
	const bool bInDanger = Squad && Squad->GetDanger(Here, static_cast<int32>(NPC->GetTeamByte()), DangerCenter, DangerRadius);

	// Lot 23: an escape under way goes on while the bot is still inside the zone. The next decision, 0.6 to 1 s later,
	// sent it back to its fight or its cover and it stopped at the edge of the zone, inside it, until the escape was
	// planned again 1.5 s after the first (strike probe: the bots stood at 7.1 m of the line of a zone of 7.6 m, and
	// were still in it at the first blast one time in three). Arrived and still inside: a new way out at once
	if (bInDanger && bMoving && Now - LastDangerEscape <= 1.5)
	{
		return;
	}

	if (bInDanger)
	{
		FVector Away = (Here - DangerCenter).GetSafeNormal2D();
		Away = Away.IsNearlyZero() ? NPC->GetActorForwardVector() : Away;
		FVector Safe = DangerCenter + Away * (DangerRadius + 450.0f);

		TArray<FVector> Exits;
		Squad->GetDangerExits(Here, static_cast<int32>(NPC->GetTeamByte()), Exits);

		// Lot 23: a way out stays out of every zone 1.5 m short of it, on the side the bot comes from: put on the
		// navigation by a wall it could come back to the edge, and the bot stopping before it stood in the zone. The
		// first way out off the zones is kept in case none is clear. (Choosing among the six nearest by the length of
		// their path was tried and dropped: in the strike probe it left the bots in a passage along the line)
		const int32 Team = static_cast<int32>(NPC->GetTeamByte());
		bool bFoundClear = false;
		FVector FirstOut = Safe;
		bool bFoundOut = false;

		for (const FVector& Exit : Exits)
		{

			FNavLocation OnNav;
			FVector ExitCenter;
			float ExitRadius = 0.0f;

			if (!NavSystem || !NavSystem->ProjectPointToNavigation(Exit, OnNav, FVector(300.0f, 300.0f, 400.0f))
				|| Squad->GetDanger(OnNav.Location, Team, ExitCenter, ExitRadius))
			{
				continue;
			}

			if (!bFoundOut)
			{
				FirstOut = OnNav.Location;
				bFoundOut = true;
			}

			const FVector Short = OnNav.Location - (OnNav.Location - Here).GetSafeNormal2D() * 150.0f;

			if (!Squad->GetDanger(Short, Team, ExitCenter, ExitRadius))
			{
				Safe = OnNav.Location;
				bFoundClear = true;
				break;
			}
		}

		if (!bFoundClear && bFoundOut)
		{
			Safe = FirstOut;
		}

		LastDangerEscape = Now;
		++DangerEscapes;
		DuckUntil = 0.0;
		bHoldsLowCover = false;
		NPC->SetCoverCrouch(false);
		MoveForIntent(EShooterBotIntent::Retreat, Safe, 50.0f);
		return;
	}

	// crouch behind a low cover while reloading (the higher difficulties), up again otherwise
	if (bReloading && !bMoving && FMath::FRand() < Difficulty.CrouchChance)
	{
		NPC->SetCoverCrouch(true);
	}
	else if (!bReloading && NPC->IsCoverCrouching() && (TargetEnemy || bMoving) && Now >= DuckUntil)
	{
		NPC->SetCoverCrouch(false);
	}

	// Lot 20: behind the low cover it fights from, a bot that is hit goes down for a moment instead of standing in the fire,
	// then comes up again. Nothing else is decided while it is down
	if (bHoldsLowCover && FVector::DistSquared2D(Here, CoverHoldPosition) > FMath::Square(160.0f))
	{
		bHoldsLowCover = false;
	}

	if (DuckUntil > 0.0 && Now >= DuckUntil)
	{
		DuckUntil = 0.0;
		if (!bReloading)
		{
			NPC->SetCoverCrouch(false);
		}
	}

	if (bHoldsLowCover && !bMoving && DuckUntil == 0.0 && Now - LastDuckTime > 3.0 && ShooterTactics::UseCoverAndWatch())
	{
		bool bJustHit = false;
		for (const FShooterThreatInfo& Threat : Threats)
		{
			bJustHit |= Now - Threat.LastHurtMe < 1.0;
		}

		if (bJustHit && FMath::FRand() < 0.35f + 0.65f * Difficulty.CrouchChance)
		{
			DuckUntil = Now + FMath::FRandRange(0.9f, 1.7f);
			LastDuckTime = Now;
			++Ducks;
			NPC->SetCoverCrouch(true);
		}
	}

	if (Now < DuckUntil)
	{
		return;
	}

	const FShooterThreatInfo* Visible = TargetEnemy ? FindThreat(TargetEnemy) : nullptr;
	const bool bEngaging = Visible && Visible->bVisible;

	// 1. hurt in a fight: break the line of sight and fall back
	if ((bEngaging || (Visible && Now - Visible->LastHurtMe < 2.0)) && NPC->GetHealthRatio() < Difficulty.CoverHealthThreshold
		&& Now - LastRetreatTime > 6.0 && FMath::FRand() < Difficulty.CoverChance)
	{
		FVector Cover;
		const FVector Threat = Visible ? Visible->LastKnown : Here;
		const FVector Away = Here + (Here - Threat).GetSafeNormal2D() * 700.0f;
		if (FindTacticalPoint(Away, 200.0f, 1100.0f, Threat, false, true, Cover))
		{
			LastRetreatTime = Now;
			++Retreats;
			MoveForIntent(EShooterBotIntent::Retreat, Cover, 60.0f);
			return;
		}
	}

	// 1b. Lot 18: under fire (hit in the last second) even in good health: break the line of sight now, come back later
	// from another angle (the reposition below), rather than trading shots in the open
	if (Intent != EShooterBotIntent::TakeCover && Intent != EShooterBotIntent::Retreat && Now - LastSuppressedCoverTime > 5.0)
	{
		const FShooterThreatInfo* Shooter = nullptr;
		for (const FShooterThreatInfo& Threat : Threats)
		{
			if (Now - Threat.LastHurtMe < 1.0 && (!Shooter || Threat.LastHurtMe > Shooter->LastHurtMe))
			{
				Shooter = &Threat;
			}
		}

		if (Shooter && FMath::FRand() < Difficulty.SuppressedCoverChance)
		{
			FVector Cover;
			if (FindTacticalPoint(Here, 150.0f, 850.0f, Shooter->LastKnown, false, true, Cover))
			{
				LastSuppressedCoverTime = Now;
				++SuppressedCovers;
				FiringSince = Now;
				MoveForIntent(EShooterBotIntent::TakeCover, Cover, 60.0f);
				return;
			}
		}
	}

	// 2. fighting an enemy in view
	if (bEngaging)
	{
		// Lot 18: contact. A bot walking a patrol, a check or a support route stops to fight (it used to run and gun along
		// its route, so it never repositioned, side-stepped nor crouched). A move with a purpose goes on: cover, flank,
		// push, trade, a firing position
		if (bMoving && (Intent == EShooterBotIntent::Roam || Intent == EShooterBotIntent::Investigate || Intent == EShooterBotIntent::Search || Intent == EShooterBotIntent::Support))
		{
			StopMovement();
			bMoving = false;
			FiringSince = Now;
			FiringPosition = Here;
			Intent = EShooterBotIntent::Engage;
		}

		const float EnemyDistance = static_cast<float>(FVector::Dist(Visible->LastKnown, Here));

		// Lot 18: punish a mistake: an enemy hurt by the bot's hits, or reloading within earshot: close in and finish it
		// (not the snipers; not when the bot itself is hurt)
		const AShooterWeapon* EnemyWeapon = ShooterTactics::GetWeaponOf(TargetEnemy);
		const bool bEnemyReloading = EnemyWeapon && EnemyWeapon->IsReloading() && EnemyDistance < 2000.0f;
		if (Role != EShooterBotRole::Anchor && !bMoving && (GetHealthRatioOf(TargetEnemy) < 0.45f || bEnemyReloading)
			&& NPC->GetHealthRatio() > 0.5f && Now - LastPushTime > 4.0 && FMath::FRand() < Difficulty.PushChance)
		{
			FVector Closer;
			const FVector Toward = Here + (Visible->LastKnown - Here).GetSafeNormal2D() * FMath::Min(EnemyDistance * 0.5f, 900.0f);
			if (FindTacticalPoint(Toward, 0.0f, 450.0f, Visible->LastKnown, true, false, Closer))
			{
				LastPushTime = Now;
				++Pushes;
				MoveForIntent(EShooterBotIntent::Push, Closer, 60.0f);
				return;
			}
		}

		// Lot 20: at contact, a firing position behind something low, a few steps away: from there the bot shoots standing
		// and goes down to reload or when it is hit. Not at close range, not when it already stands behind one.
		// (over a 300 s match only 15 % of the fighting time was spent near a cover of the map)
		if (!bMoving && EnemyDistance > 700.0f && Now - LastFiringCoverTime > 7.0 && ShooterTactics::UseCoverAndWatch())
		{
			LastFiringCoverTime = Now;

			const FVector Feet = Here - FVector(0.0f, 0.0f, NPC->GetSimpleCollisionHalfHeight());
			const FVector EnemyEye = Visible->LastKnown + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight);
			FCollisionQueryParams LowParams(SCENE_QUERY_STAT(ShooterBotLowCover), false, NPC);
			const bool bBehindLow = World->LineTraceTestByChannel(EnemyEye, Feet + FVector(0.0f, 0.0f, 70.0f), ECC_Visibility, LowParams);

			if (bBehindLow)
			{
				// already behind something: it is the cover it holds
				CoverHoldPosition = Here;
				bHoldsLowCover = true;
			}
			else if (FMath::FRand() < FMath::Min(1.0f, Difficulty.CoverChance * 1.35f))
			{
				// two draws of candidates (a dozen points each, and the cover points of the level around)
				for (int32 Try = 0; Try < 2; ++Try)
				{
					FVector Cover;
					bool bLowCover = false;
					if (FindTacticalPoint(Here, 0.0f, 900.0f, Visible->LastKnown, true, false, Cover, &bLowCover) && bLowCover
						&& FVector::DistSquared2D(Cover, Here) > FMath::Square(120.0f))
					{
						++FiringCovers;
						FiringSince = Now;
						FiringPosition = Cover;
						CoverHoldPosition = Cover;
						bHoldsLowCover = true;
						MoveForIntent(EShooterBotIntent::Reposition, Cover, 45.0f);
						return;
					}
				}

				// nothing low enough around: look again in three seconds, the fight will have moved
				LastFiringCoverTime = Now - 4.0;
			}
		}

		// Lot 18: side-step while shooting (a still target is an easy one). Lot 20: not out of the cover it holds
		if (!bMoving && !bHoldsLowCover && NavSystem && Now - LastStrafeTime > 1.2 && FMath::FRand() < Difficulty.StrafeChance)
		{
			const FVector Side = FVector::CrossProduct((Visible->LastKnown - Here).GetSafeNormal2D(), FVector::UpVector) * (FMath::RandBool() ? 1.0f : -1.0f);
			FNavLocation Step;
			if (NavSystem->ProjectPointToNavigation(Here + Side * FMath::FRandRange(180.0f, 340.0f), Step, FVector(60.0f, 60.0f, 120.0f))
				&& FMath::Abs(Step.Location.Z - (Here.Z - NPC->GetSimpleCollisionHalfHeight())) < 60.0f)
			{
				LastStrafeTime = Now;
				++Strafes;
				MoveForIntent(EShooterBotIntent::Strafe, Step.Location, 30.0f);
				return;
			}
		}

		// reloading: behind something first
		if (bReloading && Intent != EShooterBotIntent::TakeCover && FMath::FRand() < Difficulty.CoverChance)
		{
			FVector Cover;
			if (FindTacticalPoint(Here, 150.0f, 900.0f, Visible->LastKnown, false, true, Cover))
			{
				++CoverTakes;
				MoveForIntent(EShooterBotIntent::TakeCover, Cover, 60.0f);
				return;
			}
		}

		// shot from the same place long enough: another firing position, from the side
		const float Reposition = Difficulty.RepositionAfter * FMath::FRandRange(0.7f, 1.3f);
		if (Reposition > 0.0f && Now - FiringSince > Reposition && !bMoving)
		{
			FVector Next;
			const FVector Side = FVector::CrossProduct((Visible->LastKnown - Here).GetSafeNormal2D(), FVector::UpVector) * (FMath::RandBool() ? 1.0f : -1.0f);
			if (FindTacticalPoint(Here + Side * 600.0f, 250.0f, 900.0f, Visible->LastKnown, true, false, Next))
			{
				++Repositions;
				FiringSince = Now;
				FiringPosition = Next;
				MoveForIntent(EShooterBotIntent::Reposition, Next, 60.0f);
				return;
			}
		}

		// out of the comfortable range of the weapon: move into it while shooting
		const float Distance = static_cast<float>(FVector::Dist(Visible->LastKnown, Here));
		const FVector2D Range = GetPreferredRange();
		if (!bMoving && (Distance > Range.Y * 1.2f || Distance < Range.X * 0.6f))
		{
			FVector Better;
			const FVector Toward = Here + (Visible->LastKnown - Here).GetSafeNormal2D() * (Distance - (Range.X + Range.Y) * 0.5f);
			if (FindTacticalPoint(Toward, 0.0f, 700.0f, Visible->LastKnown, true, false, Better))
			{
				MoveForIntent(EShooterBotIntent::Engage, Better, 60.0f);
				return;
			}
		}

		if (Intent != EShooterBotIntent::Reposition || !bMoving)
		{
			Intent = EShooterBotIntent::Engage;
		}
		return;
	}

	// 3. an enemy known out of view (lost from sight, heard, shared by an ally)
	if (const FShooterThreatInfo* Known = GetBestKnownThreat())
	{
		// Lot 21, Domination: a bot taking a flag stays on it and watches where the enemy was; a bot on its way to a flag
		// keeps going unless the enemy is close
		if (IsTakingFlag())
		{
			SetFocalPoint(Known->LastKnown + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
			bPreAiming = true;
			DecideObjective(Now, Here, bMoving);
			return;
		}

		if (Intent == EShooterBotIntent::Capture && bMoving && FVector::DistSquared2D(Known->LastKnown, Here) > FMath::Square(1400.0f))
		{
			return;
		}

		// Lot 22, Domination: the order of the team comes before an enemy that is only known (lost from sight, heard, told
		// by an ally), unless that enemy is close: the bot keeps the flag it guards, or goes on to the flag it is sent to.
		// Since the bots tell each other what they see, a bot nearly always knows of an enemy somewhere: it left its flag
		// to go and look, and a team killed as many as the other without holding anything (61 to 27 with 33 eliminations
		// against 29)
		if (Order && Order->Task != EShooterSquadTask::None && Order->Flag.IsValid()
			&& FVector::DistSquared2D(Known->LastKnown, Here) > FMath::Square(1400.0f) && DecideObjective(Now, Here, bMoving))
		{
			++OrdersKept;
			return;
		}

		// Lot 22: hurt and behind its cover, it stays there while its health comes back, watching where the enemy was. Then it
		// comes out to a place it can shoot from, a few steps away, instead of walking straight to where the enemy was seen
		if ((Intent == EShooterBotIntent::TakeCover || Intent == EShooterBotIntent::Retreat) && !bMoving && Now - Known->LastSeen < 12.0)
		{
			if (NPC->GetHealthRatio() < 0.65f && Now - IntentStartTime < 9.0)
			{
				if (!bPreAiming)
				{
					++CoverHeals;
					SetFocalPoint(Known->LastKnown + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
					bPreAiming = true;
				}

				NPC->SetCoverCrouch(true);
				ObjectiveHoldUntil = Now + 1.5;
				return;
			}

			FVector Out;
			if (Now - LastPeekTime > 3.0 && FindTacticalPoint(Here, 80.0f, 420.0f, Known->LastKnown, true, false, Out))
			{
				LastPeekTime = Now;
				++Peeks;
				NPC->SetCoverCrouch(false);
				FiringSince = Now;
				FiringPosition = Out;
				MoveForIntent(EShooterBotIntent::Reposition, Out, 45.0f);
				return;
			}
		}

		// Lot 18: where it probably is now (its last movement, higher difficulties), not only where it was seen
		const FVector Predicted = PredictThreatLocation(*Known);

		// Lot 18: a hurt enemy that just broke the line of sight: chase it before it heals behind a wall
		if (Role != EShooterBotRole::Anchor && Intent != EShooterBotIntent::Push && Now - Known->LastSeen < 4.0 && GetHealthRatioOf(Known->Actor.Get()) < 0.45f
			&& NPC->GetHealthRatio() > 0.5f && Now - LastPushTime > 4.0 && FMath::FRand() < Difficulty.PushChance)
		{
			LastPushTime = Now;
			++Pushes;
			MoveForIntent(EShooterBotIntent::Push, Predicted, 80.0f);
			return;
		}

		if ((Intent == EShooterBotIntent::Push || Intent == EShooterBotIntent::Trade) && bMoving)
		{
			return;
		}

		// Lot 18: arrived where it was expected and nothing: search a little further, twice, then let it fade
		if ((Intent == EShooterBotIntent::Investigate || Intent == EShooterBotIntent::Search || Intent == EShooterBotIntent::Push)
			&& !bMoving && bHasIntentGoal && FVector::DistSquared2D(IntentGoal, Here) < FMath::Square(320.0f) && Now - Known->LastSeen > 1.5)
		{
			if (SearchedActor.Get() != Known->Actor.Get())
			{
				SearchedActor = Known->Actor;
				SearchSteps = 0;
			}

			if (SearchSteps < 2 && NavSystem)
			{
				// ahead along its movement, else around the place
				const FVector Ahead = Predicted + Known->LastVelocity.GetSafeNormal2D() * 500.0f * Difficulty.PredictLostTarget;
				FNavLocation Next;
				if (NavSystem->GetRandomReachablePointInRadius(Ahead, 700.0f, Next) && FVector::DistSquared2D(Next.Location, Here) > FMath::Square(300.0f))
				{
					++SearchSteps;
					++Searches;
					MoveForIntent(EShooterBotIntent::Search, Next.Location, 100.0f);
					return;
				}
			}
			else
			{
				// nothing found: the memory of it fades now
				FShooterThreatInfo& Lost = FindOrAddThreat(Known->Actor.Get());
				Lost.Awareness = FMath::Min(Lost.Awareness, 0.25f);
				Lost.LastSeen = Lost.LastHeard = FMath::Min(Lost.LastSeen, Now - Difficulty.MemoryDuration);
				SearchSteps = 0;
				SearchedActor = nullptr;
				return;
			}
		}

		// an ally already engages it, or the role and the difficulty want it: attack it from another angle
		FVector Ignored;
		const bool bAllyEngages = IsFightingNear(Known->LastKnown, 3500.0f, Ignored);
		// Lot 22: the flank of the team goes around most of the time, whatever the difficulty
		const bool bSquadFlank = Order && Order->Role == EShooterSquadRole::Flank;
		const float FlankChance = bSquadFlank ? FMath::Max(Difficulty.FlankChance * 2.5f, 0.6f)
			: Difficulty.FlankChance * (bAllyEngages ? 1.6f : 1.0f) * (Role == EShooterBotRole::Rusher ? 1.3f : (Role == EShooterBotRole::Anchor ? 0.3f : 1.0f));

		if (Intent != EShooterBotIntent::Flank && Now - LastFlankTime > 8.0 && FMath::FRand() < FlankChance)
		{
			FVector Flank;
			if (FindFlankPoint(Known->LastKnown, Flank))
			{
				LastFlankTime = Now;
				++Flanks;
				MoveForIntent(EShooterBotIntent::Flank, Flank, 80.0f);
				return;
			}
		}

		if (Intent == EShooterBotIntent::Flank && bMoving)
		{
			return;
		}

		// an anchor (sniper) holds its angle on the place, the others go and check it from a firing position near it
		if (Role == EShooterBotRole::Anchor && FVector::Dist(Known->LastKnown, Here) > 2500.0f)
		{
			if (!bPreAiming)
			{
				SetFocalPoint(Known->LastKnown + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
				bPreAiming = true;
			}
			Intent = EShooterBotIntent::Investigate;
			return;
		}

		if (Intent == EShooterBotIntent::Search && bMoving)
		{
			return;
		}

		if (Intent != EShooterBotIntent::Investigate || !bMoving || FVector::Dist(IntentGoal, Predicted) > 600.0f)
		{
			FVector Check = Predicted;
			FindTacticalPoint(Predicted, 200.0f, 800.0f, Predicted, true, false, Check);
			++Investigations;
			MoveForIntent(EShooterBotIntent::Investigate, Check, 100.0f);
		}
		return;
	}

	// 3b. Lot 21, Domination: the flags come before the patrol
	if (DecideObjective(Now, Here, bMoving))
	{
		return;
	}

	// Lot 22: the support stays with its assault: left behind, it comes back to a place beside it
	if (Order && Order->Role == EShooterSquadRole::Support && Now - LastBuddyMove > 3.0)
	{
		if (const APawn* Buddy = Order->Buddy.Get(); Buddy && ShooterTeams::IsActorAlive(Buddy) && FVector::DistSquared2D(Buddy->GetActorLocation(), Here) > FMath::Square(1300.0f))
		{
			FVector Beside;
			const FVector Ahead = Buddy->GetActorLocation() + Buddy->GetVelocity().GetSafeNormal2D() * 300.0f;

			if (FindTacticalPoint(Ahead, 250.0f, 700.0f, Ahead + Buddy->GetActorForwardVector() * 2000.0f, false, false, Beside))
			{
				LastBuddyMove = Now;
				++BuddyMoves;
				MoveForIntent(EShooterBotIntent::Support, Beside, 120.0f);
				return;
			}
		}
	}

	// 4. nothing known: an ally in a fight not too far, go and help it
	FVector AllyThreat;
	if (Intent != EShooterBotIntent::Support && IsFightingNear(Here, 5000.0f, AllyThreat) && FMath::FRand() < Difficulty.SupportChance
		&& (LaneIndex < 0 || GetLaneOf(AllyThreat) == LaneIndex || FVector::DistSquared2D(AllyThreat, Here) < FMath::Square(LaneLeashDistance)))
	{
		FVector Help;
		if (FindTacticalPoint(AllyThreat, 800.0f, 1800.0f, AllyThreat, true, false, Help))
		{
			++Supports;
			MoveForIntent(EShooterBotIntent::Support, Help, 100.0f);
			return;
		}
	}

	// 5. roam: through the map, by roam points the allies don't take.
	// Lot 20: a point is reached on its own floor only. Judged on the map, a bot at the foot of the stairs had "reached" the
	// room above and left for the next point: the bots never went upstairs
	if (Now < RoamHoldUntil)
	{
		return;
	}

	const float FeetZ = static_cast<float>(Here.Z) - NPC->GetSimpleCollisionHalfHeight();
	const bool bSameFloor = bHasIntentGoal && FMath::Abs(static_cast<float>(IntentGoal.Z) - FeetZ) < 180.0f;

	// Lot 20: arrived at a window of an upper floor: watch through it for a while before leaving
	if (Intent == EShooterBotIntent::Roam && bHasHighWatchPoint && !bHeldRoamPoint && !bMoving && bSameFloor
		&& FVector::DistSquared2D(IntentGoal, Here) < FMath::Square(200.0f))
	{
		bHeldRoamPoint = true;
		++HighHolds;
		// Lot 24: the others watch 7 to 11 s (5 to 9 before)
		RoamHoldUntil = Now + ((Role == EShooterBotRole::Anchor) ? FMath::FRandRange(12.0f, 18.0f) : FMath::FRandRange(7.0f, 11.0f));
		SetFocalPoint(HighWatchPoint + FVector(0.0f, 0.0f, ShooterTactics::EyeHeight), EAIFocusPriority::Gameplay);
		bPreAiming = true;
		return;
	}

	// on its way to a window the bot walks all the way: the usual "close enough" (6 m) would send it away before it gets there
	const bool bGoingToWindow = Intent == EShooterBotIntent::Roam && bHasHighWatchPoint && !bHeldRoamPoint;

	if (!bMoving || (!bGoingToWindow && bSameFloor && FVector::DistSquared2D(IntentGoal, Here) < FMath::Square(RoamPointReachedDistance)))
	{
		FVector Roam;
		if (PickRoamPoint(Roam))
		{
			ClearFocus(EAIFocusPriority::Gameplay);
			bPreAiming = false;
			MoveForIntent(EShooterBotIntent::Roam, Roam, 120.0f);
		}
	}
}
