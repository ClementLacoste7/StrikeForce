// Copyright Epic Games, Inc. All Rights Reserved.


#include "Variant_Shooter/AI/ShooterAIController.h"
#include "ShooterNPC.h"
#include "Components/StateTreeAIComponent.h"
#include "Perception/AIPerceptionComponent.h"
#include "ShooterGameState.h"
#include "Navigation/PathFollowingComponent.h"
#include "AI/Navigation/PathFollowingAgentInterface.h"
#include "Engine/TargetPoint.h"
#include "EngineUtils.h"
#include "NavigationSystem.h"
#include "StrikeForce.h"
#include "ShooterWeapon.h"
#include "Perception/AISenseConfig_Sight.h"
#include "Perception/AISense_Sight.h"
#include "TimerManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "ShooterSquadSubsystem.h"
#include "HAL/IConsoleManager.h"

namespace ShooterMakeWay
{
	/** Lot 24: switch of MakeWayForPlayer, to measure the same build with and without it (environment SF_BOTS_MAKEWAY=0
	 *  turns it off at the first use, in any build) */
	TAutoConsoleVariable<int32> CVarMakeWay(TEXT("sf.Bots.MakeWay"), 1,
		TEXT("1: an ally bot steps aside when a human player of its team walks into it or looks at it from less than a meter. 0: it holds its place, as before."),
		ECVF_Cheat);

	bool IsOn()
	{
		static const bool bEnvironmentOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_BOTS_MAKEWAY")) == TEXT("0");
		return !bEnvironmentOff && CVarMakeWay.GetValueOnGameThread() != 0;
	}
}

AShooterAIController::AShooterAIController()
{
	// create the StateTree component
	StateTreeAI = CreateDefaultSubobject<UStateTreeAIComponent>(TEXT("StateTreeAI"));

	// create the AI perception component. It will be configured in BP
	AIPerception = CreateDefaultSubobject<UAIPerceptionComponent>(TEXT("AIPerception"));

	// subscribe to the AI perception delegates
	AIPerception->OnTargetPerceptionUpdated.AddDynamic(this, &AShooterAIController::OnPerceptionUpdated);
	AIPerception->OnTargetPerceptionForgotten.AddDynamic(this, &AShooterAIController::OnPerceptionForgotten);
}

void AShooterAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	// ensure we're possessing an NPC
	if (AShooterNPC* NPC = Cast<AShooterNPC>(InPawn))
	{
		// add the team tag to the pawn
		NPC->Tags.Add(TeamTag);

		// subscribe to the pawn's OnDeath delegate
		NPC->OnPawnDeath.AddDynamic(this, &AShooterAIController::OnPawnDeath);
	}

	// a controller spawned during gameplay (e.g. for a respawned NPC) begins play before possessing its pawn,
	// so its StateTree could not start in BeginPlay. Start it now that the pawn is available.
	// Controllers of NPCs placed in the level possess before begin play and start their StateTree normally.
	// Lot 17: with the tactical brain, the StateTree stays off
	if (bUseTacticalBrain)
	{
		if (StateTreeAI->IsRunning())
		{
			StateTreeAI->StopLogic(TEXT("Lot 17 tactical brain"));
		}

		// the role comes from the class: SMG / AKS close in, sniper holds, rifles in between
		if (const AShooterNPC* RoleNPC = Cast<AShooterNPC>(InPawn))
		{
			const FName ClassId = RoleNPC->GetBotClassId();
			Role = ClassId == FName("Scout") ? EShooterBotRole::Rusher : (ClassId == FName("Sniper") ? EShooterBotRole::Anchor : EShooterBotRole::Rifleman);
		}

		Threats.Reset();
		Intent = EShooterBotIntent::Roam;
		bHasIntentGoal = false;
		LastBrainTime = GetWorld()->GetTimeSeconds();
		NextDecisionTime = LastBrainTime + FMath::FRandRange(0.1f, 0.5f);
		GetWorldTimerManager().SetTimer(BrainTimer, this, &AShooterAIController::BrainTick, 0.1f, true, FMath::FRandRange(0.02f, 0.1f));
	}
	else if (HasActorBegunPlay() && !StateTreeAI->IsRunning())
	{
		StateTreeAI->StartLogic();
	}

	// Lot 16: the eyes of the difficulty (sight cone of the perception)
	if (const AShooterNPC* NPC = Cast<AShooterNPC>(InPawn))
	{
		if (UAISenseConfig_Sight* Sight = AIPerception->GetSenseConfig<UAISenseConfig_Sight>())
		{
			Sight->PeripheralVisionAngleDegrees = NPC->GetDifficulty().SightHalfAngle;
			AIPerception->RequestStimuliListenerUpdate();
		}
	}

	// Lot 16: the watchdog keeps the behavior alive (see WatchdogTick)
	GetWorldTimerManager().SetTimer(WatchdogTimer, this, &AShooterAIController::WatchdogTick, 0.5f, true, 0.5f + FMath::FRand() * 0.5f);
}

