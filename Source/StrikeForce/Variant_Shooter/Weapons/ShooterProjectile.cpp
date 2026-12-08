// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterProjectile.h"
#include "ShooterProjectilePool.h"
#include "ShooterBalanceData.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/DamageType.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/Controller.h"
#include "Engine/OverlapResult.h"
#include "Engine/DamageEvents.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "TimerManager.h"
#include "ShooterCharacter.h"
#include "ShooterNPC.h"
#include "ShooterPlayerController.h"
#include "ShooterImpactFX.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "UObject/ConstructorHelpers.h"

AShooterProjectile::AShooterProjectile()
{
	// Lot 16: bullets tick (body test along their path); the tick is only enabled for them, while they fly
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	PrimaryActorTick.TickGroup = TG_PostPhysics;

	// create the collision component and assign it as the root
	RootComponent = CollisionComponent = CreateDefaultSubobject<USphereComponent>(TEXT("Collision Component"));

	CollisionComponent->SetSphereRadius(16.0f);
	CollisionComponent->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	CollisionComponent->SetCollisionResponseToAllChannels(ECR_Block);
	CollisionComponent->CanCharacterStepUpOn = ECanBeCharacterBase::ECB_No;

	// create the projectile movement component. No need to attach it because it's not a Scene Component
	ProjectileMovement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Projectile Movement"));

	ProjectileMovement->InitialSpeed = 3000.0f;
	ProjectileMovement->MaxSpeed = 3000.0f;
	ProjectileMovement->bShouldBounce = true;

	// set the default damage type
	HitDamageType = UDamageType::StaticClass();

	// the hit result carries the physical material of the surface: it selects the impact effect
	CollisionComponent->bReturnMaterialOnMove = true;

	// Lot 16: the visible bullet and its light streak. Only drawn: no collision, no shadow
	BulletMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bullet Mesh"));
	BulletMesh->SetupAttachment(CollisionComponent);
	BulletMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BulletMesh->SetCastShadow(false);
	BulletMesh->SetCanEverAffectNavigation(false);

	TracerMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Tracer Mesh"));
	TracerMesh->SetupAttachment(CollisionComponent);
	TracerMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TracerMesh->SetCastShadow(false);
	TracerMesh->SetCanEverAffectNavigation(false);
	TracerMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> TracerShape(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	TracerMesh->SetStaticMesh(TracerShape.Object);

	BulletMeshAsset = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Projectile/SM_SF_Bullet.SM_SF_Bullet")));
	TracerMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Projectile/MI_SF_Tracer.MI_SF_Tracer")));

	// default impacts (Content/Weapons/Shared). Each projectile Blueprint can override them
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> ConcreteDecal(TEXT("/Game/Weapons/Shared/Materials/MI_SF_BulletHole_Concrete.MI_SF_BulletHole_Concrete"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> MetalDecal(TEXT("/Game/Weapons/Shared/Materials/MI_SF_BulletHole_Metal.MI_SF_BulletHole_Metal"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> WoodDecal(TEXT("/Game/Weapons/Shared/Materials/MI_SF_BulletHole_Wood.MI_SF_BulletHole_Wood"));
	// impact sounds (Content/Audio/Impacts, Lot 9): several takes per surface, picked at random
	static ConstructorHelpers::FObjectFinder<USoundBase> ConcreteSound(TEXT("/Game/Audio/Impacts/SCUE_Impact_Concrete.SCUE_Impact_Concrete"));
	static ConstructorHelpers::FObjectFinder<USoundBase> MetalSound(TEXT("/Game/Audio/Impacts/SCUE_Impact_Metal.SCUE_Impact_Metal"));
	static ConstructorHelpers::FObjectFinder<USoundBase> WoodSound(TEXT("/Game/Audio/Impacts/SCUE_Impact_Wood.SCUE_Impact_Wood"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BodySound(TEXT("/Game/Audio/Impacts/SCUE_Impact_Body.SCUE_Impact_Body"));
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> ImpactAttenuation(TEXT("/Game/Audio/Attenuation/ATT_SF_Impact.ATT_SF_Impact"));

	ImpactSoundAttenuation = ImpactAttenuation.Object;

	// Lot 20: hole in the ground. Quiet lookup: the asset is made by Tools/AssetSetup/setup_lot20_gunfeel.py
	static UMaterialInterface* DirtDecal = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/Shared/Materials/MI_SF_BulletHole_Dirt.MI_SF_BulletHole_Dirt"), nullptr, LOAD_NoWarn | LOAD_Quiet);

	// concrete and default: dark chipped hole, a cloud of pale dust that lingers and a jet of it thrown off the wall
	DefaultImpact.DecalMaterial = ConcreteDecal.Object;
	DefaultImpact.DecalSize = 7.0f;
	DefaultImpact.DecalLifetime = 18.0f;
	DefaultImpact.PuffColor = FLinearColor(0.86f, 0.84f, 0.78f, 0.9f);
	DefaultImpact.PuffSize = 16.0f;
	DefaultImpact.PuffGrowth = 2.8f;
	DefaultImpact.PuffDuration = 0.9f;
	DefaultImpact.SprayColor = FLinearColor(0.86f, 0.84f, 0.78f, 0.95f);
	DefaultImpact.SprayLength = 70.0f;
	DefaultImpact.SprayDuration = 0.4f;
	DefaultImpact.Sound = ConcreteSound.Object;

	// metal: small dark dent, a flash and a short shower of hot sparks
	FShooterImpactEffect MetalImpact;
	MetalImpact.DecalMaterial = MetalDecal.Object;
	MetalImpact.DecalSize = 4.0f;
	MetalImpact.DecalLifetime = 18.0f;
	MetalImpact.PuffColor = FLinearColor(4.0f, 1.6f, 0.45f, 1.0f);
	MetalImpact.PuffSize = 10.0f;
	MetalImpact.PuffGrowth = 0.6f;
	MetalImpact.PuffDuration = 0.09f;
	MetalImpact.SprayColor = FLinearColor(7.0f, 3.2f, 0.9f, 1.0f);
	MetalImpact.SprayLength = 60.0f;
	MetalImpact.SprayDuration = 0.2f;
	MetalImpact.SprayStreaks = 1.0f;
	MetalImpact.Sound = MetalSound.Object;

	// wood: splintered hole, brown dust and splinters
	FShooterImpactEffect WoodImpact;
	WoodImpact.DecalMaterial = WoodDecal.Object;
	WoodImpact.DecalSize = 5.0f;
	WoodImpact.DecalLifetime = 18.0f;
	WoodImpact.PuffColor = FLinearColor(0.62f, 0.48f, 0.3f, 0.8f);
	WoodImpact.PuffSize = 12.0f;
	WoodImpact.PuffGrowth = 2.2f;
	WoodImpact.PuffDuration = 0.6f;
	WoodImpact.SprayColor = FLinearColor(0.62f, 0.48f, 0.3f, 0.9f);
	WoodImpact.SprayLength = 48.0f;
	WoodImpact.SprayDuration = 0.3f;
	WoodImpact.SprayStreaks = 0.35f;
	WoodImpact.Sound = WoodSound.Object;

	// Lot 20, ground and sandbags: a tall plume of sand, a dull thud, a small dark hole
	FShooterImpactEffect DirtImpact;
	DirtImpact.DecalMaterial = DirtDecal;
	DirtImpact.DecalSize = 9.0f;
	DirtImpact.DecalLifetime = 18.0f;
	DirtImpact.PuffColor = FLinearColor(0.88f, 0.76f, 0.56f, 0.9f);
	DirtImpact.PuffSize = 20.0f;
	DirtImpact.PuffGrowth = 3.0f;
	DirtImpact.PuffDuration = 1.1f;
	DirtImpact.SprayColor = FLinearColor(0.88f, 0.76f, 0.56f, 0.95f);
	DirtImpact.SprayLength = 95.0f;
	DirtImpact.SprayDuration = 0.5f;
	DirtImpact.Sound = ConcreteSound.Object;
	DirtImpact.SoundVolume = 0.5f;
	DirtImpact.SoundPitch = 0.72f;

	SurfaceImpacts.Add(SurfaceType1, DefaultImpact);
	SurfaceImpacts.Add(SurfaceType2, MetalImpact);
	SurfaceImpacts.Add(SurfaceType3, WoodImpact);
	// Lot 20, rubber, plastic, tarpaulin, netting: a small dark puff and a dull knock, no dust and no spark
	FShooterImpactEffect SoftImpact;
	SoftImpact.DecalMaterial = MetalDecal.Object;
	SoftImpact.DecalSize = 3.5f;
	SoftImpact.DecalLifetime = 18.0f;
	SoftImpact.PuffColor = FLinearColor(0.3f, 0.3f, 0.3f, 0.7f);
	SoftImpact.PuffSize = 10.0f;
	SoftImpact.PuffGrowth = 1.6f;
	SoftImpact.PuffDuration = 0.35f;
	SoftImpact.Sound = WoodSound.Object;
	SoftImpact.SoundVolume = 0.45f;
	SoftImpact.SoundPitch = 0.7f;

	SurfaceImpacts.Add(SurfaceType4, DirtImpact);
	SurfaceImpacts.Add(SurfaceType5, SoftImpact);

	// characters: dark red mist, no decal
	CharacterImpact.DecalMaterial = nullptr;
	CharacterImpact.PuffColor = FLinearColor(0.22f, 0.02f, 0.015f, 0.75f);
	CharacterImpact.PuffSize = 16.0f;
	CharacterImpact.PuffGrowth = 1.2f;
	CharacterImpact.PuffDuration = 0.3f;
	CharacterImpact.Sound = BodySound.Object;

	// Lot 18: head: the same body thud higher and drier, with the metallic crack of the helmet on top; a mist a little
	// larger and darker, as short (no gore)
	static ConstructorHelpers::FObjectFinder<USoundBase> HeadCrack(TEXT("/Game/Audio/Impacts/SCUE_Impact_Metal.SCUE_Impact_Metal"));
	HeadImpact = CharacterImpact;
	HeadImpact.PuffColor = FLinearColor(0.18f, 0.015f, 0.012f, 0.8f);
	HeadImpact.PuffSize = 19.0f;
	HeadImpact.PuffGrowth = 1.3f;
	HeadImpact.PuffDuration = 0.32f;
	HeadImpact.SoundVolume = 0.75f;
	HeadImpact.SoundPitch = 1.18f;
	HeadImpact.LayerSound = HeadCrack.Object;
	HeadImpact.LayerVolume = 0.32f;
}

void AShooterProjectile::BeginPlay()
{
	Super::BeginPlay();

	// ignore the pawn that shot this projectile, and its weapons
	IgnoreShooter(GetInstigator());

	if (!bExplodeOnHit)
	{
		// a bullet is a streak of light, not an object: no shadow
		TInlineComponentArray<UPrimitiveComponent*> Primitives(this);

		for (UPrimitiveComponent* Primitive : Primitives)
		{
			Primitive->SetCastShadow(false);
		}

		SetupBullet();
	}
	else
	{
		BulletMesh->SetVisibility(false);
	}
}

void AShooterProjectile::SetupBullet()
{
	// the model of the bullet, along the flight
	if (!BulletMesh->GetStaticMesh())
	{
		if (UStaticMesh* Mesh = BulletMeshAsset.LoadSynchronous())
		{
			BulletMesh->SetStaticMesh(Mesh);
		}
	}

	BulletMesh->SetRelativeRotation(BulletMeshRotation);
	BulletMesh->SetRelativeScale3D(BulletMeshScale);

	// the light streak: a thin cylinder lying along -X behind the bullet. Lot 20: sized on each move by UpdateTracer
	UMaterialInterface* Streak = TracerMaterial.LoadSynchronous();
	bHasTracer = Streak != nullptr && TracerLength > 0.0f;
	TracerMesh->SetVisibility(false);

	if (Streak)
	{
		TracerMesh->SetMaterial(0, Streak);
		TracerMesh->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
	}

	if (TracerFullLength <= 0.0f)
	{
		TracerFullLength = TracerLength;
	}

	// the sweep of the bullet stops on the world only. Characters are tested on their bodies (TraceCharacters);
	// other bullets and the aim traces (visibility, camera) never stop on it
	CollisionComponent->SetSphereRadius(BulletCollisionRadius);
	CollisionComponent->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CollisionComponent->SetCollisionResponseToAllChannels(ECR_Block);
	CollisionComponent->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	CollisionComponent->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);
	CollisionComponent->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	CollisionComponent->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	CollisionComponent->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Ignore);

	SetActorTickEnabled(true);
}

void AShooterProjectile::InitializeShot(const FShooterShotDamage& InDamage, float InMaxRange, float InSpeed)
{
	// explosive projectiles keep their own damage, tuned for the explosion
	if (bExplodeOnHit)
	{
		const float Speed = FMath::Max(ProjectileMovement->InitialSpeed, ProjectileMovement->MaxSpeed);

		if (Speed > 0.0f && InMaxRange > 0.0f)
		{
			SetLifeSpan(InMaxRange / Speed);
		}
		return;
	}

	ShotDamage = InDamage;
	HitDamage = InDamage.Body;

	// the speed of the weapon (balance data asset), along the direction of the shot
	if (InSpeed > 0.0f)
	{
		ProjectileMovement->InitialSpeed = InSpeed;
		ProjectileMovement->MaxSpeed = InSpeed;
	}

	const float Speed = FMath::Max(ProjectileMovement->InitialSpeed, 1.0f);
	ProjectileMovement->Velocity = GetActorForwardVector() * Speed;

	ShotOrigin = GetActorLocation();
	LastTestLocation = ShotOrigin;
	bInFlight = true;
	SetActorTickEnabled(true);

	// Lot 20: the streak is about as long as the distance flown in a frame, and starts hidden at the muzzle
	TracerFullLength = (TracerTime > 0.0f) ? FMath::Clamp(Speed * TracerTime, FMath::Min(60.0f, TracerLength), TracerLength) : TracerLength;
	UpdateTracer();

	// the bullet stops at the end of the weapon's range
	GetWorld()->GetTimerManager().SetTimer(RangeTimer, this, &AShooterProjectile::OnRangeExpired, FMath::Max(InMaxRange / Speed, 0.05f), false);
}

void AShooterProjectile::IgnoreSiblings(const TArray<AShooterProjectile*>& Siblings)
{
	for (AShooterProjectile* Sibling : Siblings)
	{
		if (Sibling && Sibling != this && CollisionComponent)
		{
			CollisionComponent->IgnoreActorWhenMoving(Sibling, true);
		}
	}
}

void AShooterProjectile::ActivateFromPool(const FTransform& Transform, AActor* InOwner, APawn* InInstigator)
{
	SetOwner(InOwner);
	SetInstigator(InInstigator);
	SetActorLocationAndRotation(Transform.GetLocation(), Transform.GetRotation(), false, nullptr, ETeleportType::ResetPhysics);

	bHit = false;
	SetActorHiddenInGame(false);
	CollisionComponent->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CollisionComponent->ClearMoveIgnoreActors();
	IgnoreShooter(InInstigator);

	ProjectileMovement->SetUpdatedComponent(CollisionComponent);
	ProjectileMovement->SetActive(true, true);
}

void AShooterProjectile::EndPlay(EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);

	GetWorld()->GetTimerManager().ClearTimer(DestructionTimer);
	GetWorld()->GetTimerManager().ClearTimer(RangeTimer);
}

void AShooterProjectile::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!bInFlight || bExplodeOnHit)
	{
		return;
	}

	// the segment travelled since the last test: the first body on it is hit
	const FVector Location = GetActorLocation();
	FHitResult BodyHit;

	if (TraceCharacters(LastTestLocation, Location, BodyHit))
	{
		ProcessCharacterHit(BodyHit);
		return;
	}

	LastTestLocation = Location;
	UpdateTracer();
}

void AShooterProjectile::UpdateTracer()
{
	if (!bHasTracer)
	{
		return;
	}

	// the streak grows behind the bullet once it is away from the muzzle
	const float Flown = static_cast<float>(FVector::Dist(ShotOrigin, GetActorLocation()));
	const float Length = FMath::Min(TracerFullLength, Flown - TracerStartDistance);

	if (Length < 5.0f)
	{
		TracerMesh->SetVisibility(false);
		return;
	}

	TracerMesh->SetRelativeLocation(FVector(-Length * 0.5f, 0.0f, 0.0f));
	TracerMesh->SetRelativeScale3D(FVector(TracerWidth / 100.0f, TracerWidth / 100.0f, Length / 100.0f));
	TracerMesh->SetVisibility(true);
}

bool AShooterProjectile::TraceCharacters(const FVector& From, const FVector& To, FHitResult& OutHit) const
{
	if (From.Equals(To, 0.01f))
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterBulletBody), false, this);

	bool bFound = false;
	float BestDistance = TNumericLimits<float>::Max();

	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACharacter* Character = *It;

		// not the shooter (unless allowed)
		if (!Character || (Character == GetInstigator() && !bDamageOwner))
		{
			continue;
		}

		USkeletalMeshComponent* Body = Character->GetMesh();
		const UCapsuleComponent* Capsule = Character->GetCapsuleComponent();

		// not a body lying on the ground (ragdoll, capsule off)
		if (!Body || !Capsule || Body->IsSimulatingPhysics() || Capsule->GetCollisionEnabled() == ECollisionEnabled::NoCollision)
		{
			continue;
		}

		// cheap test first: the segment passes near the capsule
		const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
		const FVector Center = Capsule->GetComponentLocation();
		FVector OnSegment, OnAxis;
		FMath::SegmentDistToSegmentSafe(From, To, Center - FVector(0.0f, 0.0f, HalfHeight), Center + FVector(0.0f, 0.0f, HalfHeight), OnSegment, OnAxis);

		if (FVector::DistSquared(OnSegment, OnAxis) > FMath::Square(Capsule->GetScaledCapsuleRadius() + 40.0f))
		{
			continue;
		}

		// then the bodies of its physics asset: the bone tells the zone
		FHitResult Hit;

		if (Body->LineTraceComponent(Hit, From, To, Params))
		{
			const float Distance = FVector::DistSquared(From, Hit.ImpactPoint);

			if (Distance < BestDistance)
			{
				BestDistance = Distance;
				OutHit = Hit;
				bFound = true;
			}
		}
	}

	return bFound;
}

