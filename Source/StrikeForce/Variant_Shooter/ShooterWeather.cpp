// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterWeather.h"
#include "Components/AudioComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"

namespace ShooterWeather
{
	/** Radius of the mesh of a shell (cm), and the radius of each shell around the eye */
	constexpr float MeshRadius = 100.0f;
	const float Radius[3] = { 200.0f, 600.0f, 1400.0f };

	/** Height of each shell, in mesh heights (the mesh is 10 m high, centered on the eye) */
	const float Height[3] = { 0.8f, 1.2f, 2.0f };

	/** Streaks around each shell and their length along its height (the texture comes TileV times in 10 m). The speed of
	 *  the texture on a shell (turns a second) is worked out from the speed of the drops: Lot 22 gave each shell its own,
	 *  16, 12 and 6.5 m/s, and they ran up. Lot 23: the texture comes 3.2 times in 10 m on the nearest shell, a drop draws
	 *  12 to 35 cm there (T_Dock_RainDrops); a little longer on the far ones, where a true streak would be a few pixels */
	const float TileU[3] = { 5.0f, 12.0f, 24.0f };
	const float TileV[3] = { 3.2f, 2.4f, 2.0f };
	const float Opacity[3] = { 0.5f, 0.75f, 1.0f };

	/** Length of the mesh of a shell, cm */
	constexpr float MeshHeight = 1000.0f;

	/** How fast the lean of the rain follows the motion of the player (per second) */
	constexpr float LeanRate = 6.0f;

	/** The breeze of a map without a weather actor, cm/s (smoke drifts with it, flags and grass follow it) */
	const FVector DefaultWind(180.0f, -60.0f, 0.0f);
}

AShooterWeather::AShooterWeather()
{
	PrimaryActorTick.bCanEverTick = true;

	// after the camera of the frame: the shells stand around the view that is drawn
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	static const TCHAR* Names[3] = { TEXT("RainNear"), TEXT("RainMiddle"), TEXT("RainFar") };

	for (int32 Index = 0; Index < 3; ++Index)
	{
		UStaticMeshComponent* Shell = CreateDefaultSubobject<UStaticMeshComponent>(Names[Index]);
		Shell->SetupAttachment(Root);
		Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Shell->SetCanEverAffectNavigation(false);
		Shell->SetCastShadow(false);
		Shell->bReceivesDecals = false;
		Shell->SetRelativeScale3D(FVector(ShooterWeather::Radius[Index] / ShooterWeather::MeshRadius, ShooterWeather::Radius[Index] / ShooterWeather::MeshRadius, ShooterWeather::Height[Index]));
		Shells.Add(Shell);
	}

	Flash = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Flash"));
	Flash->SetupAttachment(Root);
	Flash->SetUsingAbsoluteRotation(true);
	Flash->SetMobility(EComponentMobility::Movable);
	Flash->SetIntensity(0.0f);
	Flash->SetLightColor(FLinearColor(0.78f, 0.86f, 1.0f));
	Flash->SetCastShadows(false);
	Flash->SetAtmosphereSunLight(false);
	// Lot 23: while it strikes, the flash is the directional light of the forward shading (translucency, water,
	// volumetric fog), as the engine already chose by brightness, but said on the screen at every flash that two
	// directional lights were competing. Hidden between two flashes, it leaves that place to the moon of the map
	Flash->ForwardShadingPriority = 1;
	Flash->SetVisibility(false);

	RainAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("RainAudio"));
	RainAudio->SetupAttachment(Root);
	RainAudio->bAutoActivate = false;
	RainAudio->bAllowSpatialization = false;
	RainAudio->bIsUISound = false;

	RainSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Ambience/SCUE_Amb_Rain.SCUE_Amb_Rain")));
	ThunderSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Ambience/SCUE_Evt_Thunder.SCUE_Evt_Thunder")));

	// Lot 23: the splashes are placed in world space; their component never moves
	Splashes = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Splashes"));
	Splashes->SetupAttachment(Root);
	Splashes->SetUsingAbsoluteLocation(true);
	Splashes->SetUsingAbsoluteRotation(true);
	Splashes->SetUsingAbsoluteScale(true);
	Splashes->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Splashes->SetCanEverAffectNavigation(false);
	Splashes->SetCastShadow(false);
	Splashes->bReceivesDecals = false;
	Splashes->NumCustomDataFloats = 1;
}

