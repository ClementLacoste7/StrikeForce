// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ShooterAutoPlayComponent.generated.h"

class ACharacter;
class AShooterCharacter;
class AShooterWeaponDrop;
class AShooterPlayerController;
class AShooterGameState;
class AShooterFlag;
struct FShooterElimination;

/**
 *  Lot 23: how a player of a given level plays. Three are named (beginner, average, good); a skill between 0 and 1 takes
 *  a mix of them. The values come from what is known of players of shooters: a beginner needs 0.6 to 0.85 s to see a
 *  target, decide and bring the weapon on it, a good player under 0.35 s; a beginner holds the trigger down and stands
 *  still while firing, a good one fires short bursts and keeps moving; a beginner rarely uses the sights and fights on
 *  when hurt, a good one gives ground and heals behind cover
 */
struct FShooterAutoProfile
{
	FString Name = TEXT("average");

	/** Seconds from the first sight of a target to the first shot at it */
	float ReactionMin = 0.35f;
	float ReactionMax = 0.55f;

	/** Cosine of the half angle of view in which a new enemy is noticed (larger: narrower attention) */
	float ViewDot = 0.6f;

	/** Error of the aim, cm, at 15 m (more far away), and the share of the time the head is aimed at */
	float AimError = 30.0f;
	float HeadShare = 0.1f;

	/** How fast the aim follows (interpolation speed) and the fastest turn of the hand, degrees per second */
	float AimSpeed = 8.0f;
	float TurnRate = 440.0f;

	/** Length of a burst and the pause between two, s */
	float BurstMin = 0.4f;
	float BurstMax = 0.9f;
	float PauseMin = 0.15f;
	float PauseMax = 0.35f;

	/** Share of the fights beyond 9 m fought through the sights */
	float SightsShare = 0.8f;

	/** Side steps while fighting, 0 (stands still) to 1 */
	float Strafe = 0.6f;

	/** Health below which it gives ground while fighting (0: never), and below which it leaves to heal */
	float GiveGroundHealth = 0.25f;
	float HealHealth = 0.4f;

	/** Health at which it goes back to the fight after healing */
	float HealedHealth = 0.75f;

	static FShooterAutoProfile Named(const FString& InName);
	static FShooterAutoProfile FromSkill(float Skill);
};

/**
 *  Lot 22: plays the match in place of the player, the way a competent player would, to judge a whole match without anyone
 *  at the keyboard. It sees only what is in its view and in line of sight, takes a moment to react, aims with an error,
 *  walks the navigation toward the flags or the fight, reloads, changes weapon and uses its kill streaks.
 *  It keeps a journal of the match (lives, eliminations, contacts, scores) written to Saved/AutoPlay/<tag>.json, and may
 *  take a screenshot every few seconds. Lives on the player controller; started by the URL option AutoPlay or by a test.
 *  Works in a packaged game: nothing here needs the editor
 */
UCLASS()
class STRIKEFORCE_API UShooterAutoPlayComponent : public UActorComponent
{
	GENERATED_BODY()

public:

	UShooterAutoPlayComponent();

	/** Starts playing. Tag: name of the journal. ShotInterval: seconds between two screenshots (0: none) */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	void Start(const FString& InTag, float InShotInterval = 2.0f, bool bInQuitAtEnd = false);

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The match ended and the journal is written */
	UFUNCTION(BlueprintPure, Category="AutoPlay")
	bool IsFinished() const { return bFinished; }

	UFUNCTION(BlueprintPure, Category="AutoPlay")
	bool IsRunning() const { return bRunning; }

	UFUNCTION(BlueprintPure, Category="AutoPlay")
	FString GetJournalPath() const;

	UFUNCTION(BlueprintPure, Category="AutoPlay")
	FString GetShotFolder() const;

	UFUNCTION(BlueprintPure, Category="AutoPlay")
	int32 GetKills() const { return Kills; }

	UFUNCTION(BlueprintPure, Category="AutoPlay")
	int32 GetDeaths() const { return Deaths; }