void AShooterProjectile::ProcessCharacterHit(const FHitResult& Hit)
{
	bHit = true;
	bInFlight = false;

	AActor* HitActor = Hit.GetActor();
	const FVector Direction = ProjectileMovement->Velocity.GetSafeNormal();

	// damage: only with authority. A client copy of the bullet only shows it
	if (HasAuthority() && HitActor)
	{
		const EShooterHitZone Zone = UShooterBalanceData::GetHitZone(Hit.BoneName);
		const float Distance = FVector::Dist(ShotOrigin, Hit.ImpactPoint);
		const float Damage = ShotDamage.ForZone(Zone, Distance);

		const float DamageDealt = UGameplayStatics::ApplyPointDamage(HitActor, Damage, Direction, Hit, GetInstigatorController(), this, HitDamageType);

		// let the shooting player know they hit someone, for the hit marker (headshot marker). Not for self damage
		AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetInstigatorController());

		if (ShooterPC && DamageDealt > 0.0f && HitActor != GetInstigator())
		{
			const AShooterNPC* HitNPC = Cast<AShooterNPC>(HitActor);
			const AShooterCharacter* HitShooter = Cast<AShooterCharacter>(HitActor);
			const bool bKilled = (HitNPC && HitNPC->IsDead()) || (HitShooter && HitShooter->IsDead());

			ShooterPC->NotifyHitConfirmed(bKilled, Zone == EShooterHitZone::Head);
		}
	}

	MakeNoise(NoiseLoudness, GetInstigator(), Hit.ImpactPoint, NoiseRange, NoiseTag);

	if (bSpawnImpactEffects)
	{
		SpawnImpactEffects(Hit, HitActor);
	}

	BP_OnProjectileHit(Hit);
	FinishBullet();
}

