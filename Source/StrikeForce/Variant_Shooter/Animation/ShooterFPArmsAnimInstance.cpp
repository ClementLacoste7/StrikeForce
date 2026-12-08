// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterFPArmsAnimInstance.h"
#include "ShooterFPAnimSet.h"
#include "ShooterCharacter.h"
#include "ShooterCharacterMovementComponent.h"
#include "ShooterWeapon.h"
#include "ShooterAimComponent.h"
#include "ShooterWeaponFeelComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/BlendSpace.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "TwoBoneIK.h"
#include "BoneContainer.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "AnimNotify_StrikeForceFootstep.h"
#include "StrikeForceFootstepComponent.h"
#include "HAL/IConsoleManager.h"

namespace ShooterFPArms
{
	/** Longest step of the sprint pose spring, to keep it stable at low frame rates */
	constexpr float MaxSpringStep = 1.0f / 120.0f;

	/** Passes of the support arm clearance, and how far each pass moves the shoulder compared with the missing distance */
	constexpr int32 SupportArmClearancePasses = 3;
	constexpr float SupportArmClearanceGain = 1.5f;

	/** Depth into the clearance at which the support elbow is fully taken back down */
	constexpr float SupportArmElbowTakeoverRange = 4.0f;

	/** Distances of the left hand from its place on the weapon over which the support elbow hands over to the reload */
	constexpr float GripReleaseStart = 2.0f;
	constexpr float GripReleaseRange = 8.0f;

	/** Lot 24, cycle 24: nearest the arms Blueprint may point the weapon, ahead of the camera along the view, in cm */
	constexpr double ArmsAimMinDistance = 250.0;

	/** Lot 24, cycle 28: the magazine reloads played by a clip made for third person (MM_Rifle_Reload: the rifle, the
	 *  AK-47, the AKS-74, the machine gun) take the left hand where the clip takes it relative to the weapon hand. The
	 *  clip turns its weapon far more than the view keeps (sf.Weapon.ReloadKeepTilt), so the way of the hand to the pouch
	 *  and back turned with it: in the films the left arm swept the left of the screen at shoulder height, and the
	 *  magazine in the hand floated large in a corner (film_dock_i at 52 and 66 s). Away from the magazine well and from
	 *  its place on the weapon, the hand now goes below the bottom edge of the screen, under the well, the way a first
	 *  person reload fetches a magazine; near them it keeps the clip. Only while the magazine is carried (between the
	 *  moment it is taken and the moment it goes back in, AShooterWeapon::IsMagazineTrip): before and after, the hand
	 *  works the weapon (the charging handle of the empty reload). It holds the bottom of the magazine 16 cm from the
	 *  place of the magazine on the weapon, hence 18 cm before it leaves the clip. Weight 0: as before */
	TAutoConsoleVariable<float> CVarReloadHandBelow(TEXT("sf.Arms.ReloadHandBelow"), 1.0f,
		TEXT("Weight of the left hand sent below the screen when it leaves the weapon in a third person reload clip (0: the clip)"));
	TAutoConsoleVariable<float> CVarReloadWellStart(TEXT("sf.Arms.ReloadWellStart"), 18.0f,
		TEXT("Distance of the left hand from the magazine well (cm) up to which it keeps the clip"));
	TAutoConsoleVariable<float> CVarReloadWellRange(TEXT("sf.Arms.ReloadWellRange"), 10.0f,
		TEXT("Distance (cm) over which the left hand goes from the clip to below the screen"));
	TAutoConsoleVariable<float> CVarReloadBelowMargin(TEXT("sf.Arms.ReloadBelowMargin"), 15.0f,
		TEXT("How far below the bottom edge of the screen the free left hand goes (cm, at the depth of the well)"));

	/** Lot 24, cycle 30: at the end of the clip the left hand comes back to the handguard by way of the bottom left of the
	 *  screen, the forearm across it, then waits 10 cm beside its place, open, palm up, until the clip fades out (the place
	 *  of the hand of the third person body, not the one of the first person hold): 0.2 to 0.3 s in each magazine change
	 *  of the films (film_dock_c29 at 51 and 93 s). From this share of the reload on, the left hand more than 32 cm from
	 *  its hold goes below the screen as on the way of the magazine, and within 28 cm of it takes the place, the turn and
	 *  the fingers of the hold, fully within 12 cm (cycle 31: the clip brings it back about 20 cm from the hold, where the
	 *  first weights, 6 to 18 cm, gave a third of the hold and left the palm open beside the handguard). 0: the clip */
	TAutoConsoleVariable<float> CVarReloadEndHold(TEXT("sf.Arms.ReloadEndHold"), 0.72f,
		TEXT("Share of a third person reload clip from which the left hand comes back to its hold (0: the clip)"));

	/** Lot 24, cycle 31: the third person clip bends the whole body over the weapon. The montage plays it on the first
	 *  person body, and the post process only places the hands again: in the reload of the machine gun the left shoulder
	 *  came 24 cm in front of the eye, in the middle of the screen, from 4 to 15 % of the reload, the upper arm going from
	 *  there to the elbow at the bottom left. The head cutout of the material opened it, and its edge crossed the view as
	 *  a long olive then black ribbon (film_r4_c30 at 18.4 and 93.2 s, probe C31_bones). With this weight the upper body
	 *  is moved in one piece so the shoulders stay where they were in the view before the reload, and the weapon arm
	 *  reaches the weapon hand of the clip again. 0: the clip */
	TAutoConsoleVariable<float> CVarReloadShoulderKeep(TEXT("sf.Arms.ReloadShoulderKeep"), 1.0f,
		TEXT("Weight of the shoulders kept where they were in the view during a third person reload clip (0: the clip)"));

	/** Time over which the shoulders are let go after a third person reload clip, while its montage fades out */
	constexpr float ShoulderKeepReleaseTime = 0.4f;

	/** The place of the magazine of the rifle in the space of its weapon hand (bone hand_r), cm */
	const FVector WellFromWeaponHand(-7.0, 2.0, 0.0);

	/** SF_ARMS_RELOADVIEW "weight,start,range,margin,end,shoulders" sets the six above at the first update (probes and films) */
	void ReadReloadViewEnvironment()
	{
		static bool bRead = false;

		if (bRead)
		{
			return;
		}

		bRead = true;
		const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_ARMS_RELOADVIEW"));
		TArray<FString> Parts;
		// Lot 24, cycle 31: the empty parts kept (",,,,0" sets the fifth variable, not the first)
		Value.ParseIntoArray(Parts, TEXT(","), false);
		IConsoleVariable* const Variables[] = { CVarReloadHandBelow.AsVariable(), CVarReloadWellStart.AsVariable(),
			CVarReloadWellRange.AsVariable(), CVarReloadBelowMargin.AsVariable(), CVarReloadEndHold.AsVariable(),
			CVarReloadShoulderKeep.AsVariable() };

		for (int32 Index = 0; Index < Parts.Num() && Index < UE_ARRAY_COUNT(Variables); ++Index)
		{
			if (!Parts[Index].TrimStartAndEnd().IsEmpty())
			{
				Variables[Index]->Set(*Parts[Index].TrimStartAndEnd(), ECVF_SetByCode);
			}
		}
	}

	/** Vertical speed above which leaving the ground counts as a jump rather than a fall */
	constexpr float JumpSpeedThreshold = 50.0f;

	/** Time of the landing animation to fade in, and share of its length used to fade out */
	constexpr float LandFadeInTime = 0.05f;
	constexpr float LandFadeOutShare = 0.4f;

	/** Ease in and out, with a zero slope at both ends */
	float SmootherStep(float X)
	{
		X = FMath::Clamp(X, 0.0f, 1.0f);
		return X * X * X * (X * (X * 6.0f - 15.0f) + 10.0f);
	}

	const FName SpineRootBone(TEXT("spine_01"));
	const FName ClavicleLBone(TEXT("clavicle_l"));
	const FName ClavicleRBone(TEXT("clavicle_r"));
	const FName HeadBone(TEXT("head"));
	const FName UpperArmRBone(TEXT("upperarm_r"));
	const FName LowerArmRBone(TEXT("lowerarm_r"));
	const FName HandRBone(TEXT("hand_r"));
	const FName UpperArmLBone(TEXT("upperarm_l"));
	const FName LowerArmLBone(TEXT("lowerarm_l"));
	const FName HandLBone(TEXT("hand_l"));

	/** Index of a bone in the compact pose, or an invalid index */
	FCompactPoseBoneIndex FindBone(const FBoneContainer& Bones, FName Name)
	{
		FBoneReference Reference(Name);
		Reference.Initialize(Bones);
		return Reference.GetCompactPoseIndex(Bones);
	}

	/**
	 *  Moves a two bone chain so its end reaches the target transform. The elbow keeps its plane, or turns toward
	 *  ElbowDirection (component space) by ElbowWeight, then toward the point ElbowTarget (component space) by
	 *  ElbowTargetWeight
	 */
	void SolveArm(FCSPose<FCompactPose>& Pose, FCompactPoseBoneIndex Upper, FCompactPoseBoneIndex Lower, FCompactPoseBoneIndex Hand, const FTransform& Target, const FVector& ElbowDirection = FVector::ZeroVector, float ElbowWeight = 0.0f, const FVector& ElbowTarget = FVector::ZeroVector, float ElbowTargetWeight = 0.0f)
	{
		FTransform UpperTransform = Pose.GetComponentSpaceTransform(Upper);
		FTransform LowerTransform = Pose.GetComponentSpaceTransform(Lower);
		FTransform HandTransform = Pose.GetComponentSpaceTransform(Hand);

		// the elbow stays on the side it already points to
		FVector JointTarget = LowerTransform.GetLocation() + (LowerTransform.GetLocation() - (UpperTransform.GetLocation() + HandTransform.GetLocation()) * 0.5f);

		// or turns toward the requested side, around the line from the shoulder to the hand
		if (ElbowWeight > 0.0f && !ElbowDirection.IsNearlyZero())
		{
			const FVector Middle = (UpperTransform.GetLocation() + Target.GetLocation()) * 0.5f;
			JointTarget = FMath::Lerp(JointTarget, Middle + ElbowDirection.GetSafeNormal() * 100.0f, ElbowWeight);
		}

		// or where an animation puts the elbow
		if (ElbowTargetWeight > 0.0f)
		{
			JointTarget = FMath::Lerp(JointTarget, ElbowTarget, ElbowTargetWeight);
		}

		// a hair of stretch, never visible, so the hand always reaches the weapon
		AnimationCore::SolveTwoBoneIK(UpperTransform, LowerTransform, HandTransform, JointTarget, Target.GetLocation(), true, 1.0, 1.03);
		HandTransform.SetRotation(Target.GetRotation());

		TArray<FBoneTransform, TInlineAllocator<3>> Transforms;
		Transforms.Emplace(Upper, UpperTransform);
		Transforms.Emplace(Lower, LowerTransform);
		Transforms.Emplace(Hand, HandTransform);
		Transforms.Sort(FCompareBoneTransformIndex());
		Pose.SafeSetCSBoneTransforms(Transforms);
	}
}

//~ Anim instance, game thread

FAnimInstanceProxy* UShooterFPArmsAnimInstance::CreateAnimInstanceProxy()
{
	return new FShooterFPArmsAnimInstanceProxy(this);
}

void UShooterFPArmsAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete static_cast<FShooterFPArmsAnimInstanceProxy*>(InProxy);
}

void UShooterFPArmsAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);

	Inputs = FShooterFPArmsInputs();

	const AShooterCharacter* Character = Cast<AShooterCharacter>(TryGetPawnOwner());
	const USkeletalMeshComponent* ArmsMesh = GetSkelMeshComponent();

	if (!Character || !ArmsMesh)
	{
		return;
	}

	const AShooterWeapon* Weapon = Character->GetCurrentWeapon();
	Inputs.AnimSet = Weapon ? Weapon->GetFirstPersonAnimSet() : nullptr;
	// Lot 24: a round by round reload plays no reload animation (the weapon leads the left hand), and a reload may play it
	// in a window of its time only (the feed cover of the machine gun opens before it and closes after it)
	Inputs.bIsReloading = Weapon && Weapon->IsReloading() && Weapon->UsesArmsReloadAnimation();
	Inputs.ReloadProgress = Weapon ? Weapon->GetArmsReloadProgress() : 0.0f;

	// Lot 24, cycle 28: a magazine changed by the third person clip, and where the magazine sits on the weapon
	ShooterFPArms::ReadReloadViewEnvironment();

	if (Weapon && Inputs.bIsReloading && !(Inputs.AnimSet && (Inputs.AnimSet->Reload || Inputs.AnimSet->ViewReload)))
	{
		Inputs.bThirdPersonReload = true;
		Inputs.ReloadHandBelow = ShooterFPArms::CVarReloadHandBelow.GetValueOnGameThread();
		Inputs.ReloadWellStart = ShooterFPArms::CVarReloadWellStart.GetValueOnGameThread();
		Inputs.ReloadWellRange = FMath::Max(ShooterFPArms::CVarReloadWellRange.GetValueOnGameThread(), 1.0f);
		Inputs.ReloadBelowMargin = ShooterFPArms::CVarReloadBelowMargin.GetValueOnGameThread();
		Inputs.bMagazineTrip = Weapon->IsMagazineTrip();
		Inputs.ReloadEndStart = ShooterFPArms::CVarReloadEndHold.GetValueOnGameThread();
		Inputs.ReloadShoulderKeep = FMath::Clamp(ShooterFPArms::CVarReloadShoulderKeep.GetValueOnGameThread(), 0.0f, 1.0f);
		FVector Well = Weapon->GetMagazineRestLocation();

		// the AK-47, the AKS-74 and the machine gun have no first person magazine: the well of the rifle from the weapon
		// hand stands for theirs (measured by the probe, C28_sh_off)
		if (Well.IsZero() && ArmsMesh->DoesSocketExist(FName("hand_r")))
		{
			Well = ArmsMesh->GetSocketTransform(FName("hand_r")).TransformPosition(ShooterFPArms::WellFromWeaponHand);
		}

		Inputs.MagazineWell = ArmsMesh->GetComponentTransform().InverseTransformPosition(Well);
		Inputs.bHasMagazineWell = true;

		if (const UCameraComponent* Camera = Character->GetFirstPersonCameraComponent())
		{
			const float FieldOfView = Camera->bEnableFirstPersonFieldOfView ? Camera->FirstPersonFieldOfView : Camera->FieldOfView;
			Inputs.ScreenBottomSlope = FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(FieldOfView, 30.0f, 120.0f) * 0.5f)) * 9.0f / 16.0f;
		}
	}

	// Lot 11: the actions of the weapon, for its view animations
	if (Weapon)
	{
		Inputs.bIsEquipping = Weapon->IsEquipping();
		Inputs.EquipProgress = Weapon->GetEquipProgress();
		Inputs.bIsHolstering = Weapon->IsHolstering();
		Inputs.HolsterProgress = Weapon->GetHolsterProgress();
		Inputs.bIsCycling = Weapon->IsCycling();
		Inputs.CycleProgress = Weapon->GetCycleProgress();
		Inputs.TimeSinceShot = Weapon->GetTimeSinceLastShot();
		Inputs.ShotCount = Weapon->GetShotCount();
		Inputs.bLastShotAimed = Weapon->WasLastShotAimed();

		// Lot 22: the offset of the left hand turns with the weapon; read here, applied on the worker thread
		const FVector HandOffset = Weapon->GetSupportHandOffset();

		if (!HandOffset.IsNearlyZero() && Weapon->GetFirstPersonMesh() && GetSkelMeshComponent())
		{
			Inputs.SupportHandOffset = GetSkelMeshComponent()->GetComponentTransform().InverseTransformVectorNoScale(
				Weapon->GetFirstPersonMesh()->GetComponentQuat().RotateVector(HandOffset));
		}
	}

	// movement, read only: speeds and rules stay with the movement component
	const FVector Velocity = Character->GetVelocity();
	const FRotator ViewRotation = Character->GetControlRotation();
	const FRotator ViewYaw(0.0f, ViewRotation.Yaw, 0.0f);
	const FVector LocalVelocity = ViewYaw.UnrotateVector(Velocity);

	Inputs.GroundSpeed = static_cast<float>(Velocity.Size2D());
	Inputs.Direction = Inputs.GroundSpeed > 1.0f ? FMath::RadiansToDegrees(FMath::Atan2(LocalVelocity.Y, LocalVelocity.X)) : 0.0f;
	Inputs.VerticalSpeed = static_cast<float>(Velocity.Z);

	if (const UShooterCharacterMovementComponent* Movement = Character->GetShooterMovement())
	{
		Inputs.bIsFalling = Movement->IsFalling();
		Inputs.SprintAlpha = Movement->GetSprintAlpha();
		Inputs.SlideAlpha = Movement->GetSlideAlpha();
		Inputs.bIsSliding = Movement->IsSliding();
	}

	Inputs.ViewDrop = Character->GetViewDrop();

	// step cadence of the character, at its speed
	if (const UStrikeForceFootstepComponent* Footsteps = Character->FindComponentByClass<UStrikeForceFootstepComponent>())
	{
		Inputs.bHasStepCadence = true;
		Inputs.StepRate = Footsteps->GetStepRate(Inputs.GroundSpeed);
		Inputs.SoundStepRate = Footsteps->GetSoundStepRate(Inputs.GroundSpeed);
	}

	if (const UShooterAimComponent* AimComponent = Character->FindComponentByClass<UShooterAimComponent>())
	{
		Inputs.AimAlpha = AimComponent->GetAimAlpha();
	}

	Inputs.bIsAiming = Character->IsAiming();

	// the sprint pose is defined in view space: the view, seen from the arms mesh
	Inputs.ViewRotation = ArmsMesh->GetComponentQuat().Inverse() * ViewRotation.Quaternion();

	// the eye, for the clearance of the support arm
	if (const UCameraComponent* Camera = Character->GetFirstPersonCameraComponent())
	{
		Inputs.EyeLocation = ArmsMesh->GetComponentTransform().InverseTransformPosition(Camera->GetComponentLocation());
		Inputs.bHasEye = true;
	}

	// Lot 11: the view without the weapon feel offsets (kick, sway, aim alignment), which move the whole arms mesh after this
	// animation. The view animations place the arms relative to this view: the offsets still show on screen
	{
		const UShooterWeaponFeelComponent* Feel = Character->FindComponentByClass<UShooterWeaponFeelComponent>();
		const bool bHasBase = Feel && Feel->HasBaseTransforms();
		const USceneComponent* ArmsParent = ArmsMesh->GetAttachParent();

		if (ArmsParent)
		{
			const FTransform ParentWorld = ArmsParent->GetSocketTransform(ArmsMesh->GetAttachSocketName());
			const FTransform ArmsBase = bHasBase ? Feel->GetArmsBaseRelative() : ArmsMesh->GetRelativeTransform();
			Inputs.BaseViewRotation = (ArmsBase * ParentWorld).GetRotation().Inverse() * ViewRotation.Quaternion();
		}
		else
		{
			Inputs.BaseViewRotation = Inputs.ViewRotation;
		}

		if (const UCameraComponent* Camera = Character->GetFirstPersonCameraComponent())
		{
			// the camera hangs from the head bone of the arms
			Inputs.CameraOffsetFromHead = (bHasBase ? Feel->GetCameraBaseRelative() : Camera->GetRelativeTransform()).GetLocation();
			Inputs.bHasCameraOffset = Camera->GetAttachParent() == ArmsMesh;
		}
	}

	// Lot 24, cycle 24: the arms Anim Blueprint of the weapon (ABP_FP_Weapon, from the template) points the weapon with its
	// Control Rig at the point its trace from the camera hits (Aim Target). Against a wall or a post that point is 30 cm in
	// front of the eyes, and the weapon held at the hip turned up and across the view to point at it: the machine gun
	// covered the middle of the screen in a film of R4 for 0.7 s, the rifle the same against any wall. The point is kept
	// at least ArmsAimMinDistance ahead of the camera, along the view, written before the Control Rig reads it (the
	// Blueprint and this instance run on the game thread, the graphs after them). SF_ARMS_AIMCLAMP=0: as before
	static const bool bAimClampOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_ARMS_AIMCLAMP")) == TEXT("0");
	UAnimInstance* MainInstance = ArmsMesh->GetAnimInstance();

	if (!bAimClampOff && MainInstance && MainInstance != this)
	{
		if (AimTargetClass != MainInstance->GetClass())
		{
			AimTargetClass = MainInstance->GetClass();
			AimTargetProperty = nullptr;
			AimPinProperty = nullptr;

			for (TFieldIterator<FStructProperty> It(AimTargetClass, EFieldIteratorFlags::ExcludeSuper); It; ++It)
			{
				if (It->Struct == TBaseStructure<FVector>::Get() && It->GetFName() == FName(TEXT("Aim Target")))
				{
					AimTargetProperty = *It;
				}
				else if (It->Struct == TBaseStructure<FTransform>::Get() && It->GetName().StartsWith(TEXT("__CustomProperty_Aim_")))
				{
					AimPinProperty = *It;
				}
			}
		}

		const UCameraComponent* AimCamera = Character->GetFirstPersonCameraComponent();

		if (AimTargetProperty && AimCamera)
		{
			FVector& AimTarget = *AimTargetProperty->ContainerPtrToValuePtr<FVector>(MainInstance);
			const FVector Eye = AimCamera->GetComponentLocation();
			const FVector Forward = AimCamera->GetForwardVector();
			const double Ahead = FVector::DotProduct(AimTarget - Eye, Forward);

			if (Ahead < ShooterFPArms::ArmsAimMinDistance)
			{
				AimTarget = Eye + Forward * ShooterFPArms::ArmsAimMinDistance;

				if (AimPinProperty)
				{
					AimPinProperty->ContainerPtrToValuePtr<FTransform>(MainInstance)->SetTranslation(AimTarget);
				}
			}

			// Lot 24, cycle 34: the Control Rig sees the point from the arms mesh as it is now, moved by the weapon feel offsets of
			// the frame before (sight alignment, kick, sway). While aiming that made a loop: the alignment turned the arms, the
			// rig turned the weapon toward the point it saw turned, the alignment turned the arms further, and each kick of a
			// burst added to it. The weapon of the pose went 35 to 101 degrees off its rest in a fight aimed for 14 s (rev36_6),
			// hidden by the alignment, and when the sights came down the machine gun stood upright at the right edge of the
			// screen, then leaned 45 degrees for half a second (film_towndom_n 23.5 s, the rifle in film_dock_n 22.2 s). The
			// point is now given where it would be seen from the arms at their base transform, the one the feel component
			// works from. SF_ARMS_AIMBASE=0: as before
			static const bool bAimBaseOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_ARMS_AIMBASE")) == TEXT("0");
			const UShooterWeaponFeelComponent* AimFeel = Character->FindComponentByClass<UShooterWeaponFeelComponent>();
			const USceneComponent* AimParent = ArmsMesh->GetAttachParent();

			if (!bAimBaseOff && AimFeel && AimFeel->HasBaseTransforms() && AimParent)
			{
				const FTransform ArmsBaseWorld = AimFeel->GetArmsBaseRelative() * AimParent->GetSocketTransform(ArmsMesh->GetAttachSocketName());
				AimTarget = ArmsMesh->GetComponentTransform().TransformPosition(ArmsBaseWorld.InverseTransformPosition(AimTarget));

				if (AimPinProperty)
				{
					AimPinProperty->ContainerPtrToValuePtr<FTransform>(MainInstance)->SetTranslation(AimTarget);
				}
			}
		}
	}

	// Lot 24, cycle 24, diagnosis (SF_LOG_ARMS_BP=1): the variables of the arms Anim Blueprint of the weapon, every half second
	static const bool bLogArmsBlueprint = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_LOG_ARMS_BP")) == TEXT("1");

	if (bLogArmsBlueprint && GetWorld() && GetWorld()->GetTimeSeconds() >= NextArmsBlueprintLog)
	{
		NextArmsBlueprintLog = GetWorld()->GetTimeSeconds() + 0.5;
		const UAnimInstance* Main = MainInstance;

		if (Main && Main != this)
		{
			FString Line;

			for (TFieldIterator<FProperty> It(Main->GetClass(), EFieldIteratorFlags::ExcludeSuper); It; ++It)
			{
				FString Value;
				It->ExportTextItem_Direct(Value, It->ContainerPtrToValuePtr<void>(Main), nullptr, nullptr, PPF_None);
				Line += FString::Printf(TEXT(" | %s (%s) = %s"), *It->GetName(), *It->GetCPPType(), *Value.Left(80));
			}

			const UCameraComponent* LogCamera = Character->GetFirstPersonCameraComponent();
			UE_LOG(LogTemp, Log, TEXT("ArmsBP %s camera %s%s"), *Main->GetClass()->GetName(), LogCamera ? *LogCamera->GetComponentLocation().ToString() : TEXT("-"), *Line);
		}
	}

	// the proxy copies the inputs before this function runs (PreUpdate): hand them over now, or the animation thread
	// would work one frame late. The reload of the arms must match the one of the weapon mesh, timed on this frame
	GetProxyOnGameThread<FShooterFPArmsAnimInstanceProxy>().Inputs = Inputs;
}

