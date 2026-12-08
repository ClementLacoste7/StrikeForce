// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_LinkedInputPose.h"
#include "Animation/AnimationAsset.h"
#include "StrikeForceFootstepComponent.h"
#include "ShooterFPArmsAnimInstance.generated.h"

class UShooterFPAnimSet;

/** State of the arms, from the movement of the character */
UENUM(BlueprintType)
enum class EShooterFPArmsState : uint8
{
	/** On the ground: idle, walk, run or sprint */
	Grounded,

	/** Leaving the ground with a jump */
	JumpStart,

	/** In the air, after a jump or a fall */
	InAir,

	/** Touching the ground again */
	Landing
};

/** Values read from the character on the game thread, for the animation thread */
struct FShooterFPArmsInputs
{
	TObjectPtr<const UShooterFPAnimSet> AnimSet = nullptr;

	/** Speed on the ground plane, cm/s */
	float GroundSpeed = 0.0f;

	/** Direction of the movement relative to the view, -180 to 180 degrees */
	float Direction = 0.0f;

	/** Vertical speed, cm/s, up is positive */
	float VerticalSpeed = 0.0f;

	bool bIsFalling = false;

	/** 0 to 1, from the movement component */
	float SprintAlpha = 0.0f;

	/** 0 to 1, from the aim component */
	float AimAlpha = 0.0f;

	/** True from the moment the aim button is pressed, before the aim blend starts */
	bool bIsAiming = false;

	/** True while the weapon reloads: the left hand leaves the weapon for the magazine */
	bool bIsReloading = false;

	/** True when the character has a footstep component: its step cadence drives the walk and run cycles */
	bool bHasStepCadence = false;

	/** Foot plants per second of the walk and run cycles at the current ground speed, from the footstep component. 0 standing still */
	float StepRate = 0.0f;

	/** Step sounds per second at the current ground speed, from the footstep component (Lot 10.1). 0 standing still */
	float SoundStepRate = 0.0f;

	/** Slide blend, 0 to 1, and true while the slide lasts (the feet don't step) */
	float SlideAlpha = 0.0f;
	bool bIsSliding = false;

	/** How far the view goes down (slide, low ceiling), cm. The arms and the camera go down together */
	float ViewDrop = 0.0f;

	/** Progress of the reload, 0 to 1 */
	float ReloadProgress = 0.0f;

	/** View rotation in the space of the arms mesh */
	FQuat ViewRotation = FQuat::Identity;

	/** Camera position in the space of the arms mesh, as of the last frame */
	FVector EyeLocation = FVector::ZeroVector;
	bool bHasEye = false;

	//~ Lot 11, view animations: the actions of the weapon, and the camera without the procedural offsets of the weapon feel

	bool bIsEquipping = false;
	float EquipProgress = 1.0f;
	bool bIsHolstering = false;
	float HolsterProgress = 0.0f;
	bool bIsCycling = false;
	float CycleProgress = 0.0f;
	float TimeSinceShot = 1000.0f;
	int32 ShotCount = 0;
	bool bLastShotAimed = false;

	/** Lot 22: offset of the left hand of this weapon (AShooterWeapon::SupportHandOffset), in the space of the arms */
	FVector SupportHandOffset = FVector::ZeroVector;

	/** View rotation in the space of the arms mesh at its base transform: the weapon feel offsets still move the arms */
	FQuat BaseViewRotation = FQuat::Identity;

	/** Camera position relative to the head bone, without the weapon feel offsets */
	FVector CameraOffsetFromHead = FVector::ZeroVector;
	bool bHasCameraOffset = false;

	/** Lot 24, cycle 28: the reload is played by a clip made for third person (no reload of the anim set, no view
	 *  animation), the place of the magazine on the weapon in the space of the arms, the slope of the bottom edge of the
	 *  screen for the first person primitives (tangent of half the vertical field of view), and the settings of the left
	 *  hand sent below it (sf.Arms.ReloadHandBelow and the next ones) */
	bool bThirdPersonReload = false;
	bool bHasMagazineWell = false;
	FVector MagazineWell = FVector::ZeroVector;
	float ScreenBottomSlope = 0.4f;
	float ReloadHandBelow = 0.0f;
	float ReloadWellStart = 18.0f;
	float ReloadWellRange = 10.0f;
	float ReloadBelowMargin = 15.0f;
	bool bMagazineTrip = false;

	/** Lot 24, cycle 30: share of the reload from which the left hand comes back to its hold (sf.Arms.ReloadEndHold) */
	float ReloadEndStart = 0.0f;

