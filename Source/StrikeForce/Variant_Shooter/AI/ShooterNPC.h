// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "StrikeForceCharacter.h"
#include "ShooterWeaponHolder.h"
#include "ShooterMatchTypes.h"
#include "ShooterNPC.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FPawnDeathDelegate);

class AShooterWeapon;
class UMaterialInterface;
class UShooterOperatorComponent;
class UShooterHitReactionComponent;

/**
 *  One look of a bot: the materials of its third person mesh, by material slot. An empty entry keeps the material of the mesh.
 *  Cosmetic only (Lot 12): the mesh, its skeleton, animations, capsule and collisions stay those of the Blueprint.
 */
USTRUCT(BlueprintType)
struct FShooterNPCAppearance
{
	GENERATED_BODY()

	/** Materials applied to the third person mesh, slot by slot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Appearance")
	TArray<TObjectPtr<UMaterialInterface>> Materials;
};

/**
 *  A simple AI-controlled shooter game NPC
 *  Executes its behavior through a StateTree managed by its AI Controller
 *  Holds and manages a weapon
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterNPC : public AStrikeForceCharacter, public IShooterWeaponHolder
{
	GENERATED_BODY()

public:

	/** Current HP for this character. It dies if it reaches zero through damage */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Damage")
	float CurrentHP = 100.0f;

protected:

	/** Name of the collision profile to use during ragdoll death */
	UPROPERTY(EditAnywhere, Category="Damage")
	FName RagdollCollisionProfile = FName("Ragdoll");

	/** Time to wait after death before destroying this actor */
	UPROPERTY(EditAnywhere, Category="Damage")
	float DeferredDestructionTime = 5.0f;

	/** Team byte for this character */
	UPROPERTY(EditAnywhere, Category="Team")
	uint8 TeamByte = 1;

	/** Lot 17: operator skin of this bot (the mannequin animates hidden, the skin follows it) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterOperatorComponent> OperatorComponent;

	/** Lot 18: last hits taken, for the short body reaction */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterHitReactionComponent> HitReactionComponent;

	/** Lot 17: skin chosen by the game mode at spawn (NAME_None: the Lot 12 looks of AppearanceVariants) */
	FName OperatorSkinId;

	/** Lot 17: game time until which the bot can't be hurt (spawn protection, ends when it shoots) */
	double SpawnProtectionEnd = 0.0;

	/** Lot 22: game time of the last damage taken (health regeneration) */
	double LastDamageTime = -1000.0;

	/** Lot 22: ends a burst of suppressive fire */
	FTimerHandle SuppressTimer;

	/** Lot 21: how loud the local player hears the steps of an enemy bot and of an ally bot (1: as recorded) */
	UPROPERTY(EditAnywhere, Category="Audio", meta = (ClampMin = 0, ClampMax = 2))
	float EnemyStepsVolume = 1.25f;

	UPROPERTY(EditAnywhere, Category="Audio", meta = (ClampMin = 0, ClampMax = 2))
	float AllyStepsVolume = 0.7f;

	/**
	 *  Looks the bots of this class take in turn: each bot that begins play takes the next one, so that a squad shows
	 *  different outfits. Empty: the materials of the mesh are kept. No effect on gameplay, AI, capsule or hit boxes.
	 */
	UPROPERTY(EditAnywhere, Category="Appearance")
	TArray<FShooterNPCAppearance> AppearanceVariants;

	/** Index of the look this bot took in AppearanceVariants (INDEX_NONE without variants) */
	int32 AppearanceIndex = INDEX_NONE;

	/** Pointer to the equipped weapon */
	UPROPERTY(Transient)
	TObjectPtr<AShooterWeapon> Weapon;

	/** Type of weapon to spawn for this character */
	UPROPERTY(EditAnywhere, Category="Weapon")
	TSubclassOf<AShooterWeapon> WeaponClass;

