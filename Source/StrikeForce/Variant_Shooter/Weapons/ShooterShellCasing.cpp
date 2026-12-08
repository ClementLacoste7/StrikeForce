// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterShellCasing.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "GameFramework/RotatingMovementComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraComponent.h"
#include "HAL/PlatformMisc.h"

AShooterShellCasing::AShooterShellCasing()
{
	// Lot 24, cycle 41: a casing of the player ticks in the air to keep out of the eye (Launch turns it on)
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	// prototyping cylinder: radius 50, height 100, pivot at the base center. Lying along X and centered on the root
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Root);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCanEverAffectNavigation(false);
	Mesh->SetGenerateOverlapEvents(false);
	Mesh->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderMesh(TEXT("/Game/LevelPrototyping/Meshes/SM_Cylinder.SM_Cylinder"));

	if (CylinderMesh.Succeeded())
	{
		Mesh->SetStaticMesh(CylinderMesh.Object);
	}

	Movement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Movement"));
	Movement->SetUpdatedComponent(Root);
	Movement->ProjectileGravityScale = 1.0f;
	Movement->bRotationFollowsVelocity = false;
	Movement->InitialSpeed = 0.0f;
	Movement->MaxSpeed = 0.0f;

	Spin = CreateDefaultSubobject<URotatingMovementComponent>(TEXT("Spin"));
	Spin->SetUpdatedComponent(Root);

	CasingMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/MI_SF_Brass.MI_SF_Brass")));

	static ConstructorHelpers::FObjectFinder<USoundBase> ShellFloor(TEXT("/Game/Audio/Weapons/SCUE_Shell_Floor.SCUE_Shell_Floor"));
	static ConstructorHelpers::FObjectFinder<USoundBase> ShellMetal(TEXT("/Game/Audio/Weapons/SCUE_Shell_Metal.SCUE_Shell_Metal"));
	FloorSound = ShellFloor.Object;
	MetalFloorSound = ShellMetal.Object;
}

void AShooterShellCasing::SetCasingMesh(UStaticMesh* InMesh, float InDiameter)
{
	CasingMesh = InMesh;
	Diameter = InDiameter;
}

void AShooterShellCasing::Launch(const FVector& Velocity, bool bFirstPerson, float LifeTime)
{
	if (CasingMesh)
	{
		// Lot 24: a modelled casing, already centered and at its size: its axis turned along X, its own materials
		Mesh->SetStaticMesh(CasingMesh);
		Mesh->SetRelativeScale3D(FVector::OneVector);
		Mesh->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
		Mesh->SetRelativeLocation(FVector::ZeroVector);
	}
	else
	{
		// size the cylinder and center it on the root, axis along X
		Mesh->SetRelativeScale3D(FVector(Diameter / 100.0f, Diameter / 100.0f, Length / 100.0f));
		Mesh->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
		Mesh->SetRelativeLocation(FVector(-Length * 0.5f, 0.0f, 0.0f));

		if (UMaterialInterface* Material = CasingMaterial.LoadSynchronous())
		{
			Mesh->SetMaterial(0, Material);
		}
	}

	if (bFirstPerson)
	{
		Mesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
	}

	Movement->Velocity = Velocity;
	LaunchVelocity = Velocity;
	Spin->RotationRate = FRotator(FMath::FRandRange(-900.0f, 900.0f), FMath::FRandRange(600.0f, 1400.0f), FMath::FRandRange(-600.0f, 600.0f));

	SetLifeSpan(LifeTime);

	// Lot 24, cycle 41: thrown by the player, it is watched until it lies on the floor. SF_CASING_NEAREYE (cm) for the tests
	static const FString NearEyeSetting = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_CASING_NEAREYE"));
	if (!NearEyeSetting.IsEmpty())
	{
		NearEyeDistance = FCString::Atof(*NearEyeSetting);
	}

	FVector Eye;
	if (bFirstPerson && GetEyeLocation(Eye))
	{
		LaunchEyeDistance = static_cast<float>(FVector::Dist(GetActorLocation(), Eye));
		NearestEyeDistance = LaunchEyeDistance;
		SetActorTickEnabled(NearEyeDistance > 0.0f);
	}

	// the casing has no collision: find the floor once and time the tinkle on the fall. No sound without a floor below
	const FVector Start = GetActorLocation();
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShellCasingFloor), false, this);
	Params.bReturnPhysicalMaterial = true;

	if (!GetWorld()->LineTraceSingleByObjectType(Hit, Start, Start - FVector(0.0f, 0.0f, 400.0f), FCollisionObjectQueryParams(ECC_WorldStatic), Params))
	{
		return;
	}

	// height + vz t - g t^2 / 2 = 0
	const float Gravity = FMath::Max(1.0f, FMath::Abs(GetWorld()->GetGravityZ()) * Movement->ProjectileGravityScale);
	const float Height = static_cast<float>(Start.Z - Hit.ImpactPoint.Z);
	const float RisingSpeed = static_cast<float>(Velocity.Z);
	const float FallTime = (RisingSpeed + FMath::Sqrt(RisingSpeed * RisingSpeed + 2.0f * Gravity * Height)) / Gravity;

	// Lot 20: the casing lives until it reaches the floor, within reason: it used to vanish in the air at LifeTime, and
	// from the hip that was just before its tinkle (0.6 s of fall from the shoulder), so most casings made no sound
	constexpr float MaxLifeTime = 1.5f;

	if (FallTime > MaxLifeTime)
	{
		return;
	}

	SetLifeSpan(FMath::Max(LifeTime, FallTime) + 0.03f);

	// Lot 23: it bounces on the floor and lies there a moment (it went through the floor until Lot 22)
	FloorZ = static_cast<float>(Hit.ImpactPoint.Z);

	if (RestTime > 0.0f)
	{
		SetLifeSpan(FallTime + 0.25f + RestTime);
		GetWorldTimerManager().SetTimer(FloorTimer, this, &AShooterShellCasing::HitFloor, FMath::Max(FallTime, 0.01f), false);
	}

	if (!FloorSound && !MetalFloorSound)
	{
		return;
	}

	const FVector Landing(Start.X + Velocity.X * FallTime, Start.Y + Velocity.Y * FallTime, Hit.ImpactPoint.Z);
	const EPhysicalSurface Surface = UPhysicalMaterial::DetermineSurfaceType(Hit.PhysMaterial.Get());

	GetWorldTimerManager().SetTimer(FloorSoundTimer, FTimerDelegate::CreateUObject(this, &AShooterShellCasing::PlayFloorSound, Landing, static_cast<int32>(Surface)), FMath::Max(FallTime, 0.01f), false);
}