void AShooterWeather::BeginPlay()
{
	Super::BeginPlay();

	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Environment/Dock/Meshes/SM_Dock_RainShell.SM_Dock_RainShell"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Dock/Materials/M_Dock_Rain.M_Dock_Rain"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	ShellMaterials.Reset();

	for (int32 Index = 0; Index < Shells.Num(); ++Index)
	{
		UStaticMeshComponent* Shell = Shells[Index];

		if (!Shell || !Mesh || !Material)
		{
			continue;
		}

		Shell->SetStaticMesh(Mesh);
		UMaterialInstanceDynamic* Dynamic = UMaterialInstanceDynamic::Create(Material, this);
		Dynamic->SetScalarParameterValue(TEXT("TileU"), ShooterWeather::TileU[Index]);
		Dynamic->SetScalarParameterValue(TEXT("TileV"), ShooterWeather::TileV[Index] * ShooterWeather::Height[Index]);
		Dynamic->SetScalarParameterValue(TEXT("Phase"), 0.0f);
		Dynamic->SetScalarParameterValue(TEXT("Opacity"), ShooterWeather::Opacity[Index] * RainAmount);

		// each shell starts at its own place of the texture
		Dynamic->SetScalarParameterValue(TEXT("Offset"), 0.37f * Index);
		Shell->SetMaterial(0, Dynamic);
		ShellMaterials.Add(Dynamic);
	}

	// Lot 23: the splashes, all hidden at the start (no scale), their spawn time long ago
	UStaticMesh* SplashMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* SplashMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Dock/Materials/M_Dock_RainSplash.M_Dock_RainSplash"), nullptr, LOAD_NoWarn | LOAD_Quiet);

	if (Splashes && SplashMesh && SplashMaterial && SplashCount > 0)
	{
		Splashes->SetStaticMesh(SplashMesh);
		UMaterialInstanceDynamic* SplashDynamic = UMaterialInstanceDynamic::Create(SplashMaterial, this);
		SplashDynamic->SetScalarParameterValue(TEXT("Life"), SplashLife);
		SplashDynamic->SetScalarParameterValue(TEXT("Opacity"), 0.45f * RainAmount / 0.75f);
		Splashes->SetMaterial(0, SplashDynamic);
		Splashes->SetNumCustomDataFloats(1);

		const FTransform Hidden(FQuat::Identity, FVector(0.0, 0.0, -100000.0), FVector(0.001));
		for (int32 Index = 0; Index < SplashCount; ++Index)
		{
			const int32 Added = Splashes->AddInstance(Hidden, true);
			Splashes->SetCustomDataValue(Added, 0, -100.0f, false);
			SplashPoints.Add(Hidden.GetLocation());
			SplashTimes.Add(-100.0f);
		}
		Splashes->MarkRenderStateDirty();
	}

	// Lot 23: the layers of clouds of the map (build_cloud_layer) light up with the flashes: the sky of a storm is lit by
	// its lightning from inside, while the light of the flash only reaches the ground. Their material reads Flash
	CloudMaterials.Reset();
	TArray<AActor*> CloudLayers;
	UGameplayStatics::GetAllActorsWithTag(this, FName(TEXT("SF_CloudLayer")), CloudLayers);

	for (AActor* Layer : CloudLayers)
	{
		UStaticMeshComponent* LayerMesh = Layer ? Layer->FindComponentByClass<UStaticMeshComponent>() : nullptr;

		if (UMaterialInstanceDynamic* LayerMaterial = LayerMesh ? LayerMesh->CreateDynamicMaterialInstance(0) : nullptr)
		{
			LayerMaterial->SetScalarParameterValue(TEXT("Flash"), 0.0f);
			CloudMaterials.Add(LayerMaterial);
		}
	}

	// Lot 23: the materials of the map move with this wind
	PushWorldWind(this);

	// the light of the lightning comes from high in the sky, never from where the moon is
	Flash->SetWorldRotation(FRotator(-62.0f, FMath::FRandRange(0.0f, 360.0f), 0.0f));

	if (USoundBase* Rain = RainSound.LoadSynchronous())
	{
		RainAudio->SetSound(Rain);
		RainAudio->SetVolumeMultiplier(RainVolume);
		RainAudio->Play();
	}

	ThunderSound.LoadSynchronous();

	if (LightningMax > 0.0f)
	{
		NextLightning = GetWorld()->GetTimeSeconds() + FMath::FRandRange(LightningMin, LightningMax) * 0.5;
	}
}

