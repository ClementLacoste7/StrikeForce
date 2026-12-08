// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "ShooterAIController.generated.h"

class UStateTreeAIComponent;
class UAIPerceptionComponent;
class AShooterFlag;
struct FAIStimulus;

DECLARE_DELEGATE_TwoParams(FShooterPerceptionUpdatedDelegate, AActor*, const FAIStimulus&);
DECLARE_DELEGATE_OneParam(FShooterPerceptionForgottenDelegate, AActor*);

/** Lot 17: what a bot is doing (tactical brain) */
UENUM(BlueprintType)
enum class EShooterBotIntent : uint8
{
	Roam,
	Investigate,
	Engage,
	Reposition,
	Flank,
	Retreat,
	Support,
	TakeCover,
	/** Lot 18: closes on a hurt or reloading enemy */
	Push,
	/** Lot 18: looks for a lost enemy where it was going */
	Search,
	/** Lot 18: side-step while shooting */
	Strafe,
	/** Lot 18: goes after the shooter of an ally */
	Trade,
	/** Lot 21, Domination: goes to a flag to take, or stands on it */
	Capture,
	/** Lot 21, Domination: stays near a flag of its team */
	Defend
};

/** Lot 17: role of a bot in its team, from its weapon: how it likes to fight */
UENUM(BlueprintType)
enum class EShooterBotRole : uint8
{
	/** short range weapon: closes the distance, flanks */
	Rusher,
	/** assault rifle: takes the fights at mid range, supports */
	Rifleman,
	/** sniper: holds long sight lines, keeps its distance */
	Anchor
};

/** Lot 17: what a bot knows about an enemy, from what it saw, heard or felt */
struct FShooterThreatInfo
{
	TWeakObjectPtr<AActor> Actor;

	/** 0 to 1: how sure the bot is to have seen this enemy. 1 = spotted (it can be targeted when in view) */
	float Awareness = 0.0f;

	bool bSpotted = false;
	bool bVisible = false;

	/** Last place the bot thinks the enemy is (seen there, or heard / shot from there, with an error) */
	FVector LastKnown = FVector::ZeroVector;

	double LastSeen = -1000.0;
	double LastHeard = -1000.0;
	double FirstSeen = -1000.0;
	double LastHurtMe = -1000.0;

	/** Lot 18: its velocity when last seen (where a lost enemy was going) */
	FVector LastVelocity = FVector::ZeroVector;

	/** Lot 22: when the bot last told its team about it */
	double LastReported = -1000.0;
};

/**
 *  Simple AI Controller for a first person shooter enemy
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterAIController : public AAIController
{
	GENERATED_BODY()
	
	/** Runs the behavior StateTree for this NPC */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UStateTreeAIComponent* StateTreeAI;

	/** Detects other actors through sight, hearing and other senses */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UAIPerceptionComponent* AIPerception;