void UShooterFPArmsAnimInstance::NativePostEvaluateAnimation()
{
	Super::NativePostEvaluateAnimation();

	const FShooterFPArmsAnimInstanceProxy& Proxy = GetProxyOnGameThread<FShooterFPArmsAnimInstanceProxy>();
	ArmsState = Proxy.State;
	LocomotionWeight = Proxy.LastLocomotionWeight;
	SprintPoseAlpha = Proxy.SprintPose * Proxy.SprintPoseAimGate;
	ReloadWeight = Proxy.ReloadWeight;
	StepPhase = Proxy.StepPhase;
	SlidePoseAlpha = Proxy.SlidePose;
	bUsingViewAnimations = Proxy.bLastViewAnimated;
	ViewShoulderGap = Proxy.LastViewShoulderGap;
	ViewArmEyeDistance = Proxy.LastViewArmEyeDistance;
	ReloadEndValues = Proxy.LastReloadEnd;

	// steps of the step sound clock: the local player's footsteps (the clock runs with the arms cycle, at its own pace)
	FShooterFPArmsAnimInstanceProxy& MutableProxy = GetProxyOnGameThread<FShooterFPArmsAnimInstanceProxy>();

	if (MutableProxy.PendingSteps.Num() > 0)
	{
		const APawn* Pawn = TryGetPawnOwner();

		if (UStrikeForceFootstepComponent* Footsteps = Pawn ? Pawn->FindComponentByClass<UStrikeForceFootstepComponent>() : nullptr)
		{
			for (const EStrikeForceFoot Foot : MutableProxy.PendingSteps)
			{
				Footsteps->HandleFirstPersonStep(Foot);
			}
		}

		MutableProxy.PendingSteps.Reset();
	}
}

//~ Proxy, animation thread

void FShooterFPArmsAnimInstanceProxy::Initialize(UAnimInstance* InAnimInstance)
{
	FAnimInstanceProxy::Initialize(InAnimInstance);

	// found at the first evaluation: the engine registers the node after this
	InputPose = nullptr;
}

void FShooterFPArmsAnimInstanceProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);

	if (const UShooterFPArmsAnimInstance* Instance = Cast<UShooterFPArmsAnimInstance>(InAnimInstance))
	{
		Inputs = Instance->Inputs;
	}
}

void FShooterFPArmsAnimInstanceProxy::Update(float DeltaSeconds)
{
	FAnimInstanceProxy::Update(DeltaSeconds);

	if (DeltaSeconds <= 0.0f)
	{
		return;
	}

	// step cycle of the arms and step sound clock, even without an anim set: the steps of the player come from the clock.
	// On the ground and moving only: both hold still in the air, during a slide (the feet don't step) and standing still
	if (Inputs.bHasStepCadence && !Inputs.bIsFalling && !Inputs.bIsSliding && Inputs.StepRate > 0.0f)
	{
		StepPhase += Inputs.StepRate * DeltaSeconds;

		// step sounds, at their own cadence (Lot 10.1): quicker than the arms cycle, which keeps its pace
		const int32 Before = FMath::FloorToInt(SoundStepPhase);
		SoundStepPhase += Inputs.SoundStepRate * DeltaSeconds;
		const int32 After = FMath::FloorToInt(SoundStepPhase);

		// one step, even after a long frame
		if (After != Before)
		{
			PendingSteps.Add((After & 1) == 0 ? EStrikeForceFoot::Left : EStrikeForceFoot::Right);
		}

		// kept small, by an even number of steps so the feet stay the same
		if (StepPhase > 1000.0f)
		{
			StepPhase -= 1000.0f;
		}

		if (SoundStepPhase > 1000.0f)
		{
			SoundStepPhase -= 1000.0f;
		}
	}

	if (!Inputs.AnimSet)
	{
		return;
	}

	UpdateStateMachine(DeltaSeconds);
	UpdateLocomotion(DeltaSeconds);

	// sprint pose: a spring following the eased sprint blend, so the weapon swings into place and settles
	const UShooterFPAnimSet& Set = *Inputs.AnimSet;
	const float Target = ShooterFPArms::SmootherStep(Inputs.SprintAlpha);
	float Remaining = FMath::Min(DeltaSeconds, 0.1f);

	while (Remaining > 0.0f)
	{
		const float Step = FMath::Min(Remaining, ShooterFPArms::MaxSpringStep);
		Remaining -= Step;

		SprintPoseVelocity += (Set.SprintPoseStiffness * (Target - SprintPose) - Set.SprintPoseDamping * SprintPoseVelocity) * Step;
		SprintPose += SprintPoseVelocity * Step;
	}

	SprintPose = FMath::Clamp(SprintPose, -0.2f, 1.2f);

	// slide pose: the same kind of spring, quicker, following the slide blend
	const float SlideTarget = ShooterFPArms::SmootherStep(Inputs.SlideAlpha);
	Remaining = FMath::Min(DeltaSeconds, 0.1f);

	while (Remaining > 0.0f)
	{
		const float Step = FMath::Min(Remaining, ShooterFPArms::MaxSpringStep);
		Remaining -= Step;

		SlidePoseVelocity += (Set.SlidePoseStiffness * (SlideTarget - SlidePose) - Set.SlidePoseDamping * SlidePoseVelocity) * Step;
		SlidePose += SlidePoseVelocity * Step;
	}

	SlidePose = FMath::Clamp(SlidePose, -0.2f, 1.2f);
	SlideAnimationTime = Inputs.bIsSliding ? SlideAnimationTime + DeltaSeconds : 0.0f;

	// aiming clears the pose at once: the arms Blueprint aims the weapon at the aim point, from the combat position
	SprintPoseAimGate = FMath::FInterpConstantTo(SprintPoseAimGate, Inputs.bIsAiming ? 0.0f : 1.0f, DeltaSeconds, 1.0f / Set.SprintPoseAimClearTime);

	// first person reload: at the pace of the weapon's reload. Fades in at its start; when it ends or is interrupted
	// (sprint, weapon switch) it fades out on the last pose played. Its last frame is the hold: a full reload ends unseen
	if (Set.Reload != ReloadAnimation)
	{
		ReloadAnimation = Set.Reload;
		ReloadWeight = 0.0f;
		ReloadTime = 0.0f;
	}

	if (ReloadAnimation && Inputs.bIsReloading)
	{
		ReloadTime = Inputs.ReloadProgress * ReloadAnimation->GetPlayLength();
		ReloadWeight = FMath::Min(1.0f, ReloadWeight + DeltaSeconds / Set.ReloadBlendTime);
	}
	else
	{
		ReloadWeight = FMath::Max(0.0f, ReloadWeight - DeltaSeconds / Set.ReloadBlendTime);
	}

	// Lot 24, cycle 31: the shoulders of a third person reload clip, kept at once (the clip starts on the hold), let go
	// while its montage fades out (see CVarReloadShoulderKeep)
	// Lot 24, cycle 44: the weight comes in over 0.12 s instead of at once. On the first picture of a reload begun aiming
	// the reload pose and the clip have no weight yet, the shoulders of the aiming pose were moved 33 to 74 cm to their
	// place at the hip and dragged the weapon hand: the rifle 26 cm behind the eye instead of 11 cm in front of it
	// (C43b_dockdom_a 202.99 s, C43b_towndom 135.90 s, film_dock_ab 153.20 s). With 0.12 s the first picture moves them
	// 9 to 10 cm (probes C43_rfirst_now and C43_rfirst_ramp), the rest of the reload is the same within 0.3 cm.
	// SF_ARMS_KEEPRAMP=<seconds> another time, 0 at once as before
	static const float KeepRamp = []()
	{
		const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_ARMS_KEEPRAMP"));
		return Value.IsEmpty() ? 0.12f : FMath::Max(0.0f, FCString::Atof(*Value));
	}();
	ShoulderKeepWeight = (Inputs.bThirdPersonReload && Inputs.ReloadShoulderKeep > 0.0f)
		? (KeepRamp > 0.0f ? FMath::Min(Inputs.ReloadShoulderKeep, ShoulderKeepWeight + DeltaSeconds / KeepRamp) : Inputs.ReloadShoulderKeep)
		: FMath::Max(0.0f, ShoulderKeepWeight - DeltaSeconds / ShooterFPArms::ShoulderKeepReleaseTime);

	// Lot 24, cycle 32: and learned at the hip only, settled. Learned while aiming, the arms moved to bring the sight to the
	// eye and pushed back by the recoil of a burst, they were kept there when the magazine ran dry through the sight: the
	// weapon arm could not reach the weapon hand of the clip and the machine gun came 10 to 20 cm from the eye, moving with
	// the clip, its open top cover across the screen (reviews rev25b and rev28). Smoothed like the rest of the weapon in the
	// view, so a kick of the hip fire does not stay in it. SF_ARMS_SHOULDERLEARN=1: every frame, as before
	static const bool bShoulderLearnAlways = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_ARMS_SHOULDERLEARN")) == TEXT("1");
	ShoulderLearnAlpha = bShoulderLearnAlways ? 1.0f
		: (Inputs.AimAlpha <= 0.02f && Inputs.SprintAlpha <= 0.05f) ? FMath::Clamp(DeltaSeconds * 8.0f, 0.0f, 1.0f) : 0.0f;

	// Lot 11: complete first person animations of the weapon
	if (Set.HasViewAnimations())
	{
		UpdateViewAnimations(DeltaSeconds);
	}
}

void FShooterFPArmsAnimInstanceProxy::UpdateViewAnimations(float DeltaSeconds)
{
	const UShooterFPAnimSet& Set = *Inputs.AnimSet;

	// a new weapon: its animations start from the beginning, without replaying a shot fired before
	if (ViewSet != &Set)
	{
		ViewSet = &Set;
		ViewIdleTime = ViewWalkTime = ViewSprintTime = 0.0f;
		ViewSpeed = Inputs.GroundSpeed;
		ViewMoveWeight = FMath::Clamp(ViewSpeed / Set.ViewWalkSpeed, 0.0f, 1.0f);
		ViewShotCount = Inputs.ShotCount;
		bViewShotAimed = Inputs.bLastShotAimed;
		ViewPreviousShotAge = 1000.0f;
		ViewShotCrossfade = 1.0f;
		ViewReloadWeight = ViewCycleWeight = 0.0f;
		ViewPreviousAimAlpha = Inputs.AimAlpha;
		bViewWasFalling = Inputs.bIsFalling;
		ViewLandAge = 1000.0f;
	}

	// locomotion: the walk follows the ground speed, frozen in the air (the jump motion takes over)
	if (!Inputs.bIsFalling)
	{
		ViewSpeed = FMath::FInterpTo(ViewSpeed, Inputs.bIsSliding ? 0.0f : Inputs.GroundSpeed, DeltaSeconds, Set.SpeedSmoothing);
	}

	ViewMoveWeight = FMath::Clamp(ViewSpeed / Set.ViewWalkSpeed, 0.0f, 1.0f);
	ViewIdleTime += DeltaSeconds;

	if (!Inputs.bIsFalling)
	{
		ViewWalkTime += DeltaSeconds * FMath::Clamp(ViewSpeed / Set.ViewWalkSpeed, 0.6f, 1.5f);
		ViewSprintTime += DeltaSeconds * FMath::Clamp(ViewSpeed / Set.ViewSprintSpeed, 0.6f, 1.3f);
	}

	// aim direction, for the transition animations
	if (Inputs.AimAlpha > ViewPreviousAimAlpha + UE_KINDA_SMALL_NUMBER)
	{
		bViewAimRising = true;
	}
	else if (Inputs.AimAlpha < ViewPreviousAimAlpha - UE_KINDA_SMALL_NUMBER)
	{
		bViewAimRising = false;
	}

	ViewPreviousAimAlpha = Inputs.AimAlpha;

	// a new shot: the previous one fades out as the new one starts (automatic fire)
	if (Inputs.ShotCount != ViewShotCount)
	{
		if (ViewShotCount != INDEX_NONE)
		{
			ViewPreviousShotAge = ViewShotAge;
			bViewPreviousShotAimed = bViewShotAimed;
			ViewShotCrossfade = 0.0f;
		}

		ViewShotCount = Inputs.ShotCount;
		bViewShotAimed = Inputs.bLastShotAimed;
	}

	ViewPreviousShotAge += DeltaSeconds;
	ViewShotCrossfade = FMath::Min(1.0f, ViewShotCrossfade + DeltaSeconds / Set.ViewFireBlendTime);
	ViewShotAge = Inputs.TimeSinceShot;

	// reload and bolt cycle, at the pace of the weapon. Interrupted, they fade out on their last pose
	if (Set.ViewReload && Inputs.bIsReloading)
	{
		ViewReloadTime = Inputs.ReloadProgress * Set.ViewReload->GetPlayLength();
		ViewReloadWeight = FMath::Min(1.0f, ViewReloadWeight + DeltaSeconds / Set.ViewActionBlendTime);
	}
	else
	{
		ViewReloadWeight = FMath::Max(0.0f, ViewReloadWeight - DeltaSeconds / Set.ViewActionBlendTime);
	}

	if ((Set.ViewCycle || Set.ViewAimCycle) && Inputs.bIsCycling)
	{
		ViewCycleProgress = Inputs.CycleProgress;
		ViewCycleWeight = FMath::Min(1.0f, ViewCycleWeight + DeltaSeconds / Set.ViewActionBlendTime);
	}
	else
	{
		ViewCycleWeight = FMath::Max(0.0f, ViewCycleWeight - DeltaSeconds / Set.ViewActionBlendTime);
	}

	// landing
	if (bViewWasFalling && !Inputs.bIsFalling)
	{
		ViewLandAge = 0.0f;
	}

	bViewWasFalling = Inputs.bIsFalling;
	ViewLandAge += DeltaSeconds;
}