void AShooterProjectile::NotifyHit(class UPrimitiveComponent* MyComp, AActor* Other, class UPrimitiveComponent* OtherComp, bool bSelfMoved, FVector HitLocation, FVector HitNormal, FVector NormalImpulse, const FHitResult& Hit)
{
	// ignore if we've already hit something else
	if (bHit)
	{
		return;
	}

	if (!bExplodeOnHit)
	{
		// Lot 16: a body between the last test and the wall is hit first
		FHitResult BodyHit;

		if (TraceCharacters(LastTestLocation, Hit.Location, BodyHit))
		{
			ProcessCharacterHit(BodyHit);
			return;
		}

		bHit = true;
		bInFlight = false;

		// make AI perception noise
		MakeNoise(NoiseLoudness, GetInstigator(), GetActorLocation(), NoiseRange, NoiseTag);

		// a bullet stopped by the world: physics impulse, impact effects
		ProcessHit(Other, OtherComp, Hit.ImpactPoint, -Hit.ImpactNormal);

		if (bSpawnImpactEffects)
		{
			SpawnImpactEffects(Hit, Other);
		}

		BP_OnProjectileHit(Hit);
		FinishBullet();
		return;
	}

	bHit = true;

	// the range limit no longer applies: the deferred destruction below takes over, keeping the hit effects alive
	SetLifeSpan(0.0f);

	// disable collision on the projectile
	CollisionComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// make AI perception noise
	MakeNoise(NoiseLoudness, GetInstigator(), GetActorLocation(), NoiseRange, NoiseTag);

	// apply explosion damage centered on the projectile
	ExplosionCheck(GetActorLocation());

	// pass control to BP for any extra effects
	BP_OnProjectileHit(Hit);

	// check if we should schedule deferred destruction of the projectile
	if (DeferredDestructionTime > 0.0f)
	{
		GetWorld()->GetTimerManager().SetTimer(DestructionTimer, this, &AShooterProjectile::OnDeferredDestruction, DeferredDestructionTime, false);

	} else {

		// destroy the projectile right away
		Destroy();
	}
}

