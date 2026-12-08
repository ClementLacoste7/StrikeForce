// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterMovementTestLibrary.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "PhysicalMaterials/PhysicalMaterial.h"

AActor* UShooterMovementTestLibrary::SpawnTestBox(const UObject* WorldContextObject, FVector Location, FVector Size, float Pitch, UPhysicalMaterial* PhysicalMaterial)
{
	UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));

	if (!World || !Cube)
	{
		return nullptr;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// the engine cube is 100 cm, centered
	const FTransform Transform(FRotator(Pitch, 0.0f, 0.0f), Location, Size / 100.0f);
	AStaticMeshActor* Box = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), Transform, Params);

	if (!Box)
	{
		return nullptr;
	}

	UStaticMeshComponent* Mesh = Box->GetStaticMeshComponent();
	Mesh->SetMobility(EComponentMobility::Movable);
	Mesh->SetStaticMesh(Cube);
	Mesh->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);

	if (PhysicalMaterial)
	{
		Mesh->SetPhysMaterialOverride(PhysicalMaterial);
	}

	return Box;
}

TArray<FString> UShooterMovementTestLibrary::GetStandingBlockers(ACharacter* Character)
{
	TArray<FString> Names;

	if (!Character || !Character->GetCapsuleComponent() || !Character->GetCharacterMovement())
	{
		return Names;
	}

	const UCapsuleComponent* Capsule = Character->GetCapsuleComponent();
	const ACharacter* Defaults = Character->GetClass()->GetDefaultObject<ACharacter>();
	const float StandingHalfHeight = Defaults->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() * Capsule->GetShapeScale();
	const float Radius = Capsule->GetScaledCapsuleRadius();

	// feet where they are
	const FVector Center = Character->GetActorLocation() + FVector(0.0f, 0.0f, StandingHalfHeight - Capsule->GetScaledCapsuleHalfHeight());

	FCollisionQueryParams Params(SCENE_QUERY_STAT(StandingBlockers), false, Character);
	FCollisionResponseParams Response;
	Character->GetCharacterMovement()->InitCollisionParams(Params, Response);

	TArray<FOverlapResult> Overlaps;
	Character->GetWorld()->OverlapMultiByChannel(Overlaps, Center, FQuat::Identity, Capsule->GetCollisionObjectType(), FCollisionShape::MakeCapsule(Radius, StandingHalfHeight), Params, Response);

	for (const FOverlapResult& Overlap : Overlaps)
	{
		if (Overlap.bBlockingHit)
		{
			Names.Add(FString::Printf(TEXT("%s/%s"), *GetNameSafe(Overlap.GetActor()), *GetNameSafe(Overlap.GetComponent())));
		}
	}

	return Names;
}