void FShooterFPArmsAnimInstanceProxy::UpdateStateMachine(float DeltaSeconds)
{
	const UShooterFPAnimSet& Set = *Inputs.AnimSet;
	const float JumpStartLength = Set.JumpStart ? Set.JumpStart->GetPlayLength() : 0.0f;
	const float LandLength = Set.Land ? Set.Land->GetPlayLength() / Set.LandPlayRate : 0.0f;

	StateTime += DeltaSeconds;

	auto EnterState = [this](EShooterFPArmsState NewState)
	{
		State = NewState;
		StateTime = 0.0f;
	};

	auto LeaveGround = [this, &EnterState]()
	{
		MaxFallSpeed = 0.0f;
		InAirTime = 0.0f;
		EnterState(Inputs.VerticalSpeed > ShooterFPArms::JumpSpeedThreshold ? EShooterFPArmsState::JumpStart : EShooterFPArmsState::InAir);
	};

	auto TouchDown = [this, &Set, &EnterState]()
	{
		// a small step or drop gives a light landing, a high fall the full one
		LandingStrength = FMath::Clamp(MaxFallSpeed / Set.FullLandingSpeed, 0.15f, 1.0f);
		EnterState(EShooterFPArmsState::Landing);
	};

	if (Inputs.bIsFalling)
	{
		MaxFallSpeed = FMath::Max(MaxFallSpeed, -Inputs.VerticalSpeed);
		InAirTime += DeltaSeconds;
	}

	switch (State)
	{
	case EShooterFPArmsState::Grounded:
		if (Inputs.bIsFalling)
		{
			LeaveGround();
		}
		break;

	case EShooterFPArmsState::JumpStart:
		if (!Inputs.bIsFalling)
		{
			TouchDown();
		}
		else if (StateTime >= JumpStartLength)
		{
			EnterState(EShooterFPArmsState::InAir);
		}
		break;

	case EShooterFPArmsState::InAir:
		if (!Inputs.bIsFalling)
		{
			TouchDown();
		}
		break;

	case EShooterFPArmsState::Landing:
		if (Inputs.bIsFalling)
		{
			LeaveGround();
		}
		else if (StateTime >= LandLength)
		{
			EnterState(EShooterFPArmsState::Grounded);
		}
		break;
	}

	// the air animations blend in and out, they never cut
	const bool bAirborne = (State == EShooterFPArmsState::JumpStart || State == EShooterFPArmsState::InAir);
	AirAlpha = FMath::FInterpConstantTo(AirAlpha, bAirborne ? 1.0f : 0.0f, DeltaSeconds, 1.0f / Set.AirBlendTime);
}

void FShooterFPArmsAnimInstanceProxy::UpdateLocomotion(float DeltaSeconds)
{
	const UShooterFPAnimSet& Set = *Inputs.AnimSet;
	const UBlendSpace* BlendSpace = Set.Locomotion;

	if (!BlendSpace)
	{
		return;
	}

	// in the air, the strides freeze where they were: the jump animations take over
	if (!Inputs.bIsFalling)
	{
		SmoothedSpeed = FMath::FInterpTo(SmoothedSpeed, Inputs.GroundSpeed, DeltaSeconds, Set.SpeedSmoothing);
	}

	// direction: shortest way around, and only while moving
	if (Inputs.GroundSpeed > 20.0f)
	{
		const float Delta = FMath::FindDeltaAngleDegrees(SmoothedDirection, Inputs.Direction);
		SmoothedDirection = FRotator::NormalizeAxis(SmoothedDirection + Delta * FMath::Clamp(DeltaSeconds * Set.DirectionSmoothing, 0.0f, 1.0f));
	}

	const FVector BlendInput(SmoothedDirection, FMath::Min(SmoothedSpeed, Set.LocomotionMaxSpeed), 0.0f);
	BlendSpace->UpdateBlendSamples(BlendInput, DeltaSeconds, LocomotionSamples, LocomotionTriangulationIndex);

	// each animation keeps running at the pace of its own speed, so the steps match the ground speed
	const TArray<FBlendSample>& Samples = BlendSpace->GetBlendSamples();

	if (SampleTimesOwner != BlendSpace || SampleTimes.Num() != Samples.Num())
	{
		SampleTimes.Init(0.0f, Samples.Num());
		SampleTimesOwner = BlendSpace;

		// foot plants of each animation: its Footstep notifies, which must alternate feet (an even number of them)
		StepTimelines.Reset();
		StepTimelines.SetNum(Samples.Num());

		for (int32 Index = 0; Index < Samples.Num(); ++Index)
		{
			const UAnimSequence* Animation = Samples[Index].Animation;
			FStepTimeline& Timeline = StepTimelines[Index];

			if (!Animation || Samples[Index].SampleValue.Y <= 1.0f)
			{
				continue;
			}

			TArray<TPair<float, EStrikeForceFoot>> Plants;

			for (const FAnimNotifyEvent& Event : Animation->Notifies)
			{
				if (const UAnimNotify_StrikeForceFootstep* Step = Cast<UAnimNotify_StrikeForceFootstep>(Event.Notify))
				{
					Plants.Emplace(Event.GetTriggerTime(), Step->Foot);
				}
			}

			Plants.Sort([](const TPair<float, EStrikeForceFoot>& A, const TPair<float, EStrikeForceFoot>& B) { return A.Key < B.Key; });

			bool bAlternate = Plants.Num() >= 2 && Plants.Num() % 2 == 0;

			for (int32 Plant = 1; Plant < Plants.Num() && bAlternate; ++Plant)
			{
				bAlternate = Plants[Plant].Value != Plants[Plant - 1].Value;
			}

			if (bAlternate)
			{
				for (const TPair<float, EStrikeForceFoot>& Plant : Plants)
				{
					Timeline.Times.Add(Plant.Key);
				}

				Timeline.Length = Animation->GetPlayLength();
				Timeline.bLeftFirst = Plants[0].Value == EStrikeForceFoot::Left;
				Timeline.bValid = Timeline.Length > 0.0f;
			}
		}
	}

	// footsteps without a cadence (no footstep component): the moving animation that weighs the most gives the steps
	int32 StepSample = INDEX_NONE;
	float StepSampleWeight = 0.0f;

	for (const FBlendSampleData& Data : LocomotionSamples)
	{
		if (Samples.IsValidIndex(Data.SampleDataIndex) && Samples[Data.SampleDataIndex].SampleValue.Y > 1.0f && Data.TotalWeight > StepSampleWeight)
		{
			StepSample = Data.SampleDataIndex;
			StepSampleWeight = Data.TotalWeight;
		}
	}

	for (int32 Index = 0; Index < Samples.Num(); ++Index)
	{
		const UAnimSequence* Animation = Samples[Index].Animation;
		const float Length = Animation ? Animation->GetPlayLength() : 0.0f;

		if (Length <= 0.0f)
		{
			continue;
		}

		// samples at speed 0 (idle) play at their own pace. The others follow the step cycle, or else the ground speed
		const float SampleSpeed = static_cast<float>(Samples[Index].SampleValue.Y);

		if (SampleSpeed > 1.0f && Inputs.bHasStepCadence && StepTimelines.IsValidIndex(Index) && StepTimelines[Index].bValid)
		{
			SampleTimes[Index] = StepTimelines[Index].TimeAtPhase(StepPhase);
			continue;
		}
		const float Rate = SampleSpeed > 1.0f ? FMath::Clamp(SmoothedSpeed / SampleSpeed, 0.5f, 2.0f) : 1.0f;

		const float Previous = SampleTimes[Index];
		const float Advance = DeltaSeconds * Rate * Samples[Index].RateScale;
		SampleTimes[Index] = FMath::Fmod(Previous + Advance, Length);

		if (Inputs.bHasStepCadence || Index != StepSample || Inputs.bIsFalling || Advance <= 0.0f)
		{
			continue;
		}

		for (const FAnimNotifyEvent& Event : Animation->Notifies)
		{
			const UAnimNotify_StrikeForceFootstep* Step = Cast<UAnimNotify_StrikeForceFootstep>(Event.Notify);

			if (!Step)
			{
				continue;
			}

			// crossed this update, the loop wrapping included
			const float Trigger = Event.GetTriggerTime();
			const bool bCrossed = (Previous + Advance < Length) ? (Trigger > Previous && Trigger <= Previous + Advance)
				: (Trigger > Previous || Trigger <= Previous + Advance - Length);

			if (bCrossed)
			{
				PendingSteps.Add(Step->Foot);
			}
		}
	}
}

float FShooterFPArmsAnimInstanceProxy::FStepTimeline::TimeAtPhase(float Phase) const
{
	const int32 Count = Times.Num();

	if (!bValid || Count == 0)
	{
		return 0.0f;
	}

	// step k of the cycle (left foot when even) is the plant J of this animation, its foot matching
	const int32 Step = FMath::FloorToInt(Phase);
	const float Fraction = Phase - static_cast<float>(Step);
	int32 Plant = (Step + (bLeftFirst ? 0 : 1)) % Count;

	if (Plant < 0)
	{
		Plant += Count;
	}

	const float From = Times[Plant];
	const float To = (Plant + 1 < Count) ? Times[Plant + 1] : Times[0] + Length;

	return FMath::Fmod(From + Fraction * (To - From), Length);
}

