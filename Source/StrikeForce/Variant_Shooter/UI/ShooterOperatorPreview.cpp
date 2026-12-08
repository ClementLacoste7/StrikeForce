// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterOperatorPreview.h"
#include "ShooterOperatorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Animation/AnimInstance.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace ShooterOperatorPreviewSetup
{
	/** Far below the menu level: nothing else around, the studio lights light the operator only */
	const FVector StageLocation(0.0f, 0.0f, -60000.0f);
}

AShooterOperatorPreview::AShooterOperatorPreview()
{
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	// the mannequin: the same mesh and idle animation as the game, hidden by the skin that follows it
	Mannequin = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mannequin"));
	Mannequin->SetupAttachment(Root);
	Mannequin->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f));
	Mannequin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (USkeletalMesh* Manny = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple")))
	{
		Mannequin->SetSkeletalMeshAsset(Manny);
	}

	Operator = CreateDefaultSubobject<UShooterOperatorComponent>(TEXT("Operator"));

	// dark backdrop and floor, so the picture reads like a studio shot
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	Backdrop = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Backdrop"));
	Backdrop->SetupAttachment(Root);
	Backdrop->SetStaticMesh(Plane);
	// a vertical plane behind the operator, facing the camera (+X)
	Backdrop->SetRelativeLocationAndRotation(FVector(-280.0f, 0.0f, 150.0f), FRotator(-90.0f, 0.0f, 0.0f));
	Backdrop->SetRelativeScale3D(FVector(6.0f, 6.0f, 1.0f));
	Backdrop->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Floor = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Floor"));
	Floor->SetupAttachment(Root);
	Floor->SetStaticMesh(Plane);
	Floor->SetRelativeScale3D(FVector(6.0f, 6.0f, 1.0f));
	Floor->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// studio lights: warm key from the front left, cool fill on the right, rim from behind
	auto MakeLight = [this](const TCHAR* Name, const FVector& Location, float Intensity, const FLinearColor& Color)
	{
		UPointLightComponent* Light = CreateDefaultSubobject<UPointLightComponent>(Name);
		Light->SetupAttachment(Root);
		Light->SetRelativeLocation(Location);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(Intensity);
		Light->SetLightColor(Color);
		Light->SetAttenuationRadius(900.0f);
		Light->SetCastShadows(true);
		// soft highlights: no hot spot on the backdrop
		Light->SetSpecularScale(0.35f);
		return Light;
	};

	// dark outfits (SWAT, FSB) need a strong key and fill to read
	KeyLight = MakeLight(TEXT("KeyLight"), FVector(260.0f, -170.0f, 210.0f), 190.0f, FLinearColor(1.0f, 0.93f, 0.84f));
	FillLight = MakeLight(TEXT("FillLight"), FVector(240.0f, 220.0f, 120.0f), 80.0f, FLinearColor(0.78f, 0.86f, 1.0f));
	RimLight = MakeLight(TEXT("RimLight"), FVector(-120.0f, 80.0f, 240.0f), 110.0f, FLinearColor(1.0f, 0.78f, 0.5f));
	FillLight->SetCastShadows(false);

	// the camera of the shot: full body, slightly from below the eyes
	Capture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Capture"));
	Capture->SetupAttachment(Root);
	Capture->SetRelativeLocationAndRotation(FVector(430.0f, 0.0f, 105.0f), FRotator(-2.0f, 180.0f, 0.0f));
	Capture->FOVAngle = 30.0f;
	Capture->bCaptureEveryFrame = false;
	Capture->bCaptureOnMovement = false;
	Capture->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	Capture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	Capture->ShowFlags.SetAtmosphere(false);
	Capture->ShowFlags.SetFog(false);
	Capture->ShowFlags.SetVolumetricFog(false);
	Capture->PostProcessSettings.bOverride_AutoExposureMethod = true;
	Capture->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
	Capture->PostProcessSettings.bOverride_AutoExposureBias = true;
	Capture->PostProcessSettings.AutoExposureBias = 9.0f;
	Capture->PostProcessSettings.bOverride_MotionBlurAmount = true;
	Capture->PostProcessSettings.MotionBlurAmount = 0.0f;
}

AShooterOperatorPreview* AShooterOperatorPreview::GetOrSpawn(UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}

	for (TActorIterator<AShooterOperatorPreview> It(World); It; ++It)
	{
		return *It;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World->SpawnActor<AShooterOperatorPreview>(AShooterOperatorPreview::StaticClass(), FTransform(ShooterOperatorPreviewSetup::StageLocation), Params);
}

void AShooterOperatorPreview::BeginPlay()
{
	Super::BeginPlay();

	RenderTarget = NewObject<UTextureRenderTarget2D>(this);
	RenderTarget->RenderTargetFormat = RTF_RGBA8_SRGB;
	RenderTarget->ClearColor = FLinearColor(0.02f, 0.022f, 0.025f, 1.0f);
	RenderTarget->InitAutoFormat(600, 820);
	RenderTarget->UpdateResourceImmediate(true);
	Capture->TextureTarget = RenderTarget;

	// idle of the unarmed mannequin
	if (UClass* Idle = LoadClass<UAnimInstance>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C")))
	{
		Mannequin->SetAnimInstanceClass(Idle);
	}

	// dark studio surfaces
	if (UMaterialInterface* Marker = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Characters/Operators/Shared/M_SF_TeamMarker.M_SF_TeamMarker")))
	{
		UMaterialInstanceDynamic* Dark = UMaterialInstanceDynamic::Create(Marker, this);
		Dark->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.012f, 0.013f, 0.015f));
		Dark->SetScalarParameterValue(TEXT("EmissiveStrength"), 0.0f);
		Backdrop->SetMaterial(0, Dark);
		Floor->SetMaterial(0, Dark);
	}

	Capture->ShowOnlyActors.Add(this);
}

bool AShooterOperatorPreview::ShowSkin(FName SkinId)
{
	if (SkinId == ShownSkin && Operator->IsSkinActive())
	{
		return true;
	}

	// the armbands in the player's team color (team 0)
	const bool bOk = Operator->ApplySkinTo(Mannequin, SkinId, 0);
	if (bOk)
	{
		ShownSkin = SkinId;
		if (USkeletalMeshComponent* Skin = Operator->GetSkinMesh())
		{
			Skin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		}
	}

	return bOk;
}

void AShooterOperatorPreview::SetCapturing(bool bCapturing)
{
	Capture->bCaptureEveryFrame = bCapturing;
	SetActorTickEnabled(bCapturing);
}

void AShooterOperatorPreview::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// a slow turntable, showing the back and the profile
	Turn = FMath::Fmod(Turn + DeltaSeconds * 14.0f, 360.0f);
	const float Yaw = FMath::Sin(FMath::DegreesToRadians(Turn)) * 40.0f;
	Mannequin->SetRelativeRotation(FRotator(0.0f, -90.0f + Yaw, 0.0f));
}