protected:

	/** Team tag for pawn friend or foe identification */
	UPROPERTY(EditAnywhere, Category="Shooter")
	FName TeamTag = FName("Enemy");

	/** Enemy currently being targeted */
	UPROPERTY(Transient)
	TObjectPtr<AActor> TargetEnemy;

	/**
	 *  Tag of the Target Points used as roam destinations. When the level has some, the roam moves of the StateTree
	 *  (location moves without target and without recent perception of a hostile) are sent toward them,
	 *  so the bots travel through the whole map instead of staying near their spawn.
	 *  Levels without such points keep the original roaming
	 */
	UPROPERTY(EditAnywhere, Category="Roaming")
	FName RoamPointTag = FName("BotRoamPoint");

	/** No redirection for this long after perceiving, losing or forgetting a hostile actor: the bot is investigating */
	UPROPERTY(EditAnywhere, Category="Roaming", meta = (ClampMin = 0, Units = "s"))
	float RoamRedirectPerceptionCooldown = 8.0f;

	/** A new roam point is chosen when the bot gets this close to the current one */
	UPROPERTY(EditAnywhere, Category="Roaming", meta = (ClampMin = 0, Units = "cm"))
	float RoamPointReachedDistance = 600.0f;

	/** Random spread of the destination around the roam point */
	UPROPERTY(EditAnywhere, Category="Roaming", meta = (ClampMin = 0, Units = "cm"))
	float RoamPointRandomRadius = 400.0f;

	/** Roam point the bot is currently traveling to */
	TWeakObjectPtr<AActor> CurrentRoamPoint;

	/** Game time of the last perception of a hostile actor */
	double LastHostilePerceptionTime = -1000.0;

	//~ Lot 16: watchdog, reactions and cover

	/** Tag of the Target Points placed next to covers (low walls, crates, machines): the bots fall back to them in a fight */
	UPROPERTY(EditAnywhere, Category="Tactics")
	FName CoverPointTag = FName("BotCover");

	/** Farthest cover point a bot runs to */
	UPROPERTY(EditAnywhere, Category="Tactics", meta = (ClampMin = 100, Units = "cm"))
	float CoverSearchRadius = 1400.0f;

	/** Seconds between two cover moves of a bot */
	UPROPERTY(EditAnywhere, Category="Tactics", meta = (ClampMin = 0, Units = "s"))
	float CoverCooldown = 6.0f;

	FTimerHandle WatchdogTimer;
	FTimerHandle ReactTimer;

	/** Seconds this bot has spent without target nor movement */
	float IdleSeconds = 0.0f;

	/** Seconds without target during which the bot did not get 1 m away from AnchorLocation (walking in place against a wall) */
	float NoProgressSeconds = 0.0f;
	FVector AnchorLocation = FVector::ZeroVector;

	/**
	 *  Lot 20: seconds spent following a path without moving: the capsule is held by something the navigation runs over (the
	 *  low steep foot of a rock). After a second and a half the bot hops back and aside, then takes a new path
	 */
	float BlockedSeconds = 0.0f;

	double LastCoverTime = -1000.0;

	/** Attacker to look for once turned toward the shot */
	TWeakObjectPtr<AActor> PendingAttacker;

	/** Where the bot was at its last idle rescue: still there at the next one, it is stuck off the navigation */
	FVector LastRescueLocation = FVector(TNumericLimits<float>::Max());

	/** Statistics of the watchdog and the tactics (tests) */
	int32 Unsticks = 0;
	int32 StateTreeRestarts = 0;
	int32 IdleRescues = 0;
	int32 CoverMoves = 0;
	int32 DamageReactions = 0;

	/** Every half second: the StateTree runs, the bot doesn't stand idle, it covers when it should */
	void WatchdogTick();

	//~ Lot 17: tactical brain. Replaces the StateTree of the template (kept as a fallback with bUseTacticalBrain off)

	/** The C++ tactical brain drives the bot (perception, targets, movement). Off: the StateTree ST_Shooter of Lot 16 */
	UPROPERTY(EditAnywhere, Category="Tactics")
	bool bUseTacticalBrain = true;

	/** Farthest distance a bot can see an enemy */
	UPROPERTY(EditAnywhere, Category="Tactics", meta = (Units = "cm"))
	float SightRange = 9000.0f;

	/** Gunshots are heard up to this distance (through walls, with an error on the place) */
	UPROPERTY(EditAnywhere, Category="Tactics", meta = (Units = "cm"))
	float GunshotHearingRange = 5000.0f;

	FTimerHandle BrainTimer;
	double LastBrainTime = 0.0;
	double NextDecisionTime = 0.0;

	TArray<FShooterThreatInfo> Threats;
	EShooterBotIntent Intent = EShooterBotIntent::Roam;
	EShooterBotRole Role = EShooterBotRole::Rifleman;
	double IntentStartTime = 0.0;
	FVector IntentGoal = FVector::ZeroVector;
	bool bHasIntentGoal = false;

	/** Where the bot stood when it started shooting from there */
	FVector FiringPosition = FVector::ZeroVector;
	double FiringSince = -1000.0;
	double LastRetreatTime = -1000.0;
	double LastFlankTime = -1000.0;
	double LastTargetSeenTime = -1000.0;
	bool bPreAiming = false;

	/** Roam points visited lately (route variety) */
	TArray<TWeakObjectPtr<AActor>> RecentRoamPoints;

	/** Statistics of the brain (tests) */
	int32 SpotCount = 0;
	double SpotTimeSum = 0.0;
	int32 Flanks = 0;
	int32 Repositions = 0;
	int32 Retreats = 0;
	int32 Supports = 0;
	int32 Investigations = 0;
	int32 CoverTakes = 0;
	int32 TargetSwitches = 0;
	float TimeOutOfSight = 0.0f;
	float TimeWithThreat = 0.0f;
	float TimeCrouched = 0.0f;

	//~ Lot 18
	/** Lane of this bot (0, 1, 2 across the axis between the two bases), -1 before it is known */
	int32 LaneIndex = -1;
	double LastStrafeTime = -1000.0;
	double LastSuppressedCoverTime = -1000.0;
	double LastPushTime = -1000.0;
	double LastTradeTime = -1000.0;
	/** Searches made for the current lost enemy */
	int32 SearchSteps = 0;
	TWeakObjectPtr<AActor> SearchedActor;
	int32 Pushes = 0;
	int32 Searches = 0;
	int32 Strafes = 0;
	int32 SuppressedCovers = 0;
	int32 Trades = 0;
	int32 CoverPointPicks = 0;
	/** The last FindTacticalPoint chose a cover point of the level (statistics) */
	mutable bool bLastPickWasCoverPoint = false;

	//~ Lot 20
	/** Last time the bot looked for a firing position behind a low cover when it met an enemy */
	double LastFiringCoverTime = -1000.0;

	/** The low cover the bot fights from; until when it stays down behind it after a hit */
	FVector CoverHoldPosition = FVector::ZeroVector;
	bool bHoldsLowCover = false;
	double DuckUntil = 0.0;
	double LastDuckTime = -1000.0;

	/** Watch from a high roam point (an upper floor, tag BotHigh): where it looks, until when, whether the point was held */
	FVector HighWatchPoint = FVector::ZeroVector;
	bool bHasHighWatchPoint = false;
	double RoamHoldUntil = 0.0;
	bool bHeldRoamPoint = false;

	int32 FiringCovers = 0;
	int32 Ducks = 0;
	int32 HighHolds = 0;

	/** Lot 24, Domination: the guard of a quiet flag of the team from the window of an upper floor that overlooks it.
	 *  Where the bot looks from there, whether it is on its way or arrived, how many times */
	FVector HighGuardWatch = FVector::ZeroVector;
	bool bHighGuard = false;
	bool bHighGuardHeld = false;
	int32 HighGuards = 0;

	/** Lot 24: the window of a high point of the level (tag BotHigh) near the flag from which the flag is in sight, and
	 *  where to look from it. False when no upper floor overlooks the flag or its windows are taken */
	bool FindHighGuardPost(const class AShooterFlag* Flag, const FVector& Here, FVector& OutWindow, FVector& OutWatch) const;

	//~ Lot 21: Domination

	/** The flag the bot goes to, or stands on */
	TWeakObjectPtr<AShooterFlag> ObjectiveFlag;

	/** Until when the bot holds its place on or near a flag (it is not idle) */
	double ObjectiveHoldUntil = 0.0;

	/** When the bot may choose another flag */
	double NextObjectiveChoice = 0.0;

	/** Moves toward a flag, and stays on a flag, since the bot exists (tests) */
	int32 ObjectiveMoves = 0;
	int32 ObjectiveHolds = 0;

	//~ Lot 22: team play (UShooterSquadSubsystem gives the role and the order)

	/** Farthest ally whose callouts the bot hears */
	UPROPERTY(EditAnywhere, Category="Tactics", meta = (ClampMin = 0, Units = "cm"))
	float CalloutRange = 4500.0f;

	/** Reports of the team already taken in */
	double LastCalloutRead = 0.0;

	double LastSuppressTime = -1000.0;
	double SuppressUntil = 0.0;
	double LastPeekTime = -1000.0;
	double LastDangerEscape = -1000.0;

	/** Lot 22: dangers announced by the team that this bot has taken into account (a new one brings its next decision
	 *  forward to its reaction time) */
	int32 SeenDangerCount = 0;
	double LastBuddyMove = -1000.0;

	/** Lot 24: a step aside for a human player of the team goes on until then (see MakeWayForPlayer) */
	double YieldUntil = -1000.0;
	int32 Yields = 0;

	/** Flag the flank already went around */
	TWeakObjectPtr<AShooterFlag> FlankStepFlag;

	/** Statistics (tests) */
	int32 CalloutsHeard = 0;
	int32 Suppressions = 0;
	int32 Peeks = 0;
	int32 CoverHeals = 0;
	int32 DangerEscapes = 0;
	int32 BuddyMoves = 0;
	int32 OrderedMoves = 0;

	/** Lot 22, Domination: times the bot waited for the others of its wave short of a flag */
	int32 WaveWaits = 0;

	/** Lot 22, Domination: decisions where the order of the team was kept instead of going after an enemy only known */
	int32 OrdersKept = 0;

	/** Lot 22: how well the bots see in the weather of the map (AShooterWeather::BotSightScale), read once */
	float WeatherSightScale = 1.0f;

	/**
	 *  Domination: goes to a flag to take, stands on it until it is taken, or defends a flag of its team under attack.
	 *  True when the objective decides what the bot does now; false to let it patrol
	 */
	bool DecideObjective(double Now, const FVector& Here, bool bMoving);

	/** True when the bot stands on a flag its team does not hold: it stays there */
	bool IsTakingFlag() const;

	/** Gives the bot the lane with the fewest bots of its team */
	void AssignLane();

	/** Lane of a point (0..2) across the axis between the two team bases of the level, -1 without team bases */
	int32 GetLaneOf(const FVector& Point) const;

	/** Lot 20: false for an enemy of another lane, far away, that the bot only heard about (shared by an ally, a
	 *  distant shot): the bot keeps to its lane and leaves it to the allies there */
	bool IsWorthLeavingLaneFor(const FShooterThreatInfo& Threat) const;

	/** Lot 20: under this distance a bot goes to a fight or a known enemy whatever the lane (cm) */
	UPROPERTY(EditAnywhere, Category="Tactics", meta = (ClampMin = 0, Units = "cm"))
	float LaneLeashDistance = 2200.0f;

	/** The bot's guess of where a lost enemy is now (its last sight, plus its last movement for the higher difficulties) */
	FVector PredictThreatLocation(const FShooterThreatInfo& Threat) const;

	/** Health ratio of an actor (0..1), 1 if unknown */
	static float GetHealthRatioOf(const AActor* Actor);

	/** Ten times a second: perception, target, shooting; and the decisions at the pace of the difficulty */
	void BrainTick();

	/** Updates what the bot knows: sight (progressive), gunshots heard, callouts of its allies */
	void UpdatePerception(float DeltaTime);

	/** Picks the target among the enemies spotted and in view, shoots or stops */
	void UpdateTarget();

	/** Chooses what to do next */
	void Decide();

	/**
	 *  Lot 24: a human player of its team stands against the bot, or walks into it: the bot steps 1.7 m aside, off the
	 *  player's way, and its decisions wait until it is there. True while it does
	 */
	bool MakeWayForPlayer(double Now);

	/** Threat record of an actor, created if needed */
	FShooterThreatInfo& FindOrAddThreat(AActor* Actor);
	const FShooterThreatInfo* FindThreat(const AActor* Actor) const;

	/** The most pressing threat known but not in view (investigate, flank), nullptr if none */
	const FShooterThreatInfo* GetBestKnownThreat() const;

	/** The bot sees this point of the actor (line of sight from its eyes) */
	bool CanSeePoint(const FVector& Point, const AActor* Target) const;

	/** A reachable point around a center scored by the brain: positions to fight from, covers, flanks */
	bool FindTacticalPoint(const FVector& Center, float MinRadius, float MaxRadius, const FVector& ThreatLocation, bool bWantLineOfSight, bool bWantCover, FVector& OutPoint,
		bool* bOutLowCover = nullptr) const;

	/** Point of a flank of a threat seen from here */
	bool FindFlankPoint(const FVector& ThreatLocation, FVector& OutPoint) const;

	/** Next roam point: far, not where the allies go, not visited lately */
	bool PickRoamPoint(FVector& OutPoint);

	/** Destination of the other bots near this point (do not all go to the same place) */
	float GetCrowding(const FVector& Point) const;

	/** Moves toward a point for an intent */
	void MoveForIntent(EShooterBotIntent NewIntent, const FVector& Goal, float Acceptance = 80.0f);

	/** Combat range of the bot's weapon: min and max of its comfortable distance */
	FVector2D GetPreferredRange() const;

	/** After turning toward a shot: what the bot sees now */
	void ReactToAttacker();

	/** A cover point near the bot, out of sight of the threat. False if none */
	bool FindCoverPoint(const AActor* Threat, FVector& OutLocation) const;

	/** Sends the bot toward a roam point far away: the fight */
	void HeadForTheFight();

