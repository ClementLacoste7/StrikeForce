// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterReplaySubsystem.h"
#include "StrikeForceCharacter.h"
#include "ShooterCharacter.h"
#include "ShooterNPC.h"
#include "ShooterWeapon.h"
#include "ShooterProjectile.h"
#include "ShooterOperatorComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace ShooterReplay
{
	/** Two frames further apart than this are not the same motion (a respawn): nothing is shown between them */
	constexpr double MaxFrameGap = 0.25;

	/** Camera of the replay: behind the eye of its subject, over its right shoulder.
	 *  Lot 24: 60 cm back, 40 to the right and 20 up put the head of the killer 75 cm from the lens: in the review matches
	 *  of the cycle 11 it filled a corner of the killcam, a quarter of the picture, five killcams out of six. From 1.4 m
	 *  back the head and shoulder take the lower corner and the view of the killer stays open */
	constexpr float CameraBack = 140.0f;
	constexpr float CameraRight = 50.0f;
	constexpr float CameraUp = 28.0f;
	constexpr float CameraFieldOfView = 62.0f;

	/** Lot 24: the camera keeps this far from any wall, and looks for one this far on its outer side */
	constexpr float CameraMargin = 20.0f;
	constexpr float CameraSideRoom = 100.0f;

	/** Streak of a shot: width, and how far it flies at most */
	constexpr float StreakWidth = 1.4f;
	constexpr float StreakRange = 12000.0f;

	TArray<TWeakObjectPtr<UMaterialInterface>> MaterialsOf(const UMeshComponent* Component)
	{
		TArray<TWeakObjectPtr<UMaterialInterface>> Out;

		for (UMaterialInterface* Material : Component->GetMaterials())
		{
			Out.Add(Material);
		}

		return Out;
	}

	void SetMaterials(UMeshComponent* Component, const TArray<TWeakObjectPtr<UMaterialInterface>>& Materials)
	{
		for (int32 Index = 0; Index < Materials.Num(); ++Index)
		{
			if (UMaterialInterface* Material = Materials[Index].Get())
			{
				Component->SetMaterial(Index, Material);
			}
		}
	}

	FTransform Blend(const FTransform& A, const FTransform& B, float Alpha)
	{
		FTransform Out;
		Out.Blend(A, B, Alpha);
		return Out;
	}

	/** Static meshes a character wears on its mannequin (team armbands) */
	void WornMeshes(const AStrikeForceCharacter* Character, TArray<const UStaticMeshComponent*>& Out)
	{
		if (const USkeletalMeshComponent* Mannequin = Character->GetMesh())
		{
			for (const USceneComponent* Child : Mannequin->GetAttachChildren())
			{
				const UStaticMeshComponent* Worn = Cast<UStaticMeshComponent>(Child);

				if (Worn && Worn->GetOwner() == Character && Worn->GetStaticMesh())
				{
					Out.Add(Worn);
				}
			}
		}
	}

	const AShooterWeapon* WeaponOf(const AStrikeForceCharacter* Character)
	{
		if (const AShooterCharacter* Player = Cast<AShooterCharacter>(Character))
		{
			return Player->GetCurrentWeapon();
		}

		if (const AShooterNPC* Bot = Cast<AShooterNPC>(Character))
		{
			return Bot->GetWeapon();
		}

		return nullptr;
	}
}

//~ Puppet

AShooterReplayPuppet::AShooterReplayPuppet()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Body = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Root);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	Body->SetUsingAbsoluteLocation(true);
	Body->SetUsingAbsoluteRotation(true);
	Body->SetUsingAbsoluteScale(true);
	Body->bReceivesDecals = false;
}