	/** Name of the first person mesh weapon socket */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category ="Weapons")
	FName FirstPersonWeaponSocket = FName("HandGrip_R");

	/** Name of the third person mesh weapon socket */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category ="Weapons")
	FName ThirdPersonWeaponSocket = FName("HandGrip_R");

	/** Max range for aiming calculations */
	UPROPERTY(EditAnywhere, Category="Aim")
	float AimRange = 10000.0f;

	/** Cone variance to apply while aiming */
	UPROPERTY(EditAnywhere, Category="Aim")
	float AimVarianceHalfAngle = 10.0f;

	/** Minimum vertical offset from the target center to apply when aiming */
	UPROPERTY(EditAnywhere, Category="Aim")
	float MinAimOffsetZ = -35.0f;

	/** Maximum vertical offset from the target center to apply when aiming */
	UPROPERTY(EditAnywhere, Category="Aim")
	float MaxAimOffsetZ = -60.0f;

	/** Actor currently being targeted */
	UPROPERTY(Transient)
	TObjectPtr<AActor> CurrentAimTarget;

	/** If true, this character is currently shooting its weapon */
	bool bIsShooting = false;

	/** If true, this character has already died */
	bool bIsDead = false;

	/** Lot 14: how this bot aims and reacts, set by the game mode from the difficulty of the match */
	FShooterBotDifficultyParams Difficulty;

	/** Lot 14: last target this bot reacted to, and when it last shot at something */
	TWeakObjectPtr<AActor> ReactedTarget;
	double LastShootingTime = -1000.0;

	/** Lot 14: delays the first shot at a new target (reaction time) */
	FTimerHandle ReactionTimer;

	/** Lot 14: delays the next shot of a semi-automatic weapon (difficulty) */
	FTimerHandle ShotDelayTimer;

	/** Lot 16: full auto bursts (difficulty) */
	FTimerHandle BurstTimer;

	/** Lot 16: health at begin play (balance data asset) */
	float MaxHP = 100.0f;

	/** Lot 16: class of this bot */
	FName BotClassId;

	/** Lot 16: when the aim started settling on the current target */
	double AimAcquireTime = -1000.0;
	TWeakObjectPtr<AActor> AimSettledTarget;

	/** Lot 16: shots fired (aim requests of the weapon) */
	int32 ShotsFired = 0;

	/** Lot 16, tests: the next shot goes exactly to this bone */
	FName TestAimBone;

	/** Lot 16: ends a burst, then fires the next one after the pause */
	void EndBurst();
	void StartBurst();

	/** Deferred destruction on death timer */
	FTimerHandle DeathTimer;

public:

	/** Delegate called when this NPC dies */
	FPawnDeathDelegate OnPawnDeath;

