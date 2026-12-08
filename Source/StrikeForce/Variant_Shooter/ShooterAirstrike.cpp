// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterAirstrike.h"
#include "ShooterSquadSubsystem.h"
#include "ShooterGameState.h"
#include "ShooterGlassPane.h"
#include "ShooterImpactFX.h"
#include "ShooterWeaponTypes.h"
#include "Components/PointLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "ShooterCharacter.h"
#include "Engine/DamageEvents.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

AShooterAirstrike::AShooterAirstrike()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Flash = CreateDefaultSubobject<UPointLightComponent>(TEXT("Flash"));
	Flash->SetupAttachment(RootComponent);
	Flash->SetIntensityUnits(ELightUnits::Candelas);
	Flash->SetIntensity(0.0f);
	Flash->SetAttenuationRadius(2600.0f);
	Flash->SetLightColor(FLinearColor(1.0f, 0.72f, 0.42f));
	Flash->SetCastShadows(false);
	Flash->SetVisibility(false);

	// Lot 22: the aircraft. Its place in the world is set each frame, whatever the actor does; it throws its shadow
	Aircraft = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Aircraft"));
	Aircraft->SetupAttachment(RootComponent);
	Aircraft->SetUsingAbsoluteLocation(true);
	Aircraft->SetUsingAbsoluteRotation(true);
	Aircraft->SetUsingAbsoluteScale(true);
	Aircraft->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Aircraft->SetCanEverAffectNavigation(false);
	Aircraft->SetCastShadow(true);
	Aircraft->SetVisibility(false);

	Debris = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Debris"));
	Debris->SetupAttachment(RootComponent);
	Debris->SetUsingAbsoluteLocation(true);
	Debris->SetUsingAbsoluteRotation(true);
	Debris->SetUsingAbsoluteScale(true);
	Debris->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Debris->SetCanEverAffectNavigation(false);
	Debris->SetCastShadow(false);

	ApproachSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Streaks/SW_SF_Airstrike_Approach.SW_SF_Airstrike_Approach")));
	BlastSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Streaks/SW_SF_Explosion.SW_SF_Explosion")));
	BlastAttenuation = TSoftObjectPtr<USoundAttenuation>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Audio/ATT_SF_Gunshot.ATT_SF_Gunshot")));
}

void AShooterAirstrike::Launch(AController* InCaller, const FVector& InLineDirection)
{
	Caller = InCaller;
	LineDirection = FVector(InLineDirection.X, InLineDirection.Y, 0.0).GetSafeNormal();

	if (LineDirection.IsNearlyZero())
	{
		LineDirection = FVector::ForwardVector;
	}

	// the pass of the aircraft is heard by everyone, wherever they are
	if (USoundBase* Approach = ApproachSound.LoadSynchronous())
	{
		UGameplayStatics::PlaySound2D(this, Approach, 0.85f);
	}

	BlastSound.LoadSynchronous();
	BlastAttenuation.LoadSynchronous();

	// Lot 22: the aircraft comes in along the line of the blasts, and what it drops is made ready
	LaunchTime = GetWorld()->GetTimeSeconds();
	StrikeCenter = GetActorLocation();

	if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shared/Streaks/SM_SF_StrikeAircraft.SM_SF_StrikeAircraft"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Aircraft->SetStaticMesh(Plane);
		Aircraft->SetVisibility(true);
	}

	if (UStaticMesh* BombMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shared/Streaks/SM_SF_Bomb.SM_SF_Bomb"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		for (int32 Index = 0; Index < BlastCount; ++Index)
		{
			UStaticMeshComponent* Bomb = NewObject<UStaticMeshComponent>(this);
			Bomb->SetStaticMesh(BombMesh);
			Bomb->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Bomb->SetCanEverAffectNavigation(false);
			Bomb->SetUsingAbsoluteLocation(true);
			Bomb->SetUsingAbsoluteRotation(true);
			Bomb->SetUsingAbsoluteScale(true);
			Bomb->SetupAttachment(RootComponent);
			Bomb->RegisterComponent();
			Bomb->SetVisibility(false);
			Bombs.Add(Bomb);
		}
	}

	if (UStaticMesh* Chunk = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
	{
		Debris->SetStaticMesh(Chunk);

		if (UMaterialInterface* Dark = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/Shared/Streaks/M_SF_Aircraft_Dark.M_SF_Aircraft_Dark"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			Debris->SetMaterial(0, Dark);
		}
	}

	UpdateAircraft(0.0f);
	SetActorTickEnabled(true);

	// Lot 22: the bots it is going to hurt hear it come and leave the line of the blasts
	if (UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this))
	{
		const int32 CallerTeam = InCaller ? ShooterTeams::GetActorTeam(InCaller->GetPawn()) : INDEX_NONE;

		for (int32 Index = 0; Index < BlastCount; ++Index)
		{
			Squad->AddDanger(GetActorLocation() + LineDirection * (Index - (BlastCount - 1) * 0.5f) * BlastSpacing, OuterRadius + 120.0f,
				ApproachTime + BlastCount * BlastInterval + 0.4f, CallerTeam);
		}
	}

	GetWorldTimerManager().SetTimer(BlastTimer, this, &AShooterAirstrike::NextBlast, BlastInterval, true, ApproachTime);
}

