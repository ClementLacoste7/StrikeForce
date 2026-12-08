// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterImpactFX.h"
#include "ShooterWeather.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

AShooterImpactFX::AShooterImpactFX()
{
	// animated by its material, destroyed by its life span. Lot 23: it ticks only when it moves (SetMotion)
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	Quad = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Quad"));
	RootComponent = Quad;

	Quad->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Quad->SetCastShadow(false);
	Quad->SetCanEverAffectNavigation(false);
	Quad->SetGenerateOverlapEvents(false);

	// engine plane: 100 x 100 cm, facing +Z
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneMesh(TEXT("/Engine/BasicShapes/Plane.Plane"));

	if (PlaneMesh.Succeeded())
	{
		Quad->SetStaticMesh(PlaneMesh.Object);
	}

	PuffMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/M_SF_ImpactPuff.M_SF_ImpactPuff")));
	DustMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/M_SF_ImpactDust.M_SF_ImpactDust")));
	SprayMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/M_SF_ImpactSpray.M_SF_ImpactSpray")));
}

TArray<UObject*> AShooterImpactFX::LoadMaterials()
{
	const AShooterImpactFX* Defaults = GetDefault<AShooterImpactFX>();

	return { Defaults->PuffMaterial.LoadSynchronous(), Defaults->DustMaterial.LoadSynchronous(), Defaults->SprayMaterial.LoadSynchronous() };
}

void AShooterImpactFX::StartPuff(const FLinearColor& Color, float Size, float Growth, float Duration)
{
	// Lot 20: dust is lit by the scene; a color above 1 glows by itself (sparks) and keeps the unlit material
	const bool bGlows = Color.GetMax() > 1.0f;
	UMaterialInterface* Material = bGlows ? nullptr : DustMaterial.LoadSynchronous();

	if (!Material)
	{
		Material = PuffMaterial.LoadSynchronous();
	}

	if (!Material || !GetWorld())
	{
		Destroy();
		return;
	}

	Quad->SetMaterial(0, Material);
	Quad->SetWorldScale3D(FVector(Size / 100.0f));
	EffectKind = 0;
	SpawnTime = GetWorld()->GetTimeSeconds();

	// the material animates the puff from these values
	Quad->SetCustomPrimitiveDataFloat(0, GetWorld()->GetTimeSeconds());
	Quad->SetCustomPrimitiveDataFloat(1, Duration);
	Quad->SetCustomPrimitiveDataFloat(2, Growth);
	Quad->SetCustomPrimitiveDataVector4(3, FVector4(Color.R, Color.G, Color.B, Color.A));

	SetLifeSpan(Duration + 0.05f);
}

void AShooterImpactFX::StartSpray(const FLinearColor& Color, float Length, float Duration, float Streaks)
{
	UMaterialInterface* Material = SprayMaterial.LoadSynchronous();

	if (!Material || !GetWorld())
	{
		Destroy();
		return;
	}

	// the quad lies along the jet (X of the actor): the material draws a cone opening away from the surface
	constexpr float WidthRatio = 0.8f;

	Quad->SetMaterial(0, Material);
	Quad->SetWorldScale3D(FVector(Length / 100.0f, Length * WidthRatio / 100.0f, 1.0f));
	EffectKind = 1;
	SpawnTime = GetWorld()->GetTimeSeconds();

	Quad->SetCustomPrimitiveDataFloat(0, GetWorld()->GetTimeSeconds());
	Quad->SetCustomPrimitiveDataFloat(1, Duration);
	Quad->SetCustomPrimitiveDataFloat(2, Streaks);
	Quad->SetCustomPrimitiveDataVector4(3, FVector4(Color.R, Color.G, Color.B, Color.A));
	Quad->SetCustomPrimitiveDataFloat(7, FMath::FRand());

	SetLifeSpan(Duration + 0.05f);
}

void AShooterImpactFX::SetFirstPerson()
{
	Quad->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
	Quad->SetOnlyOwnerSee(true);
}

void AShooterImpactFX::SetMotion(const FVector& InBurst, float InSlowdown, const FVector& InDrift, float InGravity, bool bInAlongVelocity)
{
	Burst = InBurst;
	Slowdown = FMath::Max(0.0f, InSlowdown);
	Drift = InDrift;
	Gravity = InGravity;
	bAlongVelocity = bInAlongVelocity;
	Fall = FVector::ZeroVector;
	Age = 0.0f;
	CurrentVelocity = Burst + Drift;

	if (bAlongVelocity)
	{
		EffectKind = 2;
	}

	// a puff seen for a second or more turns with the camera, or it would be seen edge on once the player has moved
	bFaceCamera = !bAlongVelocity && EffectKind == 0 && GetLifeSpan() > 0.8f;
	SetActorTickEnabled(true);
}

void AShooterImpactFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	Age += DeltaSeconds;
	Fall.Z -= Gravity * DeltaSeconds;
	CurrentVelocity = Burst / (1.0f + Slowdown * Age) + Drift + Fall;
	const FVector Location = GetActorLocation() + CurrentVelocity * DeltaSeconds;

	if (!bAlongVelocity && !bFaceCamera)
	{
		SetActorLocation(Location);
		return;
	}

	FVector ToCamera = -CurrentVelocity.GetSafeNormal();

	if (const APlayerCameraManager* CameraManager = UGameplayStatics::GetPlayerCameraManager(this, 0))
	{
		ToCamera = (CameraManager->GetCameraLocation() - Location).GetSafeNormal(UE_SMALL_NUMBER, ToCamera);
	}

	// a spark: its streak along where it flies, turned around it to face the camera; a puff: its face to the camera
	const FRotator Rotation = bAlongVelocity ? FRotationMatrix::MakeFromXZ(CurrentVelocity.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector), ToCamera).Rotator()
		: FRotationMatrix::MakeFromZ(ToCamera).Rotator();
	SetActorLocationAndRotation(Location, Rotation);
}

AShooterImpactFX* AShooterImpactFX::SpawnMovingPuff(UWorld* World, const FShooterImpactEffect& Effect, const FVector& Location, const FVector& InBurst, float InSlowdown, float WindShare, float Rise)
{
	if (!World || Effect.PuffColor.A <= 0.0f || Effect.PuffSize <= 0.0f)
	{
		return nullptr;
	}

	FVector ToCamera = FVector::UpVector;

	if (const APlayerCameraManager* CameraManager = UGameplayStatics::GetPlayerCameraManager(World, 0))
	{
		ToCamera = (CameraManager->GetCameraLocation() - Location).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AShooterImpactFX* Puff = World->SpawnActor<AShooterImpactFX>(AShooterImpactFX::StaticClass(), Location, FRotationMatrix::MakeFromZ(ToCamera).Rotator(), SpawnParams);

	if (Puff)
	{
		Puff->StartPuff(Effect.PuffColor, Effect.PuffSize, Effect.PuffGrowth, Effect.PuffDuration);

		if (IsValid(Puff))
		{
			Puff->SetMotion(InBurst, InSlowdown, AShooterWeather::GetWorldWind(World) * WindShare + FVector(0.0, 0.0, Rise));
		}
	}

	return Puff;
}

void AShooterImpactFX::SpawnImpact(UWorld* World, const FShooterImpactEffect& Effect, const FVector& Location, const FVector& Normal, USoundAttenuation* Attenuation, bool bLeaveDecal)
{
	if (!World)
	{
		return;
	}

	const FVector SafeNormal = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

	// bullet hole, projected into the surface with a random rotation. Small decals are culled at distance
	if (bLeaveDecal && Effect.DecalMaterial && Effect.DecalSize > 0.0f && Effect.DecalLifetime > 0.0f)
	{
		constexpr float FadeTime = 1.5f;

		FRotator DecalRotation = (-SafeNormal).Rotation();
		DecalRotation.Roll = FMath::FRandRange(0.0f, 360.0f);

		const float HalfSize = Effect.DecalSize * 0.5f;

		if (UDecalComponent* Decal = UGameplayStatics::SpawnDecalAtLocation(World, Effect.DecalMaterial, FVector(4.0f, HalfSize, HalfSize), Location, DecalRotation, Effect.DecalLifetime + FadeTime))
		{
			Decal->SetFadeOut(Effect.DecalLifetime, FadeTime, false);
			Decal->SetFadeScreenSize(0.002f);

			// Lot 18: at most MaxBulletDecals bullet holes alive: in a 10 bot fight the holes of the last 10 s added a
			// draw call each and cost several frames per second. The oldest one leaves first
			static TArray<TWeakObjectPtr<UDecalComponent>> LiveDecals;
			constexpr int32 MaxBulletDecals = 64;
			LiveDecals.RemoveAll([](const TWeakObjectPtr<UDecalComponent>& Old) { return !Old.IsValid(); });
			LiveDecals.Add(Decal);
			while (LiveDecals.Num() > MaxBulletDecals)
			{
				if (UDecalComponent* Oldest = LiveDecals[0].Get())
				{
					Oldest->DestroyComponent();
				}
				LiveDecals.RemoveAt(0);
			}
		}
	}

	FVector ToCamera = SafeNormal;
	float CameraDistance = 0.0f;

	if (const APlayerCameraManager* CameraManager = UGameplayStatics::GetPlayerCameraManager(World, 0))
	{
		const FVector Offset = CameraManager->GetCameraLocation() - Location;
		CameraDistance = static_cast<float>(Offset.Size());
		ToCamera = Offset.GetSafeNormal(UE_SMALL_NUMBER, SafeNormal);
	}

	// dust puff or sparks, facing the local player's camera
	if (Effect.PuffColor.A > 0.0f && Effect.PuffSize > 0.0f)
	{
		const FVector PuffLocation = Location + SafeNormal * (Effect.PuffSize * 0.5f);
		const FRotator PuffRotation = FRotationMatrix::MakeFromZ(ToCamera).Rotator();

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		if (AShooterImpactFX* Puff = World->SpawnActor<AShooterImpactFX>(AShooterImpactFX::StaticClass(), PuffLocation, PuffRotation, SpawnParams))
		{
			Puff->StartPuff(Effect.PuffColor, Effect.PuffSize, Effect.PuffGrowth, Effect.PuffDuration);

			// Lot 23: dust leaves the surface along its normal, slows down, then rises a little and drifts with the wind.
			// A glowing puff (the flash of sparks) stays where it is
			if (IsValid(Puff) && Effect.PuffColor.GetMax() <= 1.0f)
			{
				Puff->SurfaceNormal = SafeNormal;
				Puff->SetMotion(SafeNormal * (Effect.PuffSize * 2.5f), 5.0f, AShooterWeather::GetWorldWind(World) * 0.3f + FVector(0.0, 0.0, 12.0));
			}
		}
	}

	// Lot 20: jet along the normal, on a quad that stands on the surface and turns around the normal to face the camera.
	// Seen along the normal it would be a line, and far away a few pixels: the puff alone is drawn then
	constexpr float MaxSprayDistance = 6000.0f;

	if (Effect.SprayColor.A > 0.0f && Effect.SprayLength > 0.0f && CameraDistance < MaxSprayDistance
		&& FMath::Abs(FVector::DotProduct(ToCamera, SafeNormal)) < 0.92f)
	{
		const FRotator SprayRotation = FRotationMatrix::MakeFromXZ(SafeNormal, ToCamera).Rotator();
		const FVector SprayLocation = Location + SafeNormal * (Effect.SprayLength * 0.5f);

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		if (AShooterImpactFX* Spray = World->SpawnActor<AShooterImpactFX>(AShooterImpactFX::StaticClass(), SprayLocation, SprayRotation, SpawnParams))
		{
			Spray->StartSpray(Effect.SprayColor, Effect.SprayLength, Effect.SprayDuration, Effect.SprayStreaks);
			Spray->SurfaceNormal = SafeNormal;
		}
	}

	// Lot 23: sparks out of metal: a few short glowing streaks thrown out of the surface, that fall as they fly
	constexpr int32 SparkCount = 5;
	constexpr float MaxSparkDistance = 4000.0f;

	if (Effect.SprayStreaks >= 0.5f && Effect.SprayColor.GetMax() > 1.0f && Effect.SprayColor.A > 0.0f && CameraDistance < MaxSparkDistance)
	{
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		for (int32 Index = 0; Index < SparkCount; ++Index)
		{
			const FVector Out = (SafeNormal + FMath::VRand() * 0.8f).GetSafeNormal(UE_SMALL_NUMBER, SafeNormal);
			const FVector Direction = (Out | SafeNormal) > 0.15f ? Out : (Out + SafeNormal * 0.6f).GetSafeNormal();
			const FVector Start = Location + SafeNormal * 2.0f;

			if (AShooterImpactFX* Spark = World->SpawnActor<AShooterImpactFX>(AShooterImpactFX::StaticClass(), Start, FRotationMatrix::MakeFromXZ(Direction, ToCamera).Rotator(), SpawnParams))
			{
				Spark->StartSpray(Effect.SprayColor, FMath::FRandRange(9.0f, 16.0f), FMath::FRandRange(0.18f, 0.34f), 1.0f);

				if (IsValid(Spark))
				{
					Spark->SurfaceNormal = SafeNormal;
					Spark->SetMotion(Direction * FMath::FRandRange(450.0f, 1000.0f), 1.5f, FVector::ZeroVector, 980.0f, true);
				}
			}
		}
	}

	if (Effect.Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(World, Effect.Sound, Location, Effect.SoundVolume, Effect.SoundPitch * FMath::FRandRange(0.92f, 1.08f), 0.0f, Attenuation);
	}

	if (Effect.LayerSound)
	{
		UGameplayStatics::PlaySoundAtLocation(World, Effect.LayerSound, Location, Effect.LayerVolume, FMath::FRandRange(0.95f, 1.05f), 0.0f, Attenuation);
	}
}
