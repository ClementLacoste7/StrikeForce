// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "ShooterMatchTypes.generated.h"

class UTexture2D;
class UWorld;

/**
 *  Lot 14: rules of a match against bots. New modes are added here, then handled by AShooterGameMode (spawns, score, winner)
 *  and offered by the match setup screen
 */
UENUM(BlueprintType)
enum class EShooterMatchMode : uint8
{
	/** Every one for himself: every bot is an enemy, individual ranking by eliminations */
	Deathmatch,

	/** Two teams, allies and enemies: a team scores a point for each enemy eliminated */
	TeamDeathmatch,

	/** Lot 21: two teams and three flags. A team scores a point for each flag it holds, every few seconds */
	Domination
};

/** Lot 14: skill of the bots of a match */
UENUM(BlueprintType)
enum class EShooterBotDifficulty : uint8
{
	Easy,
	Normal,
	Hard,

	/** Lot 17: the strongest bots: fast but human reactions, flanks and coordinated pressure. Same health and damage */
	Elite
};

/**
 *  How a difficulty changes the bots (Lot 14, extended in Lot 16). Only how they perceive, aim, react and move: never their
 *  health, their damage or what they can see (no sight through walls, no perfect instant aim).
 *  The values of the three levels live in the balance data asset (DA_SF_Balance, UShooterBalanceData)
 */
USTRUCT(BlueprintType)
struct FShooterBotDifficultyParams
{
	GENERATED_BODY()

	/** Multiplies the aim cone of the bot Blueprint (Lot 14). Kept for the older tuning; 1 uses the cone below as is */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty", meta = (ClampMin = 0.1))
	float AimVarianceScale = 1.0f;

	/** Time between seeing a new target and the first shot: the time a player needs to react */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty", meta = (ClampMin = 0, Units = "s"))
	float ReactionTime = 0.0f;

	/** Extra aim cone, in degrees, against a target crossing its view at full speed (6 m/s): how badly it tracks a moving target */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty", meta = (ClampMin = 0, Units = "deg"))
	float MovingTargetPenalty = 0.0f;

	/** Pause added between two shots of a semi-automatic weapon */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty", meta = (ClampMin = 0, Units = "s"))
	float ExtraShotDelay = 0.0f;

	/** Moves the aim point up (positive) or down on the target, in cm (0: the chest) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty", meta = (Units = "cm"))
	float AimHeightOffset = 0.0f;

	//~ Lot 16: aim like a player settling the crosshair on a target

	/** Aim error (half cone, degrees) right after acquiring a target */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Aim", meta = (ClampMin = 0, Units = "deg"))
	float InitialAimError = 6.0f;

	/** Aim error once settled on a target that stays in view (half cone, degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Aim", meta = (ClampMin = 0, Units = "deg"))
	float SettledAimError = 1.8f;

	/** Time to go from the initial error to about a third of the way to the settled one (exponential settle) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Aim", meta = (ClampMin = 0.05, Units = "s"))
	float AimSettleTime = 0.9f;

	/** Share of the shots aimed at the head instead of the chest, once settled */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Aim", meta = (ClampMin = 0, ClampMax = 1))
	float HeadAimChance = 0.0f;

	/** Full auto weapons: length of a burst, then a pause to bring the spread back (0: hold the trigger) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Aim", meta = (ClampMin = 0, Units = "s"))
	float BurstDuration = 0.6f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Aim", meta = (ClampMin = 0, Units = "s"))
	float BurstPause = 0.35f;

	//~ Lot 16: behavior

	/** Field of the eyes, in degrees, half angle (sight) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Behavior", meta = (ClampMin = 10, ClampMax = 180, Units = "deg"))
	float SightHalfAngle = 70.0f;

	/** When hit by an unseen shooter: chance to turn toward the direction of the shot at once */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Behavior", meta = (ClampMin = 0, ClampMax = 1))
	float TurnToDamageChance = 0.6f;

	/** Chance to move to a cover point when hurt or reloading in a fight */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Behavior", meta = (ClampMin = 0, ClampMax = 1))
	float CoverChance = 0.5f;

	/** Health ratio under which the bot looks for cover in a fight */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Behavior", meta = (ClampMin = 0, ClampMax = 1))
	float CoverHealthThreshold = 0.5f;

