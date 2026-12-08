// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterMuzzleFlashComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"

namespace ShooterMuzzleFlash
{
	const TCHAR* PlanePath = TEXT("/Engine/BasicShapes/Plane.Plane");
}

UShooterMuzzleFlashComponent::UShooterMuzzleFlashComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	FlashMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/M_SF_MuzzleFlash.M_SF_MuzzleFlash")));
	FlashSideMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/M_SF_MuzzleFlashSide.M_SF_MuzzleFlashSide")));
}

void UShooterMuzzleFlashComponent::AttachToMuzzle(USceneComponent* Mesh, FName SocketName, bool bInFirstPerson)
{
	if (!Mesh)
	{
		return;
	}

	bFirstPerson = bInFirstPerson;

	AttachToComponent(Mesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, SocketName);

	if (!bBuilt)
	{
		BuildFlash();
	}
}

void UShooterMuzzleFlashComponent::BuildFlash()
{
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, ShooterMuzzleFlash::PlanePath);
	UMaterialInterface* Material = FlashMaterial.LoadSynchronous();
	UMaterialInterface* SideMaterial = FlashSideMaterial.LoadSynchronous();
	AActor* Owner = GetOwner();

	if (!SideMaterial)
	{
		SideMaterial = Material;
	}

	if (!Plane || !Material || !Owner)
	{
		return;
	}

	// the plane faces +Z. Front quad faces the barrel axis (X), the two long quads contain it
	const FRotator FrontRotation = FRotationMatrix::MakeFromZX(FVector::ForwardVector, FVector::UpVector).Rotator();
	const FRotator TopRotation = FRotator::ZeroRotator;
	const FRotator SideRotation = FRotationMatrix::MakeFromZX(FVector::RightVector, FVector::ForwardVector).Rotator();

	struct FQuadSetup
	{
		FRotator Rotation;
		FVector Location;
		FVector Scale;
	};

	const FQuadSetup Setups[] =
	{
		{ FrontRotation, FVector(1.0f, 0.0f, 0.0f), FVector(FlashSize / 100.0f, FlashSize / 100.0f, 1.0f) },
		{ TopRotation, FVector(FlashLength * 0.5f, 0.0f, 0.0f), FVector(FlashLength / 100.0f, FlashSize * 0.55f / 100.0f, 1.0f) },
		{ SideRotation, FVector(FlashLength * 0.5f, 0.0f, 0.0f), FVector(FlashLength / 100.0f, FlashSize * 0.55f / 100.0f, 1.0f) },
	};

	for (const FQuadSetup& Setup : Setups)
	{
		UStaticMeshComponent* Quad = NewObject<UStaticMeshComponent>(Owner);
		Quad->SetupAttachment(this);
		Quad->SetStaticMesh(Plane);
		Quad->SetMaterial(0, Quads.Num() == 0 ? Material : SideMaterial);
		Quad->SetRelativeLocationAndRotation(Setup.Location, Setup.Rotation);
		Quad->SetRelativeScale3D(Setup.Scale);
		Quad->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Quad->SetCastShadow(false);
		Quad->SetCanEverAffectNavigation(false);
		Quad->SetGenerateOverlapEvents(false);
		Quad->SetHiddenInGame(true);

		// first person flashes follow the first person weapon rendering and are only seen by the owner.
		// Third person flashes (bots) are seen by everyone
		if (bFirstPerson)
		{
			Quad->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
			Quad->SetOnlyOwnerSee(true);
		}

		Quad->RegisterComponent();
		Quads.Add(Quad);
	}

	if (LightIntensity > 0.0f)
	{
		Light = NewObject<UPointLightComponent>(Owner);
		Light->SetupAttachment(this);
		Light->SetRelativeLocation(FVector(8.0f, 0.0f, 0.0f));
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(LightIntensity);
		Light->SetAttenuationRadius(LightRadius);
		Light->SetLightColor(LightColor);
		Light->SetCastShadows(false);
		Light->SetVolumetricScatteringIntensity(0.0f);
		Light->SetVisibility(false);
		Light->RegisterComponent();
	}

	bBuilt = true;
}

void UShooterMuzzleFlashComponent::Flash()
{
	if (!bBuilt || !GetWorld())
	{
		return;
	}

	// a different flash on each shot: roll, size, length of the flame, and the drawing itself (seed read by the materials)
	SetRelativeRotation(FRotator(0.0f, 0.0f, FMath::FRandRange(0.0f, 360.0f)));
	SetRelativeScale3D(FVector(FMath::FRandRange(0.75f, 1.3f), FMath::FRandRange(0.85f, 1.15f), FMath::FRandRange(0.85f, 1.15f)));

	for (UStaticMeshComponent* Quad : Quads)
	{
		Quad->SetCustomPrimitiveDataFloat(0, FMath::FRand());
		Quad->SetHiddenInGame(false);
	}

	if (Light)
	{
		Light->SetIntensity(LightIntensity * FMath::FRandRange(0.75f, 1.2f));
		Light->SetVisibility(true);
	}

	GetWorld()->GetTimerManager().SetTimer(HideTimer, this, &UShooterMuzzleFlashComponent::HideFlash, FlashDuration, false);
}

void UShooterMuzzleFlashComponent::HideFlash()
{
	for (UStaticMeshComponent* Quad : Quads)
	{
		if (Quad)
		{
			Quad->SetHiddenInGame(true);
		}
	}

	if (Light)
	{
		Light->SetVisibility(false);
	}
}

void UShooterMuzzleFlashComponent::OnRegister()
{
	Super::OnRegister();

	if (GetWorld() && GetWorld()->IsGameWorld())
	{
		LoadedFlashMaterial = FlashMaterial.LoadSynchronous();
		LoadedFlashSideMaterial = FlashSideMaterial.LoadSynchronous();
	}
}

void UShooterMuzzleFlashComponent::OnUnregister()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(HideTimer);
	}

	Super::OnUnregister();
}
