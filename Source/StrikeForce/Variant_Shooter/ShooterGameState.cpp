// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterGameState.h"
#include "ShooterCharacter.h"
#include "ShooterNPC.h"
#include "ShooterFlag.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

#define LOCTEXT_NAMESPACE "ShooterGameState"

namespace ShooterTeams
{
	int32 GetActorTeam(const AActor* Actor)
	{
		if (const AShooterCharacter* Character = Cast<AShooterCharacter>(Actor))
		{
			return Character->GetTeamByte();
		}

		if (const AShooterNPC* NPC = Cast<AShooterNPC>(Actor))
		{
			return NPC->GetTeamByte();
		}

		return INDEX_NONE;
	}

	bool IsActorAlive(const AActor* Actor)
	{
		if (!IsValid(Actor))
		{
			return false;
		}

		if (const AShooterCharacter* Character = Cast<AShooterCharacter>(Actor))
		{
			return !Character->IsDead();
		}

		if (const AShooterNPC* NPC = Cast<AShooterNPC>(Actor))
		{
			return !NPC->IsDead();
		}

		return true;
	}

	bool AreEnemies(const AActor* A, const AActor* B)
	{
		if (!A || !B || A == B || !IsActorAlive(A) || !IsActorAlive(B))
		{
			return false;
		}

		const int32 TeamA = GetActorTeam(A);
		const int32 TeamB = GetActorTeam(B);

		// only the fighters of the match fight each other
		if (TeamA == INDEX_NONE || TeamB == INDEX_NONE)
		{
			return false;
		}

		const UWorld* World = A->GetWorld();
		const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

		// deathmatch: everyone against everyone
		if (GameState && !GameState->IsTeamMode())
		{
			return true;
		}

		return TeamA != TeamB;
	}
}

namespace ShooterTeams
{
	bool AreTeammates(const AActor* A, const AActor* B)
	{
		if (!A || !B || A == B)
		{
			return false;
		}

		const int32 TeamA = GetActorTeam(A);
		const UWorld* World = A->GetWorld();
		const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

		return TeamA != INDEX_NONE && TeamA == GetActorTeam(B) && GameState && GameState->IsTeamMode();
	}
}

namespace ShooterCallSigns
{
	/** Call signs of the bots, given in turn */
	const TCHAR* const Names[] = {
		TEXT("VIPÈRE"), TEXT("FAUCON"), TEXT("ORAGE"), TEXT("LYNX"), TEXT("COBRA"), TEXT("SPECTRE"), TEXT("TITAN"), TEXT("CORBEAU"),
		TEXT("RAPACE"), TEXT("ACIER"), TEXT("BRASIER"), TEXT("GIVRE"), TEXT("SABRE"), TEXT("NOMADE"), TEXT("HUSSARD"), TEXT("BASALTE")
	};
}

AShooterGameState::AShooterGameState()
{
	// one score per team
	TeamScores.Init(0, ShooterTeams::NumTeams);
}

int32 AShooterGameState::GetTeamScore(uint8 TeamByte) const
{
	return TeamScores.IsValidIndex(TeamByte) ? TeamScores[TeamByte] : 0;
}

float AShooterGameState::GetRemainingMatchTime() const
{
	// no countdown without a time limit
	if (!HasTimeLimit())
	{
		return 0.0f;
	}

	// keep showing the time left when the match ended
	if (bHasMatchResult)
	{
		return RemainingTimeAtMatchEnd;
	}

	// no countdown before the match starts
	if (!IsMatchInProgress())
	{
		return 0.0f;
	}

	// server world time is also available on clients, so this works the same once replicated
	return static_cast<float>(FMath::Max(0.0, MatchEndServerTime - GetServerWorldTimeSeconds()));
}

float AShooterGameState::GetElapsedMatchTime() const
{
	if (bHasMatchResult)
	{
		return ElapsedTimeAtMatchEnd;
	}

	// no time played before the match starts
	if (!IsMatchInProgress())
	{
		return 0.0f;
	}

	return static_cast<float>(FMath::Max(0.0, GetServerWorldTimeSeconds() - MatchStartServerTime));
}

