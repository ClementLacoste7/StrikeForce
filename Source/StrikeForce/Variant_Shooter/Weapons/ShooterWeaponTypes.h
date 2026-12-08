// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "ShooterWeaponTypes.generated.h"

class USoundBase;
class USoundAttenuation;
class UMaterialInterface;
class UStaticMesh;

/**
 *  Procedural first person feel of a weapon, applied by UShooterWeaponFeelComponent to the player's arms.
 *  Positions are in cm and angles in degrees, in camera space: X forward, Y right, Z up
 */
USTRUCT(BlueprintType)
struct FShooterWeaponFeelSettings
{
	GENERATED_BODY()

	//~ Lot 21: place of the weapon at the hip

	/**
	 *  Lot 21: the weapon is moved by this much at the hip, on top of its animations: further from the eye, lower and to the
	 *  right, it takes less of the screen and shows its whole length. Given up as the weapon comes to the eye
	 */
	UPROPERTY(EditAnywhere, Category="Hip", meta = (Units = "cm"))
	FVector HipLocation = FVector::ZeroVector;

	/** Lot 21: rotation of the weapon at the hip, around its rear sight. Roll cants it, yaw points the barrel inward */
	UPROPERTY(EditAnywhere, Category="Hip")
	FRotator HipRotation = FRotator::ZeroRotator;

	/**
	 *  Lot 21: share of the hip place kept while sprinting. The sprint pose lowers the weapon on its own: with the whole
	 *  hip place on top of it, a weapon already held low would leave the screen
	 */
	UPROPERTY(EditAnywhere, Category="Hip", meta = (ClampMin = 0, ClampMax = 1))
	float HipSprintShare = 1.0f;

	//~ Aim down sights

	/** If true, aiming down sights brings the sight line of the weapon to the center of the screen */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights")
	bool bAlignSightsWhenAiming = true;