float AShooterWeather::GetBotSightScale(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;

	if (World)
	{
		for (TActorIterator<AShooterWeather> It(World); It; ++It)
		{
			return FMath::Clamp(It->BotSightScale, 0.3f, 1.0f);
		}
	}

	return 1.0f;
}

FVector AShooterWeather::GetWorldWind(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;

	if (World)
	{
		for (TActorIterator<AShooterWeather> It(World); It; ++It)
		{
			return FVector(It->Wind.X, It->Wind.Y, 0.0);
		}
	}

	return ShooterWeather::DefaultWind;
}

void AShooterWeather::PushWorldWind(const UObject* WorldContext)
{
	UMaterialParameterCollection* Collection = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Environment/Shared/MPC_SF_Wind.MPC_SF_Wind"), nullptr, LOAD_NoWarn | LOAD_Quiet);

	if (!Collection || !WorldContext || !WorldContext->GetWorld())
	{
		return;
	}

	// a strength of 1 for a wind of 5 m/s: a flag flies straight out, the grass bends
	const FVector Wind = GetWorldWind(WorldContext);
	const float Strength = FMath::Clamp(static_cast<float>(Wind.Size2D()) / 500.0f, 0.0f, 1.0f);
	UKismetMaterialLibrary::SetVectorParameterValue(const_cast<UObject*>(WorldContext), Collection, TEXT("Wind"), FLinearColor(static_cast<float>(Wind.X), static_cast<float>(Wind.Y), 0.0f, Strength));

	// Lot 24, cycle 41: how wet the walls are (M_R4_Wall darkens and shines with it), from the amount of the rain of the
	// map, 0 without rain. A collection without this parameter is left as it is
	float Wetness = 0.0f;

	for (TActorIterator<AShooterWeather> It(WorldContext->GetWorld()); It; ++It)
	{
		if (It->IsRaining())
		{
			Wetness = FMath::Clamp(It->RainAmount / 0.75f, 0.0f, 1.0f);
			break;
		}
	}

	if (Collection->GetScalarParameterByName(TEXT("Wetness")))
	{
		UKismetMaterialLibrary::SetScalarParameterValue(const_cast<UObject*>(WorldContext), Collection, TEXT("Wetness"), Wetness);
	}
}

float AShooterWeather::GetShellPeriod(int32 Index) const
{
	return (Index >= 0 && Index < 3) ? ShooterWeather::MeshHeight / ShooterWeather::TileV[Index] : 0.0f;
}

float AShooterWeather::GetShellRadius(int32 Index) const
{
	return (Index >= 0 && Index < 3) ? ShooterWeather::Radius[Index] : 0.0f;
}

void AShooterWeather::SetShellVisible(int32 Index, bool bVisible)
{
	if (Shells.IsValidIndex(Index) && Shells[Index])
	{
		Shells[Index]->SetVisibility(bVisible);
	}
}

