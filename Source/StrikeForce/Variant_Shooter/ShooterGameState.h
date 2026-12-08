// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameState.h"
#include "ShooterMatchTypes.h"
#include "ShooterGameState.generated.h"

class APawn;
class AShooterFlag;

/**
 *  Lot 13: one participant of the match (the player or a bot) and its statistics, for the scoreboard.
 *  A bot that respawns takes the entry of the bot it replaces (same call sign, same statistics)
 */
USTRUCT(BlueprintType)
struct FShooterParticipant
{
	GENERATED_BODY()

	/** Call sign shown in the scoreboard and the kill feed: VOUS, VIPÈRE... */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	FText DisplayName;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	uint8 Team = 0;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 Kills = 0;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 Deaths = 0;

	/** Lot 21: points of the objectives on the scoreboard (150 for a flag taken, in Domination) */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 ObjectivePoints = 0;

	/** Lot 21: flags this participant helped to take */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 Captures = 0;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	bool bIsLocalPlayer = false;

	/** False once dead, until the respawned pawn takes the entry again */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	bool bAlive = true;

	/** Current pawn of the participant */
	TWeakObjectPtr<APawn> Pawn;
};

/** Lot 13: an elimination, for the kill feed and the notifications of the HUD */
USTRUCT(BlueprintType)
struct FShooterElimination
{
	GENERATED_BODY()

	/** Empty when the killer is unknown */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	FText KillerName;

	/** INDEX_NONE when the killer is unknown */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 KillerTeam = INDEX_NONE;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	FText VictimName;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	uint8 VictimTeam = 0;

	/** Weapon of the killer, as shown in the HUD (RIFLE, MP7 SMG...) */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	FText WeaponName;

	/** Short name of the weapon class (Rifle, SMG...): the HUD picks its silhouette with it */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	FName WeaponKey;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	bool bKillerIsLocalPlayer = false;

	UPROPERTY(BlueprintReadOnly, Category="Match")
	bool bVictimIsLocalPlayer = false;

	/** Lot 16: the final shot hit the head */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	bool bHeadshot = false;

	/** Lot 24: distance from the killer to the victim (cm), -1 when the killer is unknown */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	float Distance = -1.0f;
};

DECLARE_MULTICAST_DELEGATE_OneParam(FOnShooterElimination, const FShooterElimination&);

namespace ShooterTeams
{
	/** Number of teams in a match. Team 0 is the player's team, team 1 the enemy bots' team (Lot 14: ally bots are in team 0) */
	inline constexpr uint8 NumTeams = 2;

	/** Returns the team facing the given one */
	inline uint8 GetOpposingTeam(uint8 TeamByte) { return (TeamByte == 0) ? 1 : 0; }

	/** Team of a shooter character or bot, INDEX_NONE for anything else */
	STRIKEFORCE_API int32 GetActorTeam(const AActor* Actor);

	/** False for a dead shooter character or bot */
	STRIKEFORCE_API bool IsActorAlive(const AActor* Actor);

	/**
	 *  Lot 14: true if A must fight B: both alive shooter characters or bots, and in different teams, or anyone in deathmatch.
	 *  The bots choose their targets with it, and the damage between team mates is ignored with it
	 */
	STRIKEFORCE_API bool AreEnemies(const AActor* A, const AActor* B);

	/** Lot 14: true if A and B are two different fighters of the same team in team deathmatch (no damage between them) */
	STRIKEFORCE_API bool AreTeammates(const AActor* A, const AActor* B);
}

/**
 *  Game State for a team based shooter match
 *  Holds the match data readable by the UI: team scores, remaining time and result
 *  The match rules themselves are run by AShooterGameMode, which is the only one writing this data
 *  Not replicated yet: these properties are the ones to replicate when multiplayer is added
 */
UCLASS()
class STRIKEFORCE_API AShooterGameState : public AGameState
{
	GENERATED_BODY()

protected:

	/** Score of each team, indexed by team byte. A team scores a point each time a member of the opposing team dies */
	UPROPERTY(Transient)
	TArray<int32> TeamScores;