void AShooterAirstrike::NextBlast()
{
	UWorld* World = GetWorld();

	if (!World)
	{
		return;
	}

	// place of this blast along the line, on what is under it
	const float Along = (BlastsDone - (BlastCount - 1) * 0.5f) * BlastSpacing;
	FVector Where = GetActorLocation() + LineDirection * Along + FVector(FMath::FRandRange(-60.0f, 60.0f), FMath::FRandRange(-60.0f, 60.0f), 0.0);

	FHitResult Ground;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(AirstrikeGround), false, this);

	if (World->LineTraceSingleByChannel(Ground, Where + FVector(0.0, 0.0, 2500.0), Where - FVector(0.0, 0.0, 2500.0), ECC_Visibility, Params))
	{
		Where = Ground.ImpactPoint;
	}

	// what the blast looks like: a short fire ball, then a cloud of dust and its plume. Lot 23: they move, the fire ball
	// and the smoke go up fast and slow down, the dust spreads up less, all of it drifts with the wind of the map
	FShooterImpactEffect Fire;
	Fire.PuffColor = FLinearColor(7.0f, 3.2f, 1.0f, 1.0f);
	Fire.PuffSize = 420.0f;
	Fire.PuffGrowth = 1.7f;
	Fire.PuffDuration = 0.28f;
	AShooterImpactFX::SpawnMovingPuff(World, Fire, Where + FVector(0.0, 0.0, 110.0), FVector(0.0, 0.0, 350.0), 6.0f, 0.2f, 40.0f);

	// Lot 22: a column of dark smoke that stays over the blast after the dust has settled
	FShooterImpactEffect Smoke;
	Smoke.PuffColor = FLinearColor(0.085f, 0.08f, 0.075f, 0.9f);
	Smoke.PuffSize = 360.0f;
	Smoke.PuffGrowth = 2.3f;
	Smoke.PuffDuration = 4.2f;
	AShooterImpactFX::SpawnMovingPuff(World, Smoke, Where + FVector(0.0, 0.0, 300.0), FVector(0.0, 0.0, 220.0), 0.8f, 0.8f, 70.0f);

	FShooterImpactEffect Dust;
	Dust.PuffColor = FLinearColor(0.5f, 0.45f, 0.38f, 0.92f);
	Dust.PuffSize = 420.0f;
	Dust.PuffGrowth = 2.4f;
	Dust.PuffDuration = 2.6f;
	AShooterImpactFX::SpawnMovingPuff(World, Dust, Where + FVector(0.0, 0.0, 30.0), FVector(0.0, 0.0, 160.0), 2.0f, 0.55f, 15.0f);

	// the jet of earth thrown up by the blast
	FShooterImpactEffect Jet;
	Jet.PuffColor.A = 0.0f;
	Jet.SprayColor = FLinearColor(0.52f, 0.47f, 0.4f, 0.9f);
	Jet.SprayLength = 620.0f;
	Jet.SprayDuration = 1.1f;
	AShooterImpactFX::SpawnImpact(World, Jet, Where + FVector(0.0, 0.0, 30.0), FVector::UpVector, nullptr, false);

	if (USoundBase* Blast = BlastSound.Get())
	{
		UGameplayStatics::PlaySoundAtLocation(this, Blast, Where, 1.0f, FMath::FRandRange(0.92f, 1.08f), 0.0f, BlastAttenuation.Get());
	}

	Flash->SetWorldLocation(Where + FVector(0.0, 0.0, 180.0));
	Flash->SetVisibility(true);
	FlashLeft = 0.16f;
	SetActorTickEnabled(true);

	// Lot 22: what was falling on this blast is gone, debris fly out of it
	if (Bombs.IsValidIndex(BlastsDone) && Bombs[BlastsDone])
	{
		Bombs[BlastsDone]->SetVisibility(false);
	}

	for (int32 Index = 0; Index < 9; ++Index)
	{
		FChunk& Chunk = Chunks.AddDefaulted_GetRef();
		const FVector Out = FVector(FMath::FRandRange(-1.0f, 1.0f), FMath::FRandRange(-1.0f, 1.0f), 0.0f).GetSafeNormal();
		Chunk.Location = Where + Out * FMath::FRandRange(20.0f, 120.0f) + FVector(0.0, 0.0, 40.0);
		Chunk.Velocity = Out * FMath::FRandRange(250.0f, 900.0f) + FVector(0.0, 0.0, FMath::FRandRange(700.0f, 1500.0f));
		Chunk.Spin = FRotator(FMath::FRandRange(-500.0f, 500.0f), FMath::FRandRange(-500.0f, 500.0f), FMath::FRandRange(-500.0f, 500.0f));
		Chunk.Size = FMath::FRandRange(0.08f, 0.24f);
		// Lot 23: it lies a while where it fell (it went through the ground until Lot 22)
		Chunk.Life = FMath::FRandRange(3.2f, 4.6f);

		// the ground where it will come down: the time of its flight back to the height it left from, then a line down
		const float Flight = 2.0f * static_cast<float>(Chunk.Velocity.Z) / 980.0f;
		const FVector Landing = Chunk.Location + FVector(Chunk.Velocity.X, Chunk.Velocity.Y, 0.0) * Flight;
		FHitResult Floor;

		if (World->LineTraceSingleByChannel(Floor, Landing + FVector(0.0, 0.0, 600.0), Landing - FVector(0.0, 0.0, 1500.0), ECC_Visibility, Params))
		{
			Chunk.GroundZ = static_cast<float>(Floor.ImpactPoint.Z);
		}
		else
		{
			Chunk.GroundZ = static_cast<float>(Where.Z);
		}
	}

	// the view of the player shakes, less with the distance
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		AShooterCharacter* Player = It->IsValid() ? Cast<AShooterCharacter>(It->Get()->GetPawn()) : nullptr;

		if (Player && !Player->IsDead() && ShakeRadius > 0.0f)
		{
			const float Near = 1.0f - FMath::Clamp(static_cast<float>(FVector::Dist(Player->GetActorLocation(), Where)) / ShakeRadius, 0.0f, 1.0f);

			if (Near > 0.0f)
			{
				Player->AddViewShake(0.35f + Near * 1.3f);
			}
		}
	}

	// Lot 22: the windows around the blast lose their panes
	AShooterGlassPane::BreakNear(this, Where, OuterRadius * 1.6f);

	// damage: the enemies of the caller in sight of the blast, less with the distance
	AController* CallerController = Caller.Get();
	const APawn* CallerPawn = CallerController ? CallerController->GetPawn() : nullptr;
	const FVector Origin = Where + FVector(0.0, 0.0, 90.0);

	for (TActorIterator<APawn> It(World); It; ++It)
	{
		APawn* Victim = *It;

		if (!Victim || Victim == CallerPawn || !ShooterTeams::IsActorAlive(Victim))
		{
			continue;
		}

		if (CallerPawn ? !ShooterTeams::AreEnemies(CallerPawn, Victim) : ShooterTeams::GetActorTeam(Victim) == INDEX_NONE)
		{
			continue;
		}

		const FVector Chest = Victim->GetActorLocation();
		const float Distance = static_cast<float>(FVector::Dist(Origin, Chest));

		if (Distance > OuterRadius)
		{
			continue;
		}

		FHitResult Wall;
		FCollisionQueryParams Sight(SCENE_QUERY_STAT(AirstrikeSight), false, this);
		Sight.AddIgnoredActor(Victim);

		if (World->LineTraceSingleByChannel(Wall, Origin, Chest, ECC_Visibility, Sight))
		{
			continue;
		}

		const float Share = FMath::Clamp((Distance - InnerRadius) / FMath::Max(OuterRadius - InnerRadius, 1.0f), 0.0f, 1.0f);
		Victim->TakeDamage(FMath::Lerp(Damage, EdgeDamage, Share), FDamageEvent(), CallerController, this);
		++Hits;
	}

	if (++BlastsDone >= BlastCount)
	{
		GetWorldTimerManager().ClearTimer(BlastTimer);
		SetLifeSpan(5.0f);

		// what the blasts threw up falls back
		if (USoundBase* Fall = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Streaks/SW_SF_Debris_Fall.SW_SF_Debris_Fall"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			UGameplayStatics::PlaySoundAtLocation(this, Fall, StrikeCenter, 0.9f, 1.0f, 0.0f, BlastAttenuation.Get());
		}
	}
}