void AShooterProjectile::OnRangeExpired()
{
	if (bInFlight)
	{
		FinishBullet();
	}
}

void AShooterProjectile::FinishBullet()
{
	bInFlight = false;
	GetWorld()->GetTimerManager().ClearTimer(RangeTimer);

	// hidden and inert at once; the pool takes it back on the next frame (we may be inside the movement update)
	SetActorHiddenInGame(true);
	CollisionComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ProjectileMovement->StopMovementImmediately();
	SetActorTickEnabled(false);

	if (bPooled)
	{
		TWeakObjectPtr<AShooterProjectile> WeakThis(this);
		GetWorld()->GetTimerManager().SetTimerForNextTick([WeakThis]()
		{
			if (AShooterProjectile* Projectile = WeakThis.Get())
			{
				UShooterProjectilePool::ReleaseProjectile(Projectile);
			}
		});
	}
	else
	{
		SetLifeSpan(0.1f);
	}
}

void AShooterProjectile::ExplosionCheck(const FVector& ExplosionCenter)
{
	// do a sphere overlap check look for nearby actors to damage
	TArray<FOverlapResult> Overlaps;

	FCollisionShape OverlapShape;
	OverlapShape.SetSphere(ExplosionRadius);

	FCollisionObjectQueryParams ObjectParams;
	ObjectParams.AddObjectTypesToQuery(ECC_Pawn);
	ObjectParams.AddObjectTypesToQuery(ECC_WorldDynamic);
	ObjectParams.AddObjectTypesToQuery(ECC_PhysicsBody);

	FCollisionQueryParams QueryParams;
	QueryParams.AddIgnoredActor(this);
	if (!bDamageOwner)
	{
		QueryParams.AddIgnoredActor(GetInstigator());
	}

	GetWorld()->OverlapMultiByObjectType(Overlaps, ExplosionCenter, FQuat::Identity, ObjectParams, OverlapShape, QueryParams);

	TArray<AActor*> DamagedActors;

	// process the overlap results
	for (const FOverlapResult& CurrentOverlap : Overlaps)
	{
		// overlaps may return the same actor multiple times per each component overlapped
		// ensure we only damage each actor once by adding it to a damaged list
		if (DamagedActors.Find(CurrentOverlap.GetActor()) == INDEX_NONE)
		{
			DamagedActors.Add(CurrentOverlap.GetActor());

			// apply physics force away from the explosion
			const FVector& ExplosionDir = CurrentOverlap.GetActor()->GetActorLocation() - GetActorLocation();

			// push and/or damage the overlapped actor
			ProcessHit(CurrentOverlap.GetActor(), CurrentOverlap.GetComponent(), GetActorLocation(), ExplosionDir.GetSafeNormal());
		}
			
	}
}

