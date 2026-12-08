// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterTPTraversalAnimInstance.h"
#include "ShooterTraversalComponent.h"
#include "ShooterHitReactionComponent.h"
#include "ShooterCharacter.h"
#include "ShooterNPC.h"
#include "ShooterWeapon.h"
#include "Animation/AnimSequence.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Animation/AnimNode_LinkedInputPose.h"
#include "Animation/AnimationPoseData.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

static TAutoConsoleVariable<int32> CVarShooterArmedStrafe(
	TEXT("sf.Bots.ArmedStrafe"), 1,
	TEXT("1: the third person layer draws the armed strafe (walk and jog in eight directions). 0: the pose of the Anim Blueprint alone"));

namespace ShooterTPTraversal
{
	const TCHAR* Folder = TEXT("/Game/Characters/Traversal/");
	const TCHAR* RifleFolder = TEXT("/Game/Characters/Mannequins/Anims/Rifle/");
	const TCHAR* DeathFolder = TEXT("/Game/Characters/Mannequins/Anims/Death/");

	UAnimSequence* LoadAt(const FString& InFolder, const FString& Name)
	{
		return LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%s%s.%s"), *InFolder, *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}

	UAnimSequence* Load(const TCHAR* Name)
	{
		return LoadAt(Folder, Name);
	}

	/** Lower body of the crouch: the pelvis carries the upper body of the Anim Blueprint (aim, weapon) down with it */
	bool IsLowerBody(const FName& Name)
	{
		const FString S = Name.ToString();
		return S == TEXT("pelvis") || S.StartsWith(TEXT("thigh")) || S.StartsWith(TEXT("calf")) || S.StartsWith(TEXT("foot")) || S.StartsWith(TEXT("ball"));
	}

	/** Speed of the ALS crouched walk, cm/s */
	constexpr float CrouchWalkSpeed = 160.0f;

	/** Lot 22: speeds the armed walk and the armed jog were made for, cm/s */
	constexpr float ArmedWalkSpeed = 200.0f;
	constexpr float ArmedJogSpeed = 450.0f;

	/** Lot 22: the hit reactions were hard to see at the distances of a fight */
	constexpr float HitBendScale = 1.6f;

	/** Lot 22: weight of the armed strafe over the run of the Anim Blueprint: nothing when the combatant moves the way it faces */
	float StrafeWeight(float Forward, float Right)
	{
		const float Speed = FMath::Sqrt(FMath::Square(Forward) + FMath::Square(Right));

		if (Speed < 40.0f)
		{
			return 0.0f;
		}

		const float Angle = FMath::Abs(FMath::RadiansToDegrees(FMath::Atan2(Right, Forward)));
		return FMath::Clamp((Angle - 25.0f) / 30.0f, 0.0f, 1.0f) * FMath::Clamp((Speed - 40.0f) / 60.0f, 0.0f, 1.0f);
	}

	/** Lot 22: weight of the reload on the arms: in over its first tenth, out over its last one */
	float ReloadWeight(float Progress)
	{
		return Progress < 0.0f ? 0.0f : FMath::Clamp(Progress / 0.08f, 0.0f, 1.0f) * FMath::Clamp((1.0f - Progress) / 0.1f, 0.0f, 1.0f);
	}

	/** Lot 22: kick of a shot, gone in a fifth of a second */
	float ShotKick(float SinceShot)
	{
		return (SinceShot >= 0.0f && SinceShot < 0.3f) ? FMath::Exp(-SinceShot / 0.06f) : 0.0f;
	}

	/** Transform of a bone in the space of the component, from the local pose */
	FTransform ComponentSpace(const FCompactPose& Pose, const FBoneContainer& Bones, FCompactPoseBoneIndex Index)
	{
		FTransform Result = Pose[Index];

		for (FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(Index); Parent.GetInt() != INDEX_NONE; Parent = Bones.GetParentBoneIndex(Parent))
		{
			Result = Result * Pose[Parent];
		}

		return Result;
	}

	/** Turns a bone about an axis of the component (expressed in the space of its parent); ComponentPose: the pose before */
	void Bend(FPoseContext& Output, FCSPose<FCompactPose>& ComponentPose, const TCHAR* BoneName, const FVector& Axis, float Degrees)
	{
		const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
		const int32 MeshIndex = Bones.GetReferenceSkeleton().FindBoneIndex(FName(BoneName));

		if (MeshIndex == INDEX_NONE || FMath::Abs(Degrees) < 0.01f)
		{
			return;
		}

		const FCompactPoseBoneIndex Index = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));

