// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "StrikeForceCharacter.h"
#include "ShooterWeaponHolder.h"
#include "ShooterCharacter.generated.h"

class AShooterWeapon;
class UInputAction;
class UInputComponent;
class UInputMappingContext;
class UPawnNoiseEmitterComponent;
class UShooterAimComponent;
class UShooterWeaponFeelComponent;
class UShooterCharacterMovementComponent;
class UAnimSequenceBase;
class UShooterOperatorComponent;
class UShooterHitReactionComponent;
class UPointLightComponent;
class URectLightComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UShooterTraversalComponent;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FBulletCountUpdatedDelegate, int32, MagazineSize, int32, Bullets);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FDamagedDelegate, float, LifePercent);

/**
 *  A player controllable first person shooter character
 *  Manages a weapon inventory through the IShooterWeaponHolder interface:
 *  starting loadout, weapon slots (1 primary, 2 secondary, 3 SMG and 4 sniper since Lot 11, mouse wheel), reload and aim
 *  down sights. Lot 11: weapons put away before the next one comes up (Holster Time), scope zoom levels, scope view
 *  Manages health and death
 *  Sprint: the gameplay rules live here (no sprint while aiming or firing, firing and aiming end the sprint,
 *  sprinting interrupts a reload), the movement side in UShooterCharacterMovementComponent.
 *  Slide (Lot 10), same split: here the controls and the rules (no aim and no shot during the main part of the slide,
 *  the reload is interrupted, a jump can end it), the camera and the sound; the physics in the movement component.
 *  Applies the player settings (UStrikeForceUserSettings): keyboard keys, mouse sensitivity, aim sensitivity, field of view
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterCharacter : public AStrikeForceCharacter, public IShooterWeaponHolder
{
	GENERATED_BODY()

	/** AI Noise emitter component */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UPawnNoiseEmitterComponent* PawnNoiseEmitter;

	/** Recoil and aim down sights */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterAimComponent> AimComponent;

	/** First person weapon feel: sight alignment, kick, sway, equip raise */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterWeaponFeelComponent> WeaponFeelComponent;

	/** Lot 17: operator skin of the third person body (seen by the others and in the shadow) and colors of the arms */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterOperatorComponent> OperatorComponent;

	/** Lot 17: vault, mantle and climb (from the jump control) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterTraversalComponent> TraversalComponent;

	/** Lot 18: last hits taken, for the short body reaction of the third person mesh */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterHitReactionComponent> HitReactionComponent;

	/**
	 *  Lot 20: weak light carried by the camera, above the left shoulder, that only lights the first person arms and weapon
	 *  (lighting channel 1). Under the fixed exposure of the maps a dark weapon in the shade was a black shape: this gives
	 *  it back its edges without lighting the world. No shadow, only for the player who holds the weapon
	 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UPointLightComponent> ArmsFillLight;

	/**
	 *  Lot 21: soft key light of the first person weapon, a wide panel above it and to its left. Its reflection runs along
	 *  the top and the left side of the weapon: metal and polymer read by their highlights, even when they are dark.
	 *  Lighting channel 1 only, no shadow
	 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<URectLightComponent> ArmsKeyLight;

	/** Lot 21: small light ahead of the weapon and to its right, which draws its edges against a dark background */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UPointLightComponent> ArmsRimLight;

	/** Lot 18: direction toward the source of the last damage (world, horizontal) and its game time (HUD indicator) */
	FVector LastDamageDirection = FVector::ZeroVector;
	double LastDamageTime = -100.0;

