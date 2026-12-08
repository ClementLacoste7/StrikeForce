// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterSquadSubsystem.h"
#include "ShooterAIController.h"
#include "ShooterCharacter.h"
#include "ShooterFlag.h"
#include "ShooterGameState.h"
#include "ShooterWeapon.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

namespace ShooterSquad
{
	/** Seconds between two rounds of orders */
	constexpr float UpdateInterval = 0.5f;

	/** Seconds a report stays on the board of a team */
	constexpr float ReportLife = 8.0f;

	/** Seconds without moving nor shooting after which the player counts as absent */
	constexpr float InactiveAfter = 25.0f;

	/** Aim error of a team per share of the score limit it leads by (a lead of a tenth of the limit: a quarter more error) */
	constexpr float LeadWeight = 2.5f;

	/** Aim error of the bots of the player's team per elimination he is ahead of his own deaths. Raising it to 0.06 with an
	 *  advance counted up to 8 changed nothing (5 team deathmatches won out of 5): the respawn delay is the lever that works */
	constexpr float PlayerNetWeight = 0.04f;

	/** Eliminations the player must be ahead of his own deaths for one more bot to aim at him with its full precision */
	constexpr int32 FocusNet = 4;

	/** Bounds of the reflex scale (reaction time and spotting): 0.31 to 0.59 s of reaction in Normal. Narrower in
	 *  Domination, where the respawn delay already evens the match out: with the bounds of team deathmatch the team of
	 *  the player won 1 Domination out of 5 on Dockside, and the player lived 22 s on average */
	constexpr float ReflexMin = 0.7f;
	constexpr float ReflexMax = 1.3f;
	constexpr float ReflexMinDomination = 0.85f;
	constexpr float ReflexMaxDomination = 1.15f;

	/** Domination: respawn delay of the bots of a team per share of the score limit it leads by (a lead of a sixth of the
	 *  limit: 30 % longer for its bots, 30 % shorter for the others), within 0.5 and 1.6 */
	constexpr float RespawnLeadWeight = 1.8f;

	/** Domination, attack by waves: a bot counts as arrived this close to the flag; the wave goes in with three bots there
	 *  (or all of its attackers), or this long after the first one arrived; it is spent when none is left for a moment */
	constexpr float WaveRadius = 3000.0f;
	constexpr float WaveMaxWait = 9.0f;
	constexpr float WaveSpentAfter = 4.0f;

	/** Domination: a flag of the enemy loses this much in the choice of the attack for each bot the enemy keeps on it */
	constexpr float GuardWeight = 0.45f;
}

UShooterSquadSubsystem* UShooterSquadSubsystem::Get(const UObject* WorldContextObject)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	return World ? World->GetSubsystem<UShooterSquadSubsystem>() : nullptr;
}

EShooterSquadRole UShooterSquadSubsystem::RoleOfSeat(int32 Seat, int32 Count)
{
	// five in a team: two assaults, a support, a flank, a defense. Fewer: the first seats
	switch (Seat)
	{
	case 1: return EShooterSquadRole::Support;
	case 2: return EShooterSquadRole::Flank;
	case 3: return EShooterSquadRole::Defense;
	default: return EShooterSquadRole::Assault;
	}
}

const FShooterSquadOrder* UShooterSquadSubsystem::GetOrder(const AShooterAIController* Bot) const
{
	return bOrders ? Orders.Find(Bot) : nullptr;
}

void UShooterSquadSubsystem::Report(AActor* Enemy, const FVector& Location, APawn* Reporter)
{
	const int32 Team = ShooterTeams::GetActorTeam(Reporter);
	const AShooterGameState* GameState = GetWorld()->GetGameState<AShooterGameState>();

	// a board per team: nothing to share when everyone fights for himself
	if (!Enemy || (Team != 0 && Team != 1) || !GameState || !GameState->IsTeamMode())
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	TArray<FShooterSquadReport>& Board = Reports[Team];

	// one line per enemy: the freshest place it was seen at
	for (FShooterSquadReport& Known : Board)
	{
		if (Known.Enemy.Get() == Enemy)
		{
			Known.Location = Location;
			Known.Time = Now;
			Known.Reporter = Reporter;
			++ReportCount;
			return;
		}
	}

	FShooterSquadReport& Added = Board.AddDefaulted_GetRef();
	Added.Enemy = Enemy;
	Added.Location = Location;
	Added.Time = Now;
	Added.Reporter = Reporter;
	++ReportCount;
}