		if (Index.GetInt() == INDEX_NONE)
		{
			return;
		}

		const FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(Index);
		const FQuat ParentRotation = Parent.GetInt() != INDEX_NONE ? ComponentPose.GetComponentSpaceTransform(Parent).GetRotation() : FQuat::Identity;
		FTransform& Local = Output.Pose[Index];
		Local.SetRotation((FQuat(ParentRotation.UnrotateVector(Axis), FMath::DegreesToRadians(Degrees)) * Local.GetRotation()).GetNormalized());
	}
}

FAnimInstanceProxy* UShooterTPTraversalAnimInstance::CreateAnimInstanceProxy()
{
	return new FShooterTPTraversalProxy(this);
}

void UShooterTPTraversalAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UShooterTPTraversalAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();

	using namespace ShooterTPTraversal;
	CrouchPose = Load(TEXT("A_SF_Crouch_Pose"));
	CrouchWalk = { Load(TEXT("A_SF_Crouch_Walk_F")), Load(TEXT("A_SF_Crouch_Walk_B")), Load(TEXT("A_SF_Crouch_Walk_L")), Load(TEXT("A_SF_Crouch_Walk_R")) };

	// Lot 22: the armed walk and jog, clockwise from the facing; the reload; the falls
	static const TCHAR* Directions[8] = { TEXT("Fwd"), TEXT("Fwd_Right"), TEXT("Right"), TEXT("Bwd_Right"), TEXT("Bwd"), TEXT("Bwd_Left"), TEXT("Left"), TEXT("Fwd_Left") };
	Walk.Reset();
	Jog.Reset();

	for (const TCHAR* Direction : Directions)
	{
		Walk.Add(LoadAt(FString(RifleFolder) + TEXT("Walk/"), FString(TEXT("MF_Rifle_Walk_")) + Direction));
		Jog.Add(LoadAt(FString(RifleFolder) + TEXT("Jog/"), FString(TEXT("MF_Rifle_Jog_")) + Direction));
	}

	Reload = LoadAt(RifleFolder, TEXT("MM_Rifle_Reload"));
	IdleAim = LoadAt(RifleFolder, TEXT("MF_Rifle_Idle_ADS"));
	Deaths = { LoadAt(DeathFolder, TEXT("MM_Death_Front_01")), LoadAt(DeathFolder, TEXT("MM_Death_Front_02")), LoadAt(DeathFolder, TEXT("MM_Death_Front_03")),
		LoadAt(DeathFolder, TEXT("MM_Death_Back_01")), LoadAt(DeathFolder, TEXT("MM_Death_Left_01")), LoadAt(DeathFolder, TEXT("MM_Death_Right_01")) };
}

void UShooterTPTraversalAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);

	const ACharacter* Character = Cast<ACharacter>(TryGetPawnOwner());
	Inputs = FShooterTPTraversalInputs();

	if (!Character)
	{
		return;
	}

	const UCharacterMovementComponent* Movement = Character->GetCharacterMovement();
	Inputs.bCrouched = Movement && Movement->IsCrouching();
	Inputs.bOnGround = Movement && Movement->IsMovingOnGround();

	const FVector Local = Character->GetActorRotation().UnrotateVector(Character->GetVelocity());
	Inputs.ForwardSpeed = static_cast<float>(Local.X);
	Inputs.RightSpeed = static_cast<float>(Local.Y);
	Inputs.AimPitch = static_cast<float>(FRotator::NormalizeAxis(Character->GetBaseAimRotation().Pitch));
	Inputs.bStrafeAllowed = CVarShooterArmedStrafe.GetValueOnGameThread() != 0;

	if (const UShooterTraversalComponent* Traversal = Character->FindComponentByClass<UShooterTraversalComponent>())
	{
		if (Traversal->IsTraversing())
		{
			Inputs.TraversalAnimation = Traversal->GetAnimation();
			Inputs.TraversalTime = Traversal->GetAnimationTime();
			Inputs.TraversalWeight = Traversal->GetAnimationWeight();
		}
	}

	// Lot 22: the weapon in hand, and the fall of a bot that was just eliminated
	const AShooterWeapon* Weapon = nullptr;

	if (const AShooterNPC* NPC = Cast<AShooterNPC>(Character))
	{
		Weapon = NPC->GetWeapon();
		const float DeathAge = NPC->GetDeathAge();

		if (DeathAge >= 0.0f && Deaths.Num() == 6)
		{
			// where the shot went, seen from the body: it came from the front when it goes toward its back
			const FVector Push = Character->GetActorRotation().UnrotateVector(NPC->GetDeathPush());
			int32 Index = NPC->GetDeathSeed() % 3;

			if (Push.X > 0.5)
			{
				Index = 3;
			}
			else if (Push.X > -0.5)
			{
				Index = Push.Y > 0.0 ? 4 : 5;
			}

			Inputs.DeathAnimation = Deaths[Index] ? Deaths[Index] : Deaths[0];
			Inputs.DeathTime = DeathAge;
		}
	}
	else if (const AShooterCharacter* Player = Cast<AShooterCharacter>(Character))
	{
		Weapon = Player->GetCurrentWeapon();
	}

	if (IsValid(Weapon))
	{
		Inputs.ReloadProgress = Weapon->IsReloading() ? Weapon->GetReloadProgress() : -1.0f;
		Inputs.SinceShot = Weapon->GetTimeSinceLastShot();
	}

	// Lot 18: hit reactions of the last two hits, the shot direction in the space of this mesh
	if (const UShooterHitReactionComponent* Reactions = Character->FindComponentByClass<UShooterHitReactionComponent>())
	{
		const USkeletalMeshComponent* Mesh = GetSkelMeshComponent();
		const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;

		for (int32 Index = 0; Index < 2; ++Index)
		{
			const FShooterHitReaction& Hit = Reactions->GetHit(Index);
			const float Weight = Reactions->GetEnvelope(Now - Hit.Time) * Hit.Strength;
			Inputs.HitWeight[Index] = Weight;

			if (Weight <= 0.0f)
			{
				continue;
			}

			const FString Bone = Hit.Bone.ToString();
			Inputs.HitZone[Index] = static_cast<uint8>(Hit.Zone);
			Inputs.HitSide[Index] = Bone.EndsWith(TEXT("_l")) ? -1.0f : (Bone.EndsWith(TEXT("_r")) ? 1.0f : 0.0f);
			Inputs.bHitLeg[Index] = Bone.StartsWith(TEXT("thigh")) || Bone.StartsWith(TEXT("calf")) || Bone.StartsWith(TEXT("foot")) || Bone.StartsWith(TEXT("ball"));
			Inputs.HitDirection[Index] = Mesh ? Mesh->GetComponentTransform().InverseTransformVectorNoScale(Hit.Direction) : Hit.Direction;
		}
	}
}

float UShooterTPTraversalAnimInstance::GetStrafeWeight() const
{
	return (Inputs.bStrafeAllowed && Inputs.bOnGround && !Inputs.bCrouched && Inputs.TraversalWeight <= 0.0f) ? ShooterTPTraversal::StrafeWeight(Inputs.ForwardSpeed, Inputs.RightSpeed) : 0.0f;
}

float UShooterTPTraversalAnimInstance::GetReloadWeight() const
{
	return Reload ? ShooterTPTraversal::ReloadWeight(Inputs.ReloadProgress) : 0.0f;
}