	/** Skill of the automatic player, 0 (slow, wide aim) to 1 (fast, tight aim). 0.5 is a decent player. Lot 23: a mix of
	 *  the named profiles (0 beginner, 0.5 average, 1 good) */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	void SetSkill(float InSkill) { Skill = FMath::Clamp(InSkill, 0.0f, 1.0f); Profile = FShooterAutoProfile::FromSkill(Skill); }

	/** Lot 23: plays as a beginner, an average or a good player (beginner, average, good) */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	void SetProfile(const FString& InName);

	UFUNCTION(BlueprintPure, Category="AutoPlay")
	FString GetProfileName() const { return Profile.Name; }

	/** The automatic player does nothing (stands where it spawned): the match as the bots play it without the player */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	void SetIdle(bool bInIdle) { bIdle = bInIdle; }

	/** Lot 24: between two fights the view goes ahead along the way (true, the default), or along the next point of the
	 *  path only as before (false, to compare) */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	void SetLookAhead(bool bInLookAhead) { bLookAhead = bInLookAhead; }

	/** Lot 24: alone on a flag it takes, the player watches the ways in one after the other (true, the default), or keeps
	 *  the yaw it came in with as before (false, to compare) */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	void SetWatch(bool bInWatch) { bWatch = bInWatch; }

	/** Lot 24, cycle 36, for the probes: the way of the navigation from the pawn to To, and the first place on it where the
	 *  capsule of the pawn finds no room (FindSqueeze, below), with what stands there (OutWhat). False when the way has no
	 *  such place or there is no way */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	static bool TestPathRoom(ACharacter* Pawn, FVector To, FVector& OutPlace, FString& OutWhat);

	/** Lot 24, cycle 37, for the probes: the way of the navigation from the pawn to To with the points put in the middle of
	 *  its narrow passages (CenterNarrowWays). Returns how many were put */
	UFUNCTION(BlueprintCallable, Category="AutoPlay")
	static int32 TestNarrowWay(ACharacter* Pawn, FVector To, TArray<FVector>& OutPoints);

	/** Called by the controller: a shot of the player hit, a flag was taken with the player in its zone */
	void NotifyHit(bool bKilled, bool bHeadshot);
	void NotifyFlagTaken(const AShooterFlag* Flag);

protected:

	bool bRunning = false;
	bool bFinished = false;

	/** Lot 24: the sound of the match is being recorded (?AutoAudio) */
	bool bRecordingAudio = false;
	bool bQuitAtEnd = false;
	bool bIdle = false;
	bool bLookAhead = true;
	bool bWatch = true;
	FString Tag;
	float ShotInterval = 0.0f;
	float Skill = 0.5f;
	FShooterAutoProfile Profile;

	/** Lot 23: this fight is fought through the sights (decided once per target) */
	bool bUsesSights = true;

	//~ Journal

	struct FEvent
	{
		float Time = 0.0f;
		FString Kind;
		FString Detail;
	};

	TArray<FEvent> Events;
	TArray<FString> Samples;
	double MatchStart = -1.0;
	double NextShotTime = 0.0;
	double NextSampleTime = 0.0;
	double NextSaveTime = 0.0;
	double QuitAtRealTime = 0.0;

	/** Lot 22, endurance: the next match of the loop is launched at this real time (0: none) */
	double RelaunchAtRealTime = 0.0;
	int32 ShotIndex = 0;

	/** Lot 24: the review cameras of the level for the tour (?AutoTour), in the order of their names, and the last step
	 *  photographed */
	TArray<TWeakObjectPtr<class ACameraActor>> TourCameras;
	TArray<FString> TourNames;
	int32 TourShotStep = -1;

	/** Lot 24: the memory report of this match was asked */
	bool bMemReportDone = false;

	/** Lot 25: the objects of this match were counted (endurance) */
	bool bObjectCountDone = false;

	/** Lot 24: the weapon of the player and its shot count at the last tick, to log each shot in a filmed match */
	TWeakObjectPtr<const class AShooterWeapon> ShotLogWeapon;
	int32 ShotLogCount = 0;
	int32 Kills = 0;
	int32 Deaths = 0;
	int32 Headshots = 0;
	int32 ShotsFiredBursts = 0;
	int32 Reloads = 0;

