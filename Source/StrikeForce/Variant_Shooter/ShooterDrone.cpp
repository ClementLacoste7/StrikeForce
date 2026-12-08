// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterDrone.h"
#include "ShooterGameState.h"
#include "ShooterProjectile.h"
#include "ShooterProjectilePool.h"
#include "ShooterWeapon.h"
#include "StrikeForceCharacter.h"
#include "EngineUtils.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

AShooterDrone::AShooterDrone()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	RootComponent = Body;
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	Body->SetCastShadow(true);

	Beacon = CreateDefaultSubobject<UPointLightComponent>(TEXT("Beacon"));
	Beacon->SetupAttachment(Body);
	Beacon->SetRelativeLocation(FVector(0.0f, 0.0f, -70.0f));
	Beacon->SetIntensityUnits(ELightUnits::Candelas);
	Beacon->SetIntensity(0.0f);
	Beacon->SetLightColor(FLinearColor(1.0f, 0.08f, 0.04f));
	Beacon->SetAttenuationRadius(1500.0f);
	Beacon->SetCastShadows(false);

	GunFlash = CreateDefaultSubobject<UPointLightComponent>(TEXT("GunFlash"));
	GunFlash->SetupAttachment(Body);
	GunFlash->SetRelativeLocation(FVector(120.0f, 0.0f, -60.0f));
	GunFlash->SetIntensityUnits(ELightUnits::Candelas);
	GunFlash->SetIntensity(0.0f);
	GunFlash->SetLightColor(FLinearColor(1.0f, 0.78f, 0.45f));
	GunFlash->SetAttenuationRadius(2500.0f);
	GunFlash->SetCastShadows(false);
}

void AShooterDrone::StartArmedWatch(const FVector& Center, float Seconds, AController* InGunner)
{
	bArmed = true;
	Gunner = InGunner;
	GunnerTeam = (InGunner && InGunner->GetPawn()) ? ShooterTeams::GetActorTeam(InGunner->GetPawn()) : INDEX_NONE;

	// its gun is the rifle of the game: the same bullet, the same damage, the same shot heard by the others
	GunClass = LoadClass<AShooterWeapon>(nullptr, TEXT("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle.BP_ShooterWeapon_Rifle_C"));

	if (GunClass)
	{
		BulletClass = GunClass->GetDefaultObject<AShooterWeapon>()->GetProjectileClass();
	}

	ShotSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Weapons/SCUE_Rifle_Fire_3P.SCUE_Rifle_Fire_3P"), nullptr, LOAD_NoWarn | LOAD_Quiet);

	StartWatch(Center, Seconds);
	NextShotTime = StartTime + TransitTime + 1.0;
}

AActor* AShooterDrone::FindTarget() const
{
	const FVector From = GetActorLocation() + FVector(0.0, 0.0, -80.0);
	AActor* Best = nullptr;
	double BestDistance = TNumericLimits<double>::Max();

	for (TActorIterator<AStrikeForceCharacter> It(GetWorld()); It; ++It)
	{
		AStrikeForceCharacter* Fighter = *It;
		const int32 Team = ShooterTeams::GetActorTeam(Fighter);

		if (Team == INDEX_NONE || Team == GunnerTeam || !ShooterTeams::IsActorAlive(Fighter))
		{
			continue;
		}

		const double Distance = FVector::DistSquared(Fighter->GetActorLocation(), From);

		if (Distance >= BestDistance)
		{
			continue;
		}

		// seen from the drone: nothing between it and the chest of the fighter (a roof hides who stands under it)
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(DroneSight), false, this);
		Params.AddIgnoredActor(Fighter);

		if (!GetWorld()->LineTraceSingleByChannel(Hit, From, Fighter->GetActorLocation() + FVector(0.0, 0.0, 30.0), ECC_Visibility, Params))
		{
			BestDistance = Distance;
			Best = Fighter;
		}
	}

	return Best;
}

void AShooterDrone::FireAt(const AActor* Target)
{
	APawn* GunnerPawn = Gunner.IsValid() ? Gunner->GetPawn() : nullptr;

	if (!Target || !BulletClass || !GunnerPawn)
	{
		return;
	}

	float BulletSpeed = 0.0f;
	const FShooterShotDamage Damage = AShooterWeapon::GetClassShotDamage(GunClass, &BulletSpeed);
	BulletSpeed = BulletSpeed > 0.0f ? BulletSpeed : 40000.0f;

	// where the target will be when the bullet gets there, in a small cone
	const FVector Muzzle = GetActorLocation() + FVector(0.0, 0.0, -80.0);
	const FVector Chest = Target->GetActorLocation() + FVector(0.0, 0.0, 30.0);
	const FVector Lead = Chest + Target->GetVelocity() * (FVector::Dist(Chest, Muzzle) / BulletSpeed);
	const FVector Direction = FMath::VRandCone((Lead - Muzzle).GetSafeNormal(), FMath::DegreesToRadians(ShotSpread));

	if (AShooterProjectile* Bullet = UShooterProjectilePool::AcquireProjectile(GetWorld(), BulletClass, FTransform(Direction.Rotation(), Muzzle), GunnerPawn, GunnerPawn))
	{
		Bullet->InitializeShot(Damage, 15000.0f, BulletSpeed);
	}

	++ShotsFired;
	FlashUntil = GetWorld()->GetTimeSeconds() + 0.05;

	if (ShotSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ShotSound, Muzzle, 1.0f, FMath::FRandRange(0.97f, 1.03f));
	}
}

