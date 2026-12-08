// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ShooterFPAnimSet.generated.h"

class UBlendSpace;
class UAnimSequence;

/**
 *  First person animation set of a weapon: the animations and settings UShooterFPArmsAnimInstance layers on the arms.
 *  One asset per weapon type (rifle, pistol, later SMG, sniper), assigned on the weapon Blueprint (First Person Anim Set).
 *
 *  The animations are additive, made from the Manny third person animations of the weapon: they hold the difference
 *  between the moving body and its idle pose, so they bring the motion of the arms (steps, breathing, jump) on top of the
 *  first person pose of the arms Anim Blueprint, without moving the weapon away from its place in the view.
 *  Positions are in cm and angles in degrees, in view space: X forward, Y right, Z up.
 */
UCLASS(BlueprintType)
class STRIKEFORCE_API UShooterFPAnimSet : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:

	//~ Locomotion

	/** Additive 2D blend space: X = movement direction relative to the view (-180 to 180), Y = ground speed (cm/s). Idle at speed 0 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion")
	TObjectPtr<UBlendSpace> Locomotion;

	/** Highest speed of the blend space samples. Faster, the animations play faster so the steps follow the speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 1, Units = "cm/s"))
	float LocomotionMaxSpeed = 600.0f;

	/**
	 *  Weight of the animations standing still (breathing). The motion captured clips are third person animations:
	 *  in first person, their motion is kept at a scale that suits the view, lower as the speed grows
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 0, ClampMax = 2))
	float IdleWeight = 1.0f;

	/** Weight of the locomotion animations at walking speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 0, ClampMax = 2))
	float WalkWeight = 0.3f;

	/** Walking speed: the weight goes from Idle Weight at rest to Walk Weight at this speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 1, Units = "cm/s"))
	float WalkSpeed = 300.0f;

	/** Weight of the locomotion animations at running speed (Locomotion Max Speed) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 0, ClampMax = 2))
	float RunWeight = 0.13f;

	/** Weight of the locomotion while aiming down sights: the shooter steadies the weapon */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 0, ClampMax = 2))
	float AimLocomotionWeight = 0.04f;

	/**
	 *  Share of the torso and head motion of the animations. The arms always keep their full motion relative to the torso.
	 *  The captured runner turns the torso at each stride while keeping the eyes ahead: in first person, the weapon stays
	 *  in front of the eyes, so only a little of that twist is kept
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 0, ClampMax = 1))
	float TorsoWeight = 0.2f;

	/** Speed at which the movement direction follows the velocity, so strafing changes don't snap */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 1, ClampMax = 50))
	float DirectionSmoothing = 8.0f;

	/** Speed at which the blended speed follows the velocity */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Locomotion", meta = (ClampMin = 1, ClampMax = 50))
	float SpeedSmoothing = 10.0f;

	//~ Sprint

	/** Weight of the locomotion while sprinting: the strides are longer and the arms move more than running */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0, ClampMax = 2))
	float SprintLocomotionWeight = 0.2f;

	/** Weapon position of the sprint pose, from the combat position. Both arms follow it by IK */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (Units = "cm"))
	FVector SprintWeaponOffset = FVector(-2.0f, -2.0f, -6.0f);

	/**
	 *  Point the weapon turns around for the sprint pose, from the right hand grip. Ahead of the grip, near the rear sight,
	 *  the receiver stays in view while the muzzle goes down and the stock comes up
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (Units = "cm"))
	FVector SprintPivot = FVector(14.0f, 0.0f, 6.0f);

	/** Weapon rotation of the sprint pose: muzzle down (pitch), across the body (yaw), canted (roll) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint")
	FRotator SprintWeaponRotation = FRotator(-22.0f, -26.0f, -24.0f);

	/** Stiffness of the spring following the sprint blend. The weapon slightly overshoots into and out of the pose */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 10, ClampMax = 1000))
	float SprintPoseStiffness = 140.0f;

	/** Damping of that spring. 2 x sqrt(stiffness) settles without overshoot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 1, ClampMax = 100))
	float SprintPoseDamping = 19.0f;

	/**
	 *  Time for the sprint pose to clear when aiming down sights starts. Short: the arms Anim Blueprint aims the weapon
	 *  at the aim point while aiming, and must start from the combat position
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0.01, ClampMax = 0.5, Units = "s"))
	float SprintPoseAimClearTime = 0.05f;

	//~ Slide (Lot 10)

	/**
	 *  Weapon position of the slide pose, from the combat position: lowered and pulled in, the body leaning back.
	 *  Procedural: there is no slide animation in the project. Both arms follow it by IK, like the sprint pose
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (Units = "cm"))
	FVector SlideWeaponOffset = FVector(-3.0f, 1.0f, -7.0f);

	/** Point the weapon turns around for the slide pose, from the right hand grip */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (Units = "cm"))
	FVector SlidePivot = FVector(14.0f, 0.0f, 6.0f);

	/** Weapon rotation of the slide pose: muzzle a little down (pitch), slightly across (yaw), canted (roll) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide")
	FRotator SlideWeaponRotation = FRotator(-9.0f, -7.0f, -20.0f);

	/** Weight of the procedural slide pose. Set it to 0 if Slide Animation brings the whole pose */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 1))
	float SlideProceduralWeight = 1.0f;

	/**
	 *  Optional additive slide animation of the upper body, looped while sliding (e.g. from a dedicated animation pack).
	 *  Made like the locomotion animations: the difference from the idle pose of the weapon. None: the procedural pose only
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide")
	TObjectPtr<UAnimSequence> SlideAnimation;

	/** Weight of Slide Animation at full slide */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 2))
	float SlideAnimationWeight = 1.0f;

	/** Stiffness of the spring following the slide blend: the weapon drops quickly and settles with a hint of overshoot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 10, ClampMax = 1000))
	float SlidePoseStiffness = 200.0f;

	/** Damping of that spring. 2 x sqrt(stiffness) settles without overshoot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 1, ClampMax = 100))
	float SlidePoseDamping = 24.0f;

	//~ Jump and landing

	/** Additive take off, played once when the jump starts */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump")
	TObjectPtr<UAnimSequence> JumpStart;

	/** Additive loop while in the air */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump")
	TObjectPtr<UAnimSequence> AirLoop;

	/** Additive landing, played once on touching the ground. Its weight grows with the falling speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump")
	TObjectPtr<UAnimSequence> Land;

	/** Weight of the jump and in air animations. Like the locomotion, the third person motion is scaled to the view */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 0, ClampMax = 2))
	float AirWeight = 0.4f;

	/** Time to blend into and out of the air animations */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 0.01, ClampMax = 1, Units = "s"))
	float AirBlendTime = 0.1f;

	/** Falling speed giving the full landing weight. Small drops give a lighter landing */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 1, Units = "cm/s"))
	float FullLandingSpeed = 700.0f;

	/** Weight of the landing at full falling speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 0, ClampMax = 2))
	float LandWeight = 0.3f;

	/** Play rate of the landing: the impact is quick, the arms get back to the run at once */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 0.5, ClampMax = 3))
	float LandPlayRate = 1.4f;

	//~ Support arm

	/**
	 *  Direction the left elbow points to, in view space (X forward, Y right, Z up), while the left hand holds the weapon.
	 *  Down and out, under the handguard like a shooter's: the upper arm stays clear of the camera. The template hold puts
	 *  it up and inward, close enough to the eye to be cut by the head cutout of the mannequin material
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Support Arm")
	FVector SupportElbowDirection = FVector(0.0f, -0.8f, -1.0f);

	/** How much the elbow turns toward Support Elbow Direction. 0 keeps the elbow of the arms Anim Blueprint */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Support Arm", meta = (ClampMin = 0, ClampMax = 1))
	float SupportElbowWeight = 1.0f;

	/**
	 *  Closest the bone line of the left upper arm may come to the eye. Closer, the shoulder is lowered and drawn back just
	 *  enough, and the hand is put back where it was. The surface of the arm is about 5 cm closer than its bone line: this
	 *  keeps it out of the head cutout of the mannequin material (16.4 cm), which removes what comes near the camera.
	 *  0 turns it off
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Support Arm", meta = (ClampMin = 0, ClampMax = 40, Units = "cm"))
	float SupportArmClearance = 24.0f;

	//~ Reload

	/**
	 *  First person reload of the arms: a full pose animation whose first and last frames are the hold of this weapon.
	 *  The arms layer plays it at the pace of the reload (start to end of Reload Time), as targets for the hands, the
	 *  elbows and the fingers relative to the view: it follows the aim, the movement and the left hand IK.
	 *  When set, leave the Reload Animation of the weapon empty, or both would play. None: the weapon's Reload Animation
	 *  is used, as before
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Reload")
	TObjectPtr<UAnimSequence> Reload;

	/** Camera of the reload animation, in the space of its mesh: the view the animation was made for */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Reload")
	FTransform ReloadView;

	/** Fade of the reload: in at its start, out when it is interrupted (sprint, weapon switch) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Reload", meta = (ClampMin = 0.01, ClampMax = 0.5, Units = "s"))
	float ReloadBlendTime = 0.12f;

	//~ Camera

	/** Share of the head motion of the animations kept by the camera. 0: the view stays steady, only the arms move */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Camera", meta = (ClampMin = 0, ClampMax = 1))
	float CameraFollow = 0.0f;

	//~ View animations (Lot 11)
	//
	// Complete first person animations made for the view, e.g. from a weapon pack, retargeted to the mannequin. When View
	// Idle is set, the arms (clavicles, arms, hands, fingers) take the poses of these animations relative to the camera,
	// instead of the hold of the arms Anim Blueprint: the weapon is where the animation shows it, sights aligned in the
	// aimed animations. The head, which carries the camera, stays where the arms Blueprint puts it. The locomotion blend
	// space, the sprint pose and the first person reload above are not used; the slide pose, the jump (as a small
	// procedural motion) and the view drop still are. The weapon must be attached to the hand that carries it in these
	// animations (weapon Blueprint, First Person Attach Socket and Offset).

	/** Hip idle, looped. Its presence turns the view animations on */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewIdle;

	/** Hip walk, looped, at the pace of the ground speed (View Walk Speed plays it at its own pace) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewWalk;

	/** Sprint, looped, blended in with the sprint of the movement */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewSprint;

	/** Aimed idle and aimed walk, looped. Blended in with the aim of the aim component */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewAimIdle;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewAimWalk;

	/**
	 *  -1: View Aim Idle loops. 0 or more: it holds the pose at this time, e.g. the last frame of a transition to the scope
	 *  when the pack has no aimed idle (a time past the end gives the last frame)
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (Units = "s"))
	float ViewAimIdleFixedTime = -1.0f;

	/**
	 *  Optional transitions from the hip to the aim and back (e.g. the scope brought to the eye). Without them, the hip and
	 *  aimed poses blend. With them, the path they take between the two (arc, tilt) is added to that blend
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewAimIn;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewAimOut;

	/** Shot from the hip and aimed, played from each shot as a motion on top of the pose (it starts and ends on the idle) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewFire;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewAimFire;

	/** Reload, played at the pace of the weapon's reload (start to end of Reload Time) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewReload;

	/** Weapon coming up, over the weapon's Equip Time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewEquip;

	/** Weapon put away, over the weapon's Holster Time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewHolster;

	/** Bolt cycle from the hip and aimed, over the weapon's Cycle Time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewCycle;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	TObjectPtr<UAnimSequence> ViewAimCycle;

	/**
	 *  Camera the view animations were made for, in their component space (X forward). The arms are placed relative to
	 *  it as they are relative to the player's camera
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	FTransform ViewCamera;

	/** Ground speed at which the walk animations play at their own pace. Faster or slower, they follow the speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (ClampMin = 1, Units = "cm/s"))
	float ViewWalkSpeed = 300.0f;

	/** Ground speed at which the sprint animation plays at its own pace */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (ClampMin = 1, Units = "cm/s"))
	float ViewSprintSpeed = 875.0f;

	/** Fade of the reload and of the bolt cycle, in and out (interrupted) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (ClampMin = 0.01, ClampMax = 0.5, Units = "s"))
	float ViewActionBlendTime = 0.12f;

	/** Crossfade from one shot to the next, when the fire animation starts again before its end (automatic fire) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (ClampMin = 0.01, ClampMax = 0.3, Units = "s"))
	float ViewFireBlendTime = 0.05f;

	/** Weight of the fire animation. Below 1 when the weapon feel component kicks the weapon too */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (ClampMin = 0, ClampMax = 2))
	float ViewFireWeight = 1.0f;

	/** Jump: the weapon goes down and tilts a little while in the air (view space, at full air blend) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (Units = "cm"))
	FVector ViewAirOffset = FVector(-0.5f, 0.0f, -1.5f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	FRotator ViewAirRotation = FRotator(-2.0f, 0.0f, 1.0f);

	/** Landing: the weapon dips (view space, at full landing strength), then comes back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations", meta = (Units = "cm"))
	FVector ViewLandOffset = FVector(0.0f, 0.0f, -2.5f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="View Animations")
	FRotator ViewLandRotation = FRotator(-3.0f, 0.0f, 0.0f);

	/** Returns true when the view animations replace the hold of the arms Anim Blueprint */
	bool HasViewAnimations() const { return ViewIdle != nullptr; }
};