void UShooterSquadSubsystem::AddDanger(const FVector& Center, float Radius, float Seconds, int32 HarmlessTeam)
{
	FDanger& Danger = Dangers.AddDefaulted_GetRef();
	Danger.Center = Center;
	Danger.Radius = Radius;
	Danger.Until = GetWorld()->GetTimeSeconds() + Seconds;
	Danger.HarmlessTeam = HarmlessTeam;
	++DangerCount;
}

bool UShooterSquadSubsystem::GetDanger(const FVector& Location, int32 Team, FVector& OutCenter, float& OutRadius) const
{
	const double Now = GetWorld()->GetTimeSeconds();

	for (const FDanger& Danger : Dangers)
	{
		if (Danger.Until > Now && Danger.HarmlessTeam != Team && FVector::DistSquared2D(Danger.Center, Location) < FMath::Square(Danger.Radius))
		{
			OutCenter = Danger.Center;
			OutRadius = Danger.Radius;
			return true;
		}
	}

	return false;
}

void UShooterSquadSubsystem::GetDangerExits(const FVector& Location, int32 Team, TArray<FVector>& OutExits) const
{
	OutExits.Reset();
	FVector Center;
	float Radius = 0.0f;

	if (!GetDanger(Location, Team, Center, Radius))
	{
		return;
	}

	TArray<TPair<float, FVector>, TInlineAllocator<16>> Exits;

	for (int32 Index = 0; Index < 16; ++Index)
	{
		const FVector Direction = FRotator(0.0f, Index * 22.5f, 0.0f).Vector();

		// Lot 23: 4.5 m past the edge (2.5 m before). The way out is looked for in 16 directions and put on the
		// navigation: taken across the line, those 2.5 m left the goal 0.6 m out of the zone, and the bot, stopping as
		// soon as it overlaps its goal, stood inside the zone (strike probe: 7.1 to 7.4 m of the line of a zone of 7.6 m)
		for (float Step = 150.0f; Step <= 3000.0f; Step += 150.0f)
		{
			if (!GetDanger(Location + Direction * Step, Team, Center, Radius))
			{
				Exits.Emplace(Step, Location + Direction * (Step + 450.0f));
				break;
			}
		}
	}

	Exits.Sort([](const TPair<float, FVector>& A, const TPair<float, FVector>& B) { return A.Key < B.Key; });

	for (const TPair<float, FVector>& Exit : Exits)
	{
		OutExits.Add(Exit.Value);
	}
}

bool UShooterSquadSubsystem::HoldsPlayerFocus(const APawn* Bot, int32 MaxHolders)
{
	if (MaxHolders <= 0 || !bBalance)
	{
		return true;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	PlayerFocus.RemoveAll([Now](const FFocus& Focus) { return Now - Focus.Time > 1.2 || !Focus.Bot.IsValid() || !ShooterTeams::IsActorAlive(Focus.Bot.Get()); });

	for (FFocus& Focus : PlayerFocus)
	{
		if (Focus.Bot.Get() == Bot)
		{
			Focus.Time = Now;
			return true;
		}
	}

	if (PlayerFocus.Num() >= MaxHolders + ExtraFocusHolders)
	{
		return false;
	}

	FFocus& Added = PlayerFocus.AddDefaulted_GetRef();
	Added.Bot = Bot;
	Added.Time = Now;
	return true;
}

FString UShooterSquadSubsystem::DescribeOrders(int32 Team) const
{
	static const TCHAR* Roles[] = { TEXT("assault"), TEXT("support"), TEXT("flank"), TEXT("defense") };
	static const TCHAR* Tasks[] = { TEXT("free"), TEXT("attack"), TEXT("defend"), TEXT("retake") };
	FString Out;

	for (const TWeakObjectPtr<AShooterAIController>& Seat : Seats[Team == 1 ? 1 : 0])
	{
		const FShooterSquadOrder* Order = Seat.IsValid() ? Orders.Find(Seat.Get()) : nullptr;

		if (!Order)
		{
			continue;
		}

		const AShooterFlag* Flag = Order->Flag.Get();
		Out += FString::Printf(TEXT("%s%s %s %s %d"), Out.IsEmpty() ? TEXT("") : TEXT(","), Roles[static_cast<int32>(Order->Role)], Tasks[static_cast<int32>(Order->Task)],
			Flag ? *Flag->GetLetter().ToString() : TEXT("-"), Order->Lane);
	}

	return Out;
}

void UShooterSquadSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	if (!GameState || !GameState->IsMatchInProgress() || !GameState->IsTeamMode())
	{
		return;
	}

	const double Now = World->GetTimeSeconds();

	if (Now < NextUpdate)
	{
		return;
	}

	NextUpdate = Now + ShooterSquad::UpdateInterval;

	Dangers.RemoveAll([Now](const FDanger& Danger) { return Danger.Until <= Now; });

	for (int32 Team = 0; Team < 2; ++Team)
	{
		Reports[Team].RemoveAll([Now](const FShooterSquadReport& Report)
		{
			return Now - Report.Time > ShooterSquad::ReportLife || !Report.Enemy.IsValid() || !ShooterTeams::IsActorAlive(Report.Enemy.Get());
		});
	}

	Orders.Reset();

	for (int32 Team = 0; Team < 2; ++Team)
	{
		TArray<AShooterAIController*> Members;
		UpdateSeats(Team, Members);

		if (GameState->IsDomination() && !GameState->GetFlags().IsEmpty())
		{
			UpdateDomination(Team, Members, GameState);
		}
		else
		{
			UpdateTeamDeathmatch(Team, Members);
		}
	}

	UpdateBalance(GameState, Now);
}