void AShooterProjectile::ProcessHit(AActor* HitActor, UPrimitiveComponent* HitComp, const FVector& HitLocation, const FVector& HitDirection)
{
	// explosions: characters in range. Bullets hit characters through ProcessCharacterHit
	if (ACharacter* HitCharacter = Cast<ACharacter>(HitActor))
	{
		// ignore the owner of this projectile; damage only with authority
		if ((HitCharacter != GetOwner() || bDamageOwner) && HasAuthority())
		{
			// apply damage to the character
			const float DamageDealt = UGameplayStatics::ApplyDamage(HitCharacter, HitDamage, GetInstigatorController(), this, HitDamageType);

			// let the shooting player know they hit someone, for the hit marker. Not for self damage
			AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetInstigatorController());

			if (ShooterPC && DamageDealt > 0.0f && HitCharacter != GetInstigator())
			{
				const AShooterNPC* HitNPC = Cast<AShooterNPC>(HitCharacter);
				const AShooterCharacter* HitShooter = Cast<AShooterCharacter>(HitCharacter);
				const bool bKilled = (HitNPC && HitNPC->IsDead()) || (HitShooter && HitShooter->IsDead());

				ShooterPC->NotifyHitConfirmed(bKilled, false);
			}
		}
	}

	// have we hit a physics object?
	if (HitComp && HitComp->IsSimulatingPhysics())
	{
		// give some physics impulse to the object
		HitComp->AddImpulseAtLocation(HitDirection * PhysicsForce, HitLocation);
	}
}

