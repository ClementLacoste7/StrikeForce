// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ShooterSquadSubsystem.generated.h"

class AShooterAIController;
class AShooterFlag;
class AShooterGameState;
class APawn;

/** Lot 22: what a bot does in its team */
UENUM(BlueprintType)
enum class EShooterSquadRole : uint8
{
	/** goes first on the objective or down the lane of the fight */
	Assault,
	/** stays with an assault, covers it, keeps the enemy down with its fire */
	Support,
	/** takes another way to come at the enemy from the side */
	Flank,
	/** holds what the team holds: a flag, its half of the map */
	Defense
};

/** Lot 22: what the team asks of a bot right now */
UENUM(BlueprintType)
enum class EShooterSquadTask : uint8
{
	None,
	/** take this flag */
	Attack,
	/** stay near this flag of the team */
	Defend,
	/** this flag of the team is being taken: go back on it */
	Retake
};

/** Lot 22: the order of a bot, renewed twice a second by the team */
struct FShooterSquadOrder
{
	EShooterSquadRole Role = EShooterSquadRole::Assault;
	EShooterSquadTask Task = EShooterSquadTask::None;
	TWeakObjectPtr<AShooterFlag> Flag;

	/** Lane to keep to (INDEX_NONE: its own choice) */
	int32 Lane = INDEX_NONE;

	/** The assault a support stays with */
	TWeakObjectPtr<APawn> Buddy;

	/** Stays on the half of the map of its base */
	bool bOwnHalf = false;

	/** Domination: the attack on a held flag goes in together. Until the team says go, the bot waits for the others short
	 *  of the flag */
	bool bWait = false;
};

/** Lot 22: an enemy seen by a bot and told to its team */
struct FShooterSquadReport
{
	TWeakObjectPtr<AActor> Enemy;
	FVector Location = FVector::ZeroVector;
	double Time = 0.0;
	TWeakObjectPtr<APawn> Reporter;
};

/**
 *  Lot 22: the teams of bots. Gives each bot a role (assault, support, flank, defense) and an order, keeps what the bots
 *  tell each other (an enemy seen is known to the allies nearby half a second later), the places to run from (an air strike
 *  coming in), and evens the match out: the bots of the team that trails aim a little better, those of the team that leads a
 *  little worse, and a team whose player does nothing is helped the same way.
 *  The bots read their order in their own decisions (AShooterAIController): the team proposes, each bot still fights for
 *  its life first
 */
UCLASS()
class STRIKEFORCE_API UShooterSquadSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:

	static UShooterSquadSubsystem* Get(const UObject* WorldContextObject);

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UShooterSquadSubsystem, STATGROUP_Tickables); }

	/** The order of a bot, nullptr when it has none (deathmatch, bot not seen yet) */
	const FShooterSquadOrder* GetOrder(const AShooterAIController* Bot) const;

	/** An enemy seen by a bot, for its team */
	void Report(AActor* Enemy, const FVector& Location, APawn* Reporter);

	/** What a team was told lately */
	const TArray<FShooterSquadReport>& GetReports(int32 Team) const { return Reports[Team == 1 ? 1 : 0]; }

	/** A place to leave for a while (explosions coming). HarmlessTeam: the team it does not hurt */
	void AddDanger(const FVector& Center, float Radius, float Seconds, int32 HarmlessTeam);

	/** True when this place is to be left by a fighter of this team */
	bool GetDanger(const FVector& Location, int32 Team, FVector& OutCenter, float& OutRadius) const;

	/** Lot 22: ways out of every danger around a place, the shortest first (16 directions, points 2.5 m past the edge of
	 *  the zones). An air strike leaves five zones that overlap along its line: going away from the middle of one of
	 *  them could lead into the next. Empty when the place is safe */
	void GetDangerExits(const FVector& Location, int32 Team, TArray<FVector>& OutExits) const;

	/** Multiplies the aim error of the bots of a team: under 1 for the team that trails, over 1 for the team that leads */
	UFUNCTION(BlueprintPure, Category="Squad")
	float GetAimErrorScale(int32 Team) const { return AimScale[Team == 1 ? 1 : 0]; }

	/** Bots allowed to aim at the player with their full precision on top of the number of the difficulty (0 or 1) */
	UFUNCTION(BlueprintPure, Category="Squad")
	int32 GetExtraFocusHolders() const { return ExtraFocusHolders; }

	/** Lot 22: what the reaction time of the bots of a team is multiplied by, and what their speed of spotting an enemy is
	 *  divided by: the same evening out as the aim, under 1 for the team that trails. Up close the bot that shoots first
	 *  wins, whatever its aim: the aim alone did not bring a team back on Dockside */
	UFUNCTION(BlueprintPure, Category="Squad")
	float GetReflexScale(int32 Team) const { return ReflexScale[Team == 1 ? 1 : 0]; }

	/** Domination: what the respawn delay of the bots of a team is multiplied by (below 1 for the team that trails) */
	UFUNCTION(BlueprintPure, Category="Squad")
	float GetRespawnScale(int32 Team) const { return RespawnScale[Team == 1 ? 1 : 0]; }

	/**
	 *  True when this bot is one of the few that may bring their full aim on the player right now (to be asked each time it
	 *  shoots at him: a bot that stops for more than a second gives its place)
	 */
	bool HoldsPlayerFocus(const APawn* Bot, int32 MaxHolders);

	/** The evening out of the match can be switched off (tests: the same match without it) */
	UFUNCTION(BlueprintCallable, Category="Squad")
	void SetBalanceEnabled(bool bEnabled) { bBalance = bEnabled; }

	/** Team orders can be switched off (tests: the bots as before Lot 22) */
	UFUNCTION(BlueprintCallable, Category="Squad")
	void SetOrdersEnabled(bool bEnabled) { bOrders = bEnabled; }

	//~ Tests

	/** Enemies reported to their team since the start of the match */
	UFUNCTION(BlueprintPure, Category="Squad|Test")
	int32 GetReportCount() const { return ReportCount; }

	/** Places to leave announced since the start of the match */
	UFUNCTION(BlueprintPure, Category="Squad|Test")
	int32 GetDangerCount() const { return DangerCount; }

	/** Roles and orders of a team, one bot per entry: "role task flag lane", separated by commas */
	UFUNCTION(BlueprintPure, Category="Squad|Test")
	FString DescribeOrders(int32 Team) const;

	/** True when the player of the match has done nothing for a while */
	UFUNCTION(BlueprintPure, Category="Squad|Test")
	bool IsPlayerInactive() const { return bPlayerInactive; }

	/** Lot 23: the lane of the main push and the lane of the flank of a team (team deathmatch), 0 to 2 */
	UFUNCTION(BlueprintPure, Category="Squad|Test")
	int32 GetFocusLane(int32 Team) const { return FocusLane[Team == 1 ? 1 : 0]; }

	UFUNCTION(BlueprintPure, Category="Squad|Test")
	int32 GetFlankLane(int32 Team) const { return FlankLane[Team == 1 ? 1 : 0]; }