void AShooterReplayPuppet::Setup(const FShooterReplayTrack& Track)
{
	TrackId = Track.Id;
	Body->SetSkinnedAssetAndUpdate(Track.BodyMesh.Get());
	ShooterReplay::SetMaterials(Body, Track.BodyMaterials);

	// the pose is given whole each frame: its bounds follow the body, wide enough for a body lying down
	Body->SetBoundsScale(2.0f);

	auto MakeStatic = [this](const FShooterReplayPart& Part, USceneComponent* Parent) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(this);
		Mesh->SetStaticMesh(Part.Mesh.Get());
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->bReceivesDecals = false;
		Mesh->SetupAttachment(Parent);
		Mesh->RegisterComponent();
		ShooterReplay::SetMaterials(Mesh, Part.Materials);
		return Mesh;
	};

	for (const FShooterReplayPart& Part : Track.Extras)
	{
		UStaticMeshComponent* Mesh = MakeStatic(Part, Root);
		Mesh->SetUsingAbsoluteLocation(true);
		Mesh->SetUsingAbsoluteRotation(true);
		Mesh->SetUsingAbsoluteScale(true);
		ExtraMeshes.Add(Mesh);
	}

	for (const FShooterReplayWeaponLook& Look : Track.Weapons)
	{
		// the mesh of the weapon in its rest pose, with the parts the game adds to it
		USkeletalMeshComponent* Mesh = NewObject<USkeletalMeshComponent>(this);
		Mesh->SetSkeletalMeshAsset(Look.Mesh.Get());
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->bReceivesDecals = false;
		Mesh->SetupAttachment(Root);
		Mesh->SetUsingAbsoluteLocation(true);
		Mesh->SetUsingAbsoluteRotation(true);
		Mesh->SetUsingAbsoluteScale(true);
		Mesh->RegisterComponent();
		ShooterReplay::SetMaterials(Mesh, Look.Materials);

		for (const FShooterReplayPart& Part : Look.Parts)
		{
			MakeStatic(Part, Mesh)->SetRelativeTransform(Part.Relative);
		}

		Mesh->SetVisibility(false, true);
		WeaponMeshes.Add(Mesh);
	}
}

void AShooterReplayPuppet::Apply(const FShooterReplayFrame& A, const FShooterReplayFrame& B, float Alpha)
{
	Body->SetWorldTransform(ShooterReplay::Blend(A.Mesh, B.Mesh, Alpha));

	// the recorded pose is in the space of the mesh, the poseable mesh wants each bone in the space of its parent
	const USkinnedAsset* Asset = Body->GetSkinnedAsset();
	const int32 Count = FMath::Min3(A.Bones.Num(), B.Bones.Num(), Body->BoneSpaceTransforms.Num());

	if (Asset && Count > 0)
	{
		const FReferenceSkeleton& Skeleton = Asset->GetRefSkeleton();
		TArray<FTransform, TInlineAllocator<160>> Pose;
		Pose.SetNum(Count);

		for (int32 Bone = 0; Bone < Count; ++Bone)
		{
			const FQuat4f Rotation = FQuat4f::Slerp(A.Bones[Bone].Rotation, B.Bones[Bone].Rotation, Alpha);
			const FVector3f Location = FMath::Lerp(A.Bones[Bone].Location, B.Bones[Bone].Location, Alpha);
			Pose[Bone] = FTransform(FQuat(Rotation), FVector(Location));
		}

		for (int32 Bone = 0; Bone < Count; ++Bone)
		{
			const int32 Parent = Skeleton.GetParentIndex(Bone);
			Body->BoneSpaceTransforms[Bone] = (Parent >= 0 && Parent < Count) ? Pose[Bone].GetRelativeTransform(Pose[Parent]) : Pose[Bone];
		}

		Body->RefreshBoneTransforms();
	}

	for (int32 Index = 0; Index < ExtraMeshes.Num(); ++Index)
	{
		const bool bKnown = A.Extras.IsValidIndex(Index) && B.Extras.IsValidIndex(Index);
		ExtraMeshes[Index]->SetVisibility(bKnown);

		if (bKnown)
		{
			ExtraMeshes[Index]->SetWorldTransform(ShooterReplay::Blend(A.Extras[Index], B.Extras[Index], Alpha));
		}
	}

	for (int32 Index = 0; Index < WeaponMeshes.Num(); ++Index)
	{
		const bool bHeld = A.WeaponLook == Index;
		WeaponMeshes[Index]->SetVisibility(bHeld, true);

		if (bHeld)
		{
			WeaponMeshes[Index]->SetWorldTransform(B.WeaponLook == Index ? ShooterReplay::Blend(A.Weapon, B.Weapon, Alpha) : A.Weapon);
		}
	}
}

//~ Subsystem

UShooterReplaySubsystem* UShooterReplaySubsystem::Get(const UObject* WorldContextObject)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	return World ? World->GetSubsystem<UShooterReplaySubsystem>() : nullptr;
}

bool UShooterReplaySubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

FShooterReplayTrack* UShooterReplaySubsystem::FindTrack(const AActor* Combatant)
{
	return Combatant ? Tracks.FindByPredicate([Combatant](const FShooterReplayTrack& Track) { return Track.Character.Get() == Combatant; }) : nullptr;
}

const FShooterReplayTrack* UShooterReplaySubsystem::FindTrack(uint32 Id) const
{
	return Tracks.FindByPredicate([Id](const FShooterReplayTrack& Track) { return Track.Id == Id; });
}