	/** Lot 24, cycle 14: reloads that ended with more rounds in the weapon, and those cut short (the sprint, a switch) */
	int32 ReloadsDone = 0;
	int32 ReloadsCut = 0;
	bool bWasReloading = false;
	int32 ReloadStartBullets = 0;
	TWeakObjectPtr<const class AShooterWeapon> ReloadWeapon;
	int32 WeaponSwitches = 0;
	int32 StreaksUsed = 0;
	int32 FlagsTaken = 0;
	int32 StuckCount = 0;
	/** Lot 24, cycle 21: the unblocking tries, a jump over what is low, a slide along what is taller than a vault */
	int32 StuckJumps = 0;
	int32 StuckSlides = 0;
	/** Lot 24, cycle 41: blocks with nothing found, the way taken again instead of a jump */
	int32 StuckWays = 0;
	float DistanceWalked = 0.0f;
	FDelegateHandle EliminationHandle;

	void Log(const FString& Kind, const FString& Detail = FString());
	void SaveJournal(bool bFinal);
	void HandleElimination(const FShooterElimination& Elimination);
	float MatchTime() const;

	//~ Life

	TWeakObjectPtr<AShooterCharacter> LastPawn;
	bool bAlive = false;
	double LifeStart = 0.0;
	/** Lot 24, cycle 35: the turn of the view in the first 2 s of a life (journal line spawn_turn): the yaw at the spawn,
	 *  the last one read, the turn added up and the largest step of one frame */
	float SpawnYaw = 0.0f;
	float SpawnTurnLastYaw = 0.0f;
	float SpawnTurnSum = 0.0f;
	float SpawnTurnStep = 0.0f;
	bool bSpawnTurnPending = false;
	double NextSpawnViewLog = 0.0;
	/** Lot 24, cycle 35: frames with the weapon of another character within 30 cm of the eye, and the times it came */
	int32 NearGunFrames = 0;
	int32 NearGunEvents = 0;
	bool bNearGunPrev = false;
	/** Lot 24, cycle 39: times the body of another character came within 20 cm of the eye (journal line near_body) */
	int32 NearBodyEvents = 0;
	bool bNearBodyPrev = false;

	//~ Contact: the player fires at an enemy it sees, hits one, or is hit

	bool bInContact = false;
	double LastContactTime = -1000.0;
	double LastHitDealtTime = -1000.0;

	//~ Target

	TWeakObjectPtr<AActor> Target;
	double TargetSince = 0.0;
	double ReactionReady = 0.0;
	double LastTargetSeen = -1000.0;
	FVector LastTargetLocation = FVector::ZeroVector;
	/** Lot 24, cycle 38: the target died out of the player's sight or by its hand (the place where it was last seen alive is
	 *  then worth 0.3 s of the view and no chase), the count of those deaths, and the view 1.5 s after one, for the journal */
	bool bLastTargetDead = false;
	int32 TargetDeaths = 0;
	double TargetDeathTime = -1000.0;
	bool bKillViewPending = false;
	FVector AimError = FVector::ZeroVector;
	double NextAimErrorTime = 0.0;
	double NextPerceptionTime = 0.0;
	bool bAimAtHead = false;

	//~ Weapon

	bool bFiring = false;
	bool bAiming = false;

	/** Lot 24, cycle 31: when the sights were last raised, and the aims shorter than 0.4 s (raised and dropped at once) */
	double AimStartTime = -1000.0;
	int32 ShortAims = 0;

	/** Lot 24, cycle 32: sights let go instead of held, a wall being close ahead */
	int32 AimHoldWalls = 0;
	/** Lot 24, cycle 46: sights let go before 0.4 s for a wall within 1.5 m in the middle of the view (journal line aim_wall_near) */
	int32 AimNearWalls = 0;

	/** Lot 24, cycle 32: last aim_reload line of the journal */
	double LastAimReloadLog = -1000.0;

	/** Lot 24, cycle 34: last pose_off line of the journal, and how many (the weapon far from its rest outside a reload) */
	double LastPoseOffLog = -1000.0;
	int32 PoseOffLines = 0;
	bool bSprinting = false;
	double BurstEnd = 0.0;
	double NextShot = 0.0;
	double LastSwitchTime = -1000.0;
	double LastReloadTime = -1000.0;
	bool bOnSecondary = false;