float UShooterTPTraversalAnimInstance::GetShotKick() const
{
	return ShooterTPTraversal::ShotKick(Inputs.SinceShot);
}

int32 UShooterTPTraversalAnimInstance::GetLoadedAnimationCount() const
{
	int32 Count = (CrouchPose ? 1 : 0) + (Reload ? 1 : 0) + (IdleAim ? 1 : 0);

	for (const TArray<TObjectPtr<UAnimSequence>>* Set : { &CrouchWalk, &Walk, &Jog, &Deaths })
	{
		for (const TObjectPtr<UAnimSequence>& Sequence : *Set)
		{
			Count += Sequence ? 1 : 0;
		}
	}

	return Count;
}

void FShooterTPTraversalProxy::Initialize(UAnimInstance* InAnimInstance)
{
	FAnimInstanceProxy::Initialize(InAnimInstance);
	InputPose = nullptr;
}

void FShooterTPTraversalProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);

	if (const UShooterTPTraversalAnimInstance* Instance = Cast<UShooterTPTraversalAnimInstance>(InAnimInstance))
	{
		Inputs = Instance->Inputs;
		CrouchPose = Instance->CrouchPose;
		Reload = Instance->Reload;
		IdleAim = Instance->IdleAim;

		for (int32 Index = 0; Index < 4; ++Index)
		{
			CrouchWalk[Index] = Instance->CrouchWalk.IsValidIndex(Index) ? Instance->CrouchWalk[Index].Get() : nullptr;
		}

		for (int32 Index = 0; Index < 8; ++Index)
		{
			Walk[Index] = Instance->Walk.IsValidIndex(Index) ? Instance->Walk[Index].Get() : nullptr;
			Jog[Index] = Instance->Jog.IsValidIndex(Index) ? Instance->Jog[Index].Get() : nullptr;
		}
	}
}

void FShooterTPTraversalProxy::Update(float DeltaSeconds)
{
	FAnimInstanceProxy::Update(DeltaSeconds);

	// the crouch blends in a little faster than it leaves, like the capsule
	CrouchAlpha = FMath::FInterpConstantTo(CrouchAlpha, Inputs.bCrouched ? 1.0f : 0.0f, DeltaSeconds, Inputs.bCrouched ? 6.0f : 4.5f);

	const float Speed = FMath::Sqrt(FMath::Square(Inputs.ForwardSpeed) + FMath::Square(Inputs.RightSpeed));
	WalkPhase += DeltaSeconds * FMath::Clamp(Speed / ShooterTPTraversal::CrouchWalkSpeed, 0.0f, 1.8f);

	// Lot 22: the armed strafe. Its animations run at the pace of the movement, within what still looks like a step
	WalkTime += DeltaSeconds * FMath::Clamp(Speed / ShooterTPTraversal::ArmedWalkSpeed, 0.5f, 1.3f);
	JogTime += DeltaSeconds * FMath::Clamp(Speed / ShooterTPTraversal::ArmedJogSpeed, 0.6f, 1.25f);

	const bool bStanding = Inputs.bStrafeAllowed && Inputs.bOnGround && !Inputs.bCrouched && Inputs.TraversalWeight <= 0.0f && Inputs.DeathTime < 0.0f;
	const float Wanted = bStanding ? ShooterTPTraversal::StrafeWeight(Inputs.ForwardSpeed, Inputs.RightSpeed) : 0.0f;
	StrafeAlpha = FMath::FInterpConstantTo(StrafeAlpha, Wanted, DeltaSeconds, 5.0f);

	// the direction is kept while the strafe fades out on a combatant that stopped
	if (Speed > 30.0f)
	{
		const float Angle = FMath::RadiansToDegrees(FMath::Atan2(Inputs.RightSpeed, Inputs.ForwardSpeed));
		StrafeAngle = Angle < 0.0f ? Angle + 360.0f : Angle;
		StrafeSpeed = Speed;
	}
}