bool AShooterAIController::IsBehaviorRunning() const
{
	if (bUseTacticalBrain)
	{
		return GetWorldTimerManager().IsTimerActive(BrainTimer);
	}

	return StateTreeAI && StateTreeAI->IsRunning();
}

void AShooterAIController::WatchdogTick()
{
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());

	if (!NPC || NPC->IsDead())
	{
		return;
	}

	const FShooterBotDifficultyParams& Difficulty = NPC->GetDifficulty();

	// 1. the StateTree stopped (a state that failed without a transition ends the tree): start it again.
	// Lot 17: the tactical brain drives the bot instead
	if (!bUseTacticalBrain && !StateTreeAI->IsRunning())
	{
		++StateTreeRestarts;
		UE_LOG(LogStrikeForce, Log, TEXT("'%s': behavior StateTree not running, restarted (%d)."), *GetNameSafe(this), StateTreeRestarts);
		StateTreeAI->StartLogic();
	}

	// 2. no target, no movement, no path: after the idle timeout of the difficulty, head for the fight
	const bool bMoving = NPC->GetVelocity().SizeSquared2D() > FMath::Square(30.0f);
	const bool bFollowingPath = GetPathFollowingComponent() && GetPathFollowingComponent()->GetStatus() == EPathFollowingStatus::Moving;

	// walking in place (a move that never gets anywhere): the same rescue, after twice the idle timeout
	const FVector Here = NPC->GetActorLocation();
	if (TargetEnemy || FVector::DistSquared(Here, AnchorLocation) > FMath::Square(100.0f))
	{
		AnchorLocation = Here;
		NoProgressSeconds = 0.0f;
	}
	else
	{
		NoProgressSeconds += 0.5f;
	}

	if (NoProgressSeconds >= Difficulty.IdleTimeout * 2.0f)
	{
		NoProgressSeconds = 0.0f;
		IdleSeconds = Difficulty.IdleTimeout;
		StopMovement();
	}

	// Lot 20: held in place while it follows a path. Seen in the matches of R4: a path that ran along the rock of lane A put
	// the bot against the low steep foot of the rock (the navigation runs over it, a capsule 55 cm in radius does not pass),
	// and it walked in place for ten seconds, until the rescues above. It now hops back and to one side after 1.5 s, toward
	// ground it can stand on, and its next decision takes a new path from there
	BlockedSeconds = (bFollowingPath && !bMoving && !NPC->GetCharacterMovement()->IsFalling()) ? BlockedSeconds + 0.5f : 0.0f;

	if (BlockedSeconds >= 1.5f)
	{
		BlockedSeconds = 0.0f;
		NoProgressSeconds = 0.0f;

		const FVector Back = -NPC->GetActorForwardVector();
		const FVector Right = FVector::CrossProduct(FVector::UpVector, Back);
		const float FirstSide = FMath::RandBool() ? 1.0f : -1.0f;
		FVector Away = Back;

		if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
		{
			// the side where there is ground to land on, 1.5 m away.
			// Lot 24: and nothing in between. Seen on Varnovo: a bot walking along a row of T-walls rode up the 46 cm foot
			// and stopped at a joint; the ground found 1.5 m to its side was on the other side of the wall, so every hop
			// went into the wall and put it back on the foot (ten seconds, five hops). A direction is kept only if the way
			// is clear at the waist and at the knees
			FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterUnstick), false, NPC);
			for (const FVector& Direction : { (Back * 0.6f + Right * FirstSide * 0.8f).GetSafeNormal(), (Back * 0.6f - Right * FirstSide * 0.8f).GetSafeNormal(), Back,
				(Right * FirstSide).GetSafeNormal(), (-Right * FirstSide).GetSafeNormal() })
			{
				FHitResult Hit;
				const FVector End = Here + Direction * 150.0f;
				if (GetWorld()->LineTraceSingleByChannel(Hit, Here, End, ECC_Visibility, Params)
					|| GetWorld()->LineTraceSingleByChannel(Hit, Here - FVector(0.0f, 0.0f, 50.0f), End - FVector(0.0f, 0.0f, 50.0f), ECC_Visibility, Params))
				{
					continue;
				}

				FNavLocation Landing;
				if (NavSystem->ProjectPointToNavigation(End, Landing, FVector(60.0f, 60.0f, 200.0f)))
				{
					Away = Direction;
					break;
				}
			}
		}

		StopMovement();
		NPC->LaunchCharacter(Away * 380.0f + FVector(0.0f, 0.0f, 300.0f), true, true);
		++Unsticks;
		UE_LOG(LogStrikeForce, Log, TEXT("'%s': held in place on its path at %s, hops aside (%d)."), *GetNameSafe(this), *Here.ToCompactString(), Unsticks);
	}

	// Lot 17: a bot holding an angle on a known enemy (sniper) is not idle
	// Lot 20: nor is a bot watching from a window of an upper floor
	// Lot 21: nor is a bot standing on a flag, or guarding one
	const bool bHoldingAngle = bUseTacticalBrain && ((Intent == EShooterBotIntent::Investigate && GetBestKnownThreat() != nullptr) || IsWatchingFromHighPoint()
		|| GetWorld()->GetTimeSeconds() < ObjectiveHoldUntil);

	if (!TargetEnemy && !bHoldingAngle && (!(bMoving || bFollowingPath) || IdleSeconds >= Difficulty.IdleTimeout))
	{
		IdleSeconds += 0.5f;

		if (IdleSeconds >= Difficulty.IdleTimeout)
		{
			IdleSeconds = 0.0f;

			// still where the last rescue left it: the bot stands off the navigation (a ledge, a plinth), no path can start
			// there. It hops toward the nearest navigable ground, as a player would jump down
			if (FVector::DistSquared(Here, LastRescueLocation) < FMath::Square(80.0f))
			{
				if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
				{
					FNavLocation Nearest;
					if (NavSystem->ProjectPointToNavigation(Here, Nearest, FVector(600.0f, 600.0f, 500.0f)))
					{
						FVector Toward = (Nearest.Location - Here) * FVector(1.0f, 1.0f, 0.0f);
						Toward = Toward.SizeSquared() > 1.0f ? Toward.GetSafeNormal() : NPC->GetActorForwardVector();
						NPC->LaunchCharacter(Toward * 420.0f + FVector(0.0f, 0.0f, 380.0f), true, true);
						++Unsticks;
						UE_LOG(LogStrikeForce, Log, TEXT("'%s': stuck off the navigation at %s, hops toward it (%d)."), *GetNameSafe(this), *GetPawn()->GetActorLocation().ToCompactString(), Unsticks);
					}
				}
			}

			LastRescueLocation = Here;
			HeadForTheFight();
		}
	}
	else
	{
		IdleSeconds = 0.0f;
	}

	// 3. in a fight: hurt or reloading, fall back to a cover out of sight of the target (difficulty: chance and threshold)
	const double Now = GetWorld()->GetTimeSeconds();
	const AShooterWeapon* Weapon = NPC->GetWeapon();
	const bool bNeedsCover = NPC->GetHealthRatio() < Difficulty.CoverHealthThreshold || (Weapon && Weapon->IsReloading());

	if (!bUseTacticalBrain && TargetEnemy && bNeedsCover && Now - LastCoverTime > CoverCooldown)
	{
		LastCoverTime = Now;

		FVector Cover;
		if (FMath::FRand() < Difficulty.CoverChance && FindCoverPoint(TargetEnemy, Cover))
		{
			++CoverMoves;
			MoveToLocation(Cover, 50.0f, true, true, true, false);
		}
	}
}