	/** Rear sight (notch, aperture or optic center) in the first person weapon mesh space */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (EditCondition = "bAlignSightsWhenAiming"))
	FVector SightRear = FVector::ZeroVector;

	/** Front sight (post tip or optic front) in the first person weapon mesh space. Defines the sight line with SightRear */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (EditCondition = "bAlignSightsWhenAiming"))
	FVector SightFront = FVector(0.0f, 30.0f, 0.0f);

	/** Distance between the eye and the rear sight while aiming, before the first person scale */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 1, ClampMax = 60, Units = "cm"))
	float AimEyeDistance = 20.0f;

	/** Time to go in or out of aim down sights with this weapon. 0 uses the character's default */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 0, ClampMax = 1, Units = "s"))
	float AimTransitionTime = 0.0f;

	/** Lot 18: rotation of the weapon around the eye while aiming, for weapons whose aim pose comes from their animations
	 *  (bAlignSightsWhenAiming off): brings their sight picture on the center of the screen. Pitch up: the sights go up */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (EditCondition = "!bAlignSightsWhenAiming"))
	FRotator AimViewCorrection = FRotator::ZeroRotator;

	/** The weapon dips by this much halfway through the aim transition, which gives it some weight */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 0, ClampMax = 10, Units = "cm"))
	float AimTransitionDip = 1.2f;

	//~ Visual kick of each shot. Separate from the view recoil handled by the aim component

	/** Backward kick of the weapon toward the shoulder */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 0, ClampMax = 20, Units = "cm"))
	float KickBack = 1.6f;

	/** Muzzle rise of the weapon */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 0, ClampMax = 20, Units = "Degrees"))
	float KickPitch = 1.8f;

	/** Maximum random roll of the weapon, left or right */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 0, ClampMax = 20, Units = "Degrees"))
	float KickRoll = 1.2f;

	/** Maximum random sideways shift of the weapon */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 0, ClampMax = 5, Units = "cm"))
	float KickSide = 0.2f;

	/** Kick multiplier while aiming down sights: the weapon stays steadier against the shoulder */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 0, ClampMax = 1))
	float AimKickMultiplier = 0.45f;

	/** Stiffness of the spring bringing the weapon back. Higher is snappier */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 10, ClampMax = 2000))
	float KickStiffness = 280.0f;

	/** Damping of the spring. Below 2 x sqrt(stiffness) the weapon slightly overshoots before settling */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 0, ClampMax = 200))
	float KickDamping = 20.0f;

	/** The accumulated kick never goes past this many times a single kick, so long bursts stay readable */
	UPROPERTY(EditAnywhere, Category="Kick", meta = (ClampMin = 1, ClampMax = 10))
	float MaxKickAccumulation = 2.5f;

	//~ Lot 20: punch of the view on each shot. It never moves the aim: the view only widens and rolls around its own axis

	/** The view widens by this much on each shot (at a 90 degree field of view) and comes back at once */
	UPROPERTY(EditAnywhere, Category="View Punch", meta = (ClampMin = 0, ClampMax = 8, Units = "Degrees"))
	float ViewPunchFieldOfView = 0.8f;

	/** The view rolls by this much on each shot, left or right */
	UPROPERTY(EditAnywhere, Category="View Punch", meta = (ClampMin = 0, ClampMax = 4, Units = "Degrees"))
	float ViewPunchRoll = 0.3f;

	/** View punch multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="View Punch", meta = (ClampMin = 0, ClampMax = 1))
	float AimViewPunchMultiplier = 0.6f;

	//~ Sway and movement

	/** Weapon lag per degree per second of look movement */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0, ClampMax = 0.1))
	float LookSway = 0.012f;

	/** Maximum lag angle of the weapon */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0, ClampMax = 20, Units = "Degrees"))
	float MaxLookSway = 3.5f;

	/** Speed at which the weapon catches up with the view */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 1, ClampMax = 50))
	float SwaySmoothing = 9.0f;

	/** Vertical weapon bob when moving at full speed */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0, ClampMax = 5, Units = "cm"))
	float BobVertical = 0.5f;

	/** Sideways weapon bob when moving at full speed */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0, ClampMax = 5, Units = "cm"))
	float BobHorizontal = 0.7f;

	/** Steps per second at full speed */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0.1, ClampMax = 5))
	float BobFrequency = 1.8f;

	/** Idle breathing amplitude */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0, ClampMax = 2, Units = "Degrees"))
	float BreathAmount = 0.15f;

	/** Sway, bob and breathing multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Sway", meta = (ClampMin = 0, ClampMax = 1))
	float AimSwayMultiplier = 0.2f;

	//~ Equip

	/** The weapon comes up from this far below when equipped */
	UPROPERTY(EditAnywhere, Category="Equip", meta = (ClampMin = 0, ClampMax = 60, Units = "cm"))
	float EquipDrop = 16.0f;

	/** The weapon comes up from this barrel-down angle when equipped */
	UPROPERTY(EditAnywhere, Category="Equip", meta = (ClampMin = 0, ClampMax = 90, Units = "Degrees"))
	float EquipPitch = 30.0f;

	//~ Sprint. No sprint animation exists for the first person arms yet: this procedural pose stands in for it

	/** Weapon offset while sprinting, around the rear sight. X forward, Y right, Z up */
	UPROPERTY(EditAnywhere, Category="Sprint", meta = (Units = "cm"))
	FVector SprintLocation = FVector(-1.0f, -1.0f, -6.0f);

	/** Weapon rotation while sprinting: barrel down and across the body */
	UPROPERTY(EditAnywhere, Category="Sprint")
	FRotator SprintRotation = FRotator(-24.0f, -34.0f, -30.0f);

	/** Bob multiplier while sprinting: longer and heavier strides */
	UPROPERTY(EditAnywhere, Category="Sprint", meta = (ClampMin = 1, ClampMax = 5))
	float SprintBobMultiplier = 2.2f;

	/**
	 *  Lot 21: added to the pose while sprinting when the arms animate the sprint themselves (the procedural pose above is
	 *  then unused). Brings back into the view a weapon that its sprint animation carries under the screen. X forward,
	 *  Y right, Z up
	 */
	UPROPERTY(EditAnywhere, Category="Sprint", meta = (Units = "cm"))
	FVector AnimatedSprintLocation = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, Category="Sprint")
	FRotator AnimatedSprintRotation = FRotator::ZeroRotator;
};