void AShooterWeather::SetTestLight(float Lux, float Yaw, float Pitch)
{
	TestLightLux = FMath::Max(0.0f, Lux);

	if (TestLightLux > 0.0f)
	{
		Flash->SetWorldRotation(FRotator(Pitch, Yaw, 0.0f));
	}
}

void AShooterWeather::SetLightningPaused(bool bPaused)
{
	bLightningPaused = bPaused;

	if (bPaused)
	{
		// the flash under way ends now
		FlashStart = -100.0;
	}
}

void AShooterWeather::PlaceSplashAt(const FVector& Location, const FVector& Normal)
{
	if (GetWorld())
	{
		PlaceSplash(Location, Normal, GetWorld()->GetTimeSeconds());
		Splashes->MarkRenderStateDirty();
	}
}

void AShooterWeather::PlaceSplash(const FVector& Location, const FVector& Normal, double Now)
{
	if (!Splashes || SplashPoints.Num() == 0)
	{
		return;
	}

	const FVector Up = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const float Size = FMath::FRandRange(0.16f, 0.32f);
	const FTransform Transform(FRotationMatrix::MakeFromZ(Up).ToQuat(), Location + Up * 1.5, FVector(Size, Size, 1.0f));
	Splashes->UpdateInstanceTransform(NextSplash, Transform, true, false, true);
	Splashes->SetCustomDataValue(NextSplash, 0, static_cast<float>(Now), false);
	SplashPoints[NextSplash] = Transform.GetLocation();
	SplashTimes[NextSplash] = static_cast<float>(Now);
	NextSplash = (NextSplash + 1) % SplashPoints.Num();
	++SplashesPlaced;
}

void AShooterWeather::UpdateRainLean(float DeltaSeconds, const APlayerController* PC)
{
	// the drops as the player sees them: they fall, the wind carries them, and a player who runs runs into them. The
	// shells lean along that line and the streaks run along it at its speed
	const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	const FVector PlayerVelocity = Pawn ? Pawn->GetVelocity() : FVector::ZeroVector;
	SmoothedPlayerVelocity = FMath::VInterpTo(SmoothedPlayerVelocity, FVector(PlayerVelocity.X, PlayerVelocity.Y, 0.0), DeltaSeconds, ShooterWeather::LeanRate);
	RainVelocity = FVector(Wind.X, Wind.Y, 0.0) - SmoothedPlayerVelocity + FVector(0.0, 0.0, -RainFallSpeed);
	RainAxis = (-RainVelocity).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	// the X of the shell stays along the X of the world: a shell built from its axis alone would spin round it each time
	// the lean changes side, and the streaks with it
	const FRotator Lean = FRotationMatrix::MakeFromZX(RainAxis, FVector::ForwardVector).Rotator();
	const float Along = static_cast<float>(RainVelocity.Size());

	// the streaks run down the shell by as many turns of the texture as the drops fall in this frame: summed here, so
	// that a change of speed changes the pace and never jumps the pattern
	for (int32 Index = 0; Index < Shells.Num() && Index < ShellMaterials.Num() && Index < 3; ++Index)
	{
		if (Shells[Index] && ShellMaterials[Index])
		{
			Shells[Index]->SetWorldRotation(Lean);
			ShellPhase[Index] = FMath::Fractional(ShellPhase[Index] + Along * DeltaSeconds / GetShellPeriod(Index));
			ShellMaterials[Index]->SetScalarParameterValue(TEXT("Phase"), ShellPhase[Index]);
		}
	}
}