void FShooterTPTraversalProxy::Sample(const UAnimSequence* Sequence, float Time, bool bLooping, FPoseContext& Output, FCompactPose& OutPose) const
{
	OutPose.SetBoneContainer(&Output.Pose.GetBoneContainer());
	FBlendedCurve Curve;
	Curve.InitFrom(Output.Curve);
	UE::Anim::FStackAttributeContainer Attributes;
	FAnimationPoseData PoseData(OutPose, Curve, Attributes);

	const float Length = Sequence->GetPlayLength();
	const float SampleTime = bLooping && Length > 0.0f ? FMath::Fmod(Time, Length) : FMath::Clamp(Time, 0.0f, Length);
	Sequence->GetAnimationPose(PoseData, FAnimExtractContext(static_cast<double>(SampleTime), false, {}, bLooping));
}

void FShooterTPTraversalProxy::UpdateMasks(FPoseContext& Output)
{
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();

	// the bones of this bone container (it changes with the LOD)
	if (LowerBodyMask.Num() == Output.Pose.GetNumBones() && MaskSerial == Bones.GetSerialNumber())
	{
		return;
	}

	const FReferenceSkeleton& Reference = Bones.GetReferenceSkeleton();
	const int32 Clavicles[2] = { Reference.FindBoneIndex(FName(TEXT("clavicle_l"))), Reference.FindBoneIndex(FName(TEXT("clavicle_r"))) };
	LowerBodyMask.SetNum(Output.Pose.GetNumBones());
	ArmMask.SetNum(Output.Pose.GetNumBones());

	for (FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
	{
		const int32 MeshIndex = Bones.MakeMeshPoseIndex(Index).GetInt();
		LowerBodyMask[Index.GetInt()] = ShooterTPTraversal::IsLowerBody(Reference.GetBoneName(MeshIndex));

		bool bArm = false;

		for (const int32 Clavicle : Clavicles)
		{
			bArm |= Clavicle != INDEX_NONE && (MeshIndex == Clavicle || Reference.BoneIsChildOf(MeshIndex, Clavicle));
		}

		ArmMask[Index.GetInt()] = bArm;
	}

	MaskSerial = Bones.GetSerialNumber();
}

bool FShooterTPTraversalProxy::Evaluate(FPoseContext& Output)
{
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

	// Lot 22: the fall of an eliminated combatant: the whole body, nothing else on top of it. The physics blend in over it
	if (Inputs.DeathTime >= 0.0f && Inputs.DeathAnimation)
	{
		FCompactPose Fall;
		Sample(Inputs.DeathAnimation, Inputs.DeathTime, false, Output, Fall);

		for (FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
		{
			if (Index.GetInt() > 0)
			{
				Output.Pose[Index] = Fall[Index];
			}
		}

		return true;
	}

	UpdateMasks(Output);

	// crouch: the ALS crouched pose, or the crouched walk in the direction of the movement, on the lower body
	if (CrouchAlpha > 0.001f && CrouchPose)
	{
		FCompactPose Crouch;
		Sample(CrouchPose, 0.0f, false, Output, Crouch);

		const float Speed = FMath::Sqrt(FMath::Square(Inputs.ForwardSpeed) + FMath::Square(Inputs.RightSpeed));
		const float WalkWeight = FMath::Clamp((Speed - 20.0f) / 80.0f, 0.0f, 1.0f);

		if (WalkWeight > 0.0f)
		{
			// the walk of the main direction, blended with the side one
			const bool bForward = Inputs.ForwardSpeed >= 0.0f;
			const bool bRight = Inputs.RightSpeed >= 0.0f;
			const UAnimSequence* Main = CrouchWalk[bForward ? 0 : 1];
			const UAnimSequence* Side = CrouchWalk[bRight ? 3 : 2];
			const float SideWeight = FMath::Clamp(FMath::Abs(Inputs.RightSpeed) / FMath::Max(Speed, 1.0f), 0.0f, 1.0f);

			if (Main && Side)
			{
				FCompactPose A, B;
				Sample(Main, WalkPhase * Main->GetPlayLength(), true, Output, A);
				Sample(Side, WalkPhase * Side->GetPlayLength(), true, Output, B);

				for (FCompactPoseBoneIndex Index : Crouch.ForEachBoneIndex())
				{
					FTransform Step = A[Index];
					Step.BlendWith(B[Index], SideWeight);
					Crouch[Index].BlendWith(Step, WalkWeight);
				}
			}
		}

		for (FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
		{
			if (LowerBodyMask[Index.GetInt()])
			{
				Output.Pose[Index].BlendWith(Crouch[Index], CrouchAlpha);
			}
		}
	}

	ApplyStrafe(Output);

	// vault, mantle, climb: the whole body (the capsule moves along the path, the root stays under it)
	if (Inputs.TraversalWeight > 0.001f && Inputs.TraversalAnimation)
	{
		FCompactPose Move;
		Sample(Inputs.TraversalAnimation, Inputs.TraversalTime, false, Output, Move);

		for (FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
		{
			if (Index.GetInt() > 0)
			{
				Output.Pose[Index].BlendWith(Move[Index], Inputs.TraversalWeight);
			}
		}
	}
	else
	{
		ApplyWeaponHandling(Output);
	}

	ApplyHitReactions(Output);

	return true;
}

void FShooterTPTraversalProxy::ApplyStrafe(FPoseContext& Output)
{
	// standing only: the crouched walk has its own four directions
	const float Weight = StrafeAlpha * (1.0f - CrouchAlpha);

	if (Weight <= 0.001f)
	{
		return;
	}

	// the two animations around the direction of the movement (every 45 degrees, clockwise from the facing)
	const float Sector = StrafeAngle / 45.0f;
	const int32 First = FMath::FloorToInt(Sector) % 8;
	const int32 Second = (First + 1) % 8;
	const float Share = Sector - FMath::FloorToFloat(Sector);

	auto Directional = [&](UAnimSequence* const* Set, float Time, FCompactPose& OutPose) -> bool
	{
		if (!Set[First] || !Set[Second])
		{
			return false;
		}

		Sample(Set[First], Time, true, Output, OutPose);

		if (Share > 0.02f)
		{
			FCompactPose Other;
			Sample(Set[Second], Time, true, Output, Other);

			for (FCompactPoseBoneIndex Index : OutPose.ForEachBoneIndex())
			{
				OutPose[Index].BlendWith(Other[Index], Share);
			}
		}

		return true;
	};

	// the walk under 2.2 m/s, the jog over 3.4 m/s, both in between
	const float JogShare = FMath::Clamp((StrafeSpeed - 220.0f) / 120.0f, 0.0f, 1.0f);
	FCompactPose Move;
	bool bFound = false;

	if (JogShare >= 0.99f)
	{
		bFound = Directional(Jog, JogTime, Move);
	}
	else
	{
		bFound = Directional(Walk, WalkTime, Move);

		if (bFound && JogShare > 0.01f)
		{
			FCompactPose Faster;

			if (Directional(Jog, JogTime, Faster))
			{
				for (FCompactPoseBoneIndex Index : Move.ForEachBoneIndex())
				{
					Move[Index].BlendWith(Faster[Index], JogShare);
				}
			}
		}
	}

	if (!bFound)
	{
		return;
	}

	// the body takes the armed strafe (hips, legs, spine, head); the arms take the rifle held at the shoulder, standing
	// still. Keeping the chest of the Anim Blueprint over these legs did not hold (its run swings the shoulders: the
	// weapon turned up to 65 degrees off the target in a side step), its arms change with its own states, and the arms
	// of the jog carry the weapon across the body, 55 degrees off
	FCompactPose Aim;
	const bool bAim = IdleAim != nullptr;

	if (bAim)
	{
		Sample(IdleAim, 0.0f, false, Output, Aim);
	}

	for (FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
	{
		if (Index.GetInt() > 0)
		{
			const bool bArm = bAim && ArmMask[Index.GetInt()];
			Output.Pose[Index].BlendWith(bArm ? Aim[Index] : Move[Index], Weight);
		}
	}

	// then the weapon is put back on the line it has in that still pose: the chest turns by what is missing, sideways
	// and in height
	float Yaw = 0.0f;
	float Elevation = 0.0f;
	float RestWeaponYaw = 0.0f;
	float RestWeaponElevation = 0.0f;

	if (bAim && WeaponLine(Aim, RestWeaponYaw, RestWeaponElevation) && WeaponLine(Output.Pose, Yaw, Elevation))
	{
		FCSPose<FCompactPose> ComponentPose;
		ComponentPose.InitPose(Output.Pose);
		const float Turn = FMath::Clamp(FMath::FindDeltaAngleDegrees(Yaw, RestWeaponYaw), -80.0f, 80.0f) * Weight;
		const float Lift = FMath::Clamp(RestWeaponElevation - Elevation, -45.0f, 45.0f) * Weight;
		const float Facing = FMath::DegreesToRadians(RestWeaponYaw);

		// about the axis that points to the left of the weapon: a positive turn raises the muzzle
		const FVector Left(FMath::Sin(Facing), -FMath::Cos(Facing), 0.0f);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("spine_03"), FVector::UpVector, Turn);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("spine_04"), Left, Lift);
	}

	// the pitch of the aim, which the Anim Blueprint gave through its aim offset: spread over the spine, about the axis
	// that points to the left of the combatant (a positive turn raises the muzzle)
	const float Pitch = FMath::Clamp(Inputs.AimPitch, -60.0f, 60.0f) * Weight;

	if (FMath::Abs(Pitch) > 0.5f)
	{
		FCSPose<FCompactPose> ComponentPose;
		ComponentPose.InitPose(Output.Pose);
		const FVector Axis(1.0, 0.0, 0.0);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("spine_02"), Axis, Pitch * 0.3f);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("spine_03"), Axis, Pitch * 0.35f);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("spine_04"), Axis, Pitch * 0.35f);
	}
}