protected:

	/** Fire weapon input action */
	UPROPERTY(EditAnywhere, Category ="Input")
	UInputAction* FireAction;

	/** Switch weapon input action */
	UPROPERTY(EditAnywhere, Category ="Input")
	UInputAction* SwitchWeaponAction;

	/** Sprint while held. If left empty, a default action is built at runtime, on the player's sprint key (Left Shift by default) */
	UPROPERTY(EditAnywhere, Category ="Input|Sprint")
	TObjectPtr<UInputAction> SprintAction;

	/** Gamepad sprint: one press sprints until the character stops moving forward. Built at runtime if empty, on the left stick click */
	UPROPERTY(EditAnywhere, Category ="Input|Sprint")
	TObjectPtr<UInputAction> SprintToggleAction;

	/** Slide, from a sprint (IA_Slide). If left empty, a default action is built at runtime, on the player's slide key (Left Ctrl by default) */
	UPROPERTY(EditAnywhere, Category ="Input|Slide")
	TObjectPtr<UInputAction> SlideAction;

	/** Lot 17: crouch on / off (IA_Crouch). Built at runtime if empty, on the player's crouch key (C by default) */
	UPROPERTY(EditAnywhere, Category ="Input|Crouch")
	TObjectPtr<UInputAction> CrouchAction;

	/**
	 *  Keyboard controls built at runtime from the player settings: movement, jump and sprint keys.
	 *  The mapping context assets of the player controller only bring the mouse and gamepad controls (see AShooterPlayerController)
	 */
	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> PlayerKeysMappingContext;

	/** Priority of the player keys mapping context */
	UPROPERTY(EditAnywhere, Category ="Input")
	int32 PlayerKeysMappingPriority = 1;

	/** True when the weapon mapping context was built at runtime, and so follows the player's reload key */
	bool bUsesDefaultWeaponInput = false;

	/**
	 *  Mapping context for the weapon controls below. If left empty, a default one is built at runtime:
	 *  R reload, right mouse button aim, 1 / & primary, 2 / é secondary, mouse wheel next / previous weapon
	 *  If set, the actions below have to be set as well
	 */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputMappingContext> WeaponMappingContext;

	/** Priority of the weapon mapping context */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	int32 WeaponMappingPriority = 1;

	/** Reload input action */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> ReloadAction;

	/** Aim down sights input action */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> AimAction;

	/** Equip the first weapon of the inventory */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> EquipPrimaryAction;

	/** Equip the second weapon of the inventory */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> EquipSecondaryAction;

	/** Equip the next weapon of the inventory */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> NextWeaponAction;

	/** Equip the previous weapon of the inventory */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> PreviousWeaponAction;

	/** Lot 11: equip the third and the fourth weapon of the inventory (SMG, sniper) */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> EquipThirdAction;

	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> EquipFourthAction;

	/** Lot 11: zoom in and out of a variable power scope while aiming (gamepad D-pad; the mouse wheel does it too while aiming) */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> ZoomInAction;

	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> ZoomOutAction;

	/** Lot 22: look at the weapon held (I, left of the D-pad) */
	UPROPERTY(EditAnywhere, Category ="Input|Weapons")
	TObjectPtr<UInputAction> InspectAction;

	/** Weapons given at spawn, in slot order: keys 1 (primary), 2 (secondary), 3 and 4 (Lot 11: SMG, sniper) */
	UPROPERTY(EditAnywhere, Category ="Weapons")
	TArray<TSoftClassPtr<AShooterWeapon>> DefaultLoadout;

	/** Name of the first person mesh weapon socket */
	UPROPERTY(EditAnywhere, Category ="Weapons")
	FName FirstPersonWeaponSocket = FName("HandGrip_R");

	/**
	 *  Animation layered after the arms Anim Blueprint of each weapon, as a post process instance of the first person mesh:
	 *  locomotion, sprint pose and jump of the arms, from the First Person Anim Set of the weapon. None to turn it off
	 */
	UPROPERTY(EditAnywhere, Category ="Animation")
	TSubclassOf<UAnimInstance> FirstPersonArmsAnimClass;

	/** Name of the third person mesh weapon socket */
	UPROPERTY(EditAnywhere, Category ="Weapons")
	FName ThirdPersonWeaponSocket = FName("HandGrip_R");

	/**
	 *  Lot 11: aim blend from which a scoped weapon shows its scope view (HUD scope, arms and weapon hidden). Below, the
	 *  scope is still on its way to the eye
	 */
	UPROPERTY(EditAnywhere, Category ="Aim", meta = (ClampMin = 0.5, ClampMax = 1))
	float ScopeViewAimAlpha = 0.97f;

	/** Max distance to use for aim traces when no weapon is equipped. Weapons use their own range */
	UPROPERTY(EditAnywhere, Category ="Aim", meta = (ClampMin = 0, ClampMax = 100000, Units = "cm"))
	float MaxAimDistance = 10000.0f;

	/** Max HP this character can have */
	UPROPERTY(EditAnywhere, Category="Health")
	float MaxHP = 500.0f;

	/** Current HP remaining to this character */
	float CurrentHP = 0.0f;

	/** Lot 16: killer and headshot of the last death */
	FText KillerName;

	/** Lot 21: who eliminated this character */
	TWeakObjectPtr<APawn> KillerPawn;
	bool bKilledByHeadshot = false;

	/** Lot 16: class of this spawn, and true when the class loadout replaced the default loadout */
	FName SpawnClassId;
	bool bClassLoadout = false;

	/** Lot 24, cycle 29: ammo taken from weapons on the ground, this life */
	int32 DroppedAmmoTaken = 0;

	/** Team ID for this character*/
	UPROPERTY(EditAnywhere, Category="Team")
	uint8 TeamByte = 0;

	/** Weapons owned by the character, in slot order */
	UPROPERTY(Transient)
	TArray<TObjectPtr<AShooterWeapon>> OwnedWeapons;

	/** Weapon currently equipped and ready to shoot with */
	UPROPERTY(Transient)
	TObjectPtr<AShooterWeapon> CurrentWeapon;

	/** Lot 11: weapon to bring up once the current one is put away */
	UPROPERTY(Transient)
	TObjectPtr<AShooterWeapon> PendingWeapon;

	/** Lot 11: ends the holster of the current weapon */
	FTimerHandle HolsterTimer;

	/** Lot 11: true while the scope view is shown (arms and weapon hidden) */
	bool bScopeViewActive = false;

	/**
	 *  Lot 21: post process material of the scope view: outside the lens the view is blurred and darkened, as what the eye
	 *  sees around a scope held close. Parameter LensRadius, in screen heights
	 */
	UPROPERTY(EditAnywhere, Category="Aim")
	TSoftObjectPtr<UMaterialInterface> ScopeViewMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ScopeViewInstance;

	/** Lot 21: radius of the lens on screen, given by the HUD that draws the scope */
	float ScopeLensRadius = 0.48f;

	/** Lot 11: aim field of view last given to the aim component, to follow the zoom changes of the weapon */
	float AppliedWeaponAimFieldOfView = -1.0f;

	/** Lot 11: first person field of view of the camera, used by the weapons that don't ask for their own */
	float DefaultFirstPersonFieldOfView = 0.0f;

	UPROPERTY(EditAnywhere, Category ="Destruction", meta = (ClampMin = 0, ClampMax = 10, Units = "s"))
	float RespawnTime = 5.0f;

	FTimerHandle RespawnTimer;

	//~ Sprint. Speeds and blend times are on the movement component

	/** The field of view widens by this much at full sprint, on top of the player's field of view setting */
	UPROPERTY(EditAnywhere, Category ="Sprint", meta = (ClampMin = 0, ClampMax = 30, Units = "Degrees"))
	float SprintFieldOfViewBoost = 8.0f;

	/** Firing from a full sprint waits this long, the time for the weapon to come up. Scaled by the sprint blend */
	UPROPERTY(EditAnywhere, Category ="Sprint", meta = (ClampMin = 0, ClampMax = 0.5, Units = "s"))
	float SprintToFireDelay = 0.12f;

	/** The sprint can't resume until this long after the last shot */
	UPROPERTY(EditAnywhere, Category ="Sprint", meta = (ClampMin = 0, ClampMax = 2, Units = "s"))
	float SprintAfterFireDelay = 0.3f;

	/** Vertical camera motion at each step of the sprint */
	UPROPERTY(EditAnywhere, Category ="Sprint", meta = (ClampMin = 0, ClampMax = 5, Units = "cm"))
	float SprintCameraBobVertical = 0.35f;

	/** Sideways camera motion over two steps of the sprint */
	UPROPERTY(EditAnywhere, Category ="Sprint", meta = (ClampMin = 0, ClampMax = 5, Units = "cm"))
	float SprintCameraBobHorizontal = 0.25f;

	/** Camera roll over two steps of the sprint */
	UPROPERTY(EditAnywhere, Category ="Sprint", meta = (ClampMin = 0, ClampMax = 5, Units = "Degrees"))
	float SprintCameraRoll = 0.4f;

	//~ Slide. Speeds and durations are on the movement component, the slide pose of the arms in the anim set of the weapon

	/** The camera goes down by this much at full slide (the arms with it). More under a low ceiling */
	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float SlideCameraDrop = 25.0f;

	/** Camera roll at full slide, to the left: the body leans into the slide */
	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 0, ClampMax = 10, Units = "Degrees"))
	float SlideCameraRoll = 2.5f;

	/** The field of view widens by this much more at full slide, on top of the sprint's */
	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 0, ClampMax = 20, Units = "Degrees"))
	float SlideFieldOfViewBoost = 5.0f;

	/**
	 *  Main part of the slide: no shot, no aim, no reload. After it, firing, aiming or reloading ends the slide at once;
	 *  a trigger or an aim held from the start takes effect then
	 */
	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 0, ClampMax = 2, Units = "s"))
	float SlideActionLockTime = 0.45f;

	/** Lot 17: the camera goes down by this much when crouched */
	UPROPERTY(EditAnywhere, Category ="Crouch", meta = (ClampMin = 0, ClampMax = 120, Units = "cm"))
	float CrouchCameraDrop = 52.0f;

	/** Lot 17: crouch blend of the view, 0 standing to 1 crouched */
	float CrouchViewAlpha = 0.0f;

	/** Lot 17: game time until which the player can't be hurt (spawn protection, ends when he shoots) */
	double SpawnProtectionEnd = 0.0;

	/** Space kept between the camera and a ceiling over the lowered capsule */
	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 0, ClampMax = 50, Units = "cm"))
	float CeilingClearance = 12.0f;

	/** Speed of the view going down under a ceiling, and back up */
	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 10, Units = "cm/s"))
	float ViewDropSpeedDown = 400.0f;

	UPROPERTY(EditAnywhere, Category ="Slide", meta = (ClampMin = 10, Units = "cm/s"))
	float ViewDropSpeedUp = 150.0f;

	/** Control of the direction while in the air, 0 to 1. Low: a jump commits to its direction */
	UPROPERTY(EditAnywhere, Category ="Jump", meta = (ClampMin = 0, ClampMax = 1))
	float JumpAirControl = 0.35f;

	/** Camera drop on a hard landing, at Landing Full Speed. The legs absorb the impact */
	UPROPERTY(EditAnywhere, Category ="Jump", meta = (ClampMin = 0, ClampMax = 10, Units = "cm"))
	float LandingCameraDrop = 2.5f;

	/** Camera pitch down on a hard landing */
	UPROPERTY(EditAnywhere, Category ="Jump", meta = (ClampMin = 0, ClampMax = 5, Units = "Degrees"))
	float LandingCameraPitch = 1.2f;

	/** Falling speed under which a landing doesn't move the camera (steps, small drops) */
	UPROPERTY(EditAnywhere, Category ="Jump", meta = (ClampMin = 0, Units = "cm/s"))
	float LandingMinSpeed = 250.0f;

	/** Falling speed giving the full camera drop */
	UPROPERTY(EditAnywhere, Category ="Jump", meta = (ClampMin = 1, Units = "cm/s"))
	float LandingFullSpeed = 800.0f;

	/** True while the sprint key is held */
	bool bSprintHeld = false;

	/** Set when an action ended the sprint while the key was held (reload): the key has to be pressed again */
	bool bSprintBlockedUntilPressed = false;

	/** Gamepad sprint latched by a press of the stick */
	bool bSprintLatched = false;
	bool bSprintLatchStarted = false;
	double SprintLatchTime = 0.0;

	/** Sprint state of the previous frame, to detect when a sprint starts */
	bool bWasSprinting = false;

	/** Slide state of the previous frame, to detect its start and end */
	bool bWasSliding = false;

	/** Fire and aim controls held: during a slide they wait for its main part to end */
	bool bFireHeld = false;
	bool bAimHeld = false;

	/** Lot 24: the aim let go while a shotgun is loaded shell by shell, to come back after it if the key is still held */
	bool bAimSuspendedForShells = false;

	/** Lot 24: a weapon loaded shell by shell is reloading now (no arms animation: the shells go in by hand) */
	bool IsLoadingShells() const;

	/** Lot 24: the reload going on lets the aim go until it ends (shells loaded one by one, or a magazine changed when
	 *  sf.Weapon.AimReload is 2) */
	bool ReloadLeavesAim() const;

	/** How far the view is lowered now (slide, low ceiling), cm, and the part of it due to a ceiling */
	float ViewDrop = 0.0f;
	float CeilingViewDrop = 0.0f;

	/** Game time of the last shot */
	double LastShotTime = -1000.0;

	/** Shot waiting for the weapon to come up from the sprint */
	FTimerHandle SprintToFireTimer;
	bool bFirePending = false;
	bool bStopFiringAfterPendingShot = false;

	/** Sprint camera motion */
	float SprintCameraPhase = 0.0f;
	bool bSprintCameraOffsetApplied = false;

	/** Landing camera spring: 0 at rest, about -1 at the bottom of a full landing */
	float LandingDip = 0.0f;
	float LandingDipVelocity = 0.0f;

	/** Lot 22: a vault, a mantle or a climb was going on at the last frame (its end pushes the view down like a landing) */
	bool bWasTraversing = false;

	/** Lot 20: true when the weapon in hand was brought up before the possession: its arms Anim Blueprint waits for the controller */
	bool bArmsAnimClassPending = false;

	/**
	 *  Lot 21: bone of the first person mesh hidden with its children. The mesh is a whole body: with the weapon held lower
	 *  and further, its neck and head came in front of the camera, past the cutout of the material
	 */
	UPROPERTY(EditAnywhere, Category="First Person")
	FName FirstPersonHiddenBone = FName("neck_01");

	/** Lot 21: the lights of the first person weapon are turned down by this factor under a roof */
	UPROPERTY(EditAnywhere, Category="Weapon Lights", meta = (ClampMin = 0, ClampMax = 1))
	float IndoorWeaponLightScale = 0.45f;

	/** Lot 21: a ceiling within this height above the eye counts as a roof for the lights of the weapon */
	UPROPERTY(EditAnywhere, Category="Weapon Lights", meta = (ClampMin = 100, ClampMax = 3000, Units = "cm"))
	float WeaponLightRoofHeight = 900.0f;

	/** Lot 21: intensities of the three lights of the weapon as set on the components, and the factor applied to them now */
	float ArmsFillBase = 0.0f;
	float ArmsKeyBase = 0.0f;
	float ArmsRimBase = 0.0f;
	float WeaponLightScale = 1.0f;
	float WeaponLightTarget = 1.0f;
	double NextWeaponLightCheck = 0.0;

	/** Lot 20: punch of the view on each shot, two springs: X is the roll and Y the widening of the field of view, in degrees */
	FVector2D ShotPunch = FVector2D::ZeroVector;
	FVector2D ShotPunchVelocity = FVector2D::ZeroVector;

	//~ Player settings, cached when they change

	float MouseSensitivityX = 1.0f;
	float MouseSensitivityY = 1.0f;
	bool bInvertMouseY = false;
	FDelegateHandle SettingsChangedHandle;

	/** Keys the mapping contexts were built with, to rebuild them only when a key changes */
	TArray<FKey> MappedPlayerKeys;