FVector AShooterAirstrike::GetBlastPoint(int32 Index) const
{
	return StrikeCenter + LineDirection * ((Index - (BlastCount - 1) * 0.5f) * BlastSpacing);
}

FVector AShooterAirstrike::GetAircraftLocation(float Time) const
{
	// over the middle of the line a little before the first blast, in level flight along the line
	const float OverCenter = ApproachTime - 0.2f;
	return StrikeCenter + LineDirection * ((Time - OverCenter) * AircraftSpeed) + FVector(0.0, 0.0, AircraftHeight);
}

bool AShooterAirstrike::IsBombFalling(int32 Index) const
{
	return Bombs.IsValidIndex(Index) && Bombs[Index] && Bombs[Index]->IsVisible();
}

FVector AShooterAirstrike::GetBombLocation(int32 Index) const
{
	return (Bombs.IsValidIndex(Index) && Bombs[Index]) ? Bombs[Index]->GetComponentLocation() : FVector::ZeroVector;
}

FVector AShooterAirstrike::GetBombForward(int32 Index) const
{
	return (Bombs.IsValidIndex(Index) && Bombs[Index]) ? Bombs[Index]->GetForwardVector() : FVector::ZeroVector;
}

FVector AShooterAirstrike::GetAircraftForward() const
{
	return Aircraft ? Aircraft->GetForwardVector() : FVector::ZeroVector;
}