	/** Lot 24, cycle 26: the sidearm was taken because the primary weapon ran dry (no round, no reserve): it stays in hand */
	bool bPrimaryDry = false;

	/** Lot 24, cycle 26: SF_AUTO_DRYTEST still to apply to the primary weapon of this life */
	bool bDryTestPending = false;

	//~ Movement

	TArray<FVector> PathPoints;
	int32 PathIndex = 0;

	/** Lot 24: the point of the way the view goes to between two fights, at eye height, and when it is looked for again */
	FVector LookAheadPoint = FVector::ZeroVector;
	bool bLookAheadValid = false;
	double NextLookAheadTime = 0.0;

	/** Lot 24, cycle 27: walking, with a wall within 3 m in the direction the view goes to, the yaw of the most open view
	 *  within 75 degrees of the way (bOpenViewValid), so that the view turns to the open side, not into the wall. The
	 *  number of times it was used, and the walking probes with the middle of the view stopped within 2.5 m */
	float OpenViewYaw = 0.0f;
	bool bOpenViewValid = false;
	int32 OpenViewUses = 0;
	int32 WalkFront = 0;

	/** Lot 24, cycle 39: the walking view went toward the point of the way at 12 or 9 m, out of sight but with the line
	 *  toward it free over 5 m, instead of the near point at 3.5 m (the baffles of the ways out of the bases) */
	int32 FarViewUses = 0;
	/** Lot 24, cycle 49: points of the way ahead not looked at because a line 50 cm under the eye toward them met something
	 *  within 1.8 m (low obstacles the lines at the eye pass over) */
	int32 LowViewRefusals = 0;

	/** Lot 24, cycle 28: the line to the spot where the last enemy was seen meets a wall within 2 m while walking (the view
	 *  goes with the walk instead), and how many times that began */
	bool bChaseWalled = false;
	int32 ChaseWallUses = 0;

	/** Lot 24, cycle 29: walking along a leg of the way, the push away from a wall within 1.5 m on one side when the other
	 *  side is more open (looked for ten times a second), how many of those looks pushed, and the walking probes with a wall
	 *  within 1 m beside the view (square to it, left or right) */
	FVector WallGapPush = FVector::ZeroVector;
	double NextWallGapTime = 0.0;
	int32 WallGapUses = 0;
	int32 WalkSide = 0;

	/** Lot 24, cycle 29: the weapon on the ground the player goes to for ammo, the trips to one and the ammo taken, and the
	 *  count of the character the last time it was looked at (a new one each life) */
	TWeakObjectPtr<AShooterWeaponDrop> AmmoDrop;
	int32 AmmoTrips = 0;
	int32 AmmoTaken = 0;
	int32 LastDroppedAmmoTaken = 0;

	/** Lot 24, cycle 29: corners of the ways moved away from the walls (SetPathTo) */
	int32 CornerGapMoves = 0;

	/** Lot 24, cycle 36: ways refused for a place too narrow for the player's capsule (FindSqueeze), ways taken all the
	 *  same when every other one was refused, the refusals of the goal being chosen now, the place last written */
	int32 SqueezeRefusals = 0;
	int32 SqueezeAllowed = 0;
	int32 ChoiceSqueezes = 0;
	bool bSqueezeAllowed = false;
	FVector LastSqueezePlace = FVector::ZeroVector;
	double LastSqueezeLogTime = -100.0;

	/** Lot 24, cycle 36: ways refused because they stop short of the place asked for (SetPathTo), the place last written */
	int32 PartialRefusals = 0;
	FVector LastPartialPlace = FVector::ZeroVector;
	double LastPartialLogTime = -100.0;

	/** Lot 24, cycle 30: the enemy just gone out of sight behind a wall within 3 m of the eyes. The view goes to the edge it
	 *  will come out from, the nearest open line beside the line to where it was seen (looked for five times a second), how
	 *  many times that began, and the view probes of those 2.5 s, with the middle line stopped within 2.5 m among them */
	float CornerAimYaw = 0.0f;
	float CornerAimPitch = 0.0f;
	bool bCornerAimValid = false;
	bool bCornerAiming = false;
	double NextCornerAimTime = 0.0;
	int32 CornerAimUses = 0;