public:

	/** Bullet count updated delegate */
	FBulletCountUpdatedDelegate OnBulletCountUpdated;

	/** Damaged delegate */
	FDamagedDelegate OnDamaged;

public:

	/** Constructor. Uses the shooter movement component, which has the sprint */
	AShooterCharacter(const FObjectInitializer& ObjectInitializer);

	/** Returns the team of this character */
	UFUNCTION(BlueprintPure, Category="Team")
	uint8 GetTeamByte() const { return TeamByte; }

	/** Returns true once this character's HP is depleted */
	UFUNCTION(BlueprintPure, Category="Health")
	bool IsDead() const { return CurrentHP <= 0.0f; }

	/** Lot 13: current hit points, for the HUD */
	UFUNCTION(BlueprintPure, Category="Damage")
	float GetCurrentHP() const { return CurrentHP; }

	/** Lot 18: direction toward the source of the last damage taken (world, horizontal, zero if unknown) */
	FVector GetLastDamageDirection() const { return LastDamageDirection; }

	/** Lot 18: game time of the last damage taken */
	double GetLastDamageTime() const { return LastDamageTime; }

	/** Lot 13: maximum hit points, for the HUD */
	UFUNCTION(BlueprintPure, Category="Damage")
	float GetMaxHP() const { return MaxHP; }

	/** Returns the equipped weapon */
	UFUNCTION(BlueprintPure, Category="Weapons")
	AShooterWeapon* GetCurrentWeapon() const { return CurrentWeapon; }

	/** Lot 24, cycle 35: the weapons of other characters within reach of the eye (not drawn in the view), and the nearest (cm) */
	int32 GetNearWeaponCount() const { return NearWeapons.Num(); }
	float GetNearWeaponDistance() const { return NearWeaponDistance; }

	/** Lot 24, cycle 39: the bodies of other characters within reach of the eye (not drawn in the view), the nearest (cm) */
	int32 GetNearBodyCount() const { return NearBodies.Num(); }
	float GetNearBodyDistance() const { return NearBodyDistance; }

	/** Returns true while aiming down sights */
	UFUNCTION(BlueprintPure, Category="Weapons")
	bool IsAiming() const;

	/** Returns true while sprinting */
	UFUNCTION(BlueprintPure, Category="Sprint")
	bool IsSprinting() const;

	/** Returns the sprint blend, from 0 (walking) to 1 (full sprint) */
	UFUNCTION(BlueprintPure, Category="Sprint")
	float GetSprintAlpha() const;

	/** Returns the movement component, with the sprint state */
	UShooterCharacterMovementComponent* GetShooterMovement() const;

	/** Returns true while sliding */
	UFUNCTION(BlueprintPure, Category="Slide")
	bool IsSliding() const;

	/** How far the view is lowered (slide, low ceiling), cm. Applied by the first person arms animation */
	UFUNCTION(BlueprintPure, Category="Slide")
	float GetViewDrop() const { return ViewDrop; }

	/** Releases the held controls (fire, aim, sprint), e.g. when a menu takes the input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void ReleaseHeldInputs();

	/** Lot 11: returns true while the scope view of a scoped weapon is shown */
	UFUNCTION(BlueprintPure, Category="Weapons")
	bool IsScopeViewActive() const { return bScopeViewActive; }

	/** Lot 21: radius of the lens of the scope drawn by the HUD, in screen heights */
	void SetScopeLensRadius(float Radius);

	/** Lot 11: weapon waiting for the current one to be put away, if any */
	UFUNCTION(BlueprintPure, Category="Weapons")
	AShooterWeapon* GetPendingWeapon() const { return PendingWeapon; }