public:

	/** Called when an AI perception has been updated. StateTree task delegate hook */
	FShooterPerceptionUpdatedDelegate OnShooterPerceptionUpdated;

	/** Called when an AI perception has been forgotten. StateTree task delegate hook */
	FShooterPerceptionForgottenDelegate OnShooterPerceptionForgotten;

public:

	/** Constructor */
	AShooterAIController();

protected:

	/** Pawn initialization */
	virtual void OnPossess(APawn* InPawn) override;

	/** Lot 17: the StateTree does not start when the tactical brain drives the bot */
	virtual void BeginPlay() override;

protected:

	/** Called when the possessed pawn dies */
	UFUNCTION()
	void OnPawnDeath();

public:

	/** Sets the targeted enemy */
	void SetCurrentTarget(AActor* Target);

	/** Clears the targeted enemy */
	void ClearCurrentTarget();

	/** Lot 14: true if this bot must fight the actor: an enemy of the match (team, mode), or an actor without its team tag */
	bool IsHostileActor(const AActor* Actor) const;

	/** Lot 14: the bots that were shooting at an eliminated actor forget it (no shooting at bodies) */
	static void ForgetEliminatedActor(AActor* Actor);

	/** Lot 18: an ally was eliminated: the bots of its team near it learn where the shot came from (they heard it) and
	 *  may go after the shooter (TradeChance) */
	static void NotifyTeammateDown(AActor* Victim, AActor* Killer);

	/** Returns the targeted enemy */
	UFUNCTION(BlueprintPure, Category="Shooter")
	AActor* GetCurrentTarget() const { return TargetEnemy; }

	/** Lot 16: the pawn was hit by a shot of this attacker coming from this location */
	void OnDamagedBy(AActor* Attacker, const FVector& ShotLocation);

	/** Lot 16: statistics (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetStateTreeRestarts() const { return StateTreeRestarts; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetIdleRescues() const { return IdleRescues; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetUnsticks() const { return Unsticks; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetCoverMoves() const { return CoverMoves; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetDamageReactions() const { return DamageReactions; }

	/** Lot 16: true while the StateTree of this bot runs. Lot 17: or the tactical brain */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	bool IsBehaviorRunning() const;

	/** Lot 17: statistics of the tactical brain (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	FString GetIntentName() const;

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetSpotCount() const { return SpotCount; }

	/** Mean time between the first sight of an enemy and the moment it is spotted (s) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	float GetMeanSpotTime() const { return SpotCount > 0 ? static_cast<float>(SpotTimeSum / SpotCount) : 0.0f; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetFlanks() const { return Flanks; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetRepositions() const { return Repositions; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetRetreats() const { return Retreats; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetSupports() const { return Supports; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetInvestigations() const { return Investigations; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetCoverTakes() const { return CoverTakes; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetTargetSwitches() const { return TargetSwitches; }

	/** Lot 18: statistics of the new behaviors (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetPushes() const { return Pushes; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetSearches() const { return Searches; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetStrafes() const { return Strafes; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetSuppressedCovers() const { return SuppressedCovers; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetTrades() const { return Trades; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetCoverPointPicks() const { return CoverPointPicks; }

	/** Lot 20: firing positions taken behind a low cover at contact, ducks behind it after a hit, watches held on an upper floor */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetFiringCovers() const { return FiringCovers; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetDucks() const { return Ducks; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetHighHolds() const { return HighHolds; }

	/** Lot 24: guards of a flag sent to an upper floor that overlooks it (Domination) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetHighGuards() const { return HighGuards; }

	/** Lot 21, Domination: moves toward a flag and stays on a flag (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetObjectiveMoves() const { return ObjectiveMoves; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetObjectiveHolds() const { return ObjectiveHolds; }

	/** Lot 21, Domination: a flag changed hands: every bot chooses its flag again at its next decision */
	static void NotifyObjectiveChanged(UWorld* World);

	//~ Lot 22: team play

	/** How the bot likes to fight, from its weapon */
	EShooterBotRole GetWeaponRole() const { return Role; }

	/** Lane of a point of the map (0, 1, 2), INDEX_NONE on a map without team bases */
	static int32 LaneOfPoint(UWorld* World, const FVector& Point);

	/** Role in the team (assault, support, flank, defense), empty without a team */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	FString GetSquadRoleName() const;

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetCalloutsHeard() const { return CalloutsHeard; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetSuppressions() const { return Suppressions; }

	/** Times the bot came out of its cover to a place it can shoot from, and times it waited behind it for its health */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetPeeks() const { return Peeks; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetCoverHeals() const { return CoverHeals; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetDangerEscapes() const { return DangerEscapes; }

	/** Lot 23, tests: where the intent of the bot leads it, and whether its path following is moving (strike probe) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	FVector GetIntentGoal() const { return IntentGoal; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	bool IsFollowingPath() const;

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetBuddyMoves() const { return BuddyMoves; }

	/** Lot 24: times the bot stepped aside for a human player of its team */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetYields() const { return Yields; }

	/** Moves made on an order of the team (a flag to take, to keep or to go back on) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetOrderedMoves() const { return OrderedMoves; }

	UFUNCTION(BlueprintPure, Category="AI|Stats")
	int32 GetWaveWaits() const { return WaveWaits; }

	UFUNCTION(BlueprintPure, Category="AI|Stats")
	int32 GetOrdersKept() const { return OrdersKept; }

	/** Lot 22: what the weather of the map multiplies the sight of this bot by (1 on a clear day) */
	UFUNCTION(BlueprintPure, Category="AI|Tactics")
	float GetWeatherSightScale() const { return WeatherSightScale; }

	/** Lot 20: true while the bot holds a window of an upper floor and watches through it (it is not idle) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	bool IsWatchingFromHighPoint() const;

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	int32 GetLaneIndex() const { return LaneIndex; }

	/** Seconds with a known threat during which no known threat could see the bot (cover, out of sight) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	float GetTimeOutOfSight() const { return TimeOutOfSight; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	float GetTimeWithThreat() const { return TimeWithThreat; }

	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	float GetTimeCrouched() const { return TimeCrouched; }

	/** Lot 17: awareness of this bot of an actor (0 to 1), and whether it can see it right now (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	float GetAwarenessOf(const AActor* Actor) const;

	/** Lot 17: the bot has seen and spotted this actor and knows where it was last (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Stats")
	bool KnowsAbout(const AActor* Actor) const;

	/** Lot 17: an ally bot spotted this enemy in view, near this location (callouts) */
	bool IsFightingNear(const FVector& Location, float Radius, FVector& OutThreatLocation) const;

	/** Sends the local roam moves toward the level roam points, see RoamPointTag */
	virtual FPathFollowingRequestResult MoveTo(const FAIMoveRequest& MoveRequest, FNavPathSharedPtr* OutPath = nullptr) override;

protected:

	/** Returns true and the new destination if this move is a local roam move that should go to a roam point */
	bool GetRoamRedirection(const FAIMoveRequest& MoveRequest, FVector& OutDestination);

protected:

	/** Called when the AI perception component updates a perception on a given actor */
	UFUNCTION()
	void OnPerceptionUpdated(AActor* Actor, FAIStimulus Stimulus);

	/** Called when the AI perception component forgets a given actor */
	UFUNCTION()
	void OnPerceptionForgotten(AActor* Actor);
};