	/** Score a team needs to reach to win the match */
	UPROPERTY(Transient)
	int32 TargetScore = 0;

	/** Duration of the match */
	UPROPERTY(Transient)
	float MatchDuration = 0.0f;

	/** Server world time at which the match runs out of time */
	UPROPERTY(Transient)
	double MatchEndServerTime = 0.0;

	/** Remaining time when the match ended. Kept so the result screen shows a stable value */
	UPROPERTY(Transient)
	float RemainingTimeAtMatchEnd = 0.0f;

	/** Team that won the match, or INDEX_NONE for a draw. Only meaningful once the result is available */
	UPROPERTY(Transient)
	int32 WinningTeam = INDEX_NONE;

	/** True once the match has ended and its result has been set */
	UPROPERTY(Transient)
	bool bHasMatchResult = false;

	/** Lot 14: rules of the match */
	UPROPERTY(Transient)
	EShooterMatchMode MatchMode = EShooterMatchMode::TeamDeathmatch;

	/** Server world time at which the match started */
	UPROPERTY(Transient)
	double MatchStartServerTime = 0.0;

	/** Time played when the match ended */
	UPROPERTY(Transient)
	float ElapsedTimeAtMatchEnd = 0.0f;

	/** Deathmatch: participant with the most eliminations, INDEX_NONE for a draw */
	UPROPERTY(Transient)
	int32 WinningParticipant = INDEX_NONE;

	/** Lot 13: participants of the match and their statistics */
	UPROPERTY(Transient)
	TArray<FShooterParticipant> Participants;

	/** Number of call signs given, for the next bot */
	int32 CallSignCounter = 0;

public:

	/** Constructor */
	AShooterGameState();

	/** Returns the score of the given team */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetTeamScore(uint8 TeamByte) const;

	/** Lot 14: rules of the match */
	UFUNCTION(BlueprintPure, Category="Match")
	EShooterMatchMode GetMatchMode() const { return MatchMode; }

	/** True in the team modes (team deathmatch, Domination): team scores, allies and enemies */
	UFUNCTION(BlueprintPure, Category="Match")
	bool IsTeamMode() const { return MatchMode != EShooterMatchMode::Deathmatch; }

	/** Lot 21: true in Domination: the score comes from the flags held, not from the eliminations */
	UFUNCTION(BlueprintPure, Category="Match")
	bool IsDomination() const { return MatchMode == EShooterMatchMode::Domination; }

	/** Lot 21: the flags of a Domination match, A first. Empty in the other modes */
	const TArray<TObjectPtr<AShooterFlag>>& GetFlags() const { return Flags; }

	/** Lot 21: the flag at this index, nullptr if there is none (tests) */
	UFUNCTION(BlueprintPure, Category="Match")
	AShooterFlag* GetFlag(int32 Index) const;

	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetFlagCount() const { return Flags.Num(); }

	/** Lot 21: flags a team holds right now */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetFlagsHeld(uint8 TeamByte) const;

	/** Lot 21: the flag whose zone this actor stands in, nullptr if none */
	AShooterFlag* GetFlagAt(const AActor* Actor) const;

	/** True if the match ends on a score (TargetScore) */
	UFUNCTION(BlueprintPure, Category="Match")
	bool HasScoreLimit() const { return TargetScore > 0; }

	/** True if the match ends after MatchDuration */
	UFUNCTION(BlueprintPure, Category="Match")
	bool HasTimeLimit() const { return MatchDuration > 0.0f; }

	/** Deathmatch: the participant who won, INDEX_NONE for a draw or in team deathmatch */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetWinningParticipant() const { return WinningParticipant; }

	/** Index of the local player in the participants, INDEX_NONE if not registered yet */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetLocalParticipantIndex() const;

	/** Most eliminations of a participant, the local player excluded or not */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetTopKills(bool bExcludeLocalPlayer) const;

	/** Eliminations of a team, all its members together */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetTeamKills(uint8 TeamByte) const;