bool AShooterAIController::MakeWayForPlayer(double Now)
{
	// Lot 24: seen in the films of the demo and the review matches of the cycle 11: an ally bot holding a flag or an angle
	// stood against the player, its head filling a quarter of the picture, and the automatic player pushed into it for
	// five seconds (R4, Domination). Bots do not avoid one another (no RVO), and a human player cannot push a character.
	// A bot the player walks into, or stands looking at from less than a meter, now steps aside, on its side of the
	// player's way; its decisions wait until it is there (1.5 s at most), its aim and its fire go on
	AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());
	UWorld* World = GetWorld();

	if (!NPC || !World || !ShooterMakeWay::IsOn())
	{
		return false;
	}

	if (Now < YieldUntil)
	{
		if (IsFollowingPath())
		{
			return true;
		}

		// there, or held on the way: its decisions take over again
		YieldUntil = 0.0;
		return false;
	}

	const FVector Here = NPC->GetActorLocation();
	const FVector Flat(1.0f, 1.0f, 0.0f);

	// never instead of the way out of an air strike
	FVector DangerCenter;
	float DangerRadius = 0.0f;
	if (const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this); Squad && Squad->GetDanger(Here, static_cast<int32>(NPC->GetTeamByte()), DangerCenter, DangerRadius))
	{
		return false;
	}

	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		const ACharacter* Player = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;

		if (!Player || !ShooterTeams::AreTeammates(Player, NPC))
		{
			continue;
		}

		const FVector PlayerLocation = Player->GetActorLocation();
		const FVector ToBot = (Here - PlayerLocation) * Flat;
		const float Distance = ToBot.Size();

		if (Distance > 130.0f || Distance < 1.0f || FMath::Abs(Here.Z - PlayerLocation.Z) > 120.0f)
		{
			continue;
		}

		const FVector ToBotDir = ToBot / Distance;

		// the way the player goes, or wants to go when the bot holds it in place (its input, not its speed)
		FVector Way = Player->GetCharacterMovement() ? Player->GetCharacterMovement()->GetCurrentAcceleration() * Flat : FVector::ZeroVector;
		Way = Way.SizeSquared() > 1.0f ? Way.GetSafeNormal() : (Player->GetVelocity() * Flat).GetSafeNormal();
		const FVector Look = (PC->GetControlRotation().Vector() * Flat).GetSafeNormal();
		const bool bWalksInto = !Way.IsNearlyZero() && FVector::DotProduct(Way, ToBotDir) > 0.35f;

		// a bot already walking out of the picture is left to it
		const FVector BotVelocity = NPC->GetVelocity() * Flat;
		const bool bLeaving = BotVelocity.SizeSquared() > FMath::Square(150.0f) && FVector::DotProduct(BotVelocity.GetSafeNormal(), ToBotDir) > -0.2f;
		const bool bInTheFace = Distance < 100.0f && !Look.IsNearlyZero() && FVector::DotProduct(Look, ToBotDir) > 0.7f && !bLeaving;

		if (!bWalksInto && !bInTheFace)
		{
			continue;
		}

		// aside from the line the player follows, on the side the bot already stands; the other side only if that one is
		// walled, then back along the player's way
		const FVector Forward = bWalksInto ? Way : Look;
		const FVector Right = FVector::CrossProduct(FVector::UpVector, Forward);
		const float Side = FVector::DotProduct(ToBot, Right) >= 0.0f ? 1.0f : -1.0f;
		UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterMakeWay), false, NPC);
		Params.AddIgnoredActor(Player);
		FCollisionObjectQueryParams Walls(ECC_WorldStatic);
		Walls.AddObjectTypesToQuery(ECC_WorldDynamic);

		for (const FVector& Step : { Right * Side * 170.0f + Forward * 40.0f, Right * Side * 160.0f - Forward * 60.0f, -Right * Side * 170.0f + Forward * 60.0f, Forward * 220.0f })
		{
			const FVector End = Here + Step;
			FHitResult Hit;
			FNavLocation Landing;

			if (World->LineTraceSingleByObjectType(Hit, Here, End, Walls, Params)
				|| World->LineTraceSingleByObjectType(Hit, Here - FVector(0.0f, 0.0f, 50.0f), End - FVector(0.0f, 0.0f, 50.0f), Walls, Params)
				|| !NavSystem || !NavSystem->ProjectPointToNavigation(End, Landing, FVector(50.0f, 50.0f, 150.0f)))
			{
				continue;
			}

			MoveToLocation(Landing.Location, 30.0f, false, true, false, true);
			YieldUntil = Now + 1.5;
			++Yields;
			UE_LOG(LogStrikeForce, Log, TEXT("'%s': makes way for '%s' at %s (%d)."), *GetNameSafe(this), *GetNameSafe(Player), *Here.ToCompactString(), Yields);
			return true;
		}
	}

	return false;
}