bool AShooterAirstrike::IsAircraftVisible() const
{
	return Aircraft && Aircraft->IsVisible() && Aircraft->GetStaticMesh() != nullptr;
}

FVector AShooterAirstrike::GetAircraftWorldLocation() const
{
	return Aircraft ? Aircraft->GetComponentLocation() : FVector::ZeroVector;
}

void AShooterAirstrike::UpdateAircraft(float Time)
{
	if (IsAircraftVisible())
	{
		// level, its nose along the line, rolled a little as it pulls up and away after the blasts
		const float Away = FMath::Clamp((Time - ApproachTime) / 1.5f, 0.0f, 1.0f);
		Aircraft->SetWorldLocationAndRotation(GetAircraftLocation(Time) + FVector(0.0, 0.0, Away * Away * 2500.0f), FRotator(Away * 14.0f, LineDirection.Rotation().Yaw, Away * 22.0f));
	}

	// the load is heard coming down, from where it will fall
	if (!bWhistled && Time >= ApproachTime - 0.95f)
	{
		bWhistled = true;

		if (USoundBase* Whistle = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Streaks/SW_SF_Bomb_Whistle.SW_SF_Bomb_Whistle"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			UGameplayStatics::PlaySoundAtLocation(this, Whistle, StrikeCenter, 0.9f, 1.0f, 0.0f, BlastAttenuation.Get());
		}
	}

	// each load leaves the aircraft BombFallTime before its blast and goes to it
	for (int32 Index = 0; Index < Bombs.Num(); ++Index)
	{
		UStaticMeshComponent* Bomb = Bombs[Index];

		if (!Bomb || Index < BlastsDone)
		{
			continue;
		}

		const float BlastTime = ApproachTime + Index * BlastInterval;
		const float Share = (Time - (BlastTime - BombFallTime)) / BombFallTime;
		const bool bFalling = Share >= 0.0f && Share < 1.0f && IsAircraftVisible();
		Bomb->SetVisibility(bFalling);

		if (bFalling)
		{
			// Lot 23: a falling body. Along the line it keeps going on from the speed of the aircraft and loses some of it;
			// down it starts at rest and falls faster and faster (until Lot 22 it slid down at one speed). The nose
			// follows the path
			const FVector From = GetAircraftLocation(BlastTime - BombFallTime) - FVector(0.0, 0.0, 120.0);
			const FVector To = GetBlastPoint(Index);

			auto PathAt = [&From, &To](float S)
			{
				const FVector Flat = FMath::Lerp(FVector(From.X, From.Y, 0.0), FVector(To.X, To.Y, 0.0), S * (1.6f - 0.6f * S));
				return FVector(Flat.X, Flat.Y, FMath::Lerp(From.Z, To.Z, S * S));
			};

			const FVector Where = PathAt(Share);
			const FVector Next = PathAt(FMath::Min(Share + 0.02f, 1.0f));
			Bomb->SetWorldLocationAndRotation(Where, (Next - Where).Rotation());
		}
	}
}

