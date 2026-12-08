// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ShooterWeaponTypes.h"
#include "ShooterWeaponFeelComponent.generated.h"

class AShooterWeapon;
class UCameraComponent;
class USkeletalMeshComponent;
class UShooterAimComponent;
class UShooterCharacterMovementComponent;
class UAnimMontage;

/**
 *  Procedural first person weapon feel of the local player, on top of the arms animation:
 *  - aim down sights: the sight line of the weapon is brought to the center of the screen
 *  - visual kick of each shot with a spring return, separate from the view recoil
 *  - look sway, weight when going in and out of aim, equip raise
 *  - movement bob, idle breathing and sprint pose: only for a weapon without first person animations. With them
 *    (First Person Anim Set, played by UShooterFPArmsAnimInstance), the arms animation brings these motions instead
 *  Moves the first person arms mesh in camera space. The camera is attached to the head bone of that mesh:
 *  its position is compensated so only the arms and the weapon move.
 *  Settings come from the equipped weapon (AShooterWeapon::GetFeelSettings).
 *  Ticks after the animation and before the camera update, only for a locally controlled character holding a weapon
 */
UCLASS(ClassGroup=(Shooter), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UShooterWeaponFeelComponent : public UActorComponent
{
	GENERATED_BODY()

protected:

	/** Bone of the arms mesh the camera is attached to */
	UPROPERTY(EditAnywhere, Category="Weapon Feel")
	FName CameraBone = FName("head");

	/** Movement speed considered as full speed for the bob */
	UPROPERTY(EditAnywhere, Category="Weapon Feel", meta = (ClampMin = 1, Units = "cm/s"))
	float FullBobSpeed = 600.0f;

	/** Global multiplier of every effect, e.g. for an accessibility option. 0 only keeps the sight alignment */
	UPROPERTY(EditAnywhere, Category="Weapon Feel", meta = (ClampMin = 0, ClampMax = 2))
	float EffectsScale = 1.0f;

	/**
	 *  The reload and dry fire animations come from the third person mannequin: they hold the weapon below the first person view.
	 *  While one plays, the weapon is brought back to where it rests in the view, by the blend weight of the animation.
	 *  The left hand keeps its own motion relative to the weapon (magazine out, magazine in)
	 */
	UPROPERTY(EditAnywhere, Category="Weapon Feel")
	bool bKeepWeaponInViewDuringAnimations = true;

	/** Part of the rotation of the weapon animation that is removed. Lower keeps more of its tilts */
	UPROPERTY(EditAnywhere, Category="Weapon Feel", meta = (ClampMin = 0, ClampMax = 1, EditCondition = "bKeepWeaponInViewDuringAnimations"))
	float AnimationRotationCompensation = 0.65f;

	/** Weapon providing the settings */
	TWeakObjectPtr<AShooterWeapon> Weapon;

	/** Weapon animation currently playing on the arms (reload, dry fire) */
	TWeakObjectPtr<UAnimMontage> WeaponAnimation;

	/** Where the weapon rests in the view, camera space, learned while no weapon animation plays */
	FTransform RestWeaponInView = FTransform::Identity;
	bool bHasRestWeaponInView = false;

	/** Lot 24, cycle 32: weapon whose rest is learned, and sprint blend of the last frame (no rest learned while sprinting) */
	TWeakObjectPtr<const AShooterWeapon> RestWeapon;
	float LastSprintAlpha = 0.0f;

	/** Lot 24, cycle 29: last weight of the weapon animation, and angle in degrees between the weapon and its rest in the view before and after the correction (probe) */
	FVector LastAnimationCorrection = FVector::ZeroVector;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> ArmsMesh;

	UPROPERTY(Transient)
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(Transient)
	TObjectPtr<UShooterAimComponent> AimComponent;

	/** Owner's movement, provides the sprint blend */
	UPROPERTY(Transient)
	TObjectPtr<UShooterCharacterMovementComponent> ShooterMovement;

	/** Relative transforms of the arms and the camera without any procedural offset */
	FTransform ArmsBaseRelative = FTransform::Identity;
	FTransform CameraBaseRelative = FTransform::Identity;

	/** True while the arms or the camera are moved away from their base transforms */
	bool bOffsetApplied = false;

	//~ Kick spring, camera space. Location: X forward, Y right, Z up (cm). Rotation: X roll, Y pitch, Z yaw (degrees)
	FVector KickLocation = FVector::ZeroVector;
	FVector KickLocationVelocity = FVector::ZeroVector;
	FVector KickRotation = FVector::ZeroVector;
	FVector KickRotationVelocity = FVector::ZeroVector;

	//~ Sway, bob, breathing
	FRotator SwayRotation = FRotator::ZeroRotator;
	FRotator LastControlRotation = FRotator::ZeroRotator;
	bool bHasLastControlRotation = false;
	float BobPhase = 0.0f;
	float BobWeight = 0.0f;
	float BreathTime = 0.0f;

	/** Lot 17: weapon lowered for a traversal, 0 to 1 */
	float TraversalLower = 0.0f;

	//~ Equip raise
	double EquipStartTime = -1000.0;
	float EquipDuration = 0.0f;

	/** Lot 22: start of the inspection of the weapon (raised and turned on one side, then on the other, then back) */
	double InspectStartTime = -1000.0;

	/** Lot 24: the weapon turned to show its loading port while it is loaded round by round, 0 to 1 */
	float RoundLoadAlpha = 0.0f;

	/** Lot 24, cycle 19: 0 to 1 while a magazine changed by a third person clip takes the pose of sf.Weapon.ReloadPose */
	float MagazinePoseAlpha = 0.0f;

	/** True when the arms animation brings the steps, the breathing and the sprint pose */
	bool bLocomotionAnimated = false;

	/**
	 *  0 to 1 while a first person reload animation (anim set of the weapon) moves the weapon off the sight line: the sight
	 *  alignment gives way, then comes back as the weapon returns to the hold
	 */
	float ReloadPoseAlpha = 0.0f;

	/** Lot 24, cycle 32: aim share, reload pose share and hip share given back of the last frame */
	FVector LastReloadHipState = FVector::ZeroVector;

	/** Lot 24, cycle 48: eye of the picture of the last frame minus the eye the offsets were computed for, in view space */
	FVector LastEyeShift = FVector::ZeroVector;

	/** Lot 21: hip pose given by a test instead of the settings of the weapon, to compare several of them in one session */
	bool bTestHipPose = false;
	FVector TestHipLocation = FVector::ZeroVector;
	FRotator TestHipRotation = FRotator::ZeroRotator;
	float TestHipSprintShare = 1.0f;

	/** Lot 21: sprint offset of the animated arms and eye distance when aiming given by a test (0: those of the weapon) */
	bool bTestSprintLift = false;
	FVector TestSprintLiftLocation = FVector::ZeroVector;
	FRotator TestSprintLiftRotation = FRotator::ZeroRotator;
	float TestAimEyeDistance = 0.0f;

public:

	/** Constructor */
	UShooterWeaponFeelComponent();

	/** Lot 17: lowers the weapon out of the way (0 to 1) during a vault, a mantle or a climb */
	void SetTraversalLower(float Alpha) { TraversalLower = FMath::Clamp(Alpha, 0.0f, 1.0f); }

	/** Uses the settings of this weapon and raises it over EquipTime */
	void SetWeapon(AShooterWeapon* NewWeapon, float EquipTime);

	/** Kicks the weapon for a shot */
	void AddFireKick(bool bAiming);

	/**
	 *  Lot 22: the player looks at the weapon: it comes up in front of the eyes, shows one side, rolls over to show the
	 *  other and goes back to the hip. Given up at once by a shot, the aim, a sprint, a reload or a change of weapon
	 */
	UFUNCTION(BlueprintCallable, Category="Weapon Feel")
	void StartInspect();

	void StopInspect() { InspectStartTime = -1000.0; }

	UFUNCTION(BlueprintPure, Category="Weapon Feel")
	bool IsInspecting() const;

	/** True when the arms animation brings the steps, the breathing and the sprint pose: the procedural ones are turned off */
	void SetLocomotionAnimated(bool bAnimated) { bLocomotionAnimated = bAnimated; }

	/** Returns true when the procedural steps, breathing and sprint pose are replaced by the arms animation */
	bool IsLocomotionAnimated() const { return bLocomotionAnimated; }

	/** Tells which weapon animation (reload, dry fire) is playing on the arms, to keep the weapon in view */
	void SetWeaponAnimation(UAnimMontage* Montage) { WeaponAnimation = Montage; }

	/** Puts the arms and the camera back to their base transforms and clears the effects, e.g. on death */
	void ResetFeel();

	/**
	 *  Lot 11: transforms of the arms (relative to their parent) and of the camera (relative to the head bone) without the
	 *  procedural offsets. The view animations of a weapon place the arms relative to this camera, so the offsets (kick,
	 *  sway) still move them on screen
	 */
	const FTransform& GetArmsBaseRelative() const { return ArmsBaseRelative; }
	const FTransform& GetCameraBaseRelative() const { return CameraBaseRelative; }

	/** Lot 21: replaces the hip pose of the weapons by this one (tests), or goes back to their own */
	UFUNCTION(BlueprintCallable, Category="Weapon Feel|Test")
	void TestSetHipPose(bool bEnable, FVector Location, FRotator Rotation, float SprintShare = 1.0f);

	/** Lot 21: replaces the sprint offset of the animated arms by this one (tests), or goes back to the one of the weapon */
	UFUNCTION(BlueprintCallable, Category="Weapon Feel|Test")
	void TestSetSprintLift(bool bEnable, FVector Location, FRotator Rotation);

	/** Lot 21: distance between the eye and the rear sight when aiming (tests). 0: the one of the weapon */
	UFUNCTION(BlueprintCallable, Category="Weapon Feel|Test")
	void TestSetAimEyeDistance(float Distance) { TestAimEyeDistance = Distance; }

	/** Lot 11: returns true once the base transforms are known (BeginPlay) */
	bool HasBaseTransforms() const { return ArmsMesh != nullptr && Camera != nullptr; }

	/** Lot 24, cycle 29: weight of the weapon animation (reload, dry fire) on the arms, and angles in degrees between the weapon and its rest in the view before and after it is brought back (probe) */
	UFUNCTION(BlueprintPure, Category="Weapon Feel|Test")
	FVector GetAnimationCorrection() const { return LastAnimationCorrection; }

	/** Lot 24, cycle 32: share of the aim, of the reload pose and of the hip place given back to a reload (probe, journal) */
	UFUNCTION(BlueprintPure, Category="Weapon Feel|Test")
	FVector GetReloadHipState() const { return LastReloadHipState; }

	/** Lot 24, cycle 32: where the weapon rests in the view (cm, x forward, y right, z up), the place a third person clip is brought back to */
	UFUNCTION(BlueprintPure, Category="Weapon Feel|Test")
	FVector GetRestWeaponLocation() const { return RestWeaponInView.GetLocation(); }

protected:

	/** Finds the arms, the camera and the aim component */
	virtual void BeginPlay() override;

	/** Applies the procedural offsets */
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Advances the kick spring */
	void UpdateKick(const FShooterWeaponFeelSettings& Settings, float DeltaTime);

	/** Advances the sway, bob and breathing. Returns the camera space offsets */
	void UpdateSway(const FShooterWeaponFeelSettings& Settings, float DeltaTime, float SprintAlpha, FVector& OutLocation, FRotator& OutRotation);

	/** Moves the arms by the given camera space offsets, aligning the sights by AimAlpha, and compensates the camera */
	void ApplyOffsets(const FShooterWeaponFeelSettings& Settings, float AimAlpha, const FVector& LocalLocation, const FRotator& LocalRotation, float DeltaTime, float ViewCorrectionAlpha = 0.0f);

	/** Returns the blend weight of the weapon animation playing on the arms, 0 if none */
	float GetWeaponAnimationWeight() const;
};