bool FShooterTPTraversalProxy::WeaponLine(const FCompactPose& Pose, float& OutYaw, float& OutElevation) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FReferenceSkeleton& Reference = Bones.GetReferenceSkeleton();
	const int32 Right = Reference.FindBoneIndex(FName(TEXT("hand_r")));
	const int32 Left = Reference.FindBoneIndex(FName(TEXT("hand_l")));

	if (Right == INDEX_NONE || Left == INDEX_NONE)
	{
		return false;
	}

	const FCompactPoseBoneIndex RightIndex = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Right));
	const FCompactPoseBoneIndex LeftIndex = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Left));

	if (RightIndex.GetInt() == INDEX_NONE || LeftIndex.GetInt() == INDEX_NONE)
	{
		return false;
	}

	const FVector Line = ShooterTPTraversal::ComponentSpace(Pose, Bones, LeftIndex).GetLocation() - ShooterTPTraversal::ComponentSpace(Pose, Bones, RightIndex).GetLocation();

	if (Line.SizeSquared2D() < 1.0)
	{
		return false;
	}

	OutYaw = FMath::RadiansToDegrees(static_cast<float>(FMath::Atan2(Line.Y, Line.X)));
	OutElevation = FMath::RadiansToDegrees(static_cast<float>(FMath::Atan2(Line.Z, Line.Size2D())));
	return true;
}