void AShooterAirstrike::UpdateChunks(float DeltaSeconds)
{
	for (int32 Index = Chunks.Num() - 1; Index >= 0; --Index)
	{
		FChunk& Chunk = Chunks[Index];
		Chunk.Life -= DeltaSeconds;

		if (Chunk.Bounces < 2)
		{
			Chunk.Velocity.Z -= 980.0f * DeltaSeconds;
			Chunk.Location += Chunk.Velocity * DeltaSeconds;
			Chunk.Rotation += Chunk.Spin * DeltaSeconds;
		}

		// Lot 23: on the ground it bounces once, low, then lies there. A piece that comes down without having risen above
		// the ground found under its landing (the top of a container it was thrown against) falls to the foot of it
		float Rest = Chunk.GroundZ + Chunk.Size * 25.0f;

		if (Chunk.Bounces == 0 && Chunk.Velocity.Z < 0.0f && Chunk.Location.Z < Rest - 30.0f && Chunk.Velocity.Z > -150.0f)
		{
			Chunk.GroundZ = static_cast<float>(StrikeCenter.Z);
			FHitResult Floor;
			FCollisionQueryParams Below(SCENE_QUERY_STAT(AirstrikeDebris), false, this);

			if (GetWorld()->LineTraceSingleByChannel(Floor, Chunk.Location, Chunk.Location - FVector(0.0, 0.0, 3000.0), ECC_Visibility, Below))
			{
				Chunk.GroundZ = static_cast<float>(Floor.ImpactPoint.Z);
			}

			Rest = Chunk.GroundZ + Chunk.Size * 25.0f;
		}

		if (Chunk.Bounces < 2 && Chunk.Velocity.Z < 0.0f && Chunk.Location.Z <= Rest)
		{
			Chunk.Location.Z = Rest;
			++Chunk.Bounces;

			if (Chunk.Bounces == 1)
			{
				Chunk.Velocity = FVector(Chunk.Velocity.X * 0.35, Chunk.Velocity.Y * 0.35, -Chunk.Velocity.Z * 0.22);
				Chunk.Spin *= 0.35f;
			}
			else
			{
				Chunk.Velocity = FVector::ZeroVector;
				Chunk.Spin = FRotator::ZeroRotator;
				Chunk.Rotation = FRotator(0.0f, Chunk.Rotation.Yaw, 0.0f);
			}
		}

		// gone when its time is up or when it is back under where it left from
		if (Chunk.Life <= 0.0f || (Chunk.Velocity.Z < 0.0f && Chunk.Location.Z < StrikeCenter.Z - 300.0f))
		{
			Chunks.RemoveAtSwap(Index);
		}
	}

	if (Debris->GetInstanceCount() != Chunks.Num())
	{
		Debris->ClearInstances();

		for (int32 Index = 0; Index < Chunks.Num(); ++Index)
		{
			Debris->AddInstance(FTransform::Identity, true);
		}
	}

	for (int32 Index = 0; Index < Chunks.Num(); ++Index)
	{
		const FChunk& Chunk = Chunks[Index];
		Debris->UpdateInstanceTransform(Index, FTransform(Chunk.Rotation, Chunk.Location, FVector(Chunk.Size, Chunk.Size * 0.7f, Chunk.Size * 0.5f)), true, Index == Chunks.Num() - 1, true);
	}
}

void AShooterAirstrike::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Lot 22: the aircraft, what it drops and the debris move every frame, from the call to the end of the actor
	UpdateAircraft(static_cast<float>(GetWorld()->GetTimeSeconds() - LaunchTime));
	UpdateChunks(DeltaSeconds);

	FlashLeft -= DeltaSeconds;

	if (FlashLeft <= 0.0f)
	{
		Flash->SetIntensity(0.0f);
		Flash->SetVisibility(false);
		return;
	}

	// 600 candelas at the instant of the blast: under the fixed exposure of the maps it whitens the ground around it
	Flash->SetIntensity(600.0f * FMath::Square(FlashLeft / 0.16f));
}