void AShooterWeather::UpdateSplashes(float DeltaSeconds, const FVector& Eye)
{
	UWorld* World = GetWorld();

	if (!World || !Splashes || SplashPoints.Num() == 0 || SplashLife <= 0.0f)
	{
		return;
	}

	// as many new splashes a second as the pool holds, divided by their life: the pool is always full
	SplashCarry += static_cast<float>(SplashPoints.Num()) * DeltaSeconds / SplashLife;
	const int32 ToPlace = FMath::Min(FMath::FloorToInt(SplashCarry), SplashPoints.Num());
	SplashCarry -= static_cast<float>(ToPlace);
	const double Now = World->GetTimeSeconds();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RainSplash), false, this);

	for (int32 Count = 0; Count < ToPlace; ++Count)
	{
		// a point of the disc around the player, as many per square meter near and far; the first thing a line from the
		// sky meets there gets the drop: a roof, a container, the quay, never what is under a roof
		const float Angle = FMath::FRandRange(0.0f, 2.0f * PI);
		const float Distance = FMath::Lerp(80.0f, SplashRadius, FMath::Sqrt(FMath::FRand()));
		const FVector Top(Eye.X + Distance * FMath::Cos(Angle), Eye.Y + Distance * FMath::Sin(Angle), Eye.Z + 2000.0);
		FHitResult Hit;

		if (World->LineTraceSingleByChannel(Hit, Top, Top - FVector(0.0, 0.0, 4000.0), ECC_Visibility, Params)
			&& !Cast<APawn>(Hit.GetActor()) && Hit.ImpactPoint.Z < Eye.Z + 300.0)
		{
			PlaceSplash(Hit.ImpactPoint, Hit.ImpactNormal, Now);
		}
	}

	if (ToPlace > 0)
	{
		Splashes->MarkRenderStateDirty();
	}
}

void AShooterWeather::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// the fog of the next map, or of the editor, gets its usual history back
	RestoreFogHistory();
	Super::EndPlay(EndPlayReason);
}

void AShooterWeather::UpdateFogHistory(float Light, double Now)
{
	IConsoleVariable* History = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog.HistoryWeight"));

	if (!History)
	{
		return;
	}

	if (Light > 0.001f)
	{
		LastFlashLightTime = Now;

		if (SavedFogHistory < 0.0f)
		{
			SavedFogHistory = History->GetFloat();
			History->Set(FMath::Min(FogHistoryDuringFlash, SavedFogHistory), ECVF_SetByCode);
		}
	}
	else if (SavedFogHistory >= 0.0f && Now - LastFlashLightTime > 0.15)
	{
		RestoreFogHistory();
	}
}