	/** Lot 24, cycle 31: weight of the shoulders kept in place during a third person reload clip (sf.Arms.ReloadShoulderKeep) */
	float ReloadShoulderKeep = 0.0f;
};

/** Animation thread side of UShooterFPArmsAnimInstance: the state machine, the timers and the pose */
struct FShooterFPArmsAnimInstanceProxy : public FAnimInstanceProxy
{
	FShooterFPArmsAnimInstanceProxy() = default;
	explicit FShooterFPArmsAnimInstanceProxy(UAnimInstance* InAnimInstance) : FAnimInstanceProxy(InAnimInstance) {}

	/**
	 *  Input pose node of the Anim Blueprint made from this class (Input Pose -> Output Pose): as a post process instance,
	 *  the skeletal mesh pushes the pose of the arms Anim Blueprint into it before each evaluation. Owned by the instance
	 */
	FAnimNode_LinkedInputPose* InputPose = nullptr;

	/** Inputs copied from the anim instance */
	FShooterFPArmsInputs Inputs;

	//~ State machine, updated on the animation thread

	EShooterFPArmsState State = EShooterFPArmsState::Grounded;
	float StateTime = 0.0f;

	/** Weight of the air animations, blended in and out */
	float AirAlpha = 0.0f;

	/** Weight of the landing, from the falling speed at touch down */
	float LandingStrength = 0.0f;

	/** Fastest falling speed of the current air time */
	float MaxFallSpeed = 0.0f;

	/** Loop time of the in air animation */
	float InAirTime = 0.0f;

	//~ Locomotion

	float SmoothedSpeed = 0.0f;
	float SmoothedDirection = 0.0f;

	/** Blend space samples of the frame, with their weights */
	TArray<FBlendSampleData> LocomotionSamples;
	int32 LocomotionTriangulationIndex = 0;

	/** Play time of each blend space sample, kept across frames so each animation runs continuously */
	TArray<float> SampleTimes;

	/**
	 *  Step cycle shared by every walk and run animation: one unit per step, a foot plant at each whole number (even: left
	 *  foot, odd: right foot). It advances at the step cadence of the footstep component; each animation plays the stretch
	 *  between two of its own foot plants as the cycle goes from one whole number to the next. So the blended animations
	 *  always put a foot down together. Visual only since Lot 10.1: the step sounds have their own clock
	 */
	float StepPhase = 0.0f;

	/**
	 *  Step sound clock of the local player (Lot 10.1): one unit per step sound, a step at each whole number (even: left
	 *  foot, odd: right foot). Advances at the sound cadence of the footstep component, quicker than the arms cycle, and
	 *  only when the arms cycle does: on the ground, moving, not sliding
	 */
	float SoundStepPhase = 0.0f;

	/** Foot plants of a blend space sample: its Footstep notifies, alternating feet */
	struct FStepTimeline
	{
		TArray<float> Times;
		float Length = 0.0f;
		bool bLeftFirst = true;
		bool bValid = false;

		/** Play time of the animation at a point of the step cycle */
		float TimeAtPhase(float Phase) const;
	};

	/** One per blend space sample */
	TArray<FStepTimeline> StepTimelines;

	/** Blend space the sample times belong to */
	TObjectPtr<const UBlendSpace> SampleTimesOwner = nullptr;

	//~ Sprint pose spring

	float SprintPose = 0.0f;
	float SprintPoseVelocity = 0.0f;

	/** 1 normally, drops to 0 quickly while aiming: clears the sprint pose */
	float SprintPoseAimGate = 1.0f;

	//~ Slide pose spring, and the play time of the optional slide animation

	float SlidePose = 0.0f;
	float SlidePoseVelocity = 0.0f;
	float SlideAnimationTime = 0.0f;

	//~ First person reload

	/** Reload animation being played (the one of the anim set), its play time and its weight */
	TObjectPtr<const UAnimSequence> ReloadAnimation = nullptr;
	float ReloadTime = 0.0f;
	float ReloadWeight = 0.0f;

	/** Steps of the step sound clock crossed in this update, for the game thread */
	TArray<EStrikeForceFoot, TInlineAllocator<2>> PendingSteps;

	/** Place of the left hand on the weapon (relative to the right hand), learned while not reloading */
	FTransform RestGrip = FTransform::Identity;
	bool bHasRestGrip = false;

	/** Last values, for debugging and automated tests */
	float LastLocomotionWeight = 0.0f;

	//~ Lot 11, view animations (UShooterFPAnimSet, View Animations)

	/** Anim set the view animation clocks belong to: they start again with a new weapon */
	TObjectPtr<const UShooterFPAnimSet> ViewSet = nullptr;