void UShooterSquadSubsystem::UpdateSeats(int32 Team, TArray<AShooterAIController*>& OutMembers)
{
	TArray<TWeakObjectPtr<AShooterAIController>>& TeamSeats = Seats[Team];

	for (TWeakObjectPtr<AShooterAIController>& Seat : TeamSeats)
	{
		const AShooterAIController* Bot = Seat.Get();

		if (!Bot || !Bot->GetPawn() || !ShooterTeams::IsActorAlive(Bot->GetPawn()))
		{
			Seat = nullptr;
		}
	}

	for (TActorIterator<AShooterAIController> It(GetWorld()); It; ++It)
	{
		AShooterAIController* Bot = *It;
		const APawn* Pawn = Bot->GetPawn();

		if (!Pawn || !ShooterTeams::IsActorAlive(Pawn) || ShooterTeams::GetActorTeam(Pawn) != Team || TeamSeats.Contains(Bot))
		{
			continue;
		}

		// the free seat that fits its weapon (a marksman defends, a short weapon flanks), else the first free one
		const EShooterBotRole WeaponRole = Bot->GetWeaponRole();
		const EShooterSquadRole Wanted = WeaponRole == EShooterBotRole::Anchor ? EShooterSquadRole::Defense
			: (WeaponRole == EShooterBotRole::Rusher ? EShooterSquadRole::Flank : EShooterSquadRole::Assault);
		int32 Chosen = INDEX_NONE;

		for (int32 Index = 0; Index < TeamSeats.Num(); ++Index)
		{
			if (!TeamSeats[Index].IsValid())
			{
				if (RoleOfSeat(Index, TeamSeats.Num()) == Wanted)
				{
					Chosen = Index;
					break;
				}

				Chosen = Chosen == INDEX_NONE ? Index : Chosen;
			}
		}

		if (Chosen == INDEX_NONE)
		{
			Chosen = TeamSeats.AddDefaulted();
		}

		TeamSeats[Chosen] = Bot;
	}

	OutMembers.Reset();

	for (int32 Index = 0; Index < TeamSeats.Num(); ++Index)
	{
		if (AShooterAIController* Bot = TeamSeats[Index].Get())
		{
			OutMembers.Add(Bot);
			Orders.Add(Bot).Role = RoleOfSeat(Index, TeamSeats.Num());
		}
	}
}