float UShooterReplaySubsystem::GetRecordedSeconds(const AActor* Combatant) const
{
	const FShooterReplayTrack* Track = Combatant ? Tracks.FindByPredicate([Combatant](const FShooterReplayTrack& Each) { return Each.Character.Get() == Combatant; }) : nullptr;
	return Track && Track->Frames.Num() > 0 ? static_cast<float>(GetWorld()->GetTimeSeconds() - Track->Frames[0].Time) : 0.0f;
}

void UShooterReplaySubsystem::CaptureLook(FShooterReplayTrack& Track, AStrikeForceCharacter* Character, USkeletalMeshComponent* Body)
{
	Track.BodyMesh = Body->GetSkeletalMeshAsset();
	Track.BodyMaterials = ShooterReplay::MaterialsOf(Body);
	Track.Extras.Reset();
	Track.Weapons.Reset();
	Track.Frames.Reset();

	TArray<const UStaticMeshComponent*> Worn;
	ShooterReplay::WornMeshes(Character, Worn);

	for (const UStaticMeshComponent* Each : Worn)
	{
		FShooterReplayPart& Part = Track.Extras.AddDefaulted_GetRef();
		Part.Mesh = Each->GetStaticMesh();
		Part.Materials = ShooterReplay::MaterialsOf(Each);
	}

	// the pose of a combatant nobody looks at is not computed by default: the replay may show it from another eye
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;

	if (USkeletalMeshComponent* Mannequin = Character->GetMesh())
	{
		Mannequin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	}
}

int32 UShooterReplaySubsystem::FindWeaponLook(FShooterReplayTrack& Track, const AShooterWeapon* Weapon)
{
	const int32 Known = Track.Weapons.IndexOfByPredicate([Weapon](const FShooterReplayWeaponLook& Look) { return Look.Weapon.Get() == Weapon; });

	if (Known != INDEX_NONE)
	{
		return Known;
	}

	const USkeletalMeshComponent* Mesh = Weapon->GetThirdPersonMesh();
	FShooterReplayWeaponLook& Look = Track.Weapons.AddDefaulted_GetRef();
	Look.Weapon = Weapon;
	Look.Mesh = Mesh->GetSkeletalMeshAsset();
	Look.Materials = ShooterReplay::MaterialsOf(Mesh);

	for (const USceneComponent* Child : Mesh->GetAttachChildren())
	{
		const UStaticMeshComponent* PartMesh = Cast<UStaticMeshComponent>(Child);

		if (PartMesh && PartMesh->GetStaticMesh() && PartMesh->IsVisible())
		{
			FShooterReplayPart& Part = Look.Parts.AddDefaulted_GetRef();
			Part.Mesh = PartMesh->GetStaticMesh();
			Part.Materials = ShooterReplay::MaterialsOf(PartMesh);
			Part.Relative = PartMesh->GetComponentTransform().GetRelativeTransform(Mesh->GetComponentTransform());
		}
	}

	return Track.Weapons.Num() - 1;
}