	/** Lot 24, cycle 33: when the view on the edge began, and how many times the edge chosen jumped by more than 15 degrees */
	double CornerAimStart = 0.0;
	double CornerAimLastTime = -1000.0;
	int32 CornerAimJumps = 0;

	/** Lot 24, cycle 33: when an edge was last found, how many times the edge in use was kept against a new one and how many
	 *  times a view on an edge was held while no edge was found */
	double CornerAimFoundTime = -1000.0;
	int32 CornerAimKept = 0;
	int32 CornerAimHeld = 0;

	/** Lot 24, cycle 34: views on an edge dropped because their line is stopped within 1 m, the branch the aim took last,
	 *  and the looks whose middle was stopped within 60 cm (journal line view_close) */
	int32 CornerAimNear = 0;
	/** Lot 24, cycle 41: the edge was the side of a post, a trunk or a pillar (open both sides), how many such views */
	bool bCornerAimThin = false;
	int32 CornerAimThins = 0;
	/** Lot 24, cycle 42: the edge turned away from a near wall (bCornerAimWide, CornerAimWides), the lines of the picture stopped
	 *  within 1.5 m for the edge in use, and the corner aims that began with four or more of them (CornerAimWalledUses) */
	bool bCornerAimWide = false;
	int32 CornerAimWalled = 0;
	int32 CornerAimWides = 0;
	int32 CornerAimWalledUses = 0;
	const TCHAR* AimBranch = TEXT("none");
	int32 ViewClose = 0;
	double NextViewCloseLog = 0.0;
	/** Lot 24, cycle 39: the ticks the turn toward a shot waited, its arc swept over a wall within 70 cm (IsHurtTurnSwept),
	 *  logged (hurt_wait) once a second at most */
	int32 HurtSweepWaits = 0;
	double NextHurtSweepLog = 0.0;
	/** Lot 24, cycle 46: turns toward a shot aimed beside a wall that stood within 2.5 m on the line of the shot (FindHurtEdge,
	 *  journal line hurt_edge), the side and offset kept for the hit they were measured for */
	int32 HurtEdges = 0;
	double HurtEdgeHitTime = -1.0;
	float HurtEdgeOffset = 0.0f;
	bool bHurtEdgeValid = false;
	/** Lot 24, cycle 47: edges whose picture had seven lines of nine or more within 3 m (FindCornerAim, journal line
	 *  corner_picture), moved farther from the wall or given up */
	int32 CornerPictures = 0;
	/** Lot 24, cycle 39: turns of 90 degrees or more out of a fight held because their arc swept a wall within 70 cm (journal
	 *  line turn_hold), since when the current one holds (below 0: none) and until when none may hold after a hold of 0.6 s */
	int32 TurnHolds = 0;
	double TurnHoldSince = -1.0;
	double TurnHoldOffUntil = 0.0;
	int32 LostProbes = 0;
	int32 LostFront = 0;

	/** Lot 24: four times a second, whether a wall fills the middle of the view of the player (three lines across it, 15
	 *  degrees apart, all stop within 2.5 m), all of its life and while it walks between two fights (the view the films
	 *  show most); whether a wall stands within 1.2 m straight ahead; and while it holds a flag alone, whether the view
	 *  goes beyond 15 m. A wall in the middle of the view while it walks is logged (view_wall), once a second at most */
	double NextViewProbeTime = 0.0;
	double NextViewWallLog = 0.0;
	int32 ViewProbes = 0;
	int32 ViewBlocked = 0;
	int32 WalkProbes = 0;
	int32 WalkBlocked = 0;
	int32 ViewNear = 0;
	int32 WalkNear = 0;
	int32 HoldProbes = 0;
	int32 HoldOpen = 0;

	/** Lot 24, cycle 14: hurt and still, waiting for its health: the probes of that wait and those with the view open
	 *  beyond 15 m; it watches the ways in then as on a flag (bHealWatching), unless SF_AUTO_HEALWATCH=0 */
	int32 HealProbes = 0;
	int32 HealOpen = 0;
	bool bHealWatching = false;

	/** Lot 24, cycle 11: probes with an ally within 1.1 m in front of the eyes; logged (ally_face) every 2 s at most */
	int32 AllyNear = 0;
	double NextAllyNearLog = 0.0;