void UShooterSquadSubsystem::UpdateDomination(int32 Team, const TArray<AShooterAIController*>& Members, const AShooterGameState* GameState)
{
	if (Members.IsEmpty())
	{
		return;
	}

	const int32 Other = 1 - Team;
	TArray<AShooterFlag*> Owned;
	TArray<AShooterFlag*> Threatened;
	TArray<AShooterFlag*> ToTake;

	for (AShooterFlag* Flag : GameState->GetFlags())
	{
		if (!Flag)
		{
			continue;
		}

		if (Flag->GetOwnerTeam() == Team)
		{
			Owned.Add(Flag);

			if (Flag->GetCapturingTeam() == Other || Flag->GetTeamCount(Other) > 0)
			{
				Threatened.Add(Flag);
			}
		}
		else
		{
			ToTake.Add(Flag);
		}
	}

	FVector Centroid = FVector::ZeroVector;

	for (const AShooterAIController* Bot : Members)
	{
		Centroid += Bot->GetPawn()->GetActorLocation();
	}

	Centroid /= Members.Num();

	// the flag the team goes for together: free before held, near before far, the one already chosen before another
	AShooterFlag* Target = nullptr;
	float BestScore = -1000.0f;

	for (AShooterFlag* Flag : ToTake)
	{
		// Lot 22: the least kept flag of the enemy before the best kept one (what the enemy posted on each at its last
		// update): the attack went again and again for the nearest flag, where three bots waited for it
		const int32* Kept = Guards[Other].Find(Flag);

		float Score = (Flag->GetOwnerTeam() == INDEX_NONE ? 1.0f : 0.0f) - static_cast<float>(FVector::Dist2D(Flag->GetActorLocation(), Centroid)) / 4000.0f
			- Flag->GetTeamCount(Other) * 0.25f + (Flag == AttackFlag[Team].Get() ? 0.8f : 0.0f) + Flag->GetTeamCount(Team) * 0.4f
			- (Kept ? *Kept : 0) * ShooterSquad::GuardWeight;

		if (Score > BestScore)
		{
			BestScore = Score;
			Target = Flag;
		}
	}

	// another flag to attack: its wave gathers again
	if (AttackFlag[Team].Get() != Target)
	{
		bWaveGo[Team] = false;
		WaveFirstArrival[Team] = 0.0;
		WaveEmptySince[Team] = 0.0;
	}

	AttackFlag[Team] = Target;

	// the flag of the team the enemy will come to first: the nearest to the flag the team wants (or to the enemy's)
	AShooterFlag* Frontline = nullptr;
	AShooterFlag* Rear = nullptr;

	if (!Owned.IsEmpty())
	{
		const FVector Toward = Target ? Target->GetActorLocation() : Centroid;
		Owned.Sort([&Toward](const AShooterFlag& A, const AShooterFlag& B)
		{
			return FVector::DistSquared2D(A.GetActorLocation(), Toward) < FVector::DistSquared2D(B.GetActorLocation(), Toward);
		});
		Frontline = Owned[0];
		Rear = Owned.Last();
	}

	TSet<const AShooterAIController*> Busy;

	// a flag of the team being taken: the two nearest bots go back on it, whatever their role
	for (AShooterFlag* Flag : Threatened)
	{
		TArray<AShooterAIController*> Nearest = Members;
		Nearest.Sort([Flag](const AShooterAIController& A, const AShooterAIController& B)
		{
			return FVector::DistSquared2D(A.GetPawn()->GetActorLocation(), Flag->GetActorLocation()) < FVector::DistSquared2D(B.GetPawn()->GetActorLocation(), Flag->GetActorLocation());
		});

		int32 Sent = 0;

		for (AShooterAIController* Bot : Nearest)
		{
			if (Sent >= 2)
			{
				break;
			}

			if (!Busy.Contains(Bot))
			{
				FShooterSquadOrder& Order = Orders.FindOrAdd(Bot);
				Order.Task = EShooterSquadTask::Retake;
				Order.Flag = Flag;
				Busy.Add(Bot);
				++Sent;
			}
		}
	}

	const APawn* FirstAssault = nullptr;

	for (AShooterAIController* Bot : Members)
	{
		FShooterSquadOrder& Order = Orders.FindOrAdd(Bot);

		if (Order.Role == EShooterSquadRole::Assault && !FirstAssault)
		{
			FirstAssault = Bot->GetPawn();
		}

		if (Busy.Contains(Bot))
		{
			continue;
		}

		const bool bHoldsEnough = Owned.Num() >= 2;

		switch (Order.Role)
		{
		case EShooterSquadRole::Defense:
			// keeps a flag of the team; without any, it attacks with the others
			Order.Task = Rear ? EShooterSquadTask::Defend : (Target ? EShooterSquadTask::Attack : EShooterSquadTask::None);
			Order.Flag = Rear ? (bHoldsEnough ? Frontline : Rear) : Target;
			break;

		case EShooterSquadRole::Support:
			// with two flags held it guards the second one; else it follows the attack
			Order.Task = (bHoldsEnough && Rear) ? EShooterSquadTask::Defend : (Target ? EShooterSquadTask::Attack : EShooterSquadTask::Defend);
			Order.Flag = (bHoldsEnough && Rear) ? Rear : (Target ? Target : Frontline);
			Order.Buddy = const_cast<APawn*>(FirstAssault);
			break;

		case EShooterSquadRole::Flank:
			// always after a flag to take, from the side: the enemy never holds its flags in peace
			Order.Task = Target ? EShooterSquadTask::Attack : EShooterSquadTask::Defend;
			Order.Flag = Target ? Target : Frontline;
			break;

		default:
			// the assaults take the second flag together, then stand between the flags held and the enemy
			Order.Task = (bHoldsEnough || !Target) ? EShooterSquadTask::Defend : EShooterSquadTask::Attack;
			Order.Flag = (bHoldsEnough || !Target) ? Frontline : Target;
			break;
		}
	}

	// Lot 22: the attack on a flag the enemy holds goes in together. Sent one by one as they came back to life, the
	// attackers fell one by one before the three bots that kept the flag, and the team ahead stayed ahead (62 to 30, 60 to
	// 33). Those who arrive wait short of the flag until three of them are there, or nine seconds after the first one
	{
		const double Now = GetWorld()->GetTimeSeconds();
		TArray<AShooterAIController*> Attackers;
		int32 Near = 0;

		if (Target && Target->GetOwnerTeam() == Other)
		{
			for (AShooterAIController* Bot : Members)
			{
				const FShooterSquadOrder* Order = Orders.Find(Bot);

				if (Order && Order->Task == EShooterSquadTask::Attack && Order->Flag.Get() == Target)
				{
					Attackers.Add(Bot);
					Near += FVector::DistSquared2D(Bot->GetPawn()->GetActorLocation(), Target->GetActorLocation()) < FMath::Square(ShooterSquad::WaveRadius) ? 1 : 0;
				}
			}
		}

		if (Attackers.Num() >= 2)
		{
			if (!bWaveGo[Team])
			{
				if (Near >= 1 && WaveFirstArrival[Team] <= 0.0)
				{
					WaveFirstArrival[Team] = Now;
				}

				if (Near >= FMath::Min(Attackers.Num(), 3) || (WaveFirstArrival[Team] > 0.0 && Now - WaveFirstArrival[Team] > ShooterSquad::WaveMaxWait))
				{
					bWaveGo[Team] = true;
					WaveEmptySince[Team] = 0.0;
					++WaveCount[Team];
				}
			}
			else if (Near > 0)
			{
				WaveEmptySince[Team] = 0.0;
			}
			else if (WaveEmptySince[Team] <= 0.0)
			{
				WaveEmptySince[Team] = Now;
			}
			else if (Now - WaveEmptySince[Team] > ShooterSquad::WaveSpentAfter)
			{
				// the wave is spent: the next one gathers
				bWaveGo[Team] = false;
				WaveFirstArrival[Team] = 0.0;
				WaveEmptySince[Team] = 0.0;
			}

			for (AShooterAIController* Bot : Attackers)
			{
				Orders.FindOrAdd(Bot).bWait = !bWaveGo[Team];
			}
		}
	}

	// what the team keeps on each of its flags, for the choice of the other team at its next update
	Guards[Team].Reset();

	for (AShooterAIController* Bot : Members)
	{
		const FShooterSquadOrder* Order = Orders.Find(Bot);

		if (Order && Order->Flag.IsValid() && (Order->Task == EShooterSquadTask::Defend || Order->Task == EShooterSquadTask::Retake))
		{
			++Guards[Team].FindOrAdd(Order->Flag.Get());
		}
	}

	// Lot 22: a team that holds every flag holds them thin: one bot posted on each (the nearest one), the others where the
	// orders above sent them. Gathered on one flag, the team ahead kept all three for a whole minute and the match was
	// over (61 to 18): the team with nothing left must be able to take a flag back by coming to it together
	if (ToTake.IsEmpty() && Owned.Num() >= 2)
	{
		TSet<const AShooterAIController*> Posted;

		for (AShooterFlag* Flag : Owned)
		{
			AShooterAIController* Nearest = nullptr;
			double Best = TNumericLimits<double>::Max();

			for (AShooterAIController* Bot : Members)
			{
				const double Distance = FVector::DistSquared2D(Bot->GetPawn()->GetActorLocation(), Flag->GetActorLocation());

				if (!Busy.Contains(Bot) && !Posted.Contains(Bot) && Distance < Best)
				{
					Best = Distance;
					Nearest = Bot;
				}
			}

			if (Nearest)
			{
				FShooterSquadOrder& Order = Orders.FindOrAdd(Nearest);
				Order.Task = EShooterSquadTask::Defend;
				Order.Flag = Flag;
				Posted.Add(Nearest);
			}
		}
	}
}