bool AShooterShellCasing::GetEyeLocation(FVector& OutEye) const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());

	if (!Pawn || !Pawn->IsLocallyControlled())
	{
		return false;
	}

	// the camera of the character, moved already this frame (the camera manager is updated after all the ticks)
	if (const UCameraComponent* Camera = Pawn->FindComponentByClass<UCameraComponent>())
	{
		OutEye = Camera->GetComponentLocation();
		return true;
	}

	const APlayerController* Controller = Cast<APlayerController>(Pawn->GetController());

	if (!Controller || !Controller->PlayerCameraManager)
	{
		return false;
	}

	OutEye = Controller->PlayerCameraManager->GetCameraLocation();
	return true;
}

void AShooterShellCasing::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	FVector Eye;

	// lying on the floor it is far below the eye: drawn, no more checks
	if (FloorHits >= 2 || !GetEyeLocation(Eye))
	{
		if (bEyeHidden)
		{
			bEyeHidden = false;
			Mesh->SetVisibility(true);
		}

		SetActorTickEnabled(false);
		return;
	}

	const float Distance = static_cast<float>(FVector::Dist(GetActorLocation(), Eye));
	NearestEyeDistance = FMath::Min(NearestEyeDistance, Distance);

	// not drawn within the distance once nearer than where it was thrown (aiming, the port is 15 cm from the eye and the
	// casing goes away from it), drawn again 4 cm further out
	const float Limit = FMath::Min(NearEyeDistance, LaunchEyeDistance - 1.0f);

	if (!bEyeHidden && Distance < Limit)
	{
		bEyeHidden = true;
		Mesh->SetVisibility(false);
	}
	else if (bEyeHidden && Distance > Limit + 4.0f)
	{
		bEyeHidden = false;
		Mesh->SetVisibility(true);
	}

	if (bEyeHidden)
	{
		++EyeHiddenFrames;
	}
}

void AShooterShellCasing::HitFloor()
{
	++FloorHits;
	FVector Location = GetActorLocation();
	Location.Z = FloorZ + Diameter * 0.5f;
	SetActorLocation(Location);

	// on the floor it is a thing of the world, no longer drawn with the weapon
	Mesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::None);

	const FVector Arrival = Movement->Velocity;

	if (FloorHits == 1 && Arrival.Z < -60.0f)
	{
		// a low hop, slower along the floor, spinning less
		const float Up = static_cast<float>(-Arrival.Z) * 0.25f;
		Movement->Velocity = FVector(Arrival.X * 0.3, Arrival.Y * 0.3, Up);
		Spin->RotationRate = Spin->RotationRate * 0.4f;
		const float Gravity = FMath::Max(1.0f, FMath::Abs(GetWorld()->GetGravityZ()) * Movement->ProjectileGravityScale);
		GetWorldTimerManager().SetTimer(FloorTimer, this, &AShooterShellCasing::HitFloor, FMath::Max(2.0f * Up / Gravity, 0.01f), false);
		return;
	}

	// it lies on its side, along where it was going
	FloorHits = 2;
	Movement->StopMovementImmediately();
	Movement->Deactivate();
	Spin->RotationRate = FRotator::ZeroRotator;
	Spin->Deactivate();
	SetActorRotation(FRotator(0.0f, GetActorRotation().Yaw, 0.0f));
}

void AShooterShellCasing::PlayFloorSound(FVector Location, int32 Surface)
{
	const bool bMetal = Surface == SurfaceType2;
	const bool bSoft = Surface == SurfaceType4;
	USoundBase* Sound = (bMetal && MetalFloorSound) ? MetalFloorSound.Get() : FloorSound.Get();

	if (Sound)
	{
		// on the ground of the quarry a casing lands with a dull tick, not a ring
		const float Volume = FloorSoundVolume * (bSoft ? 0.35f : 1.0f);
		const float Pitch = FMath::FRandRange(0.94f, 1.06f) * (bSoft ? 0.8f : 1.0f);
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Location, Volume, Pitch);
	}
}