/** A sound played at a given moment of an action, e.g. magazine out at 25% of the reload */
USTRUCT(BlueprintType)
struct FShooterTimedSound
{
	GENERATED_BODY()

	/** Moment of the action, from 0 (start) to 1 (end) */
	UPROPERTY(EditAnywhere, Category="Sound", meta = (ClampMin = 0, ClampMax = 1))
	float TimeRatio = 0.0f;

	/** Sound to play */
	UPROPERTY(EditAnywhere, Category="Sound")
	TObjectPtr<USoundBase> Sound;

	/** Volume of the sound */
	UPROPERTY(EditAnywhere, Category="Sound", meta = (ClampMin = 0, ClampMax = 4))
	float Volume = 1.0f;

	/**
	 *  Lot 11: if true, the sound stops (short fade) when the action is interrupted, e.g. a reload cancelled by a sprint or a
	 *  weapon switch. For long recordings that cover the whole action. Off: the sound plays to its end, as before
	 */
	UPROPERTY(EditAnywhere, Category="Sound")
	bool bStopWhenInterrupted = false;
};

/** Lot 24: what moves a part of the weapon */
UENUM(BlueprintType)
enum class EShooterPartMotion : uint8
{
	/** The part stays where it is put */
	None,
	/** Moved along the cycle after a shot (the pump of a shotgun goes back and returns) */
	Cycle,
	/** Moved along the reload (the feed cover of a machine gun opens, then closes) */
	Reload
};

/**
 *  Lot 11: static part added to both meshes of a weapon at play, on a socket or bone: magazine, iron sights...
 *  On a bone animated by the weapon (magazine), the part follows the reload
 */
USTRUCT(BlueprintType)
struct FShooterWeaponPart
{
	GENERATED_BODY()

	/** Mesh of the part */
	UPROPERTY(EditAnywhere, Category="Part")
	TObjectPtr<UStaticMesh> Mesh;

	/** Socket or bone of the weapon mesh it goes on. None: the root of the mesh */
	UPROPERTY(EditAnywhere, Category="Part")
	FName Socket;

	/** Place of the part on that socket */
	UPROPERTY(EditAnywhere, Category="Part")
	FTransform Offset;

	/** Lot 22: folding iron sights: put away when a reflex sight is mounted (they would stand in its window) */
	UPROPERTY(EditAnywhere, Category="Part")
	bool bHideWithSight = false;

	/** Lot 23: the magazine. During a reload of the first person weapon it leaves the weapon with the left hand of the
	 *  arms when the magazine comes out (the reload sound whose name holds MagOut) and goes back in when it goes in (MagIn) */
	UPROPERTY(EditAnywhere, Category="Part")
	bool bMagazine = false;

	/** Lot 24: what moves the part (on both meshes of the weapon: a bot pumps its shotgun too) */
	UPROPERTY(EditAnywhere, Category="Part|Motion")
	EShooterPartMotion Motion = EShooterPartMotion::None;

	/** Move of the part at the full of its motion, in its own space (after Offset) */
	UPROPERTY(EditAnywhere, Category="Part|Motion", meta = (Units = "cm"))
	FVector MotionTranslation = FVector::ZeroVector;

	/** Turn of the part at the full of its motion, around its own origin (a hinge) */
	UPROPERTY(EditAnywhere, Category="Part|Motion")
	FRotator MotionRotation = FRotator::ZeroRotator;

	/** Fractions of the cycle or of the reload: the motion starts, is full, starts back, is over (eased in and out) */
	UPROPERTY(EditAnywhere, Category="Part|Motion", meta = (ClampMin = 0, ClampMax = 1))
	float MotionStart = 0.0f;

	UPROPERTY(EditAnywhere, Category="Part|Motion", meta = (ClampMin = 0, ClampMax = 1))
	float MotionFull = 0.4f;

