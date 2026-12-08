// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameMode.h"
#include "ShooterMatchTypes.h"
#include "ShooterGameMode.generated.h"

class AShooterNPC;
class AShooterFlag;
class APawn;
class APlayerStart;

/** Lot 17: one spawn of the match, as the dynamic spawn system chose it (tests, report) */
USTRUCT(BlueprintType)
struct FShooterSpawnRecord
{
	GENERATED_BODY()

	/** Game time of the spawn */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	float Time = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	FVector Location = FVector::ZeroVector;

	/** Safety score of the point when it was chosen (higher is safer) */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	float Score = 0.0f;

	/** Distance to the nearest living enemy at that moment (cm, 0 without enemy) */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	float NearestEnemy = 0.0f;

	/** A living enemy had a line of sight on the point */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	bool bEnemyInSight = false;

	/** One of the points generated on the navigation of the level (not a player start placed in the map) */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	bool bDynamicPoint = false;

	/** Team of the spawned pawn (INDEX_NONE: deathmatch) */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	int32 Team = INDEX_NONE;

	/** Player or bot */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	bool bPlayer = false;

	/** Index of the point among all the spawn points of the level */
	UPROPERTY(BlueprintReadOnly, Category="Spawn")
	int32 PointIndex = INDEX_NONE;
};
class AController;

/** A bot waiting to respawn: its class and its team */
USTRUCT()
struct FShooterPendingBot
{
	GENERATED_BODY()

	UPROPERTY()
	TSubclassOf<AShooterNPC> BotClass;

	uint8 Team = 1;

	/** Number of this respawn: the delays differ from one team to the other, the timers do not fire in queue order */
	int32 Id = 0;
};