void FShooterFPArmsAnimInstanceProxy::CacheUpperBodyMask(const FBoneContainer& Bones)
{
	if (UpperBodyMaskSerial == Bones.GetSerialNumber() && UpperBodyMask.Num() == Bones.GetCompactPoseNumBones())
	{
		return;
	}

	UpperBodyMaskSerial = Bones.GetSerialNumber();

	const int32 NumBones = Bones.GetCompactPoseNumBones();
	UpperBodyMask.Init(false, NumBones);
	TorsoMask.Init(false, NumBones);
	UpperBodyBones.Reset();
	ReloadDetailBones.Reset();
	ReloadDetailLeft.Reset();

	TArray<bool> ArmBranch;
	ArmBranch.Init(false, NumBones);

	const FReferenceSkeleton& RefSkeleton = Bones.GetReferenceSkeleton();

	// compact poses list the parents before their children: the list stays sorted
	for (int32 Index = 0; Index < NumBones; ++Index)
	{
		const FCompactPoseBoneIndex BoneIndex(Index);
		const FName Name = RefSkeleton.GetBoneName(Bones.MakeMeshPoseIndex(BoneIndex).GetInt());
		const FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(BoneIndex);

		UpperBodyMask[Index] = (Name == ShooterFPArms::SpineRootBone) || (Parent.IsValid() && UpperBodyMask[Parent.GetInt()]);
		ArmBranch[Index] = (Name == ShooterFPArms::ClavicleLBone || Name == ShooterFPArms::ClavicleRBone) || (Parent.IsValid() && ArmBranch[Parent.GetInt()]);
		TorsoMask[Index] = UpperBodyMask[Index] && !ArmBranch[Index];

		if (UpperBodyMask[Index])
		{
			UpperBodyBones.Add(BoneIndex);
		}

		// fingers and twist bones of the arms
		const FString NameString = Name.ToString();
		static const TCHAR* DetailParts[] = { TEXT("index_"), TEXT("middle_"), TEXT("ring_"), TEXT("pinky_"), TEXT("thumb_"), TEXT("twist_") };

		for (const TCHAR* Part : DetailParts)
		{
			if (ArmBranch[Index] && NameString.Contains(Part))
			{
				ReloadDetailBones.Add(BoneIndex);
				ReloadDetailLeft.Add(NameString.EndsWith(TEXT("_l")) && !NameString.Contains(TEXT("twist_")));
				break;
			}
		}
	}
}

void FShooterFPArmsAnimInstanceProxy::SamplePose(const UAnimSequence* Sequence, float Time, FCompactPose& OutPose, FBlendedCurve& OutCurve, UE::Anim::FStackAttributeContainer& OutAttributes) const
{
	FAnimationPoseData PoseData(OutPose, OutCurve, OutAttributes);
	Sequence->GetAnimationPose(PoseData, FAnimExtractContext(static_cast<double>(FMath::Clamp(Time, 0.0f, Sequence->GetPlayLength())), false));
}

bool FShooterFPArmsAnimInstanceProxy::SampleAdditive(const UAnimSequence* Sequence, float Time, bool bLooping, FCompactPose& OutPose, FBlendedCurve& OutCurve, UE::Anim::FStackAttributeContainer& OutAttributes) const
{
	if (!Sequence || !Sequence->IsValidAdditive())
	{
		return false;
	}

	const float Length = Sequence->GetPlayLength();
	const float SampleTime = bLooping && Length > 0.0f ? FMath::Fmod(Time, Length) : FMath::Clamp(Time, 0.0f, Length);

	FAnimationPoseData PoseData(OutPose, OutCurve, OutAttributes);
	Sequence->GetAnimationPose(PoseData, FAnimExtractContext(static_cast<double>(SampleTime), false, {}, bLooping));
	return true;
}