	/** Score of a participant on the scoreboard: 100 points per elimination, plus the points of the objectives (Domination) */
	static int32 GetParticipantScore(const FShooterParticipant& Participant) { return Participant.Kills * 100 + Participant.ObjectivePoints; }

	/** Returns the score a team needs to reach to win the match (0: no score limit) */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetTargetScore() const { return TargetScore; }

	/** Returns the remaining match time in seconds (0 without time limit) */
	UFUNCTION(BlueprintPure, Category="Match")
	float GetRemainingMatchTime() const;

	/** Returns the time played so far in seconds. Stops when the match ends */
	UFUNCTION(BlueprintPure, Category="Match")
	float GetElapsedMatchTime() const;

	/** Returns true once the match has ended and its result is available */
	UFUNCTION(BlueprintPure, Category="Match")
	bool HasMatchResult() const { return bHasMatchResult; }

	/** Returns the winning team, or INDEX_NONE if there is no result yet or the match is a draw */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetWinningTeam() const { return WinningTeam; }

	/** Returns true if the match ended in a draw */
	UFUNCTION(BlueprintPure, Category="Match")
	bool IsDraw() const { return bHasMatchResult && WinningTeam == INDEX_NONE; }

	//~Begin server only, called by AShooterGameMode

	/** Resets the scores and sets the match rules when the match starts. 0: no score limit, no time limit */
	void InitMatch(EShooterMatchMode InMode, int32 InTargetScore, float InMatchDuration);

	/** Adds a point to the given team and returns its new score */
	int32 AddTeamPoint(uint8 TeamByte);

	/** Lot 21: a flag of the match, spawned by the game mode */
	void RegisterFlag(AShooterFlag* Flag);

	/** Lot 21: a flag taken by this pawn, with others or alone: its points on the scoreboard */
	void AddCapture(const APawn* Pawn, int32 Points);

	/** Stores the match result (team deathmatch: the team; deathmatch: the participant) and freezes the times */
	void SetMatchResult(int32 InWinningTeam, int32 InWinningParticipant = INDEX_NONE);

	//~ Lot 13: participants and eliminations. Only recorded data: no statistic is made up

	/** Called by the HUD for every elimination of the match (kill feed, notifications) */
	FOnShooterElimination OnElimination;

	/** Participants of the match, in the order they joined */
	UFUNCTION(BlueprintPure, Category="Match")
	const TArray<FShooterParticipant>& GetParticipants() const { return Participants; }

	/** Name of a team: ALLIÉS (team 0, the player's), ENNEMIS (team 1) */
	UFUNCTION(BlueprintPure, Category="Match")
	static FText GetTeamName(uint8 TeamByte);

	/**
	 *  Adds a pawn to the participants, or gives it the entry of a participant that died (the respawned player, a respawned bot).
	 *  Returns the index of its entry
	 */
	int32 RegisterParticipant(APawn* Pawn, uint8 TeamByte, bool bIsLocalPlayer);

	/** Index of the participant of a pawn, INDEX_NONE if it has none */
	int32 FindParticipant(const APawn* Pawn) const;

	/** Records an elimination (the killer may be null) and tells the listeners. Called by the game mode during the match */
	void RecordElimination(APawn* Victim, APawn* Killer, const FText& WeaponName, FName WeaponKey, bool bHeadshot = false);

	/** Lot 16: eliminations by a headshot since the start of the match (all participants) */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetHeadshotEliminations() const { return HeadshotEliminations; }

	/** Lot 24, tests: the eliminations of the match (weapon, distance), the last 2000 */
	UFUNCTION(BlueprintPure, Category="Match|Test")
	TArray<FShooterElimination> GetEliminationLog() const { return EliminationLog; }

protected:

	int32 HeadshotEliminations = 0;

	/** Lot 24: the eliminations of the match, for the tests */
	TArray<FShooterElimination> EliminationLog;

	/** Lot 21: flags of a Domination match */
	UPROPERTY(Transient)
	TArray<TObjectPtr<AShooterFlag>> Flags;

public:

	//~End server only
};