void AShooterAIController::HeadForTheFight()
{
	const APawn* ControlledPawn = GetPawn();
	UWorld* World = GetWorld();

	if (!ControlledPawn || !World)
	{
		return;
	}

	// a roam point far from here (the roam points are spread over the three lanes), else a reachable point around
	TArray<AActor*> Far;

	for (TActorIterator<ATargetPoint> It(World); It; ++It)
	{
		if (It->ActorHasTag(RoamPointTag) && FVector::DistSquared2D(It->GetActorLocation(), ControlledPawn->GetActorLocation()) > FMath::Square(RoamPointReachedDistance * 3.0f))
		{
			Far.Add(*It);
		}
	}

	FVector Destination = ControlledPawn->GetActorLocation();

	if (!Far.IsEmpty())
	{
		AActor* Point = Far[FMath::RandRange(0, Far.Num() - 1)];
		CurrentRoamPoint = Point;
		Destination = Point->GetActorLocation();
	}
	else if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
	{
		FNavLocation NavLocation;
		if (NavSystem->GetRandomReachablePointInRadius(Destination, 3000.0f, NavLocation))
		{
			Destination = NavLocation.Location;
		}
	}

	++IdleRescues;
	UE_LOG(LogStrikeForce, Log, TEXT("'%s': idle without target, heading for the fight (%d)."), *GetNameSafe(this), IdleRescues);
	MoveToLocation(Destination, 100.0f, true, true, true, false);

	// Lot 17: the brain follows the new destination
	Intent = EShooterBotIntent::Roam;
	IntentGoal = Destination;
	bHasIntentGoal = true;
}

