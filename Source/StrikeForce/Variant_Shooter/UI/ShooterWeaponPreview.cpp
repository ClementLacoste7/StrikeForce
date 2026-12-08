// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterWeaponPreview.h"
#include "ShooterWeapon.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace ShooterWeaponPreviewSetup
{
	/** Far below the menu level and away from the stage of the operator: each stage is lit by its own lights only */
	const FVector StageLocation(8000.0f, 0.0f, -60000.0f);

	/** Half angle of the picture, and the room left around the weapon */
	constexpr float FieldOfView = 22.0f;
	constexpr float Margin = 0.98f;
}

AShooterWeaponPreview::AShooterWeaponPreview()
{
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Pivot = CreateDefaultSubobject<USceneComponent>(TEXT("Pivot"));
	Pivot->SetupAttachment(Root);

	WeaponMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Weapon"));
	WeaponMesh->SetupAttachment(Pivot);
	WeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WeaponMesh->SetCastShadow(true);

	// a dark wall behind the weapon, facing the camera (+X)
	Backdrop = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Backdrop"));
	Backdrop->SetupAttachment(Root);
	Backdrop->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
	Backdrop->SetRelativeLocationAndRotation(FVector(-70.0f, 0.0f, 0.0f), FRotator(-90.0f, 0.0f, 0.0f));
	Backdrop->SetRelativeScale3D(FVector(4.0f, 4.0f, 1.0f));
	Backdrop->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	auto MakeLight = [this](const TCHAR* Name, const FVector& Location, float Intensity, const FLinearColor& Color, bool bShadows)
	{
		UPointLightComponent* Light = CreateDefaultSubobject<UPointLightComponent>(Name);
		Light->SetupAttachment(Root);
		Light->SetRelativeLocation(Location);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(Intensity);
		Light->SetLightColor(Color);
		Light->SetAttenuationRadius(500.0f);
		Light->SetSourceRadius(18.0f);
		Light->SetCastShadows(bShadows);
		return Light;
	};

	// dark metal needs wide lights: a warm key over the camera, a cool fill from below on the other side, a rim behind
	KeyLight = MakeLight(TEXT("KeyLight"), FVector(150.0f, -90.0f, 120.0f), 46.0f, FLinearColor(1.0f, 0.94f, 0.86f), true);
	FillLight = MakeLight(TEXT("FillLight"), FVector(140.0f, 130.0f, -40.0f), 16.0f, FLinearColor(0.75f, 0.85f, 1.0f), false);
	RimLight = MakeLight(TEXT("RimLight"), FVector(-45.0f, 40.0f, 110.0f), 34.0f, FLinearColor(1.0f, 0.8f, 0.55f), false);

	Capture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Capture"));
	Capture->SetupAttachment(Root);
	Capture->SetRelativeLocationAndRotation(FVector(300.0f, 0.0f, 0.0f), FRotator(0.0f, 180.0f, 0.0f));
	Capture->FOVAngle = ShooterWeaponPreviewSetup::FieldOfView;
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

AShooterWeaponPreview* AShooterWeaponPreview::GetOrSpawn(UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}

	for (TActorIterator<AShooterWeaponPreview> It(World); It; ++It)
	{
		return *It;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World->SpawnActor<AShooterWeaponPreview>(AShooterWeaponPreview::StaticClass(), FTransform(ShooterWeaponPreviewSetup::StageLocation), Params);
}

void AShooterWeaponPreview::BeginPlay()
{
	Super::BeginPlay();

	RenderTarget = NewObject<UTextureRenderTarget2D>(this);
	RenderTarget->RenderTargetFormat = RTF_RGBA8_SRGB;
	RenderTarget->ClearColor = FLinearColor(0.02f, 0.022f, 0.025f, 1.0f);
	RenderTarget->InitAutoFormat(1100, 560);
	RenderTarget->UpdateResourceImmediate(true);
	Capture->TextureTarget = RenderTarget;

	if (UMaterialInterface* Marker = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Characters/Operators/Shared/M_SF_TeamMarker.M_SF_TeamMarker")))
	{
		UMaterialInstanceDynamic* Dark = UMaterialInstanceDynamic::Create(Marker, this);
		Dark->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.014f, 0.015f, 0.018f));
		Dark->SetScalarParameterValue(TEXT("EmissiveStrength"), 0.0f);
		Backdrop->SetMaterial(0, Dark);
	}

	Capture->ShowOnlyActors.Add(this);
}

UStaticMeshComponent* AShooterWeaponPreview::AddPart(UStaticMesh* Mesh, FName Socket, const FTransform& Place)
{
	if (!Mesh)
	{
		return nullptr;
	}

	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetStaticMesh(Mesh);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// as AShooterWeapon::AddAttachmentMesh does: a place in the space of the mesh goes on its first bone
	FName AttachName = Socket;
	FTransform Relative = Place;

	if (Socket.IsNone() && WeaponMesh->GetNumBones() > 0)
	{
		AttachName = WeaponMesh->GetBoneName(0);
		Relative = Place.GetRelativeTransform(WeaponMesh->GetSocketTransform(AttachName, RTS_Component));
	}

	Part->SetupAttachment(WeaponMesh, AttachName);
	Part->RegisterComponent();
	Part->AttachToComponent(WeaponMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, AttachName);
	Part->SetRelativeTransform(Relative);
	Parts.Add(Part);
	return Part;
}

