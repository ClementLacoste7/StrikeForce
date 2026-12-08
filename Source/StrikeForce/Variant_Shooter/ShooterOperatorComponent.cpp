// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterOperatorComponent.h"
#include "ShooterOperatorData.h"
#include "StrikeForceCharacter.h"
#include "ShooterUIStyle.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Animation/AnimInstance.h"
#include "StrikeForce.h"

UShooterOperatorComponent::UShooterOperatorComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

FLinearColor UShooterOperatorComponent::GetTeamColor(int32 Team)
{
	// the colors of the HUD (ally markers, scores): team 0 is the player's team in team deathmatch
	if (Team == 0)
	{
		return ShooterUIStyle::Ally;
	}

	return ShooterUIStyle::Enemy;
}

bool UShooterOperatorComponent::ApplySkin(FName InSkinId, int32 Team, bool bLocalView)
{
	const AStrikeForceCharacter* Character = Cast<AStrikeForceCharacter>(GetOwner());

	if (!Character || !Character->GetMesh())
	{
		return false;
	}

	if (!ApplySkinTo(Character->GetMesh(), InSkinId, Team))
	{
		return false;
	}

	USkeletalMeshComponent* Base = Character->GetMesh();

	// the player's own body: seen by the others and in its shadow only, like the mannequin was
	SkinMesh->SetOwnerNoSee(Base->bOwnerNoSee);
	SkinMesh->bCastHiddenShadow = Base->bCastHiddenShadow;
	SkinMesh->FirstPersonPrimitiveType = Base->FirstPersonPrimitiveType;

	for (UStaticMeshComponent* Armband : Armbands)
	{
		Armband->SetOwnerNoSee(Base->bOwnerNoSee);
	}

	// first person arms: sleeves and gloves of the outfit
	if (bLocalView)
	{
		if (const FShooterOperatorSkin* Skin = UShooterOperatorData::Get()->FindSkin(InSkinId))
		{
			if (USkeletalMeshComponent* Arms = Character->GetFirstPersonMesh())
			{
				for (int32 Index = 0; Index < Skin->FirstPersonArms.Num(); ++Index)
				{
					if (UMaterialInterface* Material = Skin->FirstPersonArms[Index].LoadSynchronous())
					{
						Arms->SetMaterial(Index, Material);
					}
				}
			}
		}
	}

	return true;
}

bool UShooterOperatorComponent::ApplySkinTo(USkeletalMeshComponent* Base, FName InSkinId, int32 Team)
{
	const UShooterOperatorData* Data = UShooterOperatorData::Get();
	const FShooterOperatorSkin* Skin = Data->FindSkin(InSkinId);

	if (!Base || !Skin)
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("'%s': unknown operator skin '%s', the mannequin stays."), *GetNameSafe(GetOwner()), *InSkinId.ToString());
		return false;
	}

	USkeletalMesh* BodyMesh = Skin->Body.LoadSynchronous();
	UClass* RetargetClass = Skin->RetargetAnimClass.LoadSynchronous();

	if (!BodyMesh || !RetargetClass)
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("'%s': skin '%s' incomplete (mesh %s, retarget %s), the mannequin stays."), *GetNameSafe(GetOwner()), *InSkinId.ToString(),
			BodyMesh ? TEXT("ok") : TEXT("missing"), RetargetClass ? TEXT("ok") : TEXT("missing"));
		return false;
	}

	ClearSkin();

	if (!SkinMesh)
	{
		SkinMesh = NewObject<USkeletalMeshComponent>(GetOwner(), TEXT("OperatorSkin"));
		SkinMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SkinMesh->SetGenerateOverlapEvents(false);
		SkinMesh->SetCanEverAffectNavigation(false);
		SkinMesh->bReceivesDecals = false;
	}

	// the retarget node reads its attach parent: the skin must be attached to the mannequin mesh, and evaluated after it
	SkinMesh->SetupAttachment(Base);
	if (!SkinMesh->IsRegistered())
	{
		SkinMesh->RegisterComponent();
	}
	SkinMesh->AttachToComponent(Base, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	SkinMesh->SetRelativeTransform(Skin->BodyOffset);
	SkinMesh->SetSkeletalMesh(BodyMesh);
	SkinMesh->SetAnimInstanceClass(RetargetClass);
	SkinMesh->PrimaryComponentTick.AddPrerequisite(Base, Base->PrimaryComponentTick);
	SkinMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	SkinMesh->bEnableUpdateRateOptimizations = Base->bEnableUpdateRateOptimizations;
	SkinMesh->SetCastShadow(true);
	// the skin moves with the animation of the mannequin (vaults, crouch): bounds a little larger than the mesh
	SkinMesh->SetBoundsScale(1.2f);

	// colors and modules of the variant
	UMaterialInterface* Hidden = Data->HiddenSlotMaterial.LoadSynchronous();
	for (const FShooterOperatorMaterial& Entry : Skin->Materials)
	{
		const TArray<FName> SlotNames = SkinMesh->GetMaterialSlotNames();
		for (int32 Index = 0; Index < SlotNames.Num(); ++Index)
		{
			if (SlotNames[Index].ToString().StartsWith(Entry.Slot.ToString()))
			{
				UMaterialInterface* Material = Entry.Material.IsNull() ? Hidden : Entry.Material.LoadSynchronous();
				if (Material)
				{
					SkinMesh->SetMaterial(Index, Material);
				}
			}
		}
	}

	// the mannequin keeps animating hidden: its pose drives the skin, its physics asset the hit zones
	Base->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	DressedBase = Base;
	bBaseCastShadow = Base->CastShadow;
	Base->SetCastShadow(false);
	Base->SetHiddenInGame(true, false);

	AddArmbands(Base, Skin->ArmbandScale, Team, false);

	SkinId = InSkinId;
	return true;
}