void AShooterGameState::InitMatch(EShooterMatchMode InMode, int32 InTargetScore, float InMatchDuration)
{
	TeamScores.Init(0, ShooterTeams::NumTeams);
	MatchMode = InMode;
	TargetScore = FMath::Max(InTargetScore, 0);
	MatchDuration = FMath::Max(InMatchDuration, 0.0f);
	MatchStartServerTime = GetServerWorldTimeSeconds();
	MatchEndServerTime = MatchStartServerTime + MatchDuration;
	RemainingTimeAtMatchEnd = 0.0f;
	ElapsedTimeAtMatchEnd = 0.0f;
	WinningTeam = INDEX_NONE;
	WinningParticipant = INDEX_NONE;
	bHasMatchResult = false;
	Flags.Reset();
}

void AShooterGameState::RegisterFlag(AShooterFlag* Flag)
{
	if (Flag)
	{
		Flags.AddUnique(Flag);
	}
}

AShooterFlag* AShooterGameState::GetFlag(int32 Index) const
{
	return Flags.IsValidIndex(Index) ? Flags[Index].Get() : nullptr;
}

int32 AShooterGameState::GetFlagsHeld(uint8 TeamByte) const
{
	int32 Held = 0;

	for (const AShooterFlag* Flag : Flags)
	{
		Held += (Flag && Flag->GetOwnerTeam() == static_cast<int32>(TeamByte)) ? 1 : 0;
	}

	return Held;
}

AShooterFlag* AShooterGameState::GetFlagAt(const AActor* Actor) const
{
	for (AShooterFlag* Flag : Flags)
	{
		if (Flag && Flag->IsActorInZone(Actor))
		{
			return Flag;
		}
	}

	return nullptr;
}

void AShooterGameState::AddCapture(const APawn* Pawn, int32 Points)
{
	const int32 Index = FindParticipant(Pawn);

	if (Participants.IsValidIndex(Index))
	{
		Participants[Index].ObjectivePoints += Points;
		++Participants[Index].Captures;
	}
}

FText AShooterGameState::GetTeamName(uint8 TeamByte)
{
	return TeamByte == 0 ? LOCTEXT("TeamAllies", "ALLIÉS") : LOCTEXT("TeamEnemies", "ENNEMIS");
}

int32 AShooterGameState::RegisterParticipant(APawn* Pawn, uint8 TeamByte, bool bIsLocalPlayer)
{
	if (!Pawn)
	{
		return INDEX_NONE;
	}

	// already registered
	const int32 Existing = FindParticipant(Pawn);

	if (Existing != INDEX_NONE)
	{
		return Existing;
	}

	// the respawned player keeps its entry; a respawned bot takes the entry of a dead bot of its team
	for (int32 Index = 0; Index < Participants.Num(); ++Index)
	{
		FShooterParticipant& Participant = Participants[Index];
		const bool bSameRole = bIsLocalPlayer ? Participant.bIsLocalPlayer : (!Participant.bIsLocalPlayer && !Participant.bAlive);

		if (bSameRole && Participant.Team == TeamByte)
		{
			Participant.Pawn = Pawn;
			Participant.bAlive = true;
			return Index;
		}
	}

	FShooterParticipant& Participant = Participants.AddDefaulted_GetRef();
	Participant.Team = TeamByte;
	Participant.bIsLocalPlayer = bIsLocalPlayer;
	Participant.Pawn = Pawn;

	if (bIsLocalPlayer)
	{
		Participant.DisplayName = LOCTEXT("LocalPlayer", "VOUS");
	}
	else
	{
		const int32 Index = CallSignCounter++;
		const int32 NumNames = UE_ARRAY_COUNT(ShooterCallSigns::Names);
		FString Name = ShooterCallSigns::Names[Index % NumNames];

		// more bots than names: VIPÈRE 2...
		if (Index >= NumNames)
		{
			Name += FString::Printf(TEXT(" %d"), Index / NumNames + 1);
		}

		Participant.DisplayName = FText::FromString(Name);
	}

	return Participants.Num() - 1;
}