bool AShooterAIController::FindCoverPoint(const AActor* Threat, FVector& OutLocation) const
{
	const APawn* ControlledPawn = GetPawn();
	UWorld* World = GetWorld();

	if (!ControlledPawn || !Threat || !World)
	{
		return false;
	}

	const FVector Eyes = Threat->GetActorLocation() + FVector(0.0f, 0.0f, 60.0f);
	float Best = TNumericLimits<float>::Max();
	bool bFound = false;

	for (TActorIterator<ATargetPoint> It(World); It; ++It)
	{
		if (!It->ActorHasTag(CoverPointTag))
		{
			continue;
		}

		const FVector Point = It->GetActorLocation();
		const float Distance = FVector::DistSquared(Point, ControlledPawn->GetActorLocation());

		if (Distance > FMath::Square(CoverSearchRadius) || Distance >= Best)
		{
			continue;
		}

		// a cover hides the bot from the threat: the line from the threat's eyes to a crouched head is blocked
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterCover), false, ControlledPawn);
		Params.AddIgnoredActor(Threat);
		FHitResult Hit;

		if (World->LineTraceSingleByChannel(Hit, Eyes, Point + FVector(0.0f, 0.0f, 40.0f), ECC_Visibility, Params))
		{
			Best = Distance;
			OutLocation = Point;
			bFound = true;
		}
	}

	return bFound;
}