void UShooterOperatorComponent::AddArmbands(USkeletalMeshComponent* Base, float Scale, int32 Team, bool bLocalView)
{
	UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UMaterialInterface* Marker = UShooterOperatorData::Get()->TeamMarkerMaterial.LoadSynchronous();

	if (!Cylinder || !Marker)
	{
		return;
	}

	MarkerColor = GetTeamColor(Team);
	MarkerMaterial = UMaterialInstanceDynamic::Create(Marker, this);
	MarkerMaterial->SetVectorParameterValue(TEXT("Color"), MarkerColor);

	// a 5 cm band around each upper arm, 12 cm below the shoulder (the bone axis of the mannequin arms is X)
	for (const TCHAR* Bone : { TEXT("upperarm_l"), TEXT("upperarm_r") })
	{
		UStaticMeshComponent* Band = NewObject<UStaticMeshComponent>(GetOwner());
		Band->SetStaticMesh(Cylinder);
		Band->SetMaterial(0, MarkerMaterial);
		Band->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Band->SetCastShadow(false);
		Band->SetGenerateOverlapEvents(false);
		Band->SetCanEverAffectNavigation(false);
		Band->SetupAttachment(Base, FName(Bone));
		Band->RegisterComponent();
		Band->AttachToComponent(Base, FAttachmentTransformRules::SnapToTargetNotIncludingScale, FName(Bone));
		const float Side = FCString::Strstr(Bone, TEXT("_l")) ? 1.0f : -1.0f;
		Band->SetRelativeLocationAndRotation(FVector(12.0f * Side, 0.0f, 0.0f), FRotator(90.0f, 0.0f, 0.0f));
		Band->SetRelativeScale3D(FVector(0.125f * Scale, 0.125f * Scale, 0.05f));
		Armbands.Add(Band);
	}
}

void UShooterOperatorComponent::ClearSkin()
{
	for (UStaticMeshComponent* Band : Armbands)
	{
		if (Band)
		{
			Band->DestroyComponent();
		}
	}
	Armbands.Reset();

	if (SkinMesh)
	{
		SkinMesh->SetSkeletalMesh(nullptr);
		SkinMesh->SetAnimInstanceClass(nullptr);
	}

	if (USkeletalMeshComponent* Base = DressedBase.Get())
	{
		Base->SetHiddenInGame(false, false);
		Base->SetCastShadow(bBaseCastShadow);
	}

	DressedBase = nullptr;
	SkinId = NAME_None;
}

bool UShooterOperatorComponent::IsSkinActive() const
{
	const USkeletalMeshComponent* Base = DressedBase.Get();
	return SkinMesh && SkinMesh->GetSkeletalMeshAsset() && SkinMesh->GetAnimInstance() && Base && Base->bHiddenInGame;
}

void UShooterOperatorComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);
	Armbands.Reset();
}