void UShooterReplaySubsystem::Record(double Now)
{
	for (TActorIterator<AStrikeForceCharacter> It(GetWorld()); It; ++It)
	{
		AStrikeForceCharacter* Character = *It;

		// the body the others see: the operator skin when it wears one, the mannequin otherwise
		USkeletalMeshComponent* Body = Character->GetMesh();

		if (const UShooterOperatorComponent* Operator = Character->FindComponentByClass<UShooterOperatorComponent>())
		{
			if (Operator->IsSkinActive() && Operator->GetSkinMesh())
			{
				Body = Operator->GetSkinMesh();
			}
		}

		if (!Body || !Body->GetSkeletalMeshAsset())
		{
			continue;
		}

		FShooterReplayTrack* Track = FindTrack(Character);

		if (!Track)
		{
			Track = &Tracks.AddDefaulted_GetRef();
			Track->Character = Character;
			Track->Id = NextTrackId++;
		}

		if (Track->BodyMesh.Get() != Body->GetSkeletalMeshAsset())
		{
			CaptureLook(*Track, Character, Body);
		}

		FShooterReplayFrame& Frame = Track->Frames.AddDefaulted_GetRef();
		Frame.Time = Now;
		Frame.Mesh = Body->GetComponentTransform();
		Frame.bShown = !Character->IsHidden();
		Frame.Eye = Character->GetPawnViewLocation();
		Frame.Aim = Character->GetBaseAimRotation();

		const TArray<FTransform>& Space = Body->GetComponentSpaceTransforms();
		Frame.Bones.SetNumUninitialized(Space.Num());

		for (int32 Bone = 0; Bone < Space.Num(); ++Bone)
		{
			Frame.Bones[Bone].Rotation = FQuat4f(Space[Bone].GetRotation());
			Frame.Bones[Bone].Location = FVector3f(Space[Bone].GetLocation());
		}

		TArray<const UStaticMeshComponent*> Worn;
		ShooterReplay::WornMeshes(Character, Worn);

		for (int32 Index = 0; Index < Worn.Num() && Index < Track->Extras.Num(); ++Index)
		{
			Frame.Extras.Add(Worn[Index]->GetComponentTransform());
		}

		const AShooterWeapon* Weapon = ShooterReplay::WeaponOf(Character);
		const USkeletalMeshComponent* WeaponMesh = Weapon ? Weapon->GetThirdPersonMesh() : nullptr;

		if (WeaponMesh && WeaponMesh->GetSkeletalMeshAsset() && !Weapon->IsHidden())
		{
			Frame.WeaponLook = FindWeaponLook(*Track, Weapon);
			Frame.Weapon = WeaponMesh->GetComponentTransform();
		}
	}

	// what is older than the seconds kept goes, except what a replay being shown still needs
	const double Oldest = FMath::Min(Now - KeepSeconds, bReplaying ? PlayTime - 0.2 : Now);

	for (int32 Index = Tracks.Num() - 1; Index >= 0; --Index)
	{
		FShooterReplayTrack& Track = Tracks[Index];
		int32 Old = 0;

		while (Old < Track.Frames.Num() && Track.Frames[Old].Time < Oldest)
		{
			++Old;
		}

		if (Old > 0)
		{
			Track.Frames.RemoveAt(0, Old, EAllowShrinking::No);
		}

		if (Track.Frames.IsEmpty() && !Track.Character.IsValid())
		{
			Tracks.RemoveAtSwap(Index);
		}
	}

	int32 OldShots = 0;

	while (OldShots < Shots.Num() && Shots[OldShots].Time < Oldest)
	{
		++OldShots;
	}

	if (OldShots > 0)
	{
		Shots.RemoveAt(0, OldShots, EAllowShrinking::No);
		NextShot = FMath::Max(NextShot - OldShots, 0);
	}
}

void UShooterReplaySubsystem::NotifyShot(const AShooterWeapon* Weapon, const AActor* Shooter, const FVector& Start, const FVector& Direction, float Speed, USoundBase* Sound, USoundAttenuation* Attenuation, float Volume)
{
	const FShooterReplayTrack* Track = FindTrack(Shooter);

	if (!bRecording || !Track)
	{
		return;
	}

	FShooterReplayShot& Shot = Shots.AddDefaulted_GetRef();
	Shot.Time = GetWorld()->GetTimeSeconds();
	Shot.TrackId = Track->Id;
	Shot.Start = Start;
	Shot.Direction = Direction.GetSafeNormal();
	Shot.Speed = FMath::Max(Speed, 5000.0f);
	Shot.Sound = Sound;
	Shot.Attenuation = Attenuation;
	Shot.Volume = Volume;
}

bool UShooterReplaySubsystem::Sample(const FShooterReplayTrack& Track, double Time, int32& OutA, int32& OutB, float& OutAlpha)
{
	const TArray<FShooterReplayFrame>& Frames = Track.Frames;

	if (Frames.Num() < 2 || Time < Frames[0].Time - 0.05 || Time > Frames.Last().Time + 0.1)
	{
		return false;
	}

	// the replay runs a few seconds behind the last frame: found from the end
	int32 After = Frames.Num() - 1;

	while (After > 1 && Frames[After - 1].Time >= Time)
	{
		--After;
	}

	OutA = After - 1;
	OutB = After;
	const double Span = Frames[OutB].Time - Frames[OutA].Time;

	if (Span > ShooterReplay::MaxFrameGap)
	{
		// not the same motion on both sides: the nearest frame, when it is near
		const bool bFirst = Time - Frames[OutA].Time < Frames[OutB].Time - Time;
		OutA = OutB = bFirst ? OutA : OutB;
		OutAlpha = 0.0f;
		return FMath::Abs(Frames[OutA].Time - Time) < 0.1;
	}

	OutAlpha = Span > UE_SMALL_NUMBER ? FMath::Clamp(static_cast<float>((Time - Frames[OutA].Time) / Span), 0.0f, 1.0f) : 0.0f;
	return true;
}