void AShooterAIController::OnDamagedBy(AActor* Attacker, const FVector& ShotLocation)
{
	const AShooterNPC* NPC = Cast<AShooterNPC>(GetPawn());

	if (!NPC || !Attacker || !IsHostileActor(Attacker))
	{
		return;
	}

	LastHostilePerceptionTime = GetWorld()->GetTimeSeconds();

	// Lot 17: the brain knows the direction of the shooter, with an error (like a player hit from the side). It turns that
	// way (difficulty) and has to see the shooter to fight it
	if (bUseTacticalBrain)
	{
		FShooterThreatInfo& Threat = FindOrAddThreat(Attacker);
		Threat.LastHurtMe = GetWorld()->GetTimeSeconds();

		if (!Threat.bVisible)
		{
			const float Distance = static_cast<float>(FVector::Dist(Attacker->GetActorLocation(), NPC->GetActorLocation()));
			const float Error = NPC->GetDifficulty().HearingError * Distance / 1000.0f;
			Threat.LastKnown = Attacker->GetActorLocation() + FVector(FMath::FRandRange(-Error, Error), FMath::FRandRange(-Error, Error), 0.0f);
			Threat.Awareness = FMath::Max(Threat.Awareness, 0.6f);

			if (!TargetEnemy && FMath::FRand() < NPC->GetDifficulty().TurnToDamageChance)
			{
				++DamageReactions;
				SetFocalPoint(Threat.LastKnown + FVector(0.0f, 0.0f, 60.0f), EAIFocusPriority::Gameplay);
				bPreAiming = true;
				NextDecisionTime = FMath::Min(NextDecisionTime, GetWorld()->GetTimeSeconds() + NPC->GetDifficulty().ReactionTime);
			}
		}

		return;
	}

	// already fighting someone it sees: the StateTree handles it
	if (TargetEnemy == Attacker)
	{
		return;
	}

	// turn toward the shot (difficulty: not every bot reacts at once), then look: the StateTree decides what it sees
	if (FMath::FRand() < NPC->GetDifficulty().TurnToDamageChance)
	{
		++DamageReactions;
		PendingAttacker = Attacker;
		SetFocalPoint(ShotLocation, EAIFocusPriority::Gameplay);
		GetWorldTimerManager().SetTimer(ReactTimer, this, &AShooterAIController::ReactToAttacker, FMath::Max(NPC->GetDifficulty().ReactionTime, 0.15f), false);
	}
}

void AShooterAIController::ReactToAttacker()
{
	ClearFocus(EAIFocusPriority::Gameplay);

	AActor* Attacker = PendingAttacker.Get();
	PendingAttacker = nullptr;

	if (!Attacker || !GetPawn())
	{
		return;
	}

	// the same stimulus a sight or a sound would give: the StateTree checks its cone and the line of sight, and fights or
	// investigates the place of the shot. No knowledge through walls
	const FAIStimulus Stimulus(*GetDefault<UAISense_Sight>(), 1.0f, Attacker->GetActorLocation(), GetPawn()->GetActorLocation());
	OnShooterPerceptionUpdated.ExecuteIfBound(Attacker, Stimulus);
}

void AShooterAIController::OnPawnDeath()
{
	GetWorldTimerManager().ClearTimer(WatchdogTimer);
	GetWorldTimerManager().ClearTimer(ReactTimer);
	GetWorldTimerManager().ClearTimer(BrainTimer);

	// stop movement
	GetPathFollowingComponent()->AbortMove(*this, FPathFollowingResultFlags::UserAbort);

	// stop StateTree logic
	StateTreeAI->StopLogic(FString(""));

	// unpossess the pawn
	UnPossess();

	// destroy this controller
	Destroy();
}

void AShooterAIController::SetCurrentTarget(AActor* Target)
{
	TargetEnemy = Target;
}

void AShooterAIController::ClearCurrentTarget()
{
	TargetEnemy = nullptr;
}

FPathFollowingRequestResult AShooterAIController::MoveTo(const FAIMoveRequest& MoveRequest, FNavPathSharedPtr* OutPath)
{
	FVector RoamDestination;

	if (GetRoamRedirection(MoveRequest, RoamDestination))
	{
		// SetGoalLocation only works on a new request: UpdateGoalLocation changes the goal of this copy
		FAIMoveRequest RoamRequest = MoveRequest;
		RoamRequest.UpdateGoalLocation(RoamDestination);

		return Super::MoveTo(RoamRequest, OutPath);
	}

	return Super::MoveTo(MoveRequest, OutPath);
}