void FShooterTPTraversalProxy::ApplyWeaponHandling(FPoseContext& Output) const
{
	// the reload: the arms of the reload animation, at the share of the reload of the weapon (the hands leave the
	// weapon, the magazine is changed), on the chest of the Anim Blueprint
	const float ReloadWeight = ShooterTPTraversal::ReloadWeight(Inputs.ReloadProgress);

	if (ReloadWeight > 0.001f && Reload)
	{
		FCompactPose Arms;
		Sample(Reload, Inputs.ReloadProgress * Reload->GetPlayLength(), false, Output, Arms);

		for (FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
		{
			if (ArmMask[Index.GetInt()])
			{
				Output.Pose[Index].BlendWith(Arms[Index], ReloadWeight);
			}
		}
	}

	// the kick of a shot: the chest goes back and the muzzle climbs, a turn about the axis that points to the left of
	// the combatant (the mesh faces its +Y, its left is its +X)
	const float Kick = ShooterTPTraversal::ShotKick(Inputs.SinceShot);

	if (Kick > 0.02f)
	{
		FCSPose<FCompactPose> ComponentPose;
		ComponentPose.InitPose(Output.Pose);
		const FVector Axis(1.0, 0.0, 0.0);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("spine_03"), Axis, 1.3f * Kick);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("upperarm_r"), Axis, 2.6f * Kick);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("upperarm_l"), Axis, 2.6f * Kick);
		ShooterTPTraversal::Bend(Output, ComponentPose, TEXT("head"), Axis, -1.0f * Kick);
	}
}