bool FShooterFPArmsAnimInstanceProxy::Evaluate(FPoseContext& Output)
{
	// the pose of the arms Anim Blueprint: weapon hold, Control Rig, reload and fire montages.
	// Without an input pose node (this native class used directly), let the graph evaluate: nothing to layer on
	if (!InputPose)
	{
		if (UAnimInstance* Instance = Cast<UAnimInstance>(GetAnimInstanceObject()))
		{
			InputPose = Instance->GetLinkedInputPoseNode();
		}

		if (!InputPose)
		{
			return false;
		}
	}

	if (!InputPose->bIsCachedInputPoseInitialized)
	{
		Output.ResetToRefPose();
		return true;
	}

	Output.Pose.CopyBonesFrom(InputPose->CachedInputPose);
	Output.Curve.CopyFrom(InputPose->CachedInputCurve);
	Output.CustomAttributes.CopyFrom(InputPose->CachedAttributes);

	const UShooterFPAnimSet* Set = Inputs.AnimSet;
	bLastViewAnimated = false;

	if (!Set)
	{
		return true;
	}

	// Lot 11: complete first person animations of the weapon, relative to the camera
	if (Set->HasViewAnimations())
	{
		bLastViewAnimated = EvaluateViewAnimations(Output);
		return true;
	}

	using namespace ShooterFPArms;

	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	CacheUpperBodyMask(Bones);

	const FCompactPoseBoneIndex HeadIndex = FindBone(Bones, HeadBone);
	const FCompactPoseBoneIndex UpperArmRIndex = FindBone(Bones, UpperArmRBone);
	const FCompactPoseBoneIndex LowerArmRIndex = FindBone(Bones, LowerArmRBone);
	const FCompactPoseBoneIndex HandRIndex = FindBone(Bones, HandRBone);
	const FCompactPoseBoneIndex UpperArmLIndex = FindBone(Bones, UpperArmLBone);
	const FCompactPoseBoneIndex LowerArmLIndex = FindBone(Bones, LowerArmLBone);
	const FCompactPoseBoneIndex HandLIndex = FindBone(Bones, HandLBone);

	const bool bHasBones = HeadIndex.IsValid() && UpperArmRIndex.IsValid() && LowerArmRIndex.IsValid() && HandRIndex.IsValid() && UpperArmLIndex.IsValid() && LowerArmLIndex.IsValid() && HandLIndex.IsValid();

	if (!bHasBones)
	{
		return true;
	}

	// where the arms Blueprint put the head (camera) and the hands
	FTransform HeadBefore, HandRBefore, HandLBefore;
	{
		FCSPose<FCompactPose> Before;
		Before.InitPose(Output.Pose);
		HeadBefore = Before.GetComponentSpaceTransform(HeadIndex);
		HandRBefore = Before.GetComponentSpaceTransform(HandRIndex);
		HandLBefore = Before.GetComponentSpaceTransform(HandLIndex);
	}

	// one additive animation on the upper body: the bones out of the mask stay as they are, the torso keeps a share
	const float TorsoWeight = Set->TorsoWeight;

	auto Accumulate = [this, &Output, &Bones, TorsoWeight](FCompactPose& Additive, FBlendedCurve& AdditiveCurve, UE::Anim::FStackAttributeContainer& AdditiveAttributes, float Weight, EAdditiveAnimationType Type)
	{
		if (Weight <= UE_KINDA_SMALL_NUMBER)
		{
			return;
		}

		for (const FCompactPoseBoneIndex BoneIndex : Additive.ForEachBoneIndex())
		{
			const int32 Index = BoneIndex.GetInt();
			FTransform& Delta = Additive[BoneIndex];

			if (!UpperBodyMask.IsValidIndex(Index) || !UpperBodyMask[Index])
			{
				Delta.SetIdentityZeroScale();
			}
			else if (TorsoMask[Index])
			{
				// additive transforms: identity rotation, zero translation and zero scale mean no change
				Delta.SetRotation(FQuat::Slerp(FQuat::Identity, Delta.GetRotation(), TorsoWeight));
				Delta.SetTranslation(Delta.GetTranslation() * TorsoWeight);
				Delta.SetScale3D(Delta.GetScale3D() * TorsoWeight);
			}
		}

		// the curves of the third person animations (foot IK...) mean nothing here
		AdditiveCurve.InitFrom(Bones);

		FAnimationPoseData BaseData(Output);
		const FAnimationPoseData AdditiveData(Additive, AdditiveCurve, AdditiveAttributes);
		FAnimationRuntime::AccumulateAdditivePose(BaseData, AdditiveData, Weight, Type);
	};

	auto MakeScratch = [&Bones](FCompactPose& Pose, FBlendedCurve& Curve)
	{
		Pose.SetBoneContainer(&Bones);
		Curve.InitFrom(Bones);
	};

	// locomotion: idle, walk, run, at the pace of the ground speed. The weight eases off as the speed grows
	const float Speed = FMath::Min(SmoothedSpeed, Set->LocomotionMaxSpeed);
	float Locomotion = (Speed <= Set->WalkSpeed)
		? FMath::Lerp(Set->IdleWeight, Set->WalkWeight, Speed / Set->WalkSpeed)
		: FMath::Lerp(Set->WalkWeight, Set->RunWeight, FMath::Clamp((Speed - Set->WalkSpeed) / FMath::Max(Set->LocomotionMaxSpeed - Set->WalkSpeed, 1.0f), 0.0f, 1.0f));

	Locomotion = FMath::Lerp(Locomotion, Set->AimLocomotionWeight, Inputs.AimAlpha);
	Locomotion = FMath::Lerp(Locomotion, Set->SprintLocomotionWeight, SmootherStep(Inputs.SprintAlpha));
	Locomotion *= (1.0f - AirAlpha) * (1.0f - SmootherStep(Inputs.SlideAlpha));
	LastLocomotionWeight = Locomotion;

	if (Set->Locomotion && LocomotionSamples.Num() > 0 && Locomotion > 0.0f)
	{
		for (FBlendSampleData& Sample : LocomotionSamples)
		{
			if (SampleTimes.IsValidIndex(Sample.SampleDataIndex))
			{
				Sample.Time = SampleTimes[Sample.SampleDataIndex];
				Sample.PreviousTime = Sample.Time;
			}
		}

		FCompactPose Additive;
		FBlendedCurve AdditiveCurve;
		UE::Anim::FStackAttributeContainer AdditiveAttributes;
		MakeScratch(Additive, AdditiveCurve);

		FAnimationPoseData AdditiveData(Additive, AdditiveCurve, AdditiveAttributes);
		TArray<FBlendSampleData> Samples = LocomotionSamples;
		Set->Locomotion->GetAnimationPose(Samples, FAnimExtractContext(0.0, false, {}, true), AdditiveData);

		const UAnimSequence* FirstAnimation = Set->Locomotion->GetBlendSamples().Num() > 0 ? Set->Locomotion->GetBlendSamples()[0].Animation.Get() : nullptr;
		const EAdditiveAnimationType Type = FirstAnimation ? FirstAnimation->GetAdditiveAnimType() : AAT_RotationOffsetMeshSpace;

		Accumulate(Additive, AdditiveCurve, AdditiveAttributes, Locomotion, Type);
	}

	// jump: take off crossfading into the in air loop
	if (AirAlpha > 0.0f)
	{
		const float StartLength = Set->JumpStart ? Set->JumpStart->GetPlayLength() : 0.0f;
		const float StartShare = (State == EShooterFPArmsState::JumpStart && StartLength > 0.0f) ? 1.0f - SmootherStep(StateTime / StartLength) : 0.0f;
		const float AirWeight = AirAlpha * Set->AirWeight;

		FCompactPose Additive;
		FBlendedCurve AdditiveCurve;
		UE::Anim::FStackAttributeContainer AdditiveAttributes;

		MakeScratch(Additive, AdditiveCurve);
		if (StartShare > 0.0f && SampleAdditive(Set->JumpStart, StateTime, false, Additive, AdditiveCurve, AdditiveAttributes))
		{
			Accumulate(Additive, AdditiveCurve, AdditiveAttributes, AirWeight * StartShare, Set->JumpStart->GetAdditiveAnimType());
		}

		MakeScratch(Additive, AdditiveCurve);
		if (SampleAdditive(Set->AirLoop, InAirTime, true, Additive, AdditiveCurve, AdditiveAttributes))
		{
			Accumulate(Additive, AdditiveCurve, AdditiveAttributes, AirWeight * (1.0f - StartShare), Set->AirLoop->GetAdditiveAnimType());
		}
	}

	// optional slide animation, looped while sliding
	if (Set->SlideAnimation && Inputs.SlideAlpha > 0.0f)
	{
		FCompactPose Additive;
		FBlendedCurve AdditiveCurve;
		UE::Anim::FStackAttributeContainer AdditiveAttributes;
		MakeScratch(Additive, AdditiveCurve);

		if (SampleAdditive(Set->SlideAnimation, SlideAnimationTime, true, Additive, AdditiveCurve, AdditiveAttributes))
		{
			Accumulate(Additive, AdditiveCurve, AdditiveAttributes, SmootherStep(Inputs.SlideAlpha) * Set->SlideAnimationWeight, Set->SlideAnimation->GetAdditiveAnimType());
		}
	}

	// landing: a quick impact, faded out before its end so it hands over to the locomotion
	if (State == EShooterFPArmsState::Landing && Set->Land)
	{
		const float Length = FMath::Max(Set->Land->GetPlayLength() / Set->LandPlayRate, UE_KINDA_SMALL_NUMBER);
		const float FadeIn = FMath::Clamp(StateTime / LandFadeInTime, 0.0f, 1.0f);
		const float FadeOut = FMath::Clamp((Length - StateTime) / (Length * LandFadeOutShare), 0.0f, 1.0f);
		const float Weight = LandingStrength * Set->LandWeight * SmootherStep(FadeIn) * SmootherStep(FadeOut);

		FCompactPose Additive;
		FBlendedCurve AdditiveCurve;
		UE::Anim::FStackAttributeContainer AdditiveAttributes;
		MakeScratch(Additive, AdditiveCurve);

		if (SampleAdditive(Set->Land, StateTime * Set->LandPlayRate, false, Additive, AdditiveCurve, AdditiveAttributes))
		{
			Accumulate(Additive, AdditiveCurve, AdditiveAttributes, Weight, Set->Land->GetAdditiveAnimType());
		}
	}

	// component space: camera, sprint pose and hands
	FCSPose<FCompactPose> Pose;
	Pose.InitPose(Output.Pose);

	// the eyes lead. The head carries the camera: the whole upper body is moved rigidly so the head goes back where the
	// arms Blueprint put it. The arms keep their motion relative to the head, as the motion capture recorded it:
	// the twist of the torso at each stride turns the head with it, and doesn't swing the weapon in the view
	{
		const FTransform HeadAfter = Pose.GetComponentSpaceTransform(HeadIndex);
		FTransform Correction = HeadAfter.Inverse() * HeadBefore;

		if (Set->CameraFollow > 0.0f)
		{
			Correction.Blend(Correction, FTransform::Identity, Set->CameraFollow);
		}

		// the view goes down (slide, low ceiling) with the arms: mesh space, Z up
		if (Inputs.ViewDrop > 0.0f)
		{
			Correction.AddToTranslation(FVector(0.0f, 0.0f, -Inputs.ViewDrop));
		}

		TArray<FBoneTransform> Transforms;
		Transforms.Reserve(UpperBodyBones.Num());

		for (const FCompactPoseBoneIndex BoneIndex : UpperBodyBones)
		{
			Transforms.Emplace(BoneIndex, Pose.GetComponentSpaceTransform(BoneIndex) * Correction);
		}

		Pose.SafeSetCSBoneTransforms(Transforms);
	}

	// Lot 24, cycle 31: the shoulders in the view, learned while no reload plays, kept there during a reload played by
	// the third person clip (see CVarReloadShoulderKeep): the upper body is turned and moved in one piece, the head
	// stays where it is (it carries the camera), the weapon arm reaches the weapon hand of the clip again
	float ShoulderKeepSeen = 0.0f;
	float ShoulderMoved = 0.0f;

	if (Inputs.bHasEye)
	{
		const FTransform LiveView(Inputs.ViewRotation, Inputs.EyeLocation);
		const FVector ShoulderL = Pose.GetComponentSpaceTransform(UpperArmLIndex).GetLocation();
		const FVector ShoulderR = Pose.GetComponentSpaceTransform(UpperArmRIndex).GetLocation();

		if (!Inputs.bIsReloading && ShoulderKeepWeight <= 0.0f && (ShoulderLearnAlpha > 0.0f || !bHasRestShoulders))
		{
			const float Learn = bHasRestShoulders ? ShoulderLearnAlpha : 1.0f;
			RestShoulderL = FMath::Lerp(RestShoulderL, LiveView.InverseTransformPosition(ShoulderL), static_cast<double>(Learn));
			RestShoulderR = FMath::Lerp(RestShoulderR, LiveView.InverseTransformPosition(ShoulderR), static_cast<double>(Learn));
			bHasRestShoulders = true;
		}
		else if (bHasRestShoulders && ShoulderKeepWeight > 0.0f)
		{
			const FVector RestL = LiveView.TransformPosition(RestShoulderL);
			const FVector RestR = LiveView.TransformPosition(RestShoulderR);
			const FVector Middle = (ShoulderL + ShoulderR) * 0.5;
			const FVector RestMiddle = (RestL + RestR) * 0.5;
			const FQuat Turn = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenVectors(ShoulderR - ShoulderL, RestR - RestL), ShoulderKeepWeight).GetNormalized();
			const FVector NewMiddle = FMath::Lerp(Middle, RestMiddle, static_cast<double>(ShoulderKeepWeight));
			const FTransform Move = FTransform(-Middle) * FTransform(Turn) * FTransform(NewMiddle);

			const FTransform HandRKept = Pose.GetComponentSpaceTransform(HandRIndex);
			const FTransform HeadKept = Pose.GetComponentSpaceTransform(HeadIndex);
			TArray<FBoneTransform> Transforms;
			Transforms.Reserve(UpperBodyBones.Num());

			for (const FCompactPoseBoneIndex BoneIndex : UpperBodyBones)
			{
				Transforms.Emplace(BoneIndex, BoneIndex == HeadIndex ? HeadKept : Pose.GetComponentSpaceTransform(BoneIndex) * Move);
			}

			Pose.SafeSetCSBoneTransforms(Transforms);
			SolveArm(Pose, UpperArmRIndex, LowerArmRIndex, HandRIndex, HandRKept);

			ShoulderKeepSeen = ShoulderKeepWeight;
			ShoulderMoved = static_cast<float>((NewMiddle - Middle).Size());
		}
	}

	// right hand, which holds the weapon: animated, then moved to the sprint pose
	FTransform WeaponHand = Pose.GetComponentSpaceTransform(HandRIndex);
	const float SprintPoseWeight = SprintPose * SprintPoseAimGate;

	if (FMath::Abs(SprintPoseWeight) > UE_KINDA_SMALL_NUMBER)
	{
		// turn around a point ahead of the grip, in view space, then move
		const FQuat View = Inputs.ViewRotation;
		const FQuat Turn = View * (Set->SprintWeaponRotation * SprintPoseWeight).Quaternion() * View.Inverse();
		const FVector Pivot = WeaponHand.GetLocation() + View.RotateVector(Set->SprintPivot);
		const FVector Location = Pivot + Turn.RotateVector(WeaponHand.GetLocation() - Pivot) + View.RotateVector(Set->SprintWeaponOffset * SprintPoseWeight);

		WeaponHand.SetRotation(Turn * WeaponHand.GetRotation());
		WeaponHand.SetLocation(Location);

		SolveArm(Pose, UpperArmRIndex, LowerArmRIndex, HandRIndex, WeaponHand);
		WeaponHand = Pose.GetComponentSpaceTransform(HandRIndex);
	}

	// slide pose: the same kind of motion as the sprint pose, from wherever the weapon is. Procedural (there is no slide
	// animation): low and canted, the left hand kept on the weapon below
	const float SlidePoseWeight = SlidePose * Set->SlideProceduralWeight;

	if (FMath::Abs(SlidePoseWeight) > UE_KINDA_SMALL_NUMBER)
	{
		const FQuat View = Inputs.ViewRotation;
		const FQuat Turn = View * (Set->SlideWeaponRotation * SlidePoseWeight).Quaternion() * View.Inverse();
		const FVector Pivot = WeaponHand.GetLocation() + View.RotateVector(Set->SlidePivot);
		const FVector Location = Pivot + Turn.RotateVector(WeaponHand.GetLocation() - Pivot) + View.RotateVector(Set->SlideWeaponOffset * SlidePoseWeight);

		WeaponHand.SetRotation(Turn * WeaponHand.GetRotation());
		WeaponHand.SetLocation(Location);

		SolveArm(Pose, UpperArmRIndex, LowerArmRIndex, HandRIndex, WeaponHand);
		WeaponHand = Pose.GetComponentSpaceTransform(HandRIndex);
	}

	// first person reload. The animation starts and ends on the hold; it is played as motion relative to the view:
	// - the weapon hand moves in the view as it moves in the view of the animation, from wherever it is now (aim, steps);
	// - the left hand takes its place relative to the weapon hand: magazine, slide;
	// - the elbows bend toward the elbows of the animation, the fingers and twist bones are copied
	const bool bReload = ReloadWeight > UE_KINDA_SMALL_NUMBER && ReloadAnimation && Inputs.bHasEye;
	FCompactPose ReloadLocal;
	FTransform ReloadLeftOnWeapon = FTransform::Identity;
	FVector ReloadElbowL = FVector::ZeroVector;

	if (bReload)
	{
		FCompactPose StartLocal;
		FBlendedCurve StartCurve, ReloadCurve;
		UE::Anim::FStackAttributeContainer StartAttributes, ReloadAttributes;
		MakeScratch(StartLocal, StartCurve);
		MakeScratch(ReloadLocal, ReloadCurve);
		SamplePose(ReloadAnimation, 0.0f, StartLocal, StartCurve, StartAttributes);
		SamplePose(ReloadAnimation, ReloadTime, ReloadLocal, ReloadCurve, ReloadAttributes);

		FCSPose<FCompactPose> Start, Now;
		Start.InitPose(StartLocal);
		Now.InitPose(ReloadLocal);

		const FTransform LiveView(Inputs.ViewRotation, Inputs.EyeLocation);
		const FTransform& AnimView = Set->ReloadView;

		// motion of the weapon hand in the view since the hold, applied in the live view
		const FTransform HandStart = Start.GetComponentSpaceTransform(HandRIndex).GetRelativeTransform(AnimView);
		const FTransform HandNow = Now.GetComponentSpaceTransform(HandRIndex).GetRelativeTransform(AnimView);
		FTransform Motion;
		Motion.Blend(FTransform::Identity, HandStart.Inverse() * HandNow, ReloadWeight);

		WeaponHand = WeaponHand.GetRelativeTransform(LiveView) * Motion * LiveView;

		const FVector ElbowR = LiveView.TransformPosition(AnimView.InverseTransformPosition(Now.GetComponentSpaceTransform(LowerArmRIndex).GetLocation()));
		SolveArm(Pose, UpperArmRIndex, LowerArmRIndex, HandRIndex, WeaponHand, FVector::ZeroVector, 0.0f, ElbowR, ReloadWeight);
		WeaponHand = Pose.GetComponentSpaceTransform(HandRIndex);

		ReloadLeftOnWeapon = Now.GetComponentSpaceTransform(HandLIndex).GetRelativeTransform(Now.GetComponentSpaceTransform(HandRIndex));
		ReloadElbowL = LiveView.TransformPosition(AnimView.InverseTransformPosition(Now.GetComponentSpaceTransform(LowerArmLIndex).GetLocation()));
	}

	// left hand: back on the weapon, where the arms Blueprint (or the reload montage) placed it relative to the right hand
	const FTransform HoldOnWeapon = HandLBefore.GetRelativeTransform(HandRBefore);
	FTransform HandLOnWeapon = HoldOnWeapon;

	if (bReload)
	{
		HandLOnWeapon.Blend(HoldOnWeapon, ReloadLeftOnWeapon, ReloadWeight);
	}

	// Lot 24, cycle 30: the end of a reload played by the third person clip (see CVarReloadEndHold). Near its hold the
	// hand takes it back, far from it it goes below the screen (below)
	float EndHoldWeight = 0.0f;
	float EndAway = 0.0f;
	float EndPhaseSeen = -1.0f;
	float FromHoldSeen = -1.0f;

	if (Inputs.bThirdPersonReload && Inputs.bIsReloading && bHasRestGrip && Inputs.ReloadEndStart > 0.0f)
	{
		const float EndPhase = SmootherStep((Inputs.ReloadProgress - Inputs.ReloadEndStart) / 0.04f);
		EndPhaseSeen = EndPhase;
		FromHoldSeen = static_cast<float>((HandLOnWeapon.GetLocation() - RestGrip.GetLocation()).Size());

		if (EndPhase > 0.0f)
		{
			const float FromHold = FromHoldSeen;
			EndHoldWeight = EndPhase * (1.0f - SmootherStep((FromHold - 12.0f) / 16.0f));
			EndAway = EndPhase * SmootherStep((FromHold - 20.0f) / 12.0f);
			HandLOnWeapon.SetLocation(FMath::Lerp(HandLOnWeapon.GetLocation(), RestGrip.GetLocation(), static_cast<double>(EndHoldWeight)));
			HandLOnWeapon.SetRotation(FQuat::Slerp(HandLOnWeapon.GetRotation(), RestGrip.GetRotation(), EndHoldWeight).GetNormalized());
		}
	}

	// the support elbow turns down only while the left hand holds the weapon. During a reload the hand goes to the
	// magazine and the elbow follows the reload animation, back by degrees as the hand returns to the weapon
	float GripWeight = 1.0f;

	if (!Inputs.bIsReloading || !bHasRestGrip)
	{
		RestGrip = HoldOnWeapon;
		bHasRestGrip = true;
	}
	else
	{
		const float FromGrip = static_cast<float>((HandLOnWeapon.GetLocation() - RestGrip.GetLocation()).Size());
		GripWeight = 1.0f - SmootherStep((FromGrip - GripReleaseStart) / GripReleaseRange);
	}

	LastReloadEnd = { EndHoldWeight, FromHoldSeen, GripWeight, EndAway, EndPhaseSeen, Inputs.bThirdPersonReload ? 1.0f : 0.0f,
		Inputs.bIsReloading ? 1.0f : 0.0f, Inputs.ReloadProgress, ShoulderKeepSeen, ShoulderMoved };

	FTransform SupportHandTarget = HandLOnWeapon * WeaponHand;
	// Lot 22: the place of the left hand of this weapon, while the hand holds it (not during a reload)
	SupportHandTarget.AddToTranslation(Inputs.SupportHandOffset * GripWeight);

	// Lot 24, cycle 28: in a reload played by the third person clip, the left hand away from the magazine well and from
	// its place on the weapon goes below the bottom edge of the screen, under the well (the magazine in it goes too), and
	// comes back up to the well where the clip brings it back (see CVarReloadHandBelow)
	if (Inputs.bThirdPersonReload && (Inputs.bMagazineTrip || EndAway > 0.0f) && Inputs.bHasMagazineWell && Inputs.bHasEye && Inputs.ReloadHandBelow > 0.0f)
	{
		const FTransform LiveView(Inputs.ViewRotation, Inputs.EyeLocation);
		const FVector Hand = LiveView.InverseTransformPosition(SupportHandTarget.GetLocation());
		const FVector Well = LiveView.InverseTransformPosition(Inputs.MagazineWell);
		const float FromWell = static_cast<float>((Hand - Well).Size());
		const float NearWeapon = Inputs.bMagazineTrip ? FMath::Max(GripWeight, 1.0f - SmootherStep((FromWell - Inputs.ReloadWellStart) / Inputs.ReloadWellRange)) : 1.0f;
		const float Away = FMath::Max(1.0f - NearWeapon, EndAway) * FMath::Clamp(Inputs.ReloadHandBelow, 0.0f, 1.0f);

		if (Away > 0.0f)
		{
			// x forward, y right, z up in the view: a little nearer and to the left of the well, below the edge of the
			// screen at that depth
			const double Depth = FMath::Max(Well.X, 10.0);
			const FVector Below(Depth - 4.0, Well.Y - 4.0, FMath::Min(Well.Z, -Depth * Inputs.ScreenBottomSlope) - Inputs.ReloadBelowMargin);
			SupportHandTarget.SetLocation(LiveView.TransformPosition(FMath::Lerp(Hand, Below, static_cast<double>(Away))));
		}
	}
	const float ReloadElbowWeight = bReload ? ReloadWeight : 0.0f;
	const FVector SupportElbow = Inputs.ViewRotation.RotateVector(Set->SupportElbowDirection);
	SolveArm(Pose, UpperArmLIndex, LowerArmLIndex, HandLIndex, SupportHandTarget, SupportElbow, Set->SupportElbowWeight * GripWeight, ReloadElbowL, ReloadElbowWeight);

	// clearance: the arm never comes into the head cutout of the material, which would cut it open.
	// Upper arm too close: the shoulder gives way (lowered and drawn back by turning the clavicle), the elbow goes down,
	// then the hand goes back to its place. Forearm too close while the hand is off the weapon (reload): the hand keeps
	// its distance from the face. A hand holding the weapon is never moved
	const FCompactPoseBoneIndex ClavicleLIndex = FindBone(Bones, ClavicleLBone);

	// a few passes: the hand going back to its place brings the arm part of the way back
	for (int32 Pass = 0; Pass < SupportArmClearancePasses && Set->SupportArmClearance > 0.0f && Inputs.bHasEye && ClavicleLIndex.IsValid(); ++Pass)
	{
		const FVector Eye = Inputs.EyeLocation;
		const FVector Shoulder = Pose.GetComponentSpaceTransform(UpperArmLIndex).GetLocation();
		const FVector Elbow = Pose.GetComponentSpaceTransform(LowerArmLIndex).GetLocation();
		const FVector Hand = Pose.GetComponentSpaceTransform(HandLIndex).GetLocation();
		const FVector Closest = FMath::ClosestPointOnSegment(Eye, Shoulder, Elbow);
		const float Distance = static_cast<float>((Closest - Eye).Size());
		const FVector ClosestFore = FMath::ClosestPointOnSegment(Eye, Elbow, Hand);
		const float ForeDistance = static_cast<float>((ClosestFore - Eye).Size());
		const float HandFree = 1.0f - GripWeight;

		if (ForeDistance < Set->SupportArmClearance && ForeDistance < Distance && HandFree > 0.0f && ForeDistance > UE_KINDA_SMALL_NUMBER)
		{
			// the free hand passes in front of the face: push it away from the eye
			const FVector Away = (ClosestFore - Eye) / ForeDistance;
			SupportHandTarget.AddToTranslation(Away * (Set->SupportArmClearance - ForeDistance) * SupportArmClearanceGain * HandFree);
			SolveArm(Pose, UpperArmLIndex, LowerArmLIndex, HandLIndex, SupportHandTarget, SupportElbow, Set->SupportElbowWeight * GripWeight, ReloadElbowL, ReloadElbowWeight);
			continue;
		}

		if (Distance >= Set->SupportArmClearance || Distance <= UE_KINDA_SMALL_NUMBER)
		{
			break;
		}

		{
			FTransform Clavicle = Pose.GetComponentSpaceTransform(ClavicleLIndex);
			const FVector From = Shoulder - Clavicle.GetLocation();

			// turning the clavicle moves the shoulder across the clavicle only: away from the eye, minus the part along
			// the clavicle. When the eye is in line with it, the shoulder simply goes down
			const FVector ClavicleAxis = From.GetSafeNormal();
			FVector Away = (Closest - Eye) / Distance;
			Away -= ClavicleAxis * FVector::DotProduct(Away, ClavicleAxis);

			if (Away.SizeSquared() < 0.1f)
			{
				Away = Inputs.ViewRotation.RotateVector(FVector::DownVector);
			}

			const FVector To = Shoulder + Away.GetSafeNormal() * (Set->SupportArmClearance - Distance) * SupportArmClearanceGain - Clavicle.GetLocation();

			Clavicle.SetRotation(FQuat::FindBetweenVectors(From, To) * Clavicle.GetRotation());

			TArray<FBoneTransform, TInlineAllocator<1>> Transforms;
			Transforms.Emplace(ClavicleLIndex, Clavicle);
			Pose.SafeSetCSBoneTransforms(Transforms);

			// the elbow is taken back as well, down and out, by how far the arm got into the clearance: during a reload,
			// the hand coming back to the weapon can lift the elbow up to the eye
			const float Intrusion = FMath::Clamp((Set->SupportArmClearance - Distance) / SupportArmElbowTakeoverRange, 0.0f, 1.0f);
			const float ElbowWeight = FMath::Max(Set->SupportElbowWeight * GripWeight, Set->SupportElbowWeight * Intrusion);

			SolveArm(Pose, UpperArmLIndex, LowerArmLIndex, HandLIndex, SupportHandTarget, SupportElbow, ElbowWeight, ReloadElbowL, ReloadElbowWeight);
		}
	}

	FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(Pose, Output.Pose);

	// fingers (grip, magazine, slide) and twist bones of the reload, relative to their parents
	if (bReload)
	{
		for (const FCompactPoseBoneIndex BoneIndex : ReloadDetailBones)
		{
			FTransform& Local = Output.Pose[BoneIndex];
			Local.SetRotation(FQuat::Slerp(Local.GetRotation(), ReloadLocal[BoneIndex].GetRotation(), ReloadWeight).GetNormalized());
		}
	}

	// Lot 24, cycle 30: the fingers of the hold, learned while no reload plays, taken back by the left hand that comes
	// back to its hold at the end of a reload played by the third person clip (above)
	if (!Inputs.bIsReloading)
	{
		RestDetailRotations.SetNum(ReloadDetailBones.Num());

		for (int32 Detail = 0; Detail < ReloadDetailBones.Num(); ++Detail)
		{
			RestDetailRotations[Detail] = Output.Pose[ReloadDetailBones[Detail]].GetRotation();
		}
	}
	else if (EndHoldWeight > 0.0f && RestDetailRotations.Num() == ReloadDetailBones.Num())
	{
		for (int32 Detail = 0; Detail < ReloadDetailBones.Num(); ++Detail)
		{
			if (ReloadDetailLeft.IsValidIndex(Detail) && ReloadDetailLeft[Detail])
			{
				FTransform& Local = Output.Pose[ReloadDetailBones[Detail]];
				Local.SetRotation(FQuat::Slerp(Local.GetRotation(), RestDetailRotations[Detail], EndHoldWeight).GetNormalized());
			}
		}
	}

	return true;
}