	/** Seconds without target nor movement before the bot heads for the fight on its own (never stays idle) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Behavior", meta = (ClampMin = 0.5, Units = "s"))
	float IdleTimeout = 2.5f;

	//~ Lot 17: perception. A bot spots an enemy progressively, only through what it can see or hear

	/** Awareness gained per second on an enemy in plain view, close and in the middle of the view (1 = spotted) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Perception", meta = (ClampMin = 0.1))
	float SpotRate = 3.0f;

	/** Distance at which the spotting is twice as slow (and four times at twice this distance) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Perception", meta = (ClampMin = 100, Units = "cm"))
	float SpotHalfDistance = 2500.0f;

	/** Seconds an enemy out of view stays in memory (last known position, then forgotten) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Perception", meta = (ClampMin = 0.5, Units = "s"))
	float MemoryDuration = 6.0f;

	/** Error on the position given by a gunshot heard far away (cm per 10 m of distance) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Perception", meta = (ClampMin = 0, Units = "cm"))
	float HearingError = 250.0f;

	//~ Lot 17: tactics

	/** Seconds between two decisions (where to go, which target) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0.1, Units = "s"))
	float DecisionInterval = 0.8f;

	/** Chance to flank a known enemy instead of pushing straight at it */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0, ClampMax = 1))
	float FlankChance = 0.15f;

	/** Seconds of shooting from one place before moving to another firing position (0: never) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0, Units = "s"))
	float RepositionAfter = 0.0f;

	/** Chance to go and help an ally in a fight nearby when the bot has nothing to fight */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0, ClampMax = 1))
	float SupportChance = 0.2f;

	/** Chance to keep the weapon on the last known position of a lost enemy (pre-aim an angle, never through a wall) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0, ClampMax = 1))
	float PreAimChance = 0.2f;

	/** Chance to crouch behind a low cover between two bursts */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0, ClampMax = 1))
	float CrouchChance = 0.0f;

	/** Avoids the open: weight of the exposure of a route or a position to the known enemies (0: ignores it) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Tactics", meta = (ClampMin = 0, ClampMax = 1))
	float ExposureAvoidance = 0.2f;

	//~ Lot 18: behaviors (no stat bonus: health, damage and aim errors are those above)

	/** Chance per decision to side-step while shooting (harder to hit, never faster than a player) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot18", meta = (ClampMin = 0, ClampMax = 1))
	float StrafeChance = 0.0f;

	/** Chance to push a hurt or reloading enemy (heard reloading, seen hurt by its own hits) instead of holding */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot18", meta = (ClampMin = 0, ClampMax = 1))
	float PushChance = 0.0f;

	/** Chance to break the line of sight when hit, even in good health (under fire) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot18", meta = (ClampMin = 0, ClampMax = 1))
	float SuppressedCoverChance = 0.0f;

	/** 0..1: how far ahead of the last sight a lost enemy is searched (its last movement), 0: only where it was seen */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot18", meta = (ClampMin = 0, ClampMax = 1))
	float PredictLostTarget = 0.0f;

	/** 0..1: how much a bot keeps to its lane (the team spreads over the three lanes) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot18", meta = (ClampMin = 0, ClampMax = 1))
	float LaneDiscipline = 0.0f;

	/** Chance to answer the elimination of a nearby ally: go after the shooter from another angle (trade) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot18", meta = (ClampMin = 0, ClampMax = 1))
	float TradeChance = 0.0f;

	//~ Lot 22

	/**
	 *  Bots that bring their full aim on the player at the same time. The others still shoot at him, wide, until one of the
	 *  first stops: a player under five rifles at once is dead before he can answer. 0: no limit
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot22", meta = (ClampMin = 0, ClampMax = 8))
	int32 PlayerFocusHolders = 2;

	/** Multiplies the aim cone of a bot that shoots at the player without being one of those */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot22", meta = (ClampMin = 1, ClampMax = 5))
	float UnfocusedAimScale = 2.2f;

	//~ Lot 23

	/**
	 *  A bot that takes the player as a new target reacts this much slower and settles its aim this much slower: the time
	 *  to tell a man from what moves behind a window, and to bring the rifle on him. The bots among themselves are not
	 *  touched. 1: none
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot23", meta = (ClampMin = 1, ClampMax = 2))
	float PlayerReactionScale = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Difficulty|Lot23", meta = (ClampMin = 1, ClampMax = 2))
	float PlayerSettleScale = 1.0f;
};

/** Lot 16: part of a combatant hit by a shot */
UENUM(BlueprintType)
enum class EShooterHitZone : uint8
{
	/** Torso, pelvis, neck: the damage of the weapon */
	Body,
	/** The head bone of the physics asset */
	Head,
	/** Arms, hands, legs, feet */
	Limb
};