	/** Ground speed followed smoothly, and the share of the walk animations it gives */
	float ViewSpeed = 0.0f;
	float ViewMoveWeight = 0.0f;

	/** Play times of the looped animations */
	float ViewIdleTime = 0.0f;
	float ViewWalkTime = 0.0f;
	float ViewSprintTime = 0.0f;

	/** Direction of the aim blend: in (true) or out, for the transition animations */
	float ViewPreviousAimAlpha = 0.0f;
	bool bViewAimRising = true;

	/** Shots: the last one, and the one before it while the crossfade lasts */
	int32 ViewShotCount = INDEX_NONE;
	bool bViewShotAimed = false;
	float ViewShotAge = 1000.0f;
	float ViewPreviousShotAge = 1000.0f;
	bool bViewPreviousShotAimed = false;
	float ViewShotCrossfade = 1.0f;

	/** Reload and bolt cycle: play time and fade */
	float ViewReloadTime = 0.0f;
	float ViewReloadWeight = 0.0f;
	float ViewCycleProgress = 0.0f;
	float ViewCycleWeight = 0.0f;

	/** Landing: time since touching the ground */
	bool bViewWasFalling = false;
	float ViewLandAge = 1000.0f;

	/** Distance between the head kept for the camera and the head of the view animation (seam at the neck, inside the head cutout), cm */
	float LastViewShoulderGap = 0.0f;
	bool bLastViewAnimated = false;

	/** Closest distance between the eye and an upper arm after the clearance, cm, for the tests */
	float LastViewArmEyeDistance = 0.0f;

	/** Lot 24, cycle 30: the end of a reload played by the clip at the last evaluation, for the tests: weight of the hold
	 *  taken back, distance of the hand to its hold (cm, before), weight of the grip, share sent below, phase, clip reload */
	TArray<float> LastReloadEnd;

	//~ FAnimInstanceProxy interface
	virtual void Initialize(UAnimInstance* InAnimInstance) override;
	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual void Update(float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

protected:

	/** Advances the state machine: jump start, in air, landing, grounded */
	void UpdateStateMachine(float DeltaSeconds);

	/** Advances the play time of every blend space sample, at the pace of the ground speed */
	void UpdateLocomotion(float DeltaSeconds);

	/** Lot 11: advances the clocks and fades of the view animations */
	void UpdateViewAnimations(float DeltaSeconds);

	/** Lot 11: arms posed by the view animations, relative to the camera. Returns false if it could not (pose unchanged) */
	bool EvaluateViewAnimations(FPoseContext& Output);

	/** Samples a full pose animation at a time */
	void SamplePose(const UAnimSequence* Sequence, float Time, FCompactPose& OutPose, FBlendedCurve& OutCurve, UE::Anim::FStackAttributeContainer& OutAttributes) const;

	/** Samples a single additive animation at a time */
	bool SampleAdditive(const UAnimSequence* Sequence, float Time, bool bLooping, FCompactPose& OutPose, FBlendedCurve& OutCurve, UE::Anim::FStackAttributeContainer& OutAttributes) const;

	/** Bones moved by the additive animations: spine_01 and everything above it, arms and head included */
	void CacheUpperBodyMask(const FBoneContainer& Bones);

	TArray<bool> UpperBodyMask;

	/** Bones of the upper body that are not part of an arm: spine, neck, head */
	TArray<bool> TorsoMask;

	/** Same bones, as a sorted list */
	TArray<FCompactPoseBoneIndex> UpperBodyBones;

	/** Fingers and twist bones of the arms: taken as they are from the reload animation */
	TArray<FCompactPoseBoneIndex> ReloadDetailBones;

	/** Lot 24, cycle 30: for each of those bones, whether it is a finger of the left hand */
	TArray<bool> ReloadDetailLeft;

	/** Lot 24, cycle 30: local rotations of those bones while no reload plays (the fingers of the hold) */
	TArray<FQuat> RestDetailRotations;

	/** Lot 24, cycle 31: the shoulders (bones upperarm_l and upperarm_r) in the view while no reload plays, and the weight
	 *  that keeps them there during a reload played by the third person clip: 1 at its start, down in 0.4 s after it */
	FVector RestShoulderL = FVector::ZeroVector;
	FVector RestShoulderR = FVector::ZeroVector;
	bool bHasRestShoulders = false;
	float ShoulderKeepWeight = 0.0f;

	/** Lot 24, cycle 32: share of the shoulders of this frame taken into their rest, 0 while aiming or sprinting */
	float ShoulderLearnAlpha = 1.0f;
	uint16 UpperBodyMaskSerial = MAX_uint16;
};

/**
 *  First person arms animation, layered after the arms Anim Blueprint of the weapon (ABP_FP_Weapon, ABP_FP_Pistol) as a post
 *  process instance of the arms mesh. That Blueprint gives the hold of the weapon in the view, with its Control Rig and
 *  the reload and fire montages; this instance brings the body in motion:
 *  - locomotion: idle breathing, walk and run, from an additive blend space of motion captured animations, at the pace
 *    of the ground speed and in the direction of the movement;
 *  - sprint: the weapon goes to a lowered pose carried by both arms (IK), with stronger strides;
 *  - slide: a procedural pose (no slide animation in the project), weapon low and canted, the view lowered with the arms.
 *    An additive slide animation can be added in the anim set;
 *  - steps: the walk and run cycles follow the step cadence of the footstep component, and send a step at each foot plant;
 *  - jump: take off, in air and landing animations, through a small state machine;
 *  - reload: the first person reload animation of the anim set, if any, at the pace of the weapon's reload.
 *  The head bone, which carries the camera, stays where the arms Blueprint put it: the view doesn't shake.
 *  The left hand keeps its place on the weapon, whatever the arms do.
 *
 *  Reads the character on the game thread (NativeUpdateAnimation), computes on the animation thread (the proxy).
 *  The animations and settings come from the UShooterFPAnimSet of the current weapon; without one, the pose passes through.
 *  Movement, collisions and speeds are never changed: the instance only reads the character.
 */
UCLASS(Transient, Blueprintable)
class STRIKEFORCE_API UShooterFPArmsAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