//~ Lot 11: view animations

bool FShooterFPArmsAnimInstanceProxy::EvaluateViewAnimations(FPoseContext& Output)
{
	using namespace ShooterFPArms;

	const UShooterFPAnimSet* Set = Inputs.AnimSet;
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	CacheUpperBodyMask(Bones);

	const FCompactPoseBoneIndex HeadIndex = FindBone(Bones, HeadBone);
	const FCompactPoseBoneIndex HandRIndex = FindBone(Bones, HandRBone);

	// the arms are placed relative to the camera, which hangs from the head bone
	if (!Set || !Set->ViewIdle || !HeadIndex.IsValid() || !HandRIndex.IsValid() || UpperBodyBones.Num() == 0 || !Inputs.bHasCameraOffset)
	{
		return false;
	}

	//~ Pose of the view animations, local space, built like an Anim Graph would: loops blended, motions added, actions over

	auto Sample = [&Bones](const UAnimSequence* Sequence, float Time, bool bLooping, FCompactPose& OutPose)
	{
		OutPose.SetBoneContainer(&Bones);
		FBlendedCurve Curve;
		Curve.InitFrom(Bones);
		UE::Anim::FStackAttributeContainer Attributes;
		FAnimationPoseData PoseData(OutPose, Curve, Attributes);

		const float Length = Sequence->GetPlayLength();
		const float SampleTime = (bLooping && Length > 0.0f) ? FMath::Fmod(Time, Length) : FMath::Clamp(Time, 0.0f, Length);
		Sequence->GetAnimationPose(PoseData, FAnimExtractContext(static_cast<double>(SampleTime), false, {}, bLooping));
	};

	// Target moves toward Other by Weight, bone by bone
	auto Blend = [](FCompactPose& Target, const FCompactPose& Other, float Weight)
	{
		if (Weight <= UE_KINDA_SMALL_NUMBER)
		{
			return;
		}

		for (const FCompactPoseBoneIndex BoneIndex : Target.ForEachBoneIndex())
		{
			if (Weight >= 1.0f - UE_KINDA_SMALL_NUMBER)
			{
				Target[BoneIndex] = Other[BoneIndex];
				continue;
			}

			Target[BoneIndex].BlendWith(Other[BoneIndex], Weight);
			Target[BoneIndex].NormalizeRotation();
		}
	};

	// adds to Target the motion from Reference to Now (local space), by Weight
	auto AddMotion = [&Bones](FCompactPose& Target, const FCompactPose& Now, const FCompactPose& Reference, float Weight)
	{
		if (Weight <= UE_KINDA_SMALL_NUMBER)
		{
			return;
		}

		FCompactPose Additive;
		Additive.CopyBonesFrom(Now);
		FAnimationRuntime::ConvertPoseToAdditive(Additive, Reference);

		FBlendedCurve BaseCurve, AdditiveCurve;
		BaseCurve.InitFrom(Bones);
		AdditiveCurve.InitFrom(Bones);
		UE::Anim::FStackAttributeContainer BaseAttributes, AdditiveAttributes;

		FAnimationPoseData BaseData(Target, BaseCurve, BaseAttributes);
		const FAnimationPoseData AdditiveData(Additive, AdditiveCurve, AdditiveAttributes);
		FAnimationRuntime::AccumulateAdditivePose(BaseData, AdditiveData, Weight, AAT_LocalSpaceBase);
	};

	const float AimBlend = SmootherStep(Inputs.AimAlpha);
	const float SprintBlend = SmootherStep(Inputs.SprintAlpha) * (1.0f - SmootherStep(Inputs.SlideAlpha));
	FCompactPose Pose, Scratch, Other;

	// hip: idle, walk, sprint
	Sample(Set->ViewIdle, ViewIdleTime, true, Pose);

	if (Set->ViewWalk && ViewMoveWeight > 0.0f)
	{
		Sample(Set->ViewWalk, ViewWalkTime, true, Scratch);
		Blend(Pose, Scratch, ViewMoveWeight);
	}

	if (Set->ViewSprint && SprintBlend > 0.0f)
	{
		Sample(Set->ViewSprint, ViewSprintTime, true, Scratch);
		Blend(Pose, Scratch, SprintBlend);
	}

	// aimed: idle, walk. Blended in with the aim
	if (Set->ViewAimIdle && AimBlend > 0.0f)
	{
		// looped, or held on one frame (pack without an aimed idle)
		const bool bAimIdleLoops = Set->ViewAimIdleFixedTime < 0.0f;
		Sample(Set->ViewAimIdle, bAimIdleLoops ? ViewIdleTime : Set->ViewAimIdleFixedTime, bAimIdleLoops, Other);

		if (Set->ViewAimWalk && ViewMoveWeight > 0.0f)
		{
			Sample(Set->ViewAimWalk, ViewWalkTime, true, Scratch);
			Blend(Other, Scratch, ViewMoveWeight);
		}

		Blend(Pose, Other, AimBlend);
	}

	// transition animation: the path it takes between the hip and the aim, on top of the plain blend
	const UAnimSequence* Transition = bViewAimRising ? Set->ViewAimIn : Set->ViewAimOut;

	if (Transition && Inputs.AimAlpha > 0.001f && Inputs.AimAlpha < 0.999f)
	{
		const float Length = Transition->GetPlayLength();
		const float Progress = bViewAimRising ? AimBlend : 1.0f - AimBlend;

		FCompactPose Start, End, Now;
		Sample(Transition, 0.0f, false, Start);
		Sample(Transition, Length, false, End);
		Sample(Transition, Progress * Length, false, Now);

		Blend(Start, End, Progress);
		AddMotion(Pose, Now, Start, 1.0f);
	}

	// shots: the motion of the fire animation from its first frame, the new shot crossfading from the previous one
	auto AddShot = [&](bool bAimed, float Age, float Weight)
	{
		const UAnimSequence* Fire = (bAimed && Set->ViewAimFire) ? Set->ViewAimFire.Get() : Set->ViewFire.Get();

		if (!Fire || Weight <= UE_KINDA_SMALL_NUMBER || Age >= Fire->GetPlayLength())
		{
			return;
		}

		FCompactPose Now, Reference;
		Sample(Fire, Age, false, Now);
		Sample(Fire, 0.0f, false, Reference);
		AddMotion(Pose, Now, Reference, Weight * Set->ViewFireWeight);
	};

	AddShot(bViewPreviousShotAimed, ViewPreviousShotAge, 1.0f - ViewShotCrossfade);
	AddShot(bViewShotAimed, Inputs.TimeSinceShot, ViewShotCrossfade);

	// actions over everything: reload, bolt cycle (aimed or from the hip), then coming up or going down
	if (Set->ViewReload && ViewReloadWeight > 0.0f)
	{
		Sample(Set->ViewReload, ViewReloadTime, false, Scratch);
		Blend(Pose, Scratch, SmootherStep(ViewReloadWeight));
	}

	if (ViewCycleWeight > 0.0f)
	{
		const UAnimSequence* HipCycle = Set->ViewCycle ? Set->ViewCycle.Get() : Set->ViewAimCycle.Get();
		const UAnimSequence* AimCycle = Set->ViewAimCycle ? Set->ViewAimCycle.Get() : Set->ViewCycle.Get();

		Sample(HipCycle, ViewCycleProgress * HipCycle->GetPlayLength(), false, Scratch);

		if (AimCycle != HipCycle && AimBlend > 0.0f)
		{
			Sample(AimCycle, ViewCycleProgress * AimCycle->GetPlayLength(), false, Other);
			Blend(Scratch, Other, AimBlend);
		}

		Blend(Pose, Scratch, SmootherStep(ViewCycleWeight));
	}

	if (Inputs.bIsEquipping && Set->ViewEquip)
	{
		Sample(Set->ViewEquip, Inputs.EquipProgress * Set->ViewEquip->GetPlayLength(), false, Scratch);
		Blend(Pose, Scratch, 1.0f);
	}
	else if (Inputs.bIsHolstering && Set->ViewHolster)
	{
		Sample(Set->ViewHolster, Inputs.HolsterProgress * Set->ViewHolster->GetPlayLength(), false, Scratch);
		Blend(Pose, Scratch, 1.0f);
	}

	//~ Placement relative to the live camera

	FCSPose<FCompactPose> AnimPose;
	AnimPose.InitPose(Pose);

	FCSPose<FCompactPose> LivePose;
	LivePose.InitPose(Output.Pose);

	// the view goes down (slide, low ceiling) with the upper body of the arms Blueprint, head and camera included
	FTransform Head = LivePose.GetComponentSpaceTransform(HeadIndex);

	if (Inputs.ViewDrop > 0.0f)
	{
		const FVector Drop(0.0f, 0.0f, -Inputs.ViewDrop);
		TArray<FBoneTransform> Dropped;
		Dropped.Reserve(UpperBodyBones.Num());

		for (const FCompactPoseBoneIndex BoneIndex : UpperBodyBones)
		{
			FTransform Transform = LivePose.GetComponentSpaceTransform(BoneIndex);
			Transform.AddToTranslation(Drop);
			Dropped.Emplace(BoneIndex, Transform);
		}

		LivePose.SafeSetCSBoneTransforms(Dropped);
		Head.AddToTranslation(Drop);
	}

	const FTransform LiveView(Inputs.BaseViewRotation, Head.TransformPosition(Inputs.CameraOffsetFromHead));

	// small procedural motions in view space (X forward, Y right, Z up): in the air, landing, sliding
	FTransform Procedural = FTransform::Identity;

	if (AirAlpha > UE_KINDA_SMALL_NUMBER)
	{
		Procedural = Procedural * FTransform((Set->ViewAirRotation * AirAlpha).Quaternion(), Set->ViewAirOffset * AirAlpha);
	}

	constexpr float ViewLandDuration = 0.35f;

	if (ViewLandAge < ViewLandDuration)
	{
		// quick dip, slower return
		const float Age = ViewLandAge / ViewLandDuration;
		const float Weight = LandingStrength * SmootherStep(Age / 0.25f) * SmootherStep((1.0f - Age) / 0.75f);
		Procedural = Procedural * FTransform((Set->ViewLandRotation * Weight).Quaternion(), Set->ViewLandOffset * Weight);
	}

	const float SlideWeight = SlidePose * Set->SlideProceduralWeight;

	if (FMath::Abs(SlideWeight) > UE_KINDA_SMALL_NUMBER)
	{
		// lowered and canted around a point ahead of the weapon hand, as the slide pose of the other weapons
		const FVector HandInView = AnimPose.GetComponentSpaceTransform(HandRIndex).GetRelativeTransform(Set->ViewCamera).GetLocation();
		const FVector Pivot = HandInView + Set->SlidePivot;
		Procedural = Procedural * FTransform(-Pivot) * FTransform((Set->SlideWeaponRotation * SlideWeight).Quaternion()) * FTransform(Pivot + Set->SlideWeaponOffset * SlideWeight);
	}

	const FTransform AnimToLive = Set->ViewCamera.Inverse() * Procedural * LiveView;

	// the whole body of the animation, as it is relative to its camera, like the arms of a weapon pack follow its camera.
	// Only the arms would leave the shoulders away from the chest of the arms Blueprint, only the upper body would leave
	// the waist apart when looking down or up: the skin between them stretched in view (Lot 11 tests). The head carries
	// the camera: it stays where it is, and the seam left at the neck, inside the head cutout of the material, is measured
	// for the tests
	TArray<FBoneTransform> Transforms;
	Transforms.Reserve(Output.Pose.GetNumBones());

	for (const FCompactPoseBoneIndex BoneIndex : Output.Pose.ForEachBoneIndex())
	{
		Transforms.Emplace(BoneIndex, BoneIndex == HeadIndex ? Head : AnimPose.GetComponentSpaceTransform(BoneIndex) * AnimToLive);
	}

	LastViewShoulderGap = static_cast<float>(((AnimPose.GetComponentSpaceTransform(HeadIndex) * AnimToLive).GetLocation() - Head.GetLocation()).Size());

	LivePose.SafeSetCSBoneTransforms(Transforms);

	// clearance (Lot 8.1, Support Arm Clearance): an upper arm too close to the eye is opened by the head cutout of the
	// mannequin material (seen when looking down). The shoulder gives way by turning the clavicle, then the arm reaches
	// the hand again: the hands, and so the weapon, don't move
	LastViewArmEyeDistance = 1000.0f;

	if (Set->SupportArmClearance > 0.0f)
	{
		const FVector Eye = LiveView.GetLocation();
		const FName Sides[2][4] = { { ClavicleLBone, UpperArmLBone, LowerArmLBone, HandLBone }, { ClavicleRBone, UpperArmRBone, LowerArmRBone, HandRBone } };

		for (const FName (&Side)[4] : Sides)
		{
			const FCompactPoseBoneIndex Clavicle = FindBone(Bones, Side[0]);
			const FCompactPoseBoneIndex Upper = FindBone(Bones, Side[1]);
			const FCompactPoseBoneIndex Lower = FindBone(Bones, Side[2]);
			const FCompactPoseBoneIndex Hand = FindBone(Bones, Side[3]);

			if (!Clavicle.IsValid() || !Upper.IsValid() || !Lower.IsValid() || !Hand.IsValid())
			{
				continue;
			}

			const FTransform HandTarget = LivePose.GetComponentSpaceTransform(Hand);
			float Distance = 0.0f;

			for (int32 Pass = 0; Pass < SupportArmClearancePasses; ++Pass)
			{
				const FVector Shoulder = LivePose.GetComponentSpaceTransform(Upper).GetLocation();
				const FVector Elbow = LivePose.GetComponentSpaceTransform(Lower).GetLocation();
				const FVector Closest = FMath::ClosestPointOnSegment(Eye, Shoulder, Elbow);
				Distance = static_cast<float>((Closest - Eye).Size());

				if (Distance >= Set->SupportArmClearance || Distance <= UE_KINDA_SMALL_NUMBER)
				{
					break;
				}

				FTransform ClavicleTransform = LivePose.GetComponentSpaceTransform(Clavicle);
				const FVector From = Shoulder - ClavicleTransform.GetLocation();
				const FVector ClavicleAxis = From.GetSafeNormal();
				FVector Away = (Closest - Eye) / Distance;
				Away -= ClavicleAxis * FVector::DotProduct(Away, ClavicleAxis);

				if (Away.SizeSquared() < 0.1f)
				{
					Away = Inputs.BaseViewRotation.RotateVector(FVector::DownVector);
				}

				const FVector To = Shoulder + Away.GetSafeNormal() * (Set->SupportArmClearance - Distance) * SupportArmClearanceGain - ClavicleTransform.GetLocation();
				ClavicleTransform.SetRotation(FQuat::FindBetweenVectors(From, To) * ClavicleTransform.GetRotation());

				TArray<FBoneTransform, TInlineAllocator<1>> ClavicleTransforms;
				ClavicleTransforms.Emplace(Clavicle, ClavicleTransform);
				LivePose.SafeSetCSBoneTransforms(ClavicleTransforms);

				SolveArm(LivePose, Upper, Lower, Hand, HandTarget);
			}

			// after the last correction
			{
				const FVector Shoulder = LivePose.GetComponentSpaceTransform(Upper).GetLocation();
				const FVector Elbow = LivePose.GetComponentSpaceTransform(Lower).GetLocation();
				LastViewArmEyeDistance = FMath::Min(LastViewArmEyeDistance, static_cast<float>((FMath::ClosestPointOnSegment(Eye, Shoulder, Elbow) - Eye).Size()));
			}
		}
	}

	FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(LivePose, Output.Pose);

	return true;
}