void AShooterProjectile::SpawnImpactEffects(const FHitResult& Hit, const AActor* HitActor)
{
	// characters move: no decal on them
	if (Cast<APawn>(HitActor))
	{
		const bool bHead = UShooterBalanceData::GetHitZone(Hit.BoneName) == EShooterHitZone::Head;
		AShooterImpactFX::SpawnImpact(GetWorld(), bHead ? HeadImpact : CharacterImpact, Hit.ImpactPoint, Hit.ImpactNormal, ImpactSoundAttenuation, false);
		return;
	}

	// the surface type comes from the physical material of the hit surface
	const EPhysicalSurface SurfaceType = UPhysicalMaterial::DetermineSurfaceType(Hit.PhysMaterial.Get());
	const FShooterImpactEffect* SurfaceImpact = SurfaceImpacts.Find(SurfaceType);
	const FShooterImpactEffect& Impact = SurfaceImpact ? *SurfaceImpact : DefaultImpact;

	// decals only stick to static surfaces
	const UPrimitiveComponent* HitComponent = Hit.GetComponent();
	const bool bStaticSurface = HitComponent && HitComponent->Mobility != EComponentMobility::Movable;

	AShooterImpactFX::SpawnImpact(GetWorld(), Impact, Hit.ImpactPoint, Hit.ImpactNormal, ImpactSoundAttenuation, bStaticSurface);
}

void AShooterProjectile::OnDeferredDestruction()
{
	// destroy this actor
	Destroy();
}

void AShooterProjectile::IgnoreShooter(AActor* Shooter)
{
	if (!Shooter)
	{
		return;
	}

	CollisionComponent->IgnoreActorWhenMoving(Shooter, true);

	// the weapons of the shooter are attached to it (their meshes must never stop its own bullets)
	TArray<AActor*> Attached;
	Shooter->GetAttachedActors(Attached, true, true);

	for (AActor* Actor : Attached)
	{
		CollisionComponent->IgnoreActorWhenMoving(Actor, true);
	}
}