void AShooterDrone::UpdateGun(double Now)
{
	if (Now < NextShotTime)
	{
		return;
	}

	AActor* Target = BurstLeft > 0 ? BurstTarget.Get() : nullptr;

	if (!Target || !ShooterTeams::IsActorAlive(Target))
	{
		Target = FindTarget();
		BurstTarget = Target;
		BurstLeft = Target ? BurstShots : 0;
		TargetsEngaged += Target ? 1 : 0;
	}

	if (!Target)
	{
		// nobody in sight: it looks again a moment later
		NextShotTime = Now + 0.4;
		return;
	}

	FireAt(Target);
	--BurstLeft;
	NextShotTime = Now + (BurstLeft > 0 ? ShotInterval : BurstInterval);
}

void AShooterDrone::StartWatch(const FVector& Center, float Seconds)
{
	WatchCenter = Center;
	WatchSeconds = FMath::Max(Seconds, 1.0f);
	StartTime = GetWorld()->GetTimeSeconds();
	StartAngle = FMath::FRandRange(0.0f, 2.0f * UE_PI);

	if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shared/Streaks/SM_SF_Drone.SM_SF_Drone"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Body->SetStaticMesh(Mesh);
	}

	// its propeller, heard from the ground when it passes over (the sound stops with the drone)
	if (USoundBase* Hum = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Streaks/SW_SF_Drone_Loop.SW_SF_Drone_Loop"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		USoundAttenuation* Reach = LoadObject<USoundAttenuation>(nullptr, TEXT("/Game/Weapons/Shared/Audio/ATT_SF_Gunshot.ATT_SF_Gunshot"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		UGameplayStatics::SpawnSoundAttached(Hum, Body, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, 0.55f, 1.0f, 0.0f, Reach);
	}

	SetActorTickEnabled(true);
	SetLifeSpan(WatchSeconds + TransitTime + 0.5f);
	Tick(0.0f);
}

bool AShooterDrone::IsOnStation() const
{
	const float Time = GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds() - StartTime) : 0.0f;
	return WatchSeconds > 0.0f && Time < WatchSeconds;
}

FVector AShooterDrone::GetDroneLocation() const
{
	return GetActorLocation();
}

void AShooterDrone::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float Time = static_cast<float>(GetWorld()->GetTimeSeconds() - StartTime);

	// around the center of the watch, counter clockwise seen from above (the armed drone lower and tighter)
	const float Circle = bArmed ? ArmedRadius : Radius;
	const float Angle = StartAngle + Time * Speed / Circle;
	const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0.0f);
	const FVector Along(-Out.Y, Out.X, 0.0f);
	FVector Where = WatchCenter + Out * Circle + FVector(0.0f, 0.0f, bArmed ? ArmedHeight : Height);
	float Pitch = 0.0f;

	// it comes in from further out and higher, and leaves the same way
	const float In = 1.0f - FMath::Clamp(Time / TransitTime, 0.0f, 1.0f);
	const float Leaving = FMath::Clamp((Time - WatchSeconds) / TransitTime, 0.0f, 1.0f);
	const float Far = FMath::Max(In * In, Leaving * Leaving);
	Where += Out * (Far * 14000.0f) + FVector(0.0f, 0.0f, Far * 4000.0f);
	Pitch = (Leaving > 0.0f ? 8.0f : -6.0f) * Far;

	// banked into its turn: the center of the circle is on its right, the right side dips (a positive roll). Lot 23: it
	// leaned the other way until Lot 22
	SetActorLocationAndRotation(Where, FRotator(Pitch, Along.Rotation().Yaw, 14.0f));

	// two short flashes a second and a half
	const float Phase = FMath::Fmod(Time, 1.5f);
	Beacon->SetIntensity((Phase < 0.07f || (Phase > 0.2f && Phase < 0.27f)) ? 90.0f : 0.0f);

	// the armed drone fires while it is on station
	if (bArmed)
	{
		const double Now = GetWorld()->GetTimeSeconds();

		if (Time > TransitTime && Time < WatchSeconds)
		{
			UpdateGun(Now);
		}

		GunFlash->SetIntensity(Now < FlashUntil ? 2500.0f : 0.0f);
	}
}