protected:

	/** Seats of a team: a bot that comes back takes the seat, and the role, of a bot that fell */
	TArray<TWeakObjectPtr<AShooterAIController>> Seats[2];

	TMap<TWeakObjectPtr<const AShooterAIController>, FShooterSquadOrder> Orders;
	TArray<FShooterSquadReport> Reports[2];

	struct FDanger
	{
		FVector Center = FVector::ZeroVector;
		float Radius = 0.0f;
		double Until = 0.0;
		int32 HarmlessTeam = INDEX_NONE;
	};

	TArray<FDanger> Dangers;

	struct FFocus
	{
		TWeakObjectPtr<const APawn> Bot;
		double Time = 0.0;
	};

	/** Bots aiming at the player with their full aim */
	TArray<FFocus> PlayerFocus;

	float AimScale[2] = { 1.0f, 1.0f };
	float RespawnScale[2] = { 1.0f, 1.0f };
	float ReflexScale[2] = { 1.0f, 1.0f };
	int32 ExtraFocusHolders = 0;
	bool bBalance = true;
	bool bOrders = true;
	double NextUpdate = 0.0;
	int32 ReportCount = 0;
	int32 DangerCount = 0;

	/** Flag each team goes for, kept from one update to the next */
	TWeakObjectPtr<AShooterFlag> AttackFlag[2];

	//~ Lot 22, Domination: the attack on a flag the enemy holds goes in as a wave

	/** The wave of each team: gone in or still gathering, when its first bot arrived near the flag, since when none of it
	 *  is left there, and how many waves went in */
	bool bWaveGo[2] = { false, false };
	double WaveFirstArrival[2] = { 0.0, 0.0 };
	double WaveEmptySince[2] = { 0.0, 0.0 };
	int32 WaveCount[2] = { 0, 0 };

	/** Bots each team had on the guard of each of its flags at its last update: the other team goes for the least kept */
	TMap<TWeakObjectPtr<const AShooterFlag>, int32> Guards[2];

public:

	/** Lot 22, tests: waves of attack gone in for a team, and whether its attackers are waiting for each other right now */
	UFUNCTION(BlueprintPure, Category="Squad")
	int32 GetWaveCount(int32 Team) const { return WaveCount[Team == 1 ? 1 : 0]; }

	UFUNCTION(BlueprintPure, Category="Squad")
	bool IsWaveGathering(int32 Team) const { return !bWaveGo[Team == 1 ? 1 : 0]; }

protected:

	/** Lane of the main push and side of the flank of each team (team deathmatch) */
	int32 FocusLane[2] = { 1, 1 };
	int32 FlankLane[2] = { 0, 2 };
	double NextFlankSwap[2] = { 0.0, 0.0 };

	/** When the push of each team changes lane (team deathmatch) */
	double NextFocusSwap[2] = { 0.0, 0.0 };

	//~ Activity of the player
	FVector PlayerAnchor = FVector::ZeroVector;
	double PlayerActiveTime = 0.0;
	bool bPlayerInactive = false;

	void UpdateSeats(int32 Team, TArray<AShooterAIController*>& OutMembers);
	void UpdateDomination(int32 Team, const TArray<AShooterAIController*>& Members, const AShooterGameState* GameState);
	void UpdateTeamDeathmatch(int32 Team, const TArray<AShooterAIController*>& Members);
	void UpdateBalance(const AShooterGameState* GameState, double Now);
	static EShooterSquadRole RoleOfSeat(int32 Seat, int32 Count);
};