protected:

	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Gameplay cleanup */
	virtual void EndPlay(EEndPlayReason::Type EndPlayReason) override;

	/** Updates the sprint and its camera effects */
	virtual void Tick(float DeltaSeconds) override;

	/** Starts the landing camera motion, by the falling speed */
	virtual void Landed(const FHitResult& Hit) override;

	/** Stops the sprint when the controls are taken away, e.g. at the end of the match */
	virtual void DisableInput(APlayerController* PlayerController) override;

	/** Set up input action bindings */
	virtual void SetupPlayerInputComponent(UInputComponent* InputComponent) override;

	/** Removes the weapon controls from the controller that leaves this character */
	virtual void UnPossessed() override;

	/** Lot 20: gives the arms the Anim Blueprint of the weapon brought up before the possession */
	virtual void NotifyControllerChanged() override;

	/** Scales the look input while aiming down sights */
	virtual void DoAim(float Yaw, float Pitch) override;

	/** Applies the mouse sensitivity of the player settings */
	virtual void MouseLookInput(const FInputActionValue& Value) override;

public:

	/** Handle incoming damage */
	virtual float TakeDamage(float Damage, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	/** Lot 16: who eliminated this character and whether it was a headshot (death screen) */
	FText GetKillerName() const { return KillerName; }

	/** Lot 21: who eliminated this character (killcam), null if unknown or gone */
	APawn* GetKillerPawn() const { return KillerPawn.Get(); }
	bool WasKilledByHeadshot() const { return bKilledByHeadshot; }

	/** Lot 16: the class this character spawned with (NAME_None: the default loadout) */
	UFUNCTION(BlueprintPure, Category="Shooter|Class")
	FName GetSpawnClassId() const { return SpawnClassId; }

	/** Lot 16: number of weapons carried (2 with a class: primary and sidearm) */
	UFUNCTION(BlueprintPure, Category="Shooter|Class")
	int32 GetOwnedWeaponCount() const { return OwnedWeapons.Num(); }

	/** Lot 16: class of the weapon in a slot, nullptr if the slot is empty */
	UFUNCTION(BlueprintPure, Category="Shooter|Class")
	UClass* GetWeaponClassInSlot(int32 Slot) const;

	/** Lot 24, cycle 29: ammo from a weapon an eliminated enemy dropped (AShooterWeaponDrop): the reserve of the weapons
	 *  carried full again. False when they were all full: the weapon stays on the ground */
	bool TakeDroppedAmmo();

	/** Lot 24, cycle 29: how many times this character took ammo from a weapon on the ground */
	UFUNCTION(BlueprintPure, Category="Shooter|Class")
	int32 GetDroppedAmmoTaken() const { return DroppedAmmoTaken; }

	/** Lot 16: seconds before the respawn (death screen) */
	float GetRespawnTimeLeft() const;

public:

	/** Handles start firing input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStartFiring();

	/** Handles stop firing input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStopFiring();

	/** Handles switch weapon input: equips the next weapon */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoSwitchWeapon();

	/** Handles reload input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoReload();

	/** Lot 22: the player looks at the weapon held (given up by any action with it) */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoInspect();

	/** Lot 22: shakes the view of this character (a blast nearby). Strength 1: the blast of an air strike at its center */
	UFUNCTION(BlueprintCallable, Category="Camera")
	void AddViewShake(float Strength);

	/** Lot 22: true while the weapon is being looked at */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsInspectingWeapon() const;

	/** Handles aim down sights start input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStartAiming();

	/** Handles aim down sights stop input */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStopAiming();

	/** Equips the weapon in the given inventory slot. 0 is the primary weapon, 1 the secondary */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoEquipWeaponSlot(int32 SlotIndex);

	/** Equips the next (1) or previous (-1) weapon of the inventory */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoCycleWeapon(int32 Direction);

	/** Lot 11: zooms the scope in (1) or out (-1) while aiming. Returns true if the zoom changed */
	UFUNCTION(BlueprintCallable, Category="Input")
	bool DoAdjustAimZoom(int32 Direction);

	/** Handles sprint key pressed */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStartSprint();

	/** Handles sprint key released */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoStopSprint();

	/** Handles the gamepad sprint press: sprints until the character stops moving forward. A second press stops it */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoToggleSprint();

	/** Handles the slide press: slides if the character sprints fast enough, forward, on the ground */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoSlide();

	/** Lot 17: crouch on / off. Not during a slide or a vault; standing up only where there is room */
	UFUNCTION(BlueprintCallable, Category="Input")
	void DoToggleCrouch();

	/** Lot 17: crouched by the player (not the crouch of a slide) */
	UFUNCTION(BlueprintPure, Category="Crouch")
	bool IsPlayerCrouching() const;

	/** Lot 17: vault, mantle or climb in progress */
	UFUNCTION(BlueprintPure, Category="Traversal")
	bool IsTraversing() const;

	UFUNCTION(BlueprintPure, Category="Traversal")
	UShooterTraversalComponent* GetTraversalComponent() const { return TraversalComponent; }

	UFUNCTION(BlueprintPure, Category="Appearance")
	UShooterOperatorComponent* GetOperatorComponent() const { return OperatorComponent; }

	/** Lot 17: protected just after the spawn */
	UFUNCTION(BlueprintPure, Category="Damage")
	bool IsSpawnProtected() const;

	/** Lot 17, tests only: the hits are counted but do no damage (measures of the accuracy of the bots). Never used by the game */
	UFUNCTION(BlueprintCallable, Category="Test")
	void TestSetInvulnerable(bool bInvulnerable) { bTestInvulnerable = bInvulnerable; }

	/** Lot 22, tests: the keys of the actions mapped by the character at run time (weapons, movement keys of the player),
	 *  as "Action=Key|Key;Action=Key" */
	UFUNCTION(BlueprintPure, Category="Test")
	FString DescribeInputMappings() const;

	UFUNCTION(BlueprintPure, Category="Test")
	int32 GetTestHitsTaken() const { return TestHitsTaken; }

	UFUNCTION(BlueprintCallable, Category="Test")
	void TestResetHits() { TestHitsTaken = 0; }

protected:

	bool bTestInvulnerable = false;
	int32 TestHitsTaken = 0;

public:

	/** Handles jump start inputs. A jump ends a slide, if the character can stand up there */
	virtual void DoJumpStart() override;

protected:

	/** Input handlers bound to the weapon actions */
	void OnEquipPrimaryInput() { DoEquipWeaponSlot(0); }
	void OnEquipSecondaryInput() { DoEquipWeaponSlot(1); }
	void OnEquipThirdInput() { DoEquipWeaponSlot(2); }
	void OnEquipFourthInput() { DoEquipWeaponSlot(3); }
	void OnZoomInInput() { DoAdjustAimZoom(1); }
	void OnZoomOutInput() { DoAdjustAimZoom(-1); }

	/** Mouse wheel: zooms the scope while aiming with a zoom weapon, switches weapons otherwise */
	void OnNextWeaponInput();
	void OnPreviousWeaponInput();

	/** Lot 11: zoom of the weapon (scope levels, eye off the scope during a reload or a bolt cycle), and scope view */
	void UpdateWeaponView();

	/** Lot 21: turns the lights of the first person weapon down under a roof and back up outside */
	void UpdateWeaponLights(float DeltaSeconds);

	/** Lot 24, cycle 35: the weapon of another character that comes within 30 cm of the eye of the player is not drawn in the
	 *  view (its shadow stays) until it is 40 cm away again. An ally beside the player turned and its rifle went through the
	 *  camera, stock and receiver over the whole picture for five frames (film_dock_q, 105.9 s). SF_NEARGUN_HIDE=0: measured,
	 *  drawn as before */
	void UpdateNearWeapons();

	/** Lot 24, cycle 35: draws the third person weapon of another character, and what is attached to it, again or not */
	void DrawNearWeapon(AShooterWeapon* Weapon, bool bDrawn) const;

	/** Lot 24, cycle 35: puts back in the view every weapon UpdateNearWeapons took out of it */
	void ReleaseNearWeapons();

	/** Lot 24, cycle 35: the weapons UpdateNearWeapons took out of the view, and the nearest of them this frame (cm) */
	TArray<TWeakObjectPtr<AShooterWeapon>> NearWeapons;
	float NearWeaponDistance = 0.0f;

	/** Lot 24, cycle 39: the body of another character (alive or fallen) that comes within 20 cm of the eye of the player is
	 *  not drawn in the view (its shadow stays) until it is 30 cm away again, measured on its physics asset as animated. A
	 *  grey green blur with a dark band over it filled two thirds of the picture at Dockside, nothing of the map within
	 *  1.5 m of the eye (rev43_1, 80.8 s). SF_NEARBODY_HIDE=0: measured, drawn as before */
	void UpdateNearBodies();

	/** Lot 24, cycle 39: draws the body of another character, and its own components attached to it, again or not */
	void DrawNearBody(AShooterCharacter* Other, bool bDrawn) const;

	/** Lot 24, cycle 39: puts back in the view every body UpdateNearBodies took out of it */
	void ReleaseNearBodies();

	/** Lot 24, cycle 39: the bodies UpdateNearBodies took out of the view, and the nearest of them this frame (cm) */
	TArray<TWeakObjectPtr<AShooterCharacter>> NearBodies;
	float NearBodyDistance = 1000.0f;

	/** Lot 21: hides the neck and the head of the first person mesh */
	void HideFirstPersonHead();

	/** Lot 21: turns the scope view material of the camera on or off with the scope view */
	void ApplyScopeViewBlend();

public:

	/** Lot 21: intensities of the fill, key and rim lights of the first person weapon, before the roof factor (tests) */
	UFUNCTION(BlueprintCallable, Category="Weapon Lights|Test")
	void TestSetWeaponLights(float Fill, float Key, float Rim);

	/** Lot 21: turns the grade of the image applied by the camera on or off, to compare a map with and without it (tests) */
	UFUNCTION(BlueprintCallable, Category="Look|Test")
	void TestSetLookGrade(bool bEnable);

	/** Lot 21: factor applied now to the lights of the first person weapon: 1 outside, lower under a roof */
	UFUNCTION(BlueprintPure, Category="Weapon Lights")
	float GetWeaponLightScale() const { return WeaponLightScale; }

protected:

	/** Builds the default weapon actions and mapping context, used when none is set in the Blueprint */
	void CreateDefaultWeaponInput();

	/** Maps the keys of the default weapon mapping context. The reload key comes from the player settings */
	void MapDefaultWeaponKeys();

	/** Builds the sprint actions if needed and the mapping context of the player's keyboard keys */
	void CreatePlayerKeysInput();

	/** Maps the movement, jump and sprint keys of the player settings */
	void MapPlayerKeys();

	/** Maps the keys again after the player changed them in the settings */
	void RefreshPlayerKeyMappings();

	/** Adds or removes the weapon and player keys mapping contexts on the given controller's local player */
	void SetWeaponMappingContextActive(AController* InController, bool bActive) const;

	/** Reads the player settings and applies them: sensitivity, field of view, keys */
	void ApplyUserSettings();

	/** Returns true if the gameplay rules allow the sprint right now */
	bool CanSprint() const;

	/** Asks the movement component for the sprint or not, and handles the start of a sprint */
	void UpdateSprint();

	/** Camera field of view and step motion of the sprint, roll and field of view of the slide */
	void UpdateSprintCamera(float DeltaSeconds);

	/** Rules at the start and the end of a slide, the actions waiting for its main part, the view drop */
	void UpdateSlide(float DeltaSeconds);

	/** Returns true once the main part of the slide is over: firing, aiming or reloading ends it */
	bool IsSlideActionUnlocked() const;

	/** How far the view must go down now so the camera stays under a ceiling: over the camera, and ahead of it as far as the view needs to go down in time */
	float GetCeilingViewDrop() const;

	/** Stops the sprint at once and clears its camera effects, e.g. on death */
	void ResetSprint();

	/** Ends the sprint because of an action (fire, aim, reload) */
	void InterruptSprint(bool bRequirePressAgain);

	/** Fires the shot that waited for the weapon to come up from the sprint */
	void FirePendingShot();

public:

	//~Begin IShooterWeaponHolder interface

	/** Attaches a weapon's meshes to the owner */
	virtual void AttachWeaponMeshes(AShooterWeapon* Weapon) override;

	/** Plays a weapon montage on the first person mesh */
	virtual void PlayFiringMontage(UAnimMontage* Montage) override;

	/** Applies weapon recoil to the view */
	virtual void AddWeaponRecoil(float PitchDegrees, float YawDegrees) override;

	/** Returns true while the character is alive */
	virtual bool CanUseWeapon() const override;

	/** Updates the weapon's HUD with the current ammo count */
	virtual void UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize) override;

	/** Calculates and returns the aim location for the weapon */
	virtual FVector GetWeaponTargetLocation() override;

	/** Gives a weapon of this class to the owner. Refills its ammo if it is already owned */
	virtual void AddWeaponClass(const TSubclassOf<AShooterWeapon>& WeaponClass) override;

	/** Activates the passed weapon */
	virtual void OnWeaponActivated(AShooterWeapon* Weapon) override;

	/** Deactivates the passed weapon */
	virtual void OnWeaponDeactivated(AShooterWeapon* Weapon) override;

	/** Notifies the owner that the weapon cooldown has expired and it's ready to shoot again */
	virtual void OnSemiWeaponRefire() override;

	/** Plays a weapon animation on the first person arms */
	virtual void PlayWeaponAnimation(UAnimSequenceBase* Animation, FName SlotName, float PlayRate) override;

	/** Stops the weapon animation of a slot of the first person arms */
	virtual void StopWeaponAnimation(FName SlotName) override;

	/** Kicks the first person weapon */
	virtual void OnWeaponFired(AShooterWeapon* Weapon) override;

	//~End IShooterWeaponHolder interface

protected:

	/** Returns true if the character already owns a weapon of the given class */
	AShooterWeapon* FindWeaponOfType(TSubclassOf<AShooterWeapon> WeaponClass) const;

	/** Spawns a weapon of the given class and adds it to the inventory, holstered. Returns nullptr if it failed */
	AShooterWeapon* SpawnWeapon(TSubclassOf<AShooterWeapon> WeaponClass);

	/** Holsters the current weapon and brings up the given one. Lot 11: a weapon with a Holster Time is put away first */
	void EquipWeapon(AShooterWeapon* Weapon);

	/** Lot 11: deactivates the current weapon and activates the given one at once */
	void SwitchToWeapon(AShooterWeapon* Weapon);

	/** Lot 11: the current weapon is put away: brings up the pending one */
	void FinishHolster();

	/** Called when this character's HP is depleted */
	void Die();

	/** Called to allow Blueprint code to react to this character's death */
	UFUNCTION(BlueprintImplementableEvent, Category="Shooter", meta = (DisplayName = "On Death"))
	void BP_OnDeath();

	/** Called from the respawn timer to destroy this character and force the PC to respawn */
	void OnRespawn();
};