	UPROPERTY(EditAnywhere, Category="Part|Motion", meta = (ClampMin = 0, ClampMax = 1))
	float MotionReturn = 0.6f;

	UPROPERTY(EditAnywhere, Category="Part|Motion", meta = (ClampMin = 0, ClampMax = 1))
	float MotionEnd = 1.0f;

	/** The left hand of the first person arms holds this part and follows its motion (the pump) */
	UPROPERTY(EditAnywhere, Category="Part|Motion")
	bool bCarriesSupportHand = false;

	/** How far into its motion the part is, for a progress of its cycle or reload (0 at rest, 1 full) */
	float GetMotionAlpha(float Progress) const
	{
		const float In = (MotionFull > MotionStart) ? FMath::Clamp((Progress - MotionStart) / (MotionFull - MotionStart), 0.0f, 1.0f) : (Progress >= MotionStart ? 1.0f : 0.0f);
		const float Out = (MotionEnd > MotionReturn) ? FMath::Clamp((Progress - MotionReturn) / (MotionEnd - MotionReturn), 0.0f, 1.0f) : (Progress >= MotionReturn ? 1.0f : 0.0f);
		return FMath::SmoothStep(0.0f, 1.0f, In) * (1.0f - FMath::SmoothStep(0.0f, 1.0f, Out));
	}
};

/** What a bullet impact looks and sounds like on a type of surface */
USTRUCT(BlueprintType)
struct FShooterImpactEffect
{
	GENERATED_BODY()

	/** Decal left on the surface. None for no decal */
	UPROPERTY(EditAnywhere, Category="Impact")
	TObjectPtr<UMaterialInterface> DecalMaterial;

	/** Diameter of the decal */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float DecalSize = 6.0f;

	/** Time the decal stays before fading out */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 120, Units = "s"))
	float DecalLifetime = 10.0f;

	/** Color of the puff or sparks thrown by the impact. Fully transparent for none */
	UPROPERTY(EditAnywhere, Category="Impact")
	FLinearColor PuffColor = FLinearColor(0.35f, 0.33f, 0.3f, 0.6f);

	/** Size of the puff when it appears */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 200, Units = "cm"))
	float PuffSize = 18.0f;

	/** Growth of the puff over its life, as a multiple of its size */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 10))
	float PuffGrowth = 1.5f;

	/** Life of the puff */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0.02, ClampMax = 5, Units = "s"))
	float PuffDuration = 0.45f;

	/**
	 *  Lot 20: jet thrown out of the surface along its normal: dust, splinters or sparks. Fully transparent for none.
	 *  Components above 1 glow (sparks)
	 */
	UPROPERTY(EditAnywhere, Category="Impact")
	FLinearColor SprayColor = FLinearColor(0.42f, 0.4f, 0.36f, 0.0f);

	/** Lot 20: length of the jet */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 300, Units = "cm"))
	float SprayLength = 45.0f;

	/** Lot 20: life of the jet */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0.02, ClampMax = 3, Units = "s"))
	float SprayDuration = 0.35f;

	/** Lot 20: 0 for a cloud of dust, 1 for thin bright streaks (sparks) */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 1))
	float SprayStreaks = 0.0f;

	/** Impact sound */
	UPROPERTY(EditAnywhere, Category="Impact")
	TObjectPtr<USoundBase> Sound;

	/** Volume of the impact sound */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 4))
	float SoundVolume = 0.6f;

	/** Lot 18: pitch of the impact sound (a random +-8 % is added) */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0.25, ClampMax = 4))
	float SoundPitch = 1.0f;

	/** Lot 18: a second, layered sound (a headshot: the crack on top of the body impact). None for none */
	UPROPERTY(EditAnywhere, Category="Impact")
	TObjectPtr<USoundBase> LayerSound;

	/** Lot 18: volume of the layered sound */
	UPROPERTY(EditAnywhere, Category="Impact", meta = (ClampMin = 0, ClampMax = 4))
	float LayerVolume = 0.5f;
};