/**
 *  GameMode for a first person shooter match against bots
 *  Runs the match rules on top of the native AGameMode match cycle: mode, limits, winner and bots.
 *  Lot 14: the rules come from the match setup screen, through UStrikeForceGameInstance: mode (deathmatch or team
 *  deathmatch), number of bots, difficulty, score and time limits. The bots are spawned by the game mode at the start of the
 *  match; bots placed in the level are only used to find the bot class. A match level opened without a match launched from
 *  the menu sends the player to the main menu, so the game always starts on the menu.
 *  Match data readable by the UI lives in AShooterGameState. The match UI is owned by each AShooterPlayerController
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterGameMode : public AGameMode
{
	GENERATED_BODY()

protected:

	/** Duration of a match when no match settings are given (quick match of the tests) */
	UPROPERTY(EditAnywhere, Category="Match", meta = (ClampMin = 1, Units = "s"))
	float MatchDuration = 300.0f;

	/** Score to reach when no match settings are given */
	UPROPERTY(EditAnywhere, Category="Match", meta = (ClampMin = 1))
	int32 TargetScore = 15;

	/** Time to wait after a bot dies before it respawns */
	UPROPERTY(EditAnywhere, Category="Match", meta = (ClampMin = 0, Units = "s"))
	float BotRespawnDelay = 5.0f;

	/** Player starts closer than this to a living enemy are only used when no safer one is available */
	UPROPERTY(EditAnywhere, Category="Spawn", meta = (ClampMin = 0, Units = "cm"))
	float SafeSpawnDistance = 1500.0f;

	/**
	 *  Lot 17: spawn points generated on the navigation of the level at the start of the match, in addition to the player
	 *  starts of the map (no level is modified): the spawns rotate between many safe places. 0: map starts only
	 */
	UPROPERTY(EditAnywhere, Category="Spawn", meta = (ClampMin = 0, ClampMax = 64))
	int32 DynamicSpawnPoints = 28;

	/** Lot 17: distance kept between two generated spawn points */
	UPROPERTY(EditAnywhere, Category="Spawn", meta = (ClampMin = 100, Units = "cm"))
	float DynamicSpawnSpacing = 750.0f;

	/** Lot 17: when each spawn point was used last */
	TMap<TWeakObjectPtr<APlayerStart>, double> SpawnPointUseTimes;

	/** Lot 17: last spawn point of each controller (player) and of each bot slot (team) */
	TMap<TWeakObjectPtr<const AController>, TWeakObjectPtr<APlayerStart>> LastSpawnPoints;

	/** Lot 17: where and when combatants died lately: the dangerous sectors */
	TArray<FVector4> RecentDeaths;

	/** Lot 17: the spawns of the match (tests) */
	TArray<FShooterSpawnRecord> SpawnRecords;

	/** Lot 17: scores computed by the last GetSpawnCandidates, read when the spawn succeeds */
	mutable TMap<TWeakObjectPtr<APlayerStart>, FShooterSpawnRecord> LastScores;

	/** Lot 17: center of the player starts of each team (team sides of the generated points) */
	FVector TeamBases[2] = { FVector::ZeroVector, FVector::ZeroVector };
	bool bHasTeamBases = false;

	/** Lot 17: generated spawn points */
	UPROPERTY(Transient)
	TArray<TObjectPtr<APlayerStart>> GeneratedSpawnPoints;

	/** Lot 17: generates the spawn points on the navigation */
	void BuildDynamicSpawnPoints();

	/** Lot 17: safety of a spawn point for a pawn of this team right now (higher is safer) */
	float ScoreSpawnPoint(APlayerStart* Point, int32 Team, const AController* ForController, FShooterSpawnRecord& OutRecord) const;

	/** Lot 17: notes the use of a spawn point */
	void RecordSpawn(APlayerStart* Point, const APawn* Pawn, const AController* ForController);

	/** Class of the bots. Empty: the class of the bots placed in the level */
	UPROPERTY(EditAnywhere, Category="Bots")
	TSubclassOf<AShooterNPC> BotClass;

	/** How each difficulty changes the bots: aim, reactions, tracking. Normal keeps the bots as designed */
	UPROPERTY(EditAnywhere, Category="Bots")
	FShooterBotDifficultyParams EasyBots;

	UPROPERTY(EditAnywhere, Category="Bots")
	FShooterBotDifficultyParams NormalBots;

	UPROPERTY(EditAnywhere, Category="Bots")
	FShooterBotDifficultyParams HardBots;

	/** Settings of this match */
	FShooterMatchSettings MatchSettings;

	/** True when the level was opened without a match launched from the menu: the player is sent to the menu */
	bool bRedirectToMenu = false;

	/** Quick match option NoAllies (automated tests): every bot is an enemy, as before Lot 14 */
	bool bNoAllyBots = false;

	/** Ends the match when the time runs out */
	FTimerHandle MatchTimer;

	//~ Lot 21: Domination

	/** Every this long, a team scores one point for each flag it holds */
	UPROPERTY(EditAnywhere, Category="Domination", meta = (ClampMin = 1, Units = "s"))
	float DominationScoreInterval = 5.0f;

	/** Tag of the Target Points of a level where the flags stand, read in the order of their names. A level without them
	 *  gets three flags across the middle of the map, between the two bases */
	UPROPERTY(EditAnywhere, Category="Domination")
	FName FlagPointTag = FName("DominationFlag");

	/** The first seconds of a Domination match, every fighter spawns in its base: the race to the flags starts even */
	UPROPERTY(EditAnywhere, Category="Domination", meta = (ClampMin = 0, Units = "s"))
	float DominationOpeningTime = 12.0f;

	/** Nobody spawns on a generated point closer than this to a flag */
	UPROPERTY(EditAnywhere, Category="Domination", meta = (ClampMin = 0, Units = "cm"))
	float FlagSpawnClearance = 1600.0f;

	/** Points of a flag taken, on the scoreboard, for each fighter in the zone */
	UPROPERTY(EditAnywhere, Category="Domination", meta = (ClampMin = 0))
	int32 CapturePoints = 150;

	FTimerHandle DominationTimer;
	FTimerHandle LastMinuteTimer;
	FTimerHandle MatchStartLineTimer;

	/** Lot 22: the last instant of the match plays at this speed under the result title, for the time the result screen
	 *  gives (UShooterMatchEndUI::FinaleSeconds, in real seconds); the game stops after */
	UPROPERTY(EditAnywhere, Category="Match", meta = (ClampMin = 0.05, ClampMax = 1))
	float FinaleTimeDilation = 0.2f;

	FTimerHandle FinaleTimer;

	/** Side in the lead at the last change of the score (the team, INDEX_NONE at equal scores), and when the announcer said it */
	int32 LeadingTeam = INDEX_NONE;
	double LastLeadLineTime = -1000.0;

	/** Spawns the flags of a Domination match and starts the count of their points */
	void SpawnFlags();

	/** Where the flags of this level stand: its tagged points, else three points across the middle of the map */
	void GetFlagLocations(TArray<FVector>& OutLocations) const;

	/** One point for each flag held, to the team that holds it */
	void OnDominationScoreTick();

	/** Tells the announcer when the lead changes hands */
	void UpdateLead();

	/** Bots waiting to respawn, in death order */
	UPROPERTY(Transient)
	TArray<FShooterPendingBot> PendingBotRespawns;
	int32 NextPendingBotId = 0;

	/** Lot 24: what a bot may spawn with (every weapon of every class, every operator skin), loaded at the start of the match
	 *  and kept for its whole length. A bot that respawned with a weapon or a skin not loaded yet stopped the game while
	 *  it loaded: frames of 40 to 172 ms in ULTRA on Dockside, each at the respawn of a bot */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> PreloadedBotAssets;

	/** Lot 24: loads PreloadedBotAssets */
	void PreloadBotAssets();

