// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterGlassPane.h"
#include "ShooterProjectile.h"
#include "ShooterImpactFX.h"
#include "ShooterWeaponTypes.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

AShooterGlassPane::AShooterGlassPane()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	auto MakeMesh = [this](const TCHAR* Name)
	{
		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Mesh->SetupAttachment(Root);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCastShadow(false);
		Mesh->bReceivesDecals = false;
		return Mesh;
	};

	Whole = MakeMesh(TEXT("Whole"));
	Broken = MakeMesh(TEXT("Broken"));
	Broken->SetVisibility(false);

	// only the bullets meet this volume: the sight of the bots, the traces of the game and the characters go through
	Trigger = CreateDefaultSubobject<UBoxComponent>(TEXT("Trigger"));
	Trigger->SetupAttachment(Root);
	Trigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Trigger->SetCollisionObjectType(ECC_WorldDynamic);
	Trigger->SetCollisionResponseToAllChannels(ECR_Ignore);
	Trigger->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Overlap);
	Trigger->SetCollisionResponseToChannel(ECC_GameTraceChannel1, ECR_Overlap);
	Trigger->SetGenerateOverlapEvents(true);
	Trigger->SetCanEverAffectNavigation(false);

	BreakSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Impacts/SCUE_Impact_Glass.SCUE_Impact_Glass")));
	BreakAttenuation = TSoftObjectPtr<USoundAttenuation>(FSoftObjectPath(TEXT("/Game/Audio/Attenuation/ATT_SF_Impact.ATT_SF_Impact")));
}

void AShooterGlassPane::SetMeshes(UStaticMesh* WholeMesh, UStaticMesh* BrokenMesh)
{
	Whole->SetStaticMesh(WholeMesh);
	Broken->SetStaticMesh(BrokenMesh);
	FitTrigger();
}

void AShooterGlassPane::FitTrigger()
{
	if (const UStaticMesh* Mesh = Whole->GetStaticMesh())
	{
		// the panes are flat: a few centimeters of depth, so that a fast bullet is caught on its way through
		const FBoxSphereBounds Bounds = Mesh->GetBounds();
		Trigger->SetRelativeLocation(Bounds.Origin);
		Trigger->SetBoxExtent(FVector(FMath::Max(Bounds.BoxExtent.X, 4.0), FMath::Max(Bounds.BoxExtent.Y, 4.0), FMath::Max(Bounds.BoxExtent.Z, 4.0)));
	}
}

void AShooterGlassPane::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);

	FitTrigger();
	Whole->SetVisibility(!bStartBroken);
	Broken->SetVisibility(bStartBroken);
}

void AShooterGlassPane::BeginPlay()
{
	Super::BeginPlay();

	FitTrigger();
	bBroken = bStartBroken;
	Whole->SetVisibility(!bBroken);
	Broken->SetVisibility(bBroken);
	Trigger->SetCollisionEnabled(bBroken ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
	Trigger->OnComponentBeginOverlap.AddDynamic(this, &AShooterGlassPane::HandleOverlap);
}

void AShooterGlassPane::HandleOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (OtherActor && OtherActor->IsA<AShooterProjectile>())
	{
		Break(OtherActor->GetActorLocation() - OtherActor->GetVelocity().GetSafeNormal() * 100.0);
	}
}

void AShooterGlassPane::Break(FVector From)
{
	if (bBroken)
	{
		return;
	}

	bBroken = true;
	Whole->SetVisibility(false);
	Broken->SetVisibility(true);
	Trigger->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	const FVector Center = Trigger->GetComponentLocation();
	const FVector Away = (Center - From).GetSafeNormal(UE_SMALL_NUMBER, GetActorRightVector());

	// the shards: a pale spray away from the blow, and a short puff of glass dust
	FShooterImpactEffect Shards;
	Shards.PuffColor = FLinearColor(0.72f, 0.78f, 0.8f, 0.5f);
	Shards.PuffSize = 46.0f;
	Shards.PuffGrowth = 1.6f;
	Shards.PuffDuration = 0.4f;
	Shards.SprayColor = FLinearColor(0.85f, 0.92f, 0.95f, 0.85f);
	Shards.SprayLength = 130.0f;
	Shards.SprayDuration = 0.45f;
	AShooterImpactFX::SpawnImpact(GetWorld(), Shards, Center, Away, nullptr, false);

	if (USoundBase* Sound = BreakSound.LoadSynchronous())
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Center, 1.0f, FMath::FRandRange(0.94f, 1.06f), 0.0f, BreakAttenuation.LoadSynchronous());
	}
}

int32 AShooterGlassPane::BreakNear(const UObject* WorldContextObject, FVector Center, float Radius)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	int32 Count = 0;

	if (World)
	{
		for (TActorIterator<AShooterGlassPane> It(World); It; ++It)
		{
			if (!It->IsBroken() && FVector::DistSquared(It->Trigger->GetComponentLocation(), Center) < FMath::Square(Radius))
			{
				It->Break(Center);
				++Count;
			}
		}
	}

	return Count;
}