void AShooterWeather::RestoreFogHistory()
{
	if (SavedFogHistory < 0.0f)
	{
		return;
	}

	if (IConsoleVariable* History = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog.HistoryWeight")))
	{
		History->Set(SavedFogHistory, ECVF_SetByCode);
	}

	SavedFogHistory = -1.0f;
}

bool AShooterWeather::IsRaining() const
{
	return ShellMaterials.Num() == 3 && Shells.Num() == 3 && Shells[0] && Shells[0]->GetStaticMesh() != nullptr;
}

float AShooterWeather::FlashEnvelope(float Time)
{
	if (Time < 0.0f || Time > 0.6f)
	{
		return 0.0f;
	}

	// a first stroke, a dark tenth of a second, a second stroke that dies slower
	const float First = Time < 0.09f ? 1.0f - Time / 0.09f * 0.35f : 0.0f;
	const float Second = Time > 0.17f ? 0.7f * FMath::Exp(-(Time - 0.17f) / 0.11f) : 0.0f;
	return FMath::Max(First, Second);
}

float AShooterWeather::GetFlashIntensity() const
{
	return GetWorld() ? FlashLux * FlashEnvelope(static_cast<float>(GetWorld()->GetTimeSeconds() - FlashStart)) : 0.0f;
}

float AShooterWeather::GetDistanceToView() const
{
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;

	if (!PC)
	{
		return -1.0f;
	}

	FVector Eye;
	FRotator Look;
	PC->GetPlayerViewPoint(Eye, Look);
	return static_cast<float>(FVector::Dist(Eye, GetActorLocation()));
}

void AShooterWeather::TriggerLightning()
{
	UWorld* World = GetWorld();

	if (!World)
	{
		return;
	}

	const double Now = World->GetTimeSeconds();
	FlashStart = Now;
	++LightningCount;
	Flash->SetWorldRotation(FRotator(FMath::FRandRange(-75.0f, -50.0f), FMath::FRandRange(0.0f, 360.0f), 0.0f));

	// the thunder comes after the light: the storm is one to three hundred meters away
	ThunderTime = Now + FMath::FRandRange(0.4f, 1.1f);

	if (LightningMax > 0.0f)
	{
		NextLightning = Now + FMath::FRandRange(LightningMin, FMath::Max(LightningMin, LightningMax));
	}
}

void AShooterWeather::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UWorld* World = GetWorld();
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;

	if (!PC)
	{
		return;
	}

	const double Now = World->GetTimeSeconds();
	FVector Eye;
	FRotator Look;
	PC->GetPlayerViewPoint(Eye, Look);
	SetActorLocation(Eye);

	// Lot 23: the lean of the rain, then the splashes around the player
	UpdateRainLean(DeltaSeconds, PC);
	UpdateSplashes(DeltaSeconds, Eye);

	// something over the head of the player? Asked five times a second, eased
	if (Now >= NextShelterCheck)
	{
		NextShelterCheck = Now + 0.2;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(WeatherShelter), false, PC->GetPawn());
		ShelterTarget = World->LineTraceTestByChannel(Eye + FVector(0.0, 0.0, 30.0), Eye + FVector(0.0, 0.0, 2500.0), ECC_Visibility, Params) ? 1.0f : 0.0f;
	}

	Shelter = FMath::FInterpConstantTo(Shelter, ShelterTarget, DeltaSeconds, 2.5f);

	// under a roof the rain is not on the eye any more: the nearest shell goes, the next one thins (it is 6 m away: beyond
	// the walls of a room, seen through its windows)
	if (ShellMaterials.Num() == 3)
	{
		ShellMaterials[0]->SetScalarParameterValue(TEXT("Opacity"), ShooterWeather::Opacity[0] * RainAmount * (1.0f - Shelter));
		ShellMaterials[1]->SetScalarParameterValue(TEXT("Opacity"), ShooterWeather::Opacity[1] * RainAmount * (1.0f - 0.35f * Shelter));
	}

	if (RainAudio && RainAudio->IsPlaying())
	{
		RainAudio->SetVolumeMultiplier(RainVolume * FMath::Lerp(1.0f, ShelterVolume, Shelter));
	}

	// lightning
	if (bLightningPaused && NextLightning > 0.0 && Now >= NextLightning)
	{
		NextLightning = Now + 1.0;
	}

	if (LightningMax > 0.0f && NextLightning > 0.0 && Now >= NextLightning)
	{
		TriggerLightning();
	}

	const float Light = TestLightLux > 0.0f ? TestLightLux : GetFlashIntensity();
	Flash->SetIntensity(Light);
	Flash->SetVisibility(Light > 0.001f);

	UpdateFogHistory(Light, Now);

	// Lot 23: the clouds flash with the same strokes
	const float NewCloudFlash = FMath::Clamp(Light / FMath::Max(FlashLux, 0.01f), 0.0f, 1.5f);

	if (NewCloudFlash != CloudFlash)
	{
		CloudFlash = NewCloudFlash;

		for (UMaterialInstanceDynamic* LayerMaterial : CloudMaterials)
		{
			if (LayerMaterial)
			{
				LayerMaterial->SetScalarParameterValue(TEXT("Flash"), CloudFlash);
			}
		}
	}

	if (ThunderTime > 0.0 && Now >= ThunderTime)
	{
		ThunderTime = -1.0;

		if (USoundBase* Thunder = ThunderSound.Get())
		{
			UGameplayStatics::PlaySound2D(this, Thunder, FMath::FRandRange(0.7f, 1.0f) * FMath::Lerp(1.0f, 0.75f, Shelter), FMath::FRandRange(0.92f, 1.06f));
		}
	}
}