bool AShooterAIController::GetRoamRedirection(const FAIMoveRequest& MoveRequest, FVector& OutDestination)
{
	// only plain location moves while the bot has nothing to fight or investigate
	const APawn* ControlledPawn = GetPawn();
	UWorld* World = GetWorld();

	// Lot 17: the tactical brain chooses its own destinations
	if (bUseTacticalBrain || RoamPointTag.IsNone() || TargetEnemy || MoveRequest.IsMoveToActorRequest() || !ControlledPawn || !World)
	{
		return false;
	}

	if (World->GetTimeSeconds() - LastHostilePerceptionTime < RoamRedirectPerceptionCooldown)
	{
		UE_LOG(LogStrikeForce, VeryVerbose, TEXT("'%s' roam not redirected: hostile perceived recently."), *GetNameSafe(this));
		return false;
	}

	// the StateTree roam moves can lead back to the bot's start area: every location move outside of combat and investigation is a roam move.
	// keep traveling to the current roam point until it is reached, then pick another one, preferably far away
	const FVector PawnLocation = ControlledPawn->GetActorLocation();
	AActor* RoamPoint = CurrentRoamPoint.Get();

	if (!RoamPoint || FVector::DistSquared2D(RoamPoint->GetActorLocation(), PawnLocation) < FMath::Square(RoamPointReachedDistance))
	{
		TArray<AActor*> NearPoints;
		TArray<AActor*> FarPoints;

		for (TActorIterator<ATargetPoint> It(World); It; ++It)
		{
			if (*It != RoamPoint && It->ActorHasTag(RoamPointTag))
			{
				const bool bFar = FVector::DistSquared2D(It->GetActorLocation(), PawnLocation) > FMath::Square(RoamPointReachedDistance * 3.0f);
				(bFar ? FarPoints : NearPoints).Add(*It);
			}
		}

		const TArray<AActor*>& Pool = FarPoints.IsEmpty() ? NearPoints : FarPoints;

		// no roam points in this level: keep the original roaming
		if (Pool.IsEmpty())
		{
			UE_LOG(LogStrikeForce, VeryVerbose, TEXT("'%s' roam not redirected: no roam point tagged '%s' in the level."), *GetNameSafe(this), *RoamPointTag.ToString());
			return false;
		}

		RoamPoint = Pool[FMath::RandRange(0, Pool.Num() - 1)];
		CurrentRoamPoint = RoamPoint;
	}

	// spread the destinations around the point so the bots don't all stand on the same spot
	OutDestination = RoamPoint->GetActorLocation();

	if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
	{
		FNavLocation NavLocation;

		if (NavSystem->GetRandomReachablePointInRadius(OutDestination, RoamPointRandomRadius, NavLocation))
		{
			OutDestination = NavLocation.Location;
		}
	}

	UE_LOG(LogStrikeForce, Verbose, TEXT("'%s' roams toward '%s'."), *GetNameSafe(this), *RoamPoint->GetActorNameOrLabel());

	return true;
}

void AShooterAIController::OnPerceptionUpdated(AActor* Actor, FAIStimulus Stimulus)
{
	// Lot 14: an enemy of the match (team and mode), or for other actors, anything without our team tag. Seeing, losing or
	// hearing it puts the roaming on hold while the StateTree reacts
	if (IsHostileActor(Actor) && GetWorld())
	{
		LastHostilePerceptionTime = GetWorld()->GetTimeSeconds();
	}

	// pass the data to the StateTree delegate hook
	OnShooterPerceptionUpdated.ExecuteIfBound(Actor, Stimulus);
}

void AShooterAIController::OnPerceptionForgotten(AActor* Actor)
{
	// the StateTree may investigate the last known location of a forgotten enemy
	if (IsHostileActor(Actor) && GetWorld())
	{
		LastHostilePerceptionTime = GetWorld()->GetTimeSeconds();
	}

	// pass the data to the StateTree delegate hook
	OnShooterPerceptionForgotten.ExecuteIfBound(Actor);
}

bool AShooterAIController::IsHostileActor(const AActor* Actor) const
{
	if (!Actor)
	{
		return false;
	}

	// fighters of the match: by team and mode (deathmatch: everyone)
	if (ShooterTeams::GetActorTeam(Actor) != INDEX_NONE)
	{
		return ShooterTeams::AreEnemies(GetPawn(), Actor);
	}

	return !Actor->ActorHasTag(TeamTag);
}

void AShooterAIController::ForgetEliminatedActor(AActor* Actor)
{
	UWorld* World = Actor ? Actor->GetWorld() : nullptr;

	if (!World)
	{
		return;
	}

	// every bot that was shooting at it forgets it, as if it had lost sight of it: the StateTree looks for another target
	for (TActorIterator<AShooterAIController> It(World); It; ++It)
	{
		if (It->GetCurrentTarget() == Actor)
		{
			It->OnShooterPerceptionForgotten.ExecuteIfBound(Actor);
			It->ClearCurrentTarget();
		}
	}
}