void UShooterSquadSubsystem::UpdateTeamDeathmatch(int32 Team, const TArray<AShooterAIController*>& Members)
{
	if (Members.IsEmpty())
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();

	// the lane of the main push: where the team sees the most enemies; without news, the middle
	int32 Seen[3] = { 0, 0, 0 };

	for (const FShooterSquadReport& Report : Reports[Team])
	{
		const int32 Lane = AShooterAIController::LaneOfPoint(GetWorld(), Report.Location);

		if (Lane >= 0 && Lane < 3 && Now - Report.Time < 6.0)
		{
			++Seen[Lane];
		}
	}

	// the push changes lane now and then, so that a match visits the whole map: from a side back to the middle, from the
	// middle to the side where the team sees the most enemies (any side without news). Left to follow the sightings
	// alone, both teams stayed in the middle for the whole match (60 to 70 % of the bots of Quarry Outpost in lane B,
	// one elimination out of 24 in lane C)
	if (Now >= NextFocusSwap[Team])
	{
		const bool bFirst = NextFocusSwap[Team] <= 0.0;
		NextFocusSwap[Team] = Now + FMath::FRandRange(40.0f, 60.0f);

		if (bFirst)
		{
			// the two teams do not open on the same lane
			FocusLane[Team] = Team == 0 ? 1 : (FMath::RandBool() ? 0 : 2);
		}
		else if (FocusLane[Team] != 1)
		{
			FocusLane[Team] = 1;
		}
		else
		{
			FocusLane[Team] = Seen[0] > Seen[2] ? 0 : (Seen[2] > Seen[0] ? 2 : (FMath::RandBool() ? 0 : 2));
		}
	}

	// the flank changes side now and then, and never takes the lane of the push
	if (Now >= NextFlankSwap[Team] || FlankLane[Team] == FocusLane[Team])
	{
		NextFlankSwap[Team] = Now + FMath::FRandRange(35.0f, 55.0f);
		TArray<int32, TInlineAllocator<2>> Sides;

		for (int32 Lane = 0; Lane < 3; ++Lane)
		{
			if (Lane != FocusLane[Team])
			{
				Sides.Add(Lane);
			}
		}

		FlankLane[Team] = Sides[FMath::RandRange(0, Sides.Num() - 1)];
	}

	const int32 GuardLane = 3 - FocusLane[Team] - FlankLane[Team];
	const APawn* FirstAssault = nullptr;

	for (AShooterAIController* Bot : Members)
	{
		FShooterSquadOrder& Order = Orders.FindOrAdd(Bot);

		switch (Order.Role)
		{
		case EShooterSquadRole::Flank:
			Order.Lane = FlankLane[Team];
			break;

		case EShooterSquadRole::Defense:
			// watches the lane nobody of the team walks, from its own half: the enemy's flank ends there
			Order.Lane = GuardLane;
			Order.bOwnHalf = true;
			break;

		case EShooterSquadRole::Support:
			Order.Lane = FocusLane[Team];
			Order.Buddy = const_cast<APawn*>(FirstAssault);
			break;

		default:
			// the first assault leads the push. A second one takes the third lane, the guard behind it: no lane is left
			// to the enemy, and the fight is not one crowd in one lane (with three bots on the push the third lane of
			// Quarry Outpost held 11 % of the bots, against 17 to 25 % before the orders)
			Order.Lane = FirstAssault ? GuardLane : FocusLane[Team];
			FirstAssault = FirstAssault ? FirstAssault : Bot->GetPawn();
			break;
		}
	}
}