bool UShooterReplaySubsystem::StartReplay(AActor* Subject, APlayerController* Viewer, ACameraActor* Camera, float SecondsBefore, float SecondsAfter)
{
	UWorld* World = GetWorld();
	const FShooterReplayTrack* Track = FindTrack(Subject);

	if (bReplaying || !World || !Track || Track->Frames.Num() < 4 || !Viewer || !Camera)
	{
		return false;
	}

	const double Now = World->GetTimeSeconds();
	const double Start = FMath::Max(Now - SecondsBefore, Track->Frames[0].Time);

	if (Now - Start < 1.0)
	{
		return false;
	}

	bReplaying = true;
	PlayTime = Start;
	PlayEnd = Now + SecondsAfter;
	SubjectTrack = Track->Id;
	ReplayCamera = Camera;
	ReplayViewer = Viewer;
	ReplayedShots = 0;
	bCameraPlaced = false;
	CameraSide = 1.0f;
	++ReplayCount;

	Camera->GetCameraComponent()->SetConstraintAspectRatio(false);
	Camera->GetCameraComponent()->SetFieldOfView(ShooterReplay::CameraFieldOfView);

	NextShot = 0;

	while (NextShot < Shots.Num() && Shots[NextShot].Time < Start)
	{
		++NextShot;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;

	for (const FShooterReplayTrack& Each : Tracks)
	{
		if (Each.Frames.Num() < 2 || !Each.BodyMesh.IsValid())
		{
			continue;
		}

		if (AShooterReplayPuppet* Puppet = World->SpawnActor<AShooterReplayPuppet>(AShooterReplayPuppet::StaticClass(), Each.Frames.Last().Mesh.GetLocation(), FRotator::ZeroRotator, Params))
		{
			Puppet->Setup(Each);
			Puppets.Add(Puppet);
		}
	}

	UpdateReplay(0.0f);
	return true;
}

void UShooterReplaySubsystem::StopReplay()
{
	if (!bReplaying)
	{
		return;
	}

	bReplaying = false;

	if (APlayerController* Viewer = ReplayViewer.Get())
	{
		for (AActor* Hidden : HiddenForReplay)
		{
			Viewer->HiddenActors.Remove(Hidden);
		}
	}

	HiddenForReplay.Reset();

	for (AShooterReplayPuppet* Puppet : Puppets)
	{
		if (Puppet)
		{
			Puppet->Destroy();
		}
	}

	Puppets.Reset();

	for (FStreak& Streak : Streaks)
	{
		if (UStaticMeshComponent* Mesh = Streak.Mesh.Get())
		{
			Mesh->DestroyComponent();
		}
	}

	Streaks.Reset();
	ReplayCamera = nullptr;
	ReplayViewer = nullptr;
}

void UShooterReplaySubsystem::HideCombatants()
{
	APlayerController* Viewer = ReplayViewer.Get();

	if (!Viewer)
	{
		return;
	}

	auto Hide = [this, Viewer](AActor* Actor)
	{
		if (Actor && !HiddenForReplay.Contains(Actor))
		{
			HiddenForReplay.Add(Actor);
			Viewer->HiddenActors.AddUnique(Actor);
		}
	};

	// the combatants of the present, what they hold, and the bullets in flight: the replay shows the past
	for (TActorIterator<AStrikeForceCharacter> It(GetWorld()); It; ++It)
	{
		Hide(*It);

		TArray<AActor*> Held;
		It->GetAttachedActors(Held);

		for (AActor* Each : Held)
		{
			Hide(Each);
		}
	}

	for (TActorIterator<AShooterProjectile> It(GetWorld()); It; ++It)
	{
		Hide(*It);
	}
}

void UShooterReplaySubsystem::UpdateStreaks()
{
	for (int32 Index = Streaks.Num() - 1; Index >= 0; --Index)
	{
		FStreak& Streak = Streaks[Index];
		UStaticMeshComponent* Mesh = Streak.Mesh.Get();
		const float Flown = Streak.Speed * static_cast<float>(PlayTime - Streak.Time);

		if (!Mesh || Flown > ShooterReplay::StreakRange)
		{
			if (Mesh)
			{
				Mesh->DestroyComponent();
			}

			Streaks.RemoveAtSwap(Index);
			continue;
		}

		// a line behind the bullet, as long as what it flies in a little more than a hundredth of a second
		const float Length = FMath::Clamp(Streak.Speed * 0.012f, 120.0f, 380.0f);
		const float Shown = FMath::Min(Length, Flown);
		const FVector Head = Streak.Start + Streak.Direction * Flown;
		Mesh->SetWorldLocationAndRotation(Head - Streak.Direction * (Shown * 0.5f), FRotationMatrix::MakeFromZ(Streak.Direction).ToQuat());
		Mesh->SetWorldScale3D(FVector(ShooterReplay::StreakWidth / 100.0f, ShooterReplay::StreakWidth / 100.0f, FMath::Max(Shown, 1.0f) / 100.0f));
		Mesh->SetVisibility(Shown > 20.0f);
	}
}

FVector UShooterReplaySubsystem::PlaceShoulderCamera(const UWorld* World, const FVector& Eye, const FVector& Forward, const FVector& Right, float Back, float Aside, float Up, float& InOutSide)
{
	// Lot 24: over the right shoulder of a subject that peeks out with a wall on its right, the camera sat a few centimeters
	// from that wall, which filled a quarter of the picture (review matches of the cycle 6). Each shoulder is swept with a
	// sphere from the eye, then the wall beside it and the corner ahead of it on its outer side are looked for: the camera
	// takes the freer shoulder, and the sphere keeps it from any wall
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(ShooterReplay::CameraMargin);
	const FCollisionObjectQueryParams Objects(ECC_WorldStatic);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterReplayCamera), false);
	FVector Spot[2];
	float Free[2];

	// Lot 24, cycle 28: with a wall or a container behind the subject, the sweep stopped the camera 20 to 40 cm behind
	// its head, which then filled the middle of the killcam. Two more places are tried, shorter and higher over the same
	// shoulder, and the one that keeps the camera furthest from the eye is taken (the first one while it gets most of
	// its length). SF_KILLCAM_HIGH=0 tries only the first one
	static const bool bTryHigher = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_KILLCAM_HIGH")) != TEXT("0");
	const FVector Offsets[3] = { FVector(Back, Aside, Up), FVector(Back * 0.6f, Aside * 1.3f, Up + 45.0f), FVector(Back * 0.35f, Aside * 0.7f, Up + 85.0f) };
	const int32 Tries = bTryHigher ? 3 : 1;

	// Lot 24, cycle 49: the line of the camera toward what the subject aims at. A bot holding a window of an upper floor
	// stands at one side of it: from 50 cm beside its eye the camera looked through the wall beside the window, which
	// filled 60 % of the killcam, the killer and the window in a corner (film_r4_r 155.0 to 157.5 s). The line from the
	// place to the point 3 m ahead of the eye must be free; else the place comes closer to the line of the eye (half,
	// then a seventh of the shoulder offset, 5 and 10 cm higher: the head of the killer stays in the lower part of the
	// picture, 13 to 15 degrees under its middle), and a shoulder whose line is free is taken over one whose line is not.
	// SF_KILLCAM_SIGHT=0: as before
	static const bool bSightOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_KILLCAM_SIGHT")) == TEXT("0");
	const FVector Ahead = Eye + Forward * 300.0f;
	bool bSees[2] = { true, true };

	for (int32 Index = 0; Index < 2; ++Index)
	{
		const FVector Outer = Right * (Index == 0 ? 1.0f : -1.0f);
		const float FullLength = static_cast<float>(FVector(Back, Aside, Up).Size());
		float BestReach = -1.0f;

		for (int32 Try = 0; Try < Tries; ++Try)
		{
			const FVector Wanted = Eye - Forward * Offsets[Try].X + Outer * Offsets[Try].Y + FVector(0.0f, 0.0f, Offsets[Try].Z);
			FHitResult Hit;
			FVector Place = Wanted;

			if (World->SweepSingleByObjectType(Hit, Eye, Wanted, FQuat::Identity, Objects, Sphere, Params))
			{
				Place = Hit.bStartPenetrating ? Eye : Hit.Location;
			}

			const float Reach = static_cast<float>(FVector::Dist(Place, Eye));

			if (Reach > BestReach)
			{
				BestReach = Reach;
				Spot[Index] = Place;
			}

			// the first place while it keeps most of its length: the usual framing
			if (BestReach >= FullLength * 0.8f)
			{
				break;
			}
		}

		if (!bSightOff && World->LineTraceTestByObjectType(Spot[Index], Ahead, Objects, Params))
		{
			bSees[Index] = false;

			for (const FVector& Closer : { FVector(Back, Aside * 0.5f, Up + 5.0f), FVector(Back, Aside * 0.15f, Up + 10.0f) })
			{
				const FVector Wanted = Eye - Forward * Closer.X + Outer * Closer.Y + FVector(0.0f, 0.0f, Closer.Z);
				FHitResult Hit;
				FVector Place = Wanted;

				if (World->SweepSingleByObjectType(Hit, Eye, Wanted, FQuat::Identity, Objects, Sphere, Params))
				{
					Place = Hit.bStartPenetrating ? Eye : Hit.Location;
				}

				const float Reach = static_cast<float>(FVector::Dist(Place, Eye));

				if (Reach >= FullLength * 0.6f && !World->LineTraceTestByObjectType(Place, Ahead, Objects, Params))
				{
					Spot[Index] = Place;
					BestReach = Reach;
					bSees[Index] = true;
					break;
				}
			}
		}

		Free[Index] = FMath::Clamp(BestReach / FMath::Max(FullLength, 1.0f), 0.0f, 1.0f);
		FHitResult Hit;

		for (const FVector& Direction : { Outer, (Forward + Outer).GetSafeNormal() })
		{
			if (World->LineTraceSingleByObjectType(Hit, Spot[Index], Spot[Index] + Direction * ShooterReplay::CameraSideRoom, Objects, Params))
			{
				Free[Index] = FMath::Min(Free[Index], Hit.Time);
			}
		}
	}

	// the side kept unless the other one is clearly freer: no swing from one shoulder to the other along a wall
	const int32 Current = InOutSide >= 0.0f ? 0 : 1;
	int32 Pick = Free[1 - Current] > Free[Current] + 0.3f ? 1 - Current : Current;

	if (bSees[Pick] != bSees[1 - Pick])
	{
		Pick = bSees[0] ? 0 : 1;
	}

	InOutSide = Pick == 0 ? 1.0f : -1.0f;
	return Spot[Pick];
}