	/** Lot 24: alone on a flag it takes, the player watches the ways the enemies may come by, one after the other
	 *  (ChooseWatchYaw), not the wall it faced as it came in */
	bool bHoldingFlag = false;
	float WatchYaw = 0.0f;
	/** Lot 24, cycle 20: below 0 when the way watched opens only under the level of the eyes (a door seen from a stair) */
	float WatchPitch = 0.0f;
	double NextWatchTime = 0.0;
	/** Lot 24, cycle 42: the next check of the line of the watch, and the watches chosen again for a wall within 2 m */
	double NextWatchWallCheck = 0.0;
	int32 WatchWalls = 0;
	/** Lot 24, cycle 43: watches chosen elsewhere for a thin obstacle beside the line (journal line watch_thin) */
	int32 WatchThins = 0;
	/** Lot 24, cycle 45: watches chosen elsewhere for walls within 3 m over most of the picture (journal line watch_picture) */
	int32 WatchPictures = 0;
	FVector Goal = FVector::ZeroVector;
	FString GoalKind;
	TWeakObjectPtr<AShooterFlag> GoalFlag;
	bool bHasGoal = false;
	double NextGoalTime = 0.0;
	/** Lot 24, cycle 36: ways taken to the middle of a flag zone the straight line to which was cut, and the next time one
	 *  is asked for */
	int32 HoldWays = 0;
	/** Lot 24, cycle 40: holding a flag, the step toward the middle of the zone tried with the capsule four times a second,
	 *  and the stops in front of a step of the ground */
	double NextHoldStepCheck = 0.0;
	bool bHoldStepStopped = false;
	int32 HoldStepStops = 0;
	/** Lot 24, cycle 41: holding a flag with something at the hips within 40 cm of the capsule, how many times that began */
	double NextHoldRoomCheck = 0.0;
	bool bHoldCrowded = false;
	int32 HoldRoomMoves = 0;
	/** Lot 24, cycle 43: the most open place of the flag zone, chosen when a hold begins, whether it is reached, since when it is sought, and how many were chosen */
	FVector HoldSpot = FVector::ZeroVector;
	bool bHasHoldSpot = false;
	bool bHoldSpotReached = false;
	double HoldSpotSince = 0.0;
	int32 HoldSpots = 0;
	/** Lot 24, cycle 44: the middle of the zone the place of the hold belongs to, and the last time a hold ran */
	FVector HoldSpotMiddle = FVector::ZeroVector;
	double LastHoldTime = -100.0;
	/** Lot 24, cycle 44: jumps of the edge aim not made because their arc met something within 70 cm of the eye */
	int32 CornerSweeps = 0;
	/** Lot 24, cycle 44: the picture probe four times a second, by what drives the view (target, hurt, corner, seen, watch,
	 *  walk, the first 2 s of a life, other): probes, and probes with seven of nine lines over the middle 80 degrees of the
	 *  picture stopped within 3 m */
	int32 PictureProbes[8] = {};
	int32 PictureWalled[8] = {};
	double NextPictureLog = 0.0;
	bool bPictureWalledPrev = false;
	/** Lot 24, cycle 49: probes with the low half of the picture stopped near the eye (four of five lines 50 cm under the eye
	 *  over the middle 40 degrees within 1.5 m, the middle line at the eye free over 3 m: a stack of sandbags, the roof of a
	 *  car), by what drives the view as PictureProbes */
	int32 PictureLow[8] = {};
	double NextPictureLowLog = 0.0;
	bool bPictureLowPrev = false;
	/** Lot 24, cycle 37: points put in the middle of narrow passages (CenterNarrowWays), and points of the way not passed
	 *  from afar because the capsule would rub on the way to the next one */
	int32 NarrowFixes = 0;
	int32 NarrowHolds = 0;
	/** Lot 24, cycle 41: a point within 45 cm walked to while the capsule cannot set off toward the next one (CloseKeeps),
	 *  the point and since when, 1 s at most */
	int32 CloseKeeps = 0;
	FVector CloseKeepPoint = FVector::ZeroVector;
	double CloseKeepSince = 0.0;
	bool bCloseKeepLogged = false;
	/** Lot 24, cycle 41: when the keep of the point last held (0 when it did not hold yet), and the keeps of the same point armed again after 1.5 s */
	double CloseKeepLast = 0.0;
	int32 CloseKeepRearms = 0;
	/** Lot 24, cycle 41: walk turns made quick while the line of the view meets a wall within 4 m (WallFlicks, starts) */
	int32 WallFlicks = 0;
	bool bWallFlicking = false;
	/** Lot 24, cycle 37: the straight way of the capsule to the next point of the path, swept five times a second; blocked
	 *  within 1.5 m, the lean away from the walls stops and after 0.3 s the way is taken again from here (ReWays) */
	double NextLegCheckTime = 0.0;
	double LegBlockedSince = 0.0;
	double NextReWayTime = 0.0;
	bool bLegBlocked = false;
	int32 ReWays = 0;
	double NextHoldWayTime = 0.0;
	double NextStrafeFlip = 0.0;
	float StrafeSign = 1.0f;
	/** Lot 24, cycle 40: the side step of a fight and its step back tried with the capsule five times a second (a free side,
	 *  else none), and a block in a fight that turns the side step, then stops it 1 s, instead of a jump */
	double NextFightStepCheck = 0.0;
	bool bFightSideBlocked = false;
	bool bFightBackBlocked = false;
	double FightStillUntil = 0.0;
	double NextFightBlockLog = 0.0;
	int32 FightSideFlips = 0;
	int32 FightSideDrops = 0;
	int32 FightBlocks = 0;
	/** Lot 24, cycle 43: an ally on the line of fire holds the fire (journal line ally_line, frames and times), and an ally
	 *  ahead within 1.6 m in a fight takes the step toward the enemy away and turns the side step away from it (ally_step) */
	int32 AllyLineFrames = 0;
	int32 AllyLineHolds = 0;
	bool bAllyLinePrev = false;
	int32 AllyStepFrames = 0;
	double NextAllyStepLog = 0.0;
	/** Lot 24, cycle 43: ticks since the reload began, and whether it began aiming (its first six ticks are logged) */
	int32 ReloadTicks = 0;
	bool bReloadBeganAimed = false;
	FVector StuckAnchor = FVector::ZeroVector;
	double StuckSince = 0.0;
	int32 StuckTries = 0;
	/** Lot 24, cycle 21: held by something taller than a jump clears, the player slides along it until then */
	double SlideUntil = 0.0;
	FVector SlideDirection = FVector::ZeroVector;
	/** Lot 24, cycle 21b: the last slide, and how many came one after the other at the same place (the second is a block) */
	double LastSlideTime = -100.0;
	FVector LastSlidePlace = FVector::ZeroVector;
	int32 SlideRepeats = 0;