	friend struct FShooterFPArmsAnimInstanceProxy;

public:

	/** Current state of the arms */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	EShooterFPArmsState GetArmsState() const { return ArmsState; }

	/** Weight of the locomotion animations on the arms at the last update */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetLocomotionWeight() const { return LocomotionWeight; }

	/** Blend of the sprint pose at the last update, 0 to about 1 (the spring slightly overshoots) */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetSprintPoseAlpha() const { return SprintPoseAlpha; }

	/** Weight of the first person reload animation at the last update, 0 to 1 */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetReloadWeight() const { return ReloadWeight; }

	/** Point of the step cycle: a foot plant at each whole number. For the camera motion of the steps */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetStepPhase() const { return StepPhase; }

	/** Blend of the slide pose at the last update, 0 to about 1 (the spring slightly overshoots) */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetSlidePoseAlpha() const { return SlidePoseAlpha; }

	/** Animation set in use. None: the arms pose passes through unchanged */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	const UShooterFPAnimSet* GetAnimSet() const { return Inputs.AnimSet; }

	/** Lot 11: returns true when the arms were posed by the view animations of the weapon at the last update */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	bool IsUsingViewAnimations() const { return bUsingViewAnimations; }

	/** Lot 11: distance between the head kept for the camera and the head of the view animation (cm): the seam at the neck, for the tests */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetViewShoulderGap() const { return ViewShoulderGap; }

	/** Lot 11: closest distance between the eye and an upper arm with the view animations (cm), for the tests */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	float GetViewArmEyeDistance() const { return ViewArmEyeDistance; }

	/** Lot 24, cycle 30: the end of a reload played by the clip at the last evaluation (see LastReloadEnd), for the tests */
	UFUNCTION(BlueprintPure, Category="First Person Arms")
	TArray<float> GetReloadEndValues() const { return ReloadEndValues; }

protected:

	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

	/** Reads the character */
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Copies the results of the animation thread, for the getters */
	virtual void NativePostEvaluateAnimation() override;

	FShooterFPArmsInputs Inputs;

	EShooterFPArmsState ArmsState = EShooterFPArmsState::Grounded;
	float LocomotionWeight = 0.0f;
	float SprintPoseAlpha = 0.0f;
	float ReloadWeight = 0.0f;
	float StepPhase = 0.0f;
	float SlidePoseAlpha = 0.0f;
	bool bUsingViewAnimations = false;
	float ViewShoulderGap = 0.0f;
	float ViewArmEyeDistance = 0.0f;
	TArray<float> ReloadEndValues;

	/** Lot 24, cycle 24: next log of the variables of the arms Blueprint (SF_LOG_ARMS_BP=1) */
	double NextArmsBlueprintLog = 0.0;

	/** Lot 24, cycle 24: the aim point of the arms Blueprint of the weapon and the Control Rig pin it feeds, found by name */
	UPROPERTY(Transient)
	TObjectPtr<UClass> AimTargetClass;
	FStructProperty* AimTargetProperty = nullptr;
	FStructProperty* AimPinProperty = nullptr;
};