bool AShooterWeaponPreview::ShowWeapon(TSubclassOf<AShooterWeapon> WeaponClass, bool bGrip, bool bSuppressor, bool bSight)
{
	const AShooterWeapon* Weapon = WeaponClass ? WeaponClass->GetDefaultObject<AShooterWeapon>() : nullptr;
	const USkeletalMeshComponent* Source = Weapon ? Weapon->GetFirstPersonMesh() : nullptr;
	USkeletalMesh* Mesh = Source ? Source->GetSkeletalMeshAsset() : nullptr;

	if (!Mesh)
	{
		return false;
	}

	for (UStaticMeshComponent* Part : Parts)
	{
		if (Part)
		{
			Part->DestroyComponent();
		}
	}

	Parts.Reset();

	// the mesh of the weapon in its rest pose, with the materials its Blueprint gives it
	WeaponMesh->SetSkeletalMeshAsset(Mesh);
	WeaponMesh->EmptyOverrideMaterials();

	for (int32 Index = 0; Index < Source->GetNumOverrideMaterials(); ++Index)
	{
		if (UMaterialInterface* Material = Source->OverrideMaterials[Index])
		{
			WeaponMesh->SetMaterial(Index, Material);
		}
	}

	// a weapon remodelled as parts: its own mesh draws nothing, here as in play
	if (Weapon->HidesWeaponMesh())
	{
		if (UMaterialInterface* Hidden = AShooterWeapon::GetHiddenMeshMaterial())
		{
			for (int32 Index = 0; Index < WeaponMesh->GetNumMaterials(); ++Index)
			{
				WeaponMesh->SetMaterial(Index, Hidden);
			}
		}
	}

	// the barrel across the picture, the top of the weapon up: the sights give both (they sit on the top, along the barrel)
	const FShooterWeaponFeelSettings& Feel = Weapon->GetFeelSettings();
	const FBoxSphereBounds Bounds = Mesh->GetBounds();
	FVector Axis = (Feel.SightFront - Feel.SightRear).GetSafeNormal();
	Axis = Axis.IsNearlyZero() ? FVector::YAxisVector : Axis;
	FVector Up = FVector::VectorPlaneProject(Feel.SightRear - Bounds.Origin, Axis).GetSafeNormal();
	Up = Up.IsNearlyZero() ? FVector::UpVector : Up;

	const FQuat FromMesh = FRotationMatrix::MakeFromXZ(Axis, Up).ToQuat();
	const FQuat ToStage = FRotationMatrix::MakeFromXZ(FVector::YAxisVector, FVector::UpVector).ToQuat();
	const FQuat Rotation = ToStage * FromMesh.Inverse();
	WeaponMesh->SetRelativeLocationAndRotation(-Rotation.RotateVector(Bounds.Origin), Rotation);

	// its own parts (scope, rails), then the attachments, each where the game mounts it
	const bool bSightShown = bSight && Weapon->HasAttachmentMounts() && !Weapon->HasOwnSight();

	for (const FShooterWeaponPart& Part : Weapon->GetAttachedParts())
	{
		// folding iron sights are put away under a reflex sight, as in play
		if (!(Part.bHideWithSight && bSightShown))
		{
			AddPart(Part.Mesh, Part.Socket, Part.Offset);
		}
	}

	Shown = WeaponClass->GetName() + TEXT(":");
	float Reach = Bounds.SphereRadius;

	if (bSuppressor)
	{
		if (AddPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shared/Attachments/SM_SF_Att_Suppressor.SM_SF_Att_Suppressor")), Weapon->GetMuzzleSocketName(), Weapon->GetSuppressorMount()))
		{
			Shown += TEXT(" suppressor");
			Reach += 9.0f;
		}
	}

	if (bGrip && Weapon->HasAttachmentMounts() && AddPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shared/Attachments/SM_SF_Att_Grip.SM_SF_Att_Grip")), NAME_None, Weapon->GetGripMount()))
	{
		Shown += TEXT(" grip");
	}

	if (bSight && Weapon->HasAttachmentMounts() && !Weapon->HasOwnSight()
		&& AddPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shared/Attachments/SM_SF_Att_RedDot.SM_SF_Att_RedDot")), NAME_None, Weapon->GetSightMount()))
	{
		Shown += TEXT(" sight");
	}

	// the camera far enough for the whole weapon, whatever its length
	const float Distance = Reach * ShooterWeaponPreviewSetup::Margin / FMath::Tan(FMath::DegreesToRadians(ShooterWeaponPreviewSetup::FieldOfView * 0.5f));
	Capture->SetRelativeLocation(FVector(Distance, 0.0f, 0.0f));
	return true;
}

void AShooterWeaponPreview::SetCapturing(bool bCapturing)
{
	Capture->bCaptureEveryFrame = bCapturing;
	SetActorTickEnabled(bCapturing);
}

void AShooterWeaponPreview::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// a slow swing around the vertical: the side, then a little of the top and of the muzzle
	Turn = FMath::Fmod(Turn + DeltaSeconds * 16.0f, 360.0f);
	Pivot->SetRelativeRotation(FRotator(FMath::Sin(FMath::DegreesToRadians(Turn * 2.0f)) * 5.0f, FMath::Sin(FMath::DegreesToRadians(Turn)) * 22.0f, 8.0f));
}