/** Lot 16: damage of one shot by hit zone, and its falloff with distance. Set by the weapon on each projectile */
USTRUCT(BlueprintType)
struct FShooterShotDamage
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage")
	float Body = 25.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage")
	float Head = 40.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage")
	float Limb = 21.0f;

	/** Full damage up to this distance */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage", meta = (Units = "cm"))
	float FalloffStart = 0.0f;

	/** Damage reaches MinDamageScale at this distance (0: no falloff) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage", meta = (Units = "cm"))
	float FalloffEnd = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage", meta = (ClampMin = 0, ClampMax = 1))
	float MinDamageScale = 1.0f;

	float ForZone(EShooterHitZone Zone, float Distance) const
	{
		const float Base = Zone == EShooterHitZone::Head ? Head : (Zone == EShooterHitZone::Limb ? Limb : Body);
		if (FalloffEnd <= FalloffStart || Distance <= FalloffStart)
		{
			return Base;
		}
		const float Alpha = FMath::Clamp((Distance - FalloffStart) / (FalloffEnd - FalloffStart), 0.0f, 1.0f);
		return Base * FMath::Lerp(1.0f, MinDamageScale, Alpha);
	}
};

/** Lot 16: a class of the player (and of the bots): a primary weapon and a sidearm, chosen before spawning */
USTRUCT(BlueprintType)
struct FShooterClassInfo
{
	GENERATED_BODY()

	/** Identifier kept by the game instance (Assault, Scout, Sniper...) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class")
	FName Id;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class")
	FText DisplayName;

	/** Role in one line */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class")
	FText Description;

	/** Slot 1 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class")
	TSoftClassPtr<class AShooterWeapon> PrimaryWeapon;

	/** Slot 2 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class")
	TSoftClassPtr<class AShooterWeapon> SecondaryWeapon;

	/**
	 *  Lot 17: primary weapons the class may take, chosen on the class screen (one at a time, never all of them).
	 *  Empty: PrimaryWeapon only. PrimaryWeapon is the default choice
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class")
	TArray<TSoftClassPtr<class AShooterWeapon>> PrimaryOptions;

	/** Share of the bots that take this class (0: never a bot) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Class", meta = (ClampMin = 0))
	float BotWeight = 1.0f;
};

/** Lot 14: a playable map of the match setup screen */
USTRUCT(BlueprintType)
struct FShooterMapInfo
{
	GENERATED_BODY()

	/** Identifier kept in the match settings */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map")
	FName Id;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map")
	FText DisplayName;

	/** One line under the name: setting, size, style of combat */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map")
	FText Description;

	/** Level loaded for a match */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map")
	TSoftObjectPtr<UWorld> Level;

	/** Picture of the map. Empty: the screen shows the name only */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map")
	TSoftObjectPtr<UTexture2D> Preview;

	/** Most bots the map can hold (its player starts, its size) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map", meta = (ClampMin = 1))
	int32 MaxBots = 11;
};

/** Lot 14: settings of a match chosen on the match setup screen, kept by the game instance across map loads */
USTRUCT(BlueprintType)
struct FShooterMatchSettings
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	FName MapId = FName("QuarryOutpost");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	EShooterMatchMode Mode = EShooterMatchMode::TeamDeathmatch;

	/** Bots of the match, both teams together. 9 makes 5 against 5 in team deathmatch */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	int32 BotCount = 9;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	EShooterBotDifficulty Difficulty = EShooterBotDifficulty::Normal;

	/** The match ends when a team (or a player, in deathmatch) reaches ScoreLimit */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	bool bUseScoreLimit = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	int32 ScoreLimit = 15;

	/** The match ends after TimeLimitMinutes */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	bool bUseTimeLimit = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Match")
	int32 TimeLimitMinutes = 5;

	/** Limits of the setup screen */
	static constexpr int32 MinBots = 1;
	static constexpr int32 MinScoreLimit = 5;
	static constexpr int32 MaxScoreLimit = 100;
	static constexpr int32 ScoreLimitStep = 5;
	static constexpr int32 MinTimeLimit = 1;
	static constexpr int32 MaxTimeLimit = 30;

	/** Lot 21: score limit a Domination match starts with on the setup screen (points of the flags, not eliminations) */
	static constexpr int32 DominationScoreLimit = 100;

	/** Number of bots on the side of the player and against him. Deathmatch: no ally */
	void GetTeamSizes(int32& OutAllyBots, int32& OutEnemyBots) const
	{
		if (Mode != EShooterMatchMode::Deathmatch)
		{
			// the player counts in his team: the extra bot of an uneven match goes to the enemies
			OutEnemyBots = (BotCount + 2) / 2;
			OutAllyBots = BotCount - OutEnemyBots;
		}
		else
		{
			OutAllyBots = 0;
			OutEnemyBots = BotCount;
		}
	}
};