void UShooterReplaySubsystem::UpdateCamera(const FShooterReplayTrack& Track, float DeltaTime)
{
	ACameraActor* Camera = ReplayCamera.Get();
	int32 A = 0;
	int32 B = 0;
	float Alpha = 0.0f;

	// nothing of the subject at this instant (it fell since): the camera stays where it was
	if (!Camera || !Sample(Track, PlayTime, A, B, Alpha))
	{
		return;
	}

	const FVector Eye = FMath::Lerp(Track.Frames[A].Eye, Track.Frames[B].Eye, Alpha);
	const FQuat Aim = FQuat::Slerp(Track.Frames[A].Aim.Quaternion(), Track.Frames[B].Aim.Quaternion(), Alpha);
	const FVector Forward = Aim.GetForwardVector();
	const FVector Right = FRotator(0.0f, Aim.Rotator().Yaw, 0.0f).Quaternion().GetRightVector();
	const FVector Wanted = PlaceShoulderCamera(GetWorld(), Eye, Forward, Right, ShooterReplay::CameraBack, ShooterReplay::CameraRight, ShooterReplay::CameraUp, CameraSide);
	const FRotator Look = (Eye + Forward * 2500.0f - Wanted).Rotation();

	// Lot 24: how close to the head of the subject the camera is put (the journal of the automatic player reads it)
	const float FromEye = static_cast<float>(FVector::Dist(Wanted, Eye));
	CameraNearest = CameraFrames ? FMath::Min(CameraNearest, FromEye) : FromEye;
	++CameraFrames;
	CameraClose += FromEye < 100.0f ? 1 : 0;
	// Lot 24, cycle 49: and whether its line toward the point 3 m ahead of the eye meets a wall while the line of the eye
	// itself does not (a wall over the killcam that the killer does not face: in film_r4_s a killer walking in a room
	// counted 315 frames of 1482 when the line of the eye was not looked at)
	{
		const FCollisionObjectQueryParams BlindObjects(ECC_WorldStatic);
		const FCollisionQueryParams BlindParams(SCENE_QUERY_STAT(ShooterReplayCamera), false);
		const FVector BlindAhead = Eye + Forward * 300.0f;
		CameraBlind += (GetWorld()->LineTraceTestByObjectType(Wanted, BlindAhead, BlindObjects, BlindParams)
			&& !GetWorld()->LineTraceTestByObjectType(Eye, BlindAhead, BlindObjects, BlindParams)) ? 1 : 0;
	}

	if (!bCameraPlaced || DeltaTime <= 0.0f)
	{
		Camera->SetActorLocationAndRotation(Wanted, Look);
		bCameraPlaced = true;
	}
	else
	{
		FVector Next = FMath::VInterpTo(Camera->GetActorLocation(), Wanted, DeltaTime, 18.0f);

		// Lot 24, cycle 34: the place is found by a sweep from the eye, so no wall is ever between them, but the camera is
		// brought to it late, and when the place jumped (the killer going round the corner of a room) the way from the old
		// place to the new one went through the wall: in film_towndom_n at 149 s a frame of the killcam was all beige, the
		// camera inside the wall of a room. The camera is now stopped where a sweep from the eye toward it meets a wall.
		// SF_KILLCAM_WALLSTOP=0: as before
		static const bool bWallStopOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_KILLCAM_WALLSTOP")) == TEXT("0");
		FHitResult Hit;

		if (!bWallStopOff && GetWorld()->SweepSingleByObjectType(Hit, Eye, Next, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic),
			FCollisionShape::MakeSphere(ShooterReplay::CameraMargin), FCollisionQueryParams(SCENE_QUERY_STAT(ShooterReplayCamera), false)))
		{
			Next = Hit.bStartPenetrating ? Wanted : Hit.Location;
			++CameraWall;
		}

		Camera->SetActorLocationAndRotation(Next, FMath::RInterpTo(Camera->GetActorRotation(), Look, DeltaTime, 16.0f));
	}
}