public:

	/** Constructor */
	AShooterGameMode();

	/** Command line switch that starts a match on a match level without the menu (automated tests) */
	static bool IsQuickMatchAllowed(const FString& Options);

	/** True when this level only sends the player to the main menu: no match, no HUD */
	bool IsRedirectingToMenu() const { return bRedirectToMenu; }

	/** Settings of this match */
	const FShooterMatchSettings& GetMatchSettings() const { return MatchSettings; }

	/** Aim and reaction settings of the bots of this match */
	const FShooterBotDifficultyParams& GetBotDifficultyParams() const;

protected:

	/** Reads the match settings of the game instance, or decides to send the player to the menu */
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;

	/** Removes the bots placed in the level (the match spawns its own), sends the player to the menu if needed */
	virtual void StartPlay() override;

	/** Black screen for a player who is sent to the menu */
	virtual void PostLogin(APlayerController* NewPlayer) override;

	/** No match while the player is sent to the menu */
	virtual bool ReadyToStartMatch_Implementation() override;

	/** Starts the match timer, resets the scores and spawns the bots */
	virtual void HandleMatchHasStarted() override;

	/** Sets the match result, shows it to the players and freezes the gameplay */
	virtual void HandleMatchHasEnded() override;

	/** Called from the match timer when the time runs out */
	void OnMatchTimeExpired();

	/** Called from a respawn timer to respawn the oldest pending bot */
	void RespawnPendingBot(int32 PendingId);

	/** Spawns the bots of the match settings, in their teams */
	void SpawnMatchBots();

	/** Spawns a bot of a team at a player start, with the difficulty of the match. Returns nullptr if it failed */
	AShooterNPC* SpawnBot(TSubclassOf<AShooterNPC> InBotClass, uint8 Team);

	/** Chooses the initial player start of a player among the player starts of its team */
	virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;

	/** Lot 18: never the cached start spot of the controller (the engine default respawned the player at his first start
	 *  forever): every respawn goes through ChoosePlayerStart and the dynamic spawn scoring, like the bots */
	virtual bool ShouldSpawnAtStartSpot(AController* Player) override { return false; }

	/** Lot 24: the first spawn of the player faces the open side of its start (OpenFacingYaw) */
	virtual void FinishRestartPlayer(AController* NewPlayer, const FRotator& StartRotation) override;

	/** Lot 24: the yaw nearest to Yaw that opens the view from a place where a character stands (the middle of its
	 *  capsule): the first one free over 6 m at the height of the eyes, 20 degrees at a time up to 120 on each side, else the
	 *  freest. A player who comes back to life no longer faces a wall a meter away */
	float OpenFacingYaw(const FVector& Location, float Yaw, const AActor* Ignore = nullptr) const;

	/** Lot 24, cycle 35: the yaw of a player who comes back to life. Toward the way out of its spawn, along the path of the
	 *  navigation to the base of the other team (team modes), else OpenFacingYaw */
	float SpawnFacingYaw(const FVector& Location, float Yaw, int32 Team, const AActor* Ignore) const;

	/**
	 *  Lot 22: the first character of a player is spawned in any case, moved out of what touches its spawn point. The engine
	 *  default gave up on a collision, and the player then had no character for the whole match
	 */
	virtual APawn* SpawnDefaultPawnAtTransform_Implementation(AController* NewPlayer, const FTransform& SpawnTransform) override;

	/**
	 *  Gathers the player starts a pawn of the given team can use, in random order, the ones far from living enemies first.
	 *  Player starts tagged with GetTeamPlayerStartTag are reserved to their team (team deathmatch only).
	 *  If the level has no player start tagged for this team, every player start is used
	 */
	void GetSpawnCandidates(int32 Team, TArray<APlayerStart*>& OutPlayerStarts, const AController* ForController = nullptr) const;

	/** Lot 17: spawns of the match so far (tests) */
	UFUNCTION(BlueprintPure, Category="Spawn")
	int32 GetSpawnRecordCount() const { return SpawnRecords.Num(); }

	UFUNCTION(BlueprintPure, Category="Spawn")
	FShooterSpawnRecord GetSpawnRecord(int32 Index) const { return SpawnRecords.IsValidIndex(Index) ? SpawnRecords[Index] : FShooterSpawnRecord(); }

	/** Lot 17: number of spawn points generated on the navigation of this level */
	UFUNCTION(BlueprintPure, Category="Spawn")
	int32 GetDynamicSpawnPointCount() const { return GeneratedSpawnPoints.Num(); }

	/** Lot 17: index of a spawn point among all the spawn points of the level (records, tests) */
	int32 GetSpawnPointIndex(const APlayerStart* Point) const;

	/** Returns the team of a pawn class, or INDEX_NONE if it has none */
	static int32 GetPawnClassTeam(TSubclassOf<APawn> PawnClass);

	/** Returns the team of a pawn, or INDEX_NONE if it has none */
	static int32 GetPawnTeam(const APawn* Pawn);

	/** Returns false if the pawn is a dead shooter character or NPC */
	static bool IsPawnAlive(const APawn* Pawn);

	/** True in the team modes: team deathmatch and Domination */
	bool IsTeamMode() const { return MatchSettings.Mode != EShooterMatchMode::Deathmatch; }