	/** Held again and again at the same place: where, how many times in a row, and until when the next goals are far
	 *  roam points only (what a player does when a way does not work: he leaves by another one) */
	FVector LastStuckPlace = FVector::ZeroVector;
	double LastStuckTime = -100.0;
	int32 StuckRepeats = 0;
	double ForceRoamUntil = 0.0;
	int32 ForcedRoams = 0;
	FVector LastLocation = FVector::ZeroVector;
	TArray<TWeakObjectPtr<AActor>> RecentRoamPoints;

	/** The last meters walked, oldest first, and the times it had to back out along them */
	TArray<FVector> Trail;
	int32 Recoveries = 0;

	/** Out of the fight the time for its health to come back, and the times it did */
	bool bHealing = false;
	int32 Heals = 0;

	/** Lot 24, cycle 24: the poses that carry the weapon across the view, noted in the journal (sprint, falls, vaults, inspections) */
	bool bPoseSprint = false;
	bool bPoseFalling = false;
	bool bPoseTraversing = false;
	bool bPoseInspecting = false;
	float PoseFallTopZ = 0.0f;
	double PoseFallStart = 0.0;

	void UpdateTarget(AShooterPlayerController* PC, AShooterCharacter* Me, const AShooterGameState* GameState, double Now);
	bool CanSee(const FVector& Eye, const AShooterCharacter* Me, const AActor* Other) const;
	void UpdateAim(AShooterPlayerController* PC, AShooterCharacter* Me, double Now, float DeltaTime, const FVector& MoveDirection);
	bool IsSeenSpotWalled(const AShooterCharacter* Me, const FVector& Eye, const FVector& MoveDirection);