public:

	/** Lot 17: creates the operator component, allows the crouch */
	AShooterNPC(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

protected:

	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Gameplay cleanup */
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

public:

	/** Handle incoming damage */
	virtual float TakeDamage(float Damage, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	/** Returns true once this NPC has died */
	UFUNCTION(BlueprintPure, Category="Damage")
	bool IsDead() const { return bIsDead; }

	/** Returns the team byte of this NPC */
	UFUNCTION(BlueprintPure, Category="Team")
	uint8 GetTeamByte() const { return TeamByte; }

	/** Lot 14: how this bot aims and reacts (difficulty of the match) */
	UFUNCTION(BlueprintPure, Category="Difficulty")
	FShooterBotDifficultyParams GetDifficulty() const { return Difficulty; }

	/** Lot 14: sets the team of this bot. Before it begins play (the game mode sets it at spawn) */
	void SetTeamByte(uint8 InTeamByte) { TeamByte = InTeamByte; }

	/** Lot 14: sets how this bot aims and reacts (difficulty of the match) */
	void SetDifficulty(const FShooterBotDifficultyParams& InDifficulty) { Difficulty = InDifficulty; }

	/** Lot 16: the weapon of the class of this bot. Before it begins play (the game mode sets it at spawn) */
	void SetWeaponClassOverride(TSubclassOf<AShooterWeapon> InWeaponClass, FName InClassId) { WeaponClass = InWeaponClass; BotClassId = InClassId; }

	/** Lot 17: operator skin of this bot. Before it begins play (the game mode sets it at spawn) */
	void SetOperatorSkin(FName InSkinId) { OperatorSkinId = InSkinId; }

	UFUNCTION(BlueprintPure, Category="Appearance")
	FName GetOperatorSkin() const { return OperatorSkinId; }

	UFUNCTION(BlueprintPure, Category="Appearance")
	UShooterOperatorComponent* GetOperatorComponent() const { return OperatorComponent; }

	/** Lot 17: protected just after its spawn */
	UFUNCTION(BlueprintPure, Category="Damage")
	bool IsSpawnProtected() const;

	/** Lot 17: crouches behind a low cover (the AI), stands up to shoot or move on */
	void SetCoverCrouch(bool bCrouch);

	UFUNCTION(BlueprintPure, Category="Movement")
	bool IsCoverCrouching() const { return bIsCrouched; }

	/** Lot 16: class of this bot (Assault, Scout, Sniper), NAME_None for the weapon of the Blueprint */
	UFUNCTION(BlueprintPure, Category="Class")
	FName GetBotClassId() const { return BotClassId; }

	/** Lot 16: health left, 0 to 1 */
	UFUNCTION(BlueprintPure, Category="Damage")
	float GetHealthRatio() const { return MaxHP > 0.0f ? FMath::Clamp(CurrentHP / MaxHP, 0.0f, 1.0f) : 0.0f; }

	/** Lot 22: health regeneration */
	virtual void Tick(float DeltaSeconds) override;

	/** Lot 22: fires for this long where the bot looks, without a target: the place an enemy just went behind */
	void SuppressFire(float Seconds);

	/** Lot 22: seconds since the last damage taken */
	UFUNCTION(BlueprintPure, Category="Shooter")
	float GetTimeSinceDamage() const;

	/** Lot 22: seconds since the bot was eliminated (negative while it lives) */
	UFUNCTION(BlueprintPure, Category="Death")
	float GetDeathAge() const;

	/** Lot 22: direction the shot that eliminated the bot pushed its body, world space */
	UFUNCTION(BlueprintPure, Category="Death")
	FVector GetDeathPush() const { return DeathPush; }

	/** Lot 22: strength of that push on the body (tests) */
	UFUNCTION(BlueprintPure, Category="Death")
	float GetDeathImpulse() const { return DeathImpulse; }

	/** Lot 22: share of the physics in the pose of the body, 0 to 1 (tests) */
	UFUNCTION(BlueprintPure, Category="Death")
	float GetRagdollBlend() const { return RagdollBlend; }

	/** Lot 22: picks one of the falls */
	int32 GetDeathSeed() const { return DeathSeed; }

	/** Lot 16: current aim error, degrees (half cone), for the tests */
	UFUNCTION(BlueprintPure, Category="Aim")
	float GetCurrentAimError() const;

	/** Lot 16, tests only: one real shot of the weapon of this bot at a bone of a target, without aim error (checks the hit
	 *  zones and the headshot feedback received by the player). Never used by the AI */
	UFUNCTION(BlueprintCallable, Category="Test")
	void TestFireAtBone(AActor* Target, FName Bone);

	/** Lot 22, tests only: starts the reload of the weapon of this bot (its magazine must not be full). Returns true when
	 *  the reload started */
	UFUNCTION(BlueprintCallable, Category="Test")
	bool TestReload();

	/** Lot 16: shots fired and hits on a combatant since begin play (accuracy, tests) */
	UFUNCTION(BlueprintPure, Category="Aim")
	int32 GetShotsFired() const { return ShotsFired; }

	/** Returns the weapon of this NPC (Lot 13: kill feed) */
	AShooterWeapon* GetWeapon() const { return Weapon; }

	/** Lot 21: game time of the last damage a player dealt to this bot (assists), and who it was */
	double GetLastPlayerDamageTime() const { return LastPlayerDamageTime; }
	AController* GetLastPlayerDamager() const { return LastPlayerDamager.Get(); }

	/** Lot 21, tests: health left */
	UFUNCTION(BlueprintPure, Category="Health")
	float GetCurrentHealth() const { return CurrentHP; }

protected:

	double LastPlayerDamageTime = -1000.0;
	TWeakObjectPtr<AController> LastPlayerDamager;

	//~ Lot 22: the fall. The body starts as the animation of a fall and the physics take it over in RagdollBlendTime

	/** Seconds the physics take to replace the animation of the fall */
	UPROPERTY(EditAnywhere, Category="Death", meta = (ClampMin = 0, ClampMax = 2, Units = "s"))
	float RagdollBlendTime = 0.3f;

	/** Share of the physics at the instant of the death */
	UPROPERTY(EditAnywhere, Category="Death", meta = (ClampMin = 0, ClampMax = 1))
	float RagdollStartBlend = 0.35f;

	/** Push of a bullet on the bone it hit, and of a blast on the hips (kg cm/s) */
	UPROPERTY(EditAnywhere, Category="Death", meta = (ClampMin = 0))
	float BulletImpulse = 4200.0f;

	UPROPERTY(EditAnywhere, Category="Death", meta = (ClampMin = 0))
	float BlastImpulse = 30000.0f;

	double DeathTime = -1.0;
	FVector DeathPush = FVector::ForwardVector;
	float DeathImpulse = 0.0f;
	float RagdollBlend = 0.0f;
	int32 DeathSeed = 0;

public:

	/** Returns the index of the look this bot took in AppearanceVariants (-1 without variants) */
	UFUNCTION(BlueprintPure, Category="Appearance")
	int32 GetAppearanceIndex() const { return AppearanceIndex; }

public:

	//~Begin IShooterWeaponHolder interface

	/** Attaches a weapon's meshes to the owner */
	virtual void AttachWeaponMeshes(AShooterWeapon* Weapon) override;

	/** Plays the firing montage for the weapon */
	virtual void PlayFiringMontage(UAnimMontage* Montage) override;

	/** Applies weapon recoil to the owner */
	virtual void AddWeaponRecoil(float PitchDegrees, float YawDegrees) override;

	/** Returns true while the NPC is alive */
	virtual bool CanUseWeapon() const override { return !bIsDead; }

	/** Updates the weapon's HUD with the current ammo count */
	virtual void UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize) override;

	/** Calculates and returns the aim location for the weapon */
	virtual FVector GetWeaponTargetLocation() override;

	/** Gives a weapon of this class to the owner */
	virtual void AddWeaponClass(const TSubclassOf<AShooterWeapon>& WeaponClass) override;

	/** Activates the passed weapon */
	virtual void OnWeaponActivated(AShooterWeapon* Weapon) override;

	/** Deactivates the passed weapon */
	virtual void OnWeaponDeactivated(AShooterWeapon* Weapon) override;

	/** Notifies the owner that the weapon cooldown has expired and it's ready to shoot again */
	virtual void OnSemiWeaponRefire() override;

	//~End IShooterWeaponHolder interface

protected:

	/** Gives this bot the next look of AppearanceVariants (cosmetic only) */
	void ApplyAppearance();

	/** Called when HP is depleted and the character should die */
	void Die();

	/** Called after death to destroy the actor */
	void DeferredDestruction();

	/** Lot 14: pulls the trigger if this bot still wants to shoot (after its reaction time or a shot delay) */
	void PullTrigger();

public:

	/** Signals this character to start shooting at the passed actor */
	void StartShooting(AActor* ActorToShoot);

	/** Signals this character to stop shooting */
	void StopShooting();
};