public:

	/** Lot 17: true in the team modes (public: the skins pick their team markers) */
	bool IsTeamMatch() const { return IsTeamMode(); }

	/** Lot 21: true in Domination */
	bool IsDomination() const { return MatchSettings.Mode == EShooterMatchMode::Domination; }

	/** Lot 21: called by a flag when a team takes it. PreviousOwner: INDEX_NONE for a flag nobody held */
	void NotifyFlagCaptured(AShooterFlag* Flag, int32 PreviousOwner, const TArray<APawn*>& Capturers);

	/** Returns the Player Start Tag reserving a player start to a team: "Team0" or "Team1" */
	static FName GetTeamPlayerStartTag(uint8 TeamByte);

	/** Called when a character of the given team dies. Team deathmatch: gives a point to the opposing team */
	void IncrementTeamScore(uint8 VictimTeamByte);

	/**
	 *  Lot 13: called by a character or a bot when a damage is lethal, just before it dies. Records the elimination for the
	 *  scoreboard and the kill feed (killer, victim, weapon), during the match only. Lot 14: ends a deathmatch when the killer
	 *  reaches the score limit
	 */
	void NotifyElimination(APawn* Victim, AController* KillerController, bool bHeadshot = false);

	/** Lot 21, tests: ends the match now, as when the time runs out */
	UFUNCTION(BlueprintCallable, Category="Match|Test")
	void TestEndMatch() { if (IsMatchInProgress()) { EndMatch(); } }

	/** Target score of a match (0: no score limit) */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetTargetScore() const { return TargetScore; }

	/** Duration of a match, in seconds (0: no time limit) */
	UFUNCTION(BlueprintPure, Category="Match")
	float GetMatchDuration() const { return MatchDuration; }

	/** Schedules a bot of the given class and team to respawn after the respawn delay, while the match is in progress */
	void ScheduleBotRespawn(TSubclassOf<AShooterNPC> InBotClass, uint8 Team);

	/**
	 *  Spawns a pawn at a random player start of its team, preferring the ones far from enemies
	 *  and trying the other ones if it is blocked. Returns nullptr if it failed
	 */
	APawn* SpawnPawnAtPlayerStart(TSubclassOf<APawn> PawnClass, AController* ForController = nullptr, int32 TeamOverride = INDEX_NONE);
};