int32 AShooterGameState::FindParticipant(const APawn* Pawn) const
{
	if (!Pawn)
	{
		return INDEX_NONE;
	}

	return Participants.IndexOfByPredicate([Pawn](const FShooterParticipant& Participant) { return Participant.Pawn.Get() == Pawn; });
}

int32 AShooterGameState::GetLocalParticipantIndex() const
{
	return Participants.IndexOfByPredicate([](const FShooterParticipant& Participant) { return Participant.bIsLocalPlayer; });
}

int32 AShooterGameState::GetTopKills(bool bExcludeLocalPlayer) const
{
	int32 Top = 0;

	for (const FShooterParticipant& Participant : Participants)
	{
		if (!(bExcludeLocalPlayer && Participant.bIsLocalPlayer))
		{
			Top = FMath::Max(Top, Participant.Kills);
		}
	}

	return Top;
}

int32 AShooterGameState::GetTeamKills(uint8 TeamByte) const
{
	int32 Kills = 0;

	for (const FShooterParticipant& Participant : Participants)
	{
		if (Participant.Team == TeamByte)
		{
			Kills += Participant.Kills;
		}
	}

	return Kills;
}

void AShooterGameState::RecordElimination(APawn* Victim, APawn* Killer, const FText& WeaponName, FName WeaponKey, bool bHeadshot)
{
	FShooterElimination Elimination;
	Elimination.WeaponName = WeaponName;
	Elimination.WeaponKey = WeaponKey;
	Elimination.bHeadshot = bHeadshot;
	HeadshotEliminations += bHeadshot ? 1 : 0;

	const int32 VictimIndex = FindParticipant(Victim);

	if (Participants.IsValidIndex(VictimIndex))
	{
		FShooterParticipant& VictimEntry = Participants[VictimIndex];
		++VictimEntry.Deaths;
		VictimEntry.bAlive = false;

		Elimination.VictimName = VictimEntry.DisplayName;
		Elimination.VictimTeam = VictimEntry.Team;
		Elimination.bVictimIsLocalPlayer = VictimEntry.bIsLocalPlayer;
	}

	const int32 KillerIndex = (Killer && Killer != Victim) ? FindParticipant(Killer) : INDEX_NONE;

	if (Participants.IsValidIndex(KillerIndex))
	{
		FShooterParticipant& KillerEntry = Participants[KillerIndex];

		// a kill of a teammate is not counted as a kill (team deathmatch only: in deathmatch, everyone is an enemy)
		if (!IsTeamMode() || KillerEntry.Team != Elimination.VictimTeam)
		{
			++KillerEntry.Kills;
		}

		Elimination.KillerName = KillerEntry.DisplayName;
		Elimination.KillerTeam = KillerEntry.Team;
		Elimination.bKillerIsLocalPlayer = KillerEntry.bIsLocalPlayer;
	}

	// Lot 24: how far the killer stood (the range each weapon is used at)
	if (Killer && Victim && Killer != Victim)
	{
		Elimination.Distance = static_cast<float>(FVector::Dist(Killer->GetActorLocation(), Victim->GetActorLocation()));
	}

	if (EliminationLog.Num() < 2000)
	{
		EliminationLog.Add(Elimination);
	}

	OnElimination.Broadcast(Elimination);
}

int32 AShooterGameState::AddTeamPoint(uint8 TeamByte)
{
	if (!TeamScores.IsValidIndex(TeamByte))
	{
		return 0;
	}

	return ++TeamScores[TeamByte];
}

void AShooterGameState::SetMatchResult(int32 InWinningTeam, int32 InWinningParticipant)
{
	// freeze the times before raising the result flag
	RemainingTimeAtMatchEnd = GetRemainingMatchTime();
	ElapsedTimeAtMatchEnd = GetElapsedMatchTime();
	WinningTeam = InWinningTeam;
	WinningParticipant = InWinningParticipant;
	bHasMatchResult = true;
}

#undef LOCTEXT_NAMESPACE