	/** Lot 24, cycle 30: the view on the edge of the wall the enemy went behind (see CornerAimYaw). False: none */
	bool FindCornerAim(const AShooterCharacter* Me, const FVector& Eye, float CurrentYaw, double Now, FRotator& OutAim);

	/** Lot 24, cycle 39: whether the turn of the view toward the last shot taken would sweep a wall within 70 cm of the eye
	 *  (then the view does not turn yet) */
	bool IsHurtTurnSwept(AShooterCharacter* Me, const FVector& Eye, const FRotator& View, double Now);
	bool FindHurtEdge(AShooterCharacter* Me, const FVector& Eye, float ShotYaw, float& OutYaw);

	/** Lot 24: the yaw to watch from a flag the player holds: the open ways (lines at the height of the eyes every 30
	 *  degrees, up to 25 m, a way under 8 m only when nothing else opens), more the one where an enemy was seen lately and
	 *  those toward the other flags, less the one watched now, so the view goes from one way to the next. Lot 24, cycle 20:
	 *  lines 10 and 20 degrees down too, a way that opens only there is watched with that pitch (OutPitch)
	 *  Lot 24, cycle 43: a way whose lines 3, 6 and 9 degrees aside meet something within 4 m, nearer than half its middle
	 *  line (a post or a mast beside the line), costs 500; bOutThin tells whether that changed the way chosen */
	float ChooseWatchYaw(const AShooterCharacter* Me, const AShooterGameState* GameState, const FVector& Eye, float CurrentYaw, double Now, float& OutPitch, bool* bOutThin = nullptr, bool* bOutPicture = nullptr) const;
	/** Lot 24, cycle 21: how the player gets free of what holds it. True: a slide along the face OutNormal, something
	 *  over 1.5 m within a step along Direction (lines at the middle and the two sides of its capsule), or, with nothing
	 *  in the middle at the height of the knees, a door jamb, the corner of a wall or an ally caught on the side of the
	 *  capsule (a sweep of the capsule over the floor). False: a jump, over something low (OutWhat "low") or when nothing
	 *  is found ("none"). OutWhat says which, for the journal */
	bool FindSlideFace(const AShooterCharacter* Me, const FVector& Direction, FVector& OutNormal, FString& OutWhat) const;
	/** Lot 24, cycle 40: whether the capsule, its foot raised over the steps, can move Length along Direction */
	bool IsStepFree(const AShooterCharacter* Me, const FVector& Direction, float Length) const;
	/** Lot 24, cycle 43: the living ally nearest to From whose capsule comes within Clearance of the segment From-To */
	const ACharacter* FindAllyOnSegment(const AShooterCharacter* Me, const FVector& From, const FVector& To, float Clearance) const;
	void UpdateWeapon(AShooterPlayerController* PC, AShooterCharacter* Me, double Now);
	void ChooseGoal(AShooterPlayerController* PC, AShooterCharacter* Me, const AShooterGameState* GameState, double Now);
	bool SetPathTo(AShooterCharacter* Me, const FVector& Destination);
	/** Lot 24, cycle 36: true when the way Points passes a place where the capsule of Me fits neither on the way nor
	 *  within 30 cm to either side of it (OutPlace, on the ground; OutWhat, when given, the actor and mesh there) */
	static bool FindSqueeze(UWorld* World, const ACharacter* Me, const TArray<FVector>& Points, FVector& OutPlace, FString* OutWhat = nullptr);
	/** Lot 24, cycle 37: points put in the way where the capsule of Me fits only moved aside (a door, a narrow passage), at the
	 *  middle of each such stretch. Returns how many */
	static int32 CenterNarrowWays(UWorld* World, const ACharacter* Me, TArray<FVector>& Points);
	FVector UpdateMovement(AShooterPlayerController* PC, AShooterCharacter* Me, const AShooterGameState* GameState, double Now, float DeltaTime);
	void ReleaseControls(AShooterCharacter* Me);
	void Finish();
};