void UShooterSquadSubsystem::UpdateBalance(const AShooterGameState* GameState, double Now)
{
	AimScale[0] = AimScale[1] = 1.0f;
	RespawnScale[0] = RespawnScale[1] = 1.0f;
	ReflexScale[0] = ReflexScale[1] = 1.0f;
	ExtraFocusHolders = 0;

	if (!bBalance)
	{
		return;
	}

	// is the player playing? It moved or fired lately
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const AShooterCharacter* Player = PC ? Cast<AShooterCharacter>(PC->GetPawn()) : nullptr;
	int32 PlayerTeam = INDEX_NONE;

	if (Player && !Player->IsDead())
	{
		PlayerTeam = static_cast<int32>(Player->GetTeamByte());
		const AShooterWeapon* Weapon = Player->GetCurrentWeapon();

		if (FVector::DistSquared2D(Player->GetActorLocation(), PlayerAnchor) > FMath::Square(350.0f) || (Weapon && Weapon->GetTimeSinceLastShot() < 2.0f))
		{
			PlayerAnchor = Player->GetActorLocation();
			PlayerActiveTime = Now;
		}
	}
	else if (Player)
	{
		PlayerTeam = static_cast<int32>(Player->GetTeamByte());
	}

	bPlayerInactive = Now - PlayerActiveTime > ShooterSquad::InactiveAfter;

	// the score: the team that trails aims better, the team that leads worse
	const int32 Score0 = GameState->GetTeamScore(0);
	const int32 Score1 = GameState->GetTeamScore(1);
	const float Scale = GameState->GetTargetScore() > 0 ? static_cast<float>(GameState->GetTargetScore()) : static_cast<float>(FMath::Max3(Score0, Score1, 10));
	const float Lead0 = static_cast<float>(Score0 - Score1) / Scale;

	AimScale[0] = FMath::Clamp(1.0f + Lead0 * ShooterSquad::LeadWeight, 0.7f, 1.4f);
	AimScale[1] = FMath::Clamp(1.0f - Lead0 * ShooterSquad::LeadWeight, 0.7f, 1.4f);

	// Domination: the score comes from the flags held, so from how many bots stand near them, and the aim alone does not
	// bring a team back (the aim scales were at their limits in matches lost 60 to 32). The bots of the team that trails
	// come back sooner, those of the team that leads later. The delay of the player never changes. Not in team deathmatch:
	// tried there, a team that comes back sooner gives more eliminations to the other (30 to 21, 18 for the player alone)
	if (GameState->IsDomination())
	{
		RespawnScale[0] = FMath::Clamp(1.0f + Lead0 * ShooterSquad::RespawnLeadWeight, 0.5f, 1.6f);
		RespawnScale[1] = FMath::Clamp(1.0f - Lead0 * ShooterSquad::RespawnLeadWeight, 0.5f, 1.6f);
	}

	// the player counts for more or less than a bot: the bots of his team make up for it, so that the match is decided by
	// the team and not by him alone. His own fights are untouched
	if (PlayerTeam == 0 || PlayerTeam == 1)
	{
		for (const FShooterParticipant& Participant : GameState->GetParticipants())
		{
			if (Participant.bIsLocalPlayer)
			{
				const float Net = FMath::Clamp(static_cast<float>(Participant.Kills - Participant.Deaths), -4.0f, 6.0f);
				AimScale[PlayerTeam] = FMath::Clamp(AimScale[PlayerTeam] * (1.0f + Net * ShooterSquad::PlayerNetWeight), 0.65f, 1.55f);

				// a player well ahead draws more fire: one more bot may bring its full aim on him
				ExtraFocusHolders = (Participant.Kills - Participant.Deaths >= ShooterSquad::FocusNet) ? 1 : 0;
				break;
			}
		}
	}

	// a team whose player does nothing fights one short: its bots are helped, the others held back a little (measured: 54
	// eliminations each in a six minute match with the player standing still)
	if (bPlayerInactive && (PlayerTeam == 0 || PlayerTeam == 1))
	{
		AimScale[PlayerTeam] *= 0.8f;
		AimScale[1 - PlayerTeam] *= 1.15f;
	}

	// Lot 22: the reflexes follow the aim once every rule above has set it (score, the player's own record, a player
	// standing still), within narrower bounds
	const float ReflexLow = GameState->IsDomination() ? ShooterSquad::ReflexMinDomination : ShooterSquad::ReflexMin;
	const float ReflexHigh = GameState->IsDomination() ? ShooterSquad::ReflexMaxDomination : ShooterSquad::ReflexMax;
	ReflexScale[0] = FMath::Clamp(AimScale[0], ReflexLow, ReflexHigh);
	ReflexScale[1] = FMath::Clamp(AimScale[1], ReflexLow, ReflexHigh);
}