void UShooterReplaySubsystem::UpdateReplay(float DeltaTime)
{
	UWorld* World = GetWorld();

	// the last instant is held until the caller ends the replay
	PlayTime = FMath::Min(PlayTime + DeltaTime, PlayEnd);

	// those that came back into the match since the last frame
	HideCombatants();

	for (AShooterReplayPuppet* Puppet : Puppets)
	{
		if (!Puppet)
		{
			continue;
		}

		const FShooterReplayTrack* Track = FindTrack(Puppet->TrackId);
		int32 A = 0;
		int32 B = 0;
		float Alpha = 0.0f;
		const bool bThere = Track && Sample(*Track, PlayTime, A, B, Alpha) && Track->Frames[A].bShown;
		Puppet->SetActorHiddenInGame(!bThere);

		if (bThere)
		{
			Puppet->Apply(Track->Frames[A], Track->Frames[B], Alpha);
		}
	}

	// the shots of this instant: a streak from the muzzle and the sound of the weapon
	while (NextShot < Shots.Num() && Shots[NextShot].Time <= PlayTime)
	{
		const FShooterReplayShot& Shot = Shots[NextShot++];
		++ReplayedShots;

		if (USoundBase* Sound = Shot.Sound.Get())
		{
			UGameplayStatics::PlaySoundAtLocation(World, Sound, Shot.Start, Shot.Volume, 1.0f, 0.0f, Shot.Attenuation.Get());
		}

		ACameraActor* Stage = ReplayCamera.Get();
		UStaticMesh* Shape = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

		if (Stage && Shape)
		{
			UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(Stage);
			Mesh->SetStaticMesh(Shape);
			Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Mesh->SetCastShadow(false);
			Mesh->SetCanEverAffectNavigation(false);
			Mesh->SetUsingAbsoluteLocation(true);
			Mesh->SetUsingAbsoluteRotation(true);
			Mesh->SetUsingAbsoluteScale(true);
			Mesh->SetupAttachment(Stage->GetRootComponent());
			Mesh->RegisterComponent();

			if (UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/Shared/Projectile/MI_SF_Tracer.MI_SF_Tracer")))
			{
				Mesh->SetMaterial(0, Material);
			}

			FStreak& Streak = Streaks.AddDefaulted_GetRef();
			Streak.Mesh = Mesh;
			Streak.Start = Shot.Start;
			Streak.Direction = Shot.Direction;
			Streak.Speed = Shot.Speed;
			Streak.Time = Shot.Time;
		}
	}

	UpdateStreaks();

	if (const FShooterReplayTrack* Subject = FindTrack(SubjectTrack))
	{
		UpdateCamera(*Subject, DeltaTime);
	}
}

void UShooterReplaySubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	const UWorld* World = GetWorld();

	if (!World || !World->HasBegunPlay())
	{
		return;
	}

	const double Now = World->GetTimeSeconds();

	if (bRecording && Now >= NextRecord)
	{
		NextRecord = Now + 1.0 / RecordRate - 0.002;
		Record(Now);
	}

	if (bReplaying)
	{
		// the viewer or its camera went away (end of the match, level change): nothing left to show
		if (!ReplayViewer || !ReplayCamera)
		{
			StopReplay();
			return;
		}

		UpdateReplay(DeltaTime);
	}
}