void FShooterTPTraversalProxy::ApplyHitReactions(FPoseContext& Output) const
{
	if (Inputs.HitWeight[0] <= 0.001f && Inputs.HitWeight[1] <= 0.001f)
	{
		return;
	}

	// the component space pose before the reaction: each bend turns a bone about an axis of the component, expressed in
	// the space of its parent
	FCSPose<FCompactPose> ComponentPose;
	ComponentPose.InitPose(Output.Pose);

	auto Bend = [&](const TCHAR* BoneName, const FVector& Axis, float Degrees)
	{
		ShooterTPTraversal::Bend(Output, ComponentPose, BoneName, Axis, Degrees);
	};

	for (int32 Hit = 1; Hit >= 0; --Hit)
	{
		const float Weight = Inputs.HitWeight[Hit] * ShooterTPTraversal::HitBendScale;
		if (Weight <= 0.001f)
		{
			continue;
		}

		// horizontal direction of the shot; the bones lean along it (the top of a bone moves with the bullet)
		FVector Push = Inputs.HitDirection[Hit];
		Push.Z = 0.0;
		Push = Push.GetSafeNormal(UE_SMALL_NUMBER, FVector(0.0, 1.0, 0.0));
		const FVector Axis = FVector::CrossProduct(FVector::UpVector, Push);

		switch (Inputs.HitZone[Hit])
		{
		case static_cast<uint8>(EShooterHitZone::Head):
			// a headshot snaps the head and the neck back, a little of the chest
			Bend(TEXT("spine_04"), Axis, 3.0f * Weight);
			Bend(TEXT("neck_01"), Axis, 6.0f * Weight);
			Bend(TEXT("head"), Axis, 11.0f * Weight);
			break;

		case static_cast<uint8>(EShooterHitZone::Limb):
			if (Inputs.bHitLeg[Hit])
			{
				// a leg hit: the knee gives a little, the hips follow
				Bend(Inputs.HitSide[Hit] < 0.0f ? TEXT("thigh_l") : TEXT("thigh_r"), Axis, 7.0f * Weight);
				Bend(TEXT("spine_02"), Axis, 2.5f * Weight);
			}
			else
			{
				// an arm hit: the shoulder of that side is pushed back, the weapon follows the hands (no aim change)
				const bool bLeft = Inputs.HitSide[Hit] < 0.0f;
				Bend(bLeft ? TEXT("clavicle_l") : TEXT("clavicle_r"), Axis, 6.0f * Weight);
				Bend(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"), Axis, 5.0f * Weight);
				Bend(TEXT("spine_04"), Axis, 2.5f * Weight);
			}
			break;

		default:
			// a body hit: the torso folds away from the shot, spread over the spine
			Bend(TEXT("spine_02"), Axis, 3.0f * Weight);
			Bend(TEXT("spine_03"), Axis, 3.5f * Weight);
			Bend(TEXT("spine_04"), Axis, 3.0f * Weight);
			Bend(TEXT("neck_01"), Axis, -2.0f * Weight);
			break;
		}
	}
}
