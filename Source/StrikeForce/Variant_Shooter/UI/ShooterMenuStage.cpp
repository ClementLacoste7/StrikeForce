// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterMenuStage.h"
#include "ShooterOperatorComponent.h"
#include "ShooterWeapon.h"
#include "StrikeForceGameInstance.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraTypes.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"

namespace ShooterMenuStageSetup
{
	/** Far from the menu level and from the stages of the previews: nothing else in the light of its lamps */
	const FVector StageLocation(30000.0f, 0.0f, -60000.0f);

	/** Where the operator stands (to the left of the view: the menu is on its right) and where he faces */
	const FVector OperatorLocation(0.0f, 95.0f, 0.0f);
	constexpr float OperatorYaw = -64.0f;

	/** The camera of the menu: in front of the operator, at the height of his chest, and what it looks at */
	const FVector CameraLocation(505.0f, -45.0f, 138.0f);
	const FVector CameraTarget(0.0f, -20.0f, 118.0f);

	const TCHAR* Kit = TEXT("/Game/Environment/R4Kit/Meshes/");
	const TCHAR* KitMaterials = TEXT("/Game/Environment/R4Kit/Materials/");
}

AShooterMenuStage::AShooterMenuStage()
{
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	// the mannequin: the mesh and the rifle pose of the game, hidden by the skin that follows it
	Mannequin = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mannequin"));
	Mannequin->SetupAttachment(Root);
	Mannequin->SetRelativeLocationAndRotation(ShooterMenuStageSetup::OperatorLocation, FRotator(0.0f, -90.0f + ShooterMenuStageSetup::OperatorYaw, 0.0f));
	Mannequin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mannequin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;

	WeaponMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Weapon"));
	WeaponMesh->SetupAttachment(Mannequin, FName("HandGrip_R"));
	WeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Operator = CreateDefaultSubobject<UShooterOperatorComponent>(TEXT("Operator"));

	auto MakeSpot = [this](const TCHAR* Name, const FVector& Location, const FVector& Target, float Candelas, const FLinearColor& Color, float Inner, float Outer)
	{
		USpotLightComponent* Light = CreateDefaultSubobject<USpotLightComponent>(Name);
		Light->SetupAttachment(Root);
		Light->SetRelativeLocationAndRotation(Location, (Target - Location).Rotation());
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(Candelas);
		Light->SetLightColor(Color);
		Light->SetAttenuationRadius(1600.0f);
		Light->SetInnerConeAngle(Inner);
		Light->SetOuterConeAngle(Outer);
		Light->SetCastShadows(true);
		Light->SetVolumetricScatteringIntensity(0.7f);
		return Light;
	};

	auto MakePoint = [this](const TCHAR* Name, const FVector& Location, float Candelas, const FLinearColor& Color, float Radius)
	{
		UPointLightComponent* Light = CreateDefaultSubobject<UPointLightComponent>(Name);
		Light->SetupAttachment(Root);
		Light->SetRelativeLocation(Location);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetIntensity(Candelas);
		Light->SetLightColor(Color);
		Light->SetAttenuationRadius(Radius);
		Light->SetCastShadows(false);
		return Light;
	};

	const FVector Chest = ShooterMenuStageSetup::OperatorLocation + FVector(0.0f, 0.0f, 130.0f);

	// a warm key from the front, on the side of the menu; a cold rim from behind that draws the outline; the lamp post
	// over the wall; a hint of fill so that the shadows keep their detail
	KeyLight = MakeSpot(TEXT("KeyLight"), FVector(340.0f, -210.0f, 290.0f), Chest, 70.0f, FLinearColor(1.0f, 0.88f, 0.74f), 14.0f, 30.0f);
	RimLight = MakeSpot(TEXT("RimLight"), FVector(-300.0f, 420.0f, 340.0f), Chest, 110.0f, FLinearColor(0.58f, 0.74f, 1.0f), 16.0f, 34.0f);
	LampLight = MakePoint(TEXT("LampLight"), FVector(-880.0f, -560.0f, 690.0f), 260.0f, FLinearColor(1.0f, 0.6f, 0.28f), 2400.0f);
	LampLight->SetVolumetricScatteringIntensity(1.2f);
	FillLight = MakePoint(TEXT("FillLight"), FVector(380.0f, 200.0f, 110.0f), 3.0f, FLinearColor(0.7f, 0.8f, 1.0f), 900.0f);

	// a light mist: the lamps draw their cones in it, and the far end of the decor fades
	Mist = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Mist"));
	Mist->SetupAttachment(Root);
	Mist->SetFogDensity(0.035f);
	Mist->SetFogHeightFalloff(0.05f);
	Mist->SetFogInscatteringColor(FLinearColor(0.006f, 0.009f, 0.014f));
	Mist->SetStartDistance(150.0f);
	Mist->SetVolumetricFog(true);
	Mist->SetVolumetricFogExtinctionScale(1.2f);
	Mist->SetVolumetricFogDistance(3000.0f);
}

AShooterMenuStage* AShooterMenuStage::GetOrSpawn(UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}

	for (TActorIterator<AShooterMenuStage> It(World); It; ++It)
	{
		return *It;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World->SpawnActor<AShooterMenuStage>(AShooterMenuStage::StaticClass(), FTransform(ShooterMenuStageSetup::StageLocation), Params);
}

UStaticMeshComponent* AShooterMenuStage::AddProp(const TCHAR* MeshPath, const FVector& Location, float Yaw, const TCHAR* MaterialPath, const FVector& Scale)
{
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath, nullptr, LOAD_NoWarn | LOAD_Quiet);

	if (!Mesh)
	{
		return nullptr;
	}

	UStaticMeshComponent* Prop = NewObject<UStaticMeshComponent>(this);
	Prop->SetStaticMesh(Mesh);
	Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Prop->SetupAttachment(Root);
	Prop->SetRelativeLocationAndRotation(Location, FRotator(0.0f, Yaw, 0.0f));
	Prop->SetRelativeScale3D(Scale);

	if (MaterialPath)
	{
		if (UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, MaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			Prop->SetMaterial(0, Material);
		}
	}

	Prop->RegisterComponent();
	Props.Add(Prop);
	return Prop;
}

void AShooterMenuStage::BeginPlay()
{
	Super::BeginPlay();

	using namespace ShooterMenuStageSetup;

	if (USkeletalMesh* Manny = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple")))
	{
		Mannequin->SetSkeletalMeshAsset(Manny);
	}

	// the rifle held at the shoulder, looping
	if (UAnimSequence* Pose = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS.MF_Rifle_Idle_ADS"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Mannequin->PlayAnimation(Pose, true);
	}

	auto KitMesh = [](const TCHAR* Name) { return FString::Printf(TEXT("%s%s.%s"), Kit, Name, Name); };
	auto KitMaterial = [](const TCHAR* Name) { return FString::Printf(TEXT("%s%s.%s"), KitMaterials, Name, Name); };

	// the ground: wet asphalt when the surfaces of Dockside are there (it shines under the lamps), else the precast concrete
	const FString Wet = KitMaterial(TEXT("MI_R4_Asphalt_Wet"));
	const FString Dry = KitMaterial(TEXT("MI_R4_Asphalt"));
	const bool bWet = LoadObject<UMaterialInterface>(nullptr, *Wet, nullptr, LOAD_NoWarn | LOAD_Quiet) != nullptr;
	AddProp(TEXT("/Engine/BasicShapes/Plane.Plane"), FVector(-200.0f, 0.0f, 0.0f), 0.0f, bWet ? *Wet : *Dry, FVector(40.0f, 40.0f, 1.0f));

	// the wall of the outpost runs away from the view, from behind the operator to the far right: the picture has a depth
	const FVector WallStart(-170.0f, 600.0f, -6.0f);
	const FVector WallStep = FVector(-1100.0f, -910.0f, 0.0f).GetSafeNormal() * 150.0f;
	const float WallYaw = static_cast<float>(WallStep.Rotation().Yaw);

	for (int32 Index = 0; Index < 11; ++Index)
	{
		AddProp(*KitMesh(TEXT("SM_R4_TWall")), WallStart + WallStep * (Index + 0.5f), WallYaw);
	}

	// far on the side of the menu: two containers under the lamp post, in its orange pool
	const TCHAR* Container = TEXT("/Game/Environment/MegaScan/Meshes/Structures/SM_MS_Container.SM_MS_Container");
	AddProp(Container, FVector(-1150.0f, -820.0f, 0.0f), -24.0f, TEXT("/Game/Environment/MegaScan/MaterialInstances/Props/MI_MS_Container_Olive.MI_MS_Container_Olive"));
	AddProp(Container, FVector(-1150.0f, -820.0f, 262.0f), -20.0f, TEXT("/Game/Environment/MegaScan/MaterialInstances/Props/MI_MS_Container_Sand.MI_MS_Container_Sand"));
	AddProp(Container, FVector(-760.0f, -1250.0f, 0.0f), 58.0f, TEXT("/Game/Environment/MegaScan/MaterialInstances/Props/MI_MS_Container_Blue.MI_MS_Container_Blue"));
	AddProp(*KitMesh(TEXT("SM_R4_LampPost")), FVector(-900.0f, -560.0f, -3.0f), 150.0f);

	// what a detachment leaves around: sandbags, bastion cells, crates, a generator, a cable reel
	AddProp(*KitMesh(TEXT("SM_R4_SandbagsWall")), FVector(-230.0f, -150.0f, -4.0f), 48.0f);
	AddProp(*KitMesh(TEXT("SM_R4_Hesco3")), FVector(-420.0f, 330.0f, -4.0f), WallYaw);
	AddProp(*KitMesh(TEXT("SM_R4_AmmoCrate")), FVector(-70.0f, 250.0f, 0.0f), 18.0f);
	AddProp(*KitMesh(TEXT("SM_R4_AmmoCrate")), FVector(-122.0f, 265.0f, 0.0f), 12.0f);
	AddProp(*KitMesh(TEXT("SM_R4_AmmoCrate")), FVector(-96.0f, 257.0f, 32.0f), 24.0f);
	AddProp(*KitMesh(TEXT("SM_R4_Generator")), FVector(-620.0f, -260.0f, -2.0f), 30.0f);
	AddProp(*KitMesh(TEXT("SM_R4_CableReel")), FVector(-330.0f, -420.0f, -2.0f), 40.0f);
	AddProp(*KitMesh(TEXT("SM_R4_Jersey")), FVector(-520.0f, -700.0f, -3.0f), 70.0f);

	Refresh();
}

void AShooterMenuStage::Refresh()
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);

	if (!GameInstance || !Mannequin->GetSkeletalMeshAsset())
	{
		return;
	}

	// the operator of the profile, the armbands in the color of the team of the player
	const FName SkinId = GameInstance->GetSelectedSkinId();

	if (SkinId != ShownSkin || !Operator->IsSkinActive())
	{
		if (Operator->ApplySkinTo(Mannequin, SkinId, 0))
		{
			ShownSkin = SkinId;

			if (USkeletalMeshComponent* Skin = Operator->GetSkinMesh())
			{
				Skin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			}
		}
	}

	// the primary weapon of his class, as the others see it in play (third person mesh and its materials)
	const TSubclassOf<AShooterWeapon> WeaponClass = GameInstance->GetSelectedPrimary(GameInstance->GetSelectedClassId()).LoadSynchronous();
	const AShooterWeapon* Weapon = WeaponClass ? WeaponClass->GetDefaultObject<AShooterWeapon>() : nullptr;
	const USkeletalMeshComponent* Source = Weapon ? Weapon->GetThirdPersonMesh() : nullptr;

	if (Source && Source->GetSkeletalMeshAsset() && Source->GetSkeletalMeshAsset() != WeaponMesh->GetSkeletalMeshAsset())
	{
		WeaponMesh->SetSkeletalMeshAsset(Source->GetSkeletalMeshAsset());
		WeaponMesh->EmptyOverrideMaterials();

		for (int32 Index = 0; Index < Source->GetNumOverrideMaterials(); ++Index)
		{
			if (UMaterialInterface* Material = Source->OverrideMaterials[Index])
			{
				WeaponMesh->SetMaterial(Index, Material);
			}
		}

		// in the hand as the combatants of a match carry it: the socket and the offset of the weapon
		const FName Socket = Weapon->GetThirdPersonAttachSocket().IsNone() ? FName("HandGrip_R") : Weapon->GetThirdPersonAttachSocket();
		WeaponMesh->AttachToComponent(Mannequin, FAttachmentTransformRules(EAttachmentRule::SnapToTarget, false), Socket);
		WeaponMesh->SetRelativeTransform(Weapon->GetThirdPersonAttachOffset());

		// its static parts where the weapon carries them in play (magazine, sights); a weapon remodelled as parts draws
		// nothing of its own mesh
		for (UStaticMeshComponent* Old : WeaponParts)
		{
			if (Old)
			{
				Old->DestroyComponent();
			}
		}

		WeaponParts.Reset();

		if (UMaterialInterface* Hidden = Weapon->HidesWeaponMesh() ? AShooterWeapon::GetHiddenMeshMaterial() : nullptr)
		{
			for (int32 Slot = 0; Slot < WeaponMesh->GetNumMaterials(); ++Slot)
			{
				WeaponMesh->SetMaterial(Slot, Hidden);
			}
		}

		for (const FShooterWeaponPart& Part : Weapon->GetAttachedParts())
		{
			if (!Part.Mesh)
			{
				continue;
			}

			UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this);
			Piece->SetStaticMesh(Part.Mesh);
			Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Piece->SetupAttachment(WeaponMesh, Part.Socket);
			Piece->SetRelativeTransform(Part.Offset);
			Piece->RegisterComponent();
			WeaponParts.Add(Piece);
		}
	}
}

bool AShooterMenuStage::IsStageReady() const
{
	return Mannequin && Mannequin->GetSkeletalMeshAsset() != nullptr && Props.Num() >= 6;
}

FString AShooterMenuStage::GetShownWeapon() const
{
	return (WeaponMesh && WeaponMesh->GetSkeletalMeshAsset()) ? WeaponMesh->GetSkeletalMeshAsset()->GetName() : FString();
}

void AShooterMenuStage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	// the class, its weapon and the operator are chosen on the screens drawn over the stage: what stands on it follows
	// them (a look at the profile twice a second; nothing is done while nothing changed)
	NextRefresh -= DeltaSeconds;

	if (NextRefresh <= 0.0f)
	{
		NextRefresh = 0.5f;
		Refresh();
	}
}

void AShooterMenuStage::CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult)
{
	using namespace ShooterMenuStageSetup;

	// the view breathes: a slow drift of a few centimeters around its place, never a cut
	const FVector Drift(FMath::Sin(Age * 0.21f) * 6.0f, FMath::Sin(Age * 0.13f + 1.0f) * 9.0f, FMath::Sin(Age * 0.17f + 2.0f) * 3.0f);
	const FTransform Stage = GetActorTransform();
	const FVector Location = Stage.TransformPosition(CameraLocation + Drift);
	const FVector Target = Stage.TransformPosition(CameraTarget);

	OutResult.Location = Location;
	OutResult.Rotation = (Target - Location).Rotation();
	OutResult.FOV = FieldOfView;
	OutResult.ProjectionMode = ECameraProjectionMode::Perspective;
	OutResult.bConstrainAspectRatio = false;

	// the exposure of the maps: manual, so that the lamps of the stage look the same on every machine
	OutResult.PostProcessBlendWeight = 1.0f;
	FPostProcessSettings& Settings = OutResult.PostProcessSettings;
	Settings.bOverride_AutoExposureMethod = true;
	Settings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
	Settings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	Settings.AutoExposureApplyPhysicalCameraExposure = false;
	Settings.bOverride_AutoExposureBias = true;
	Settings.AutoExposureBias = ExposureBias;
	Settings.bOverride_MotionBlurAmount = true;
	Settings.MotionBlurAmount = 0.0f;
	Settings.bOverride_VignetteIntensity = true;
	Settings.VignetteIntensity = 0.45f;
	Settings.bOverride_BloomIntensity = true;
	Settings.BloomIntensity = 0.6f;
	Settings.bOverride_FilmGrainIntensity = true;
	Settings.FilmGrainIntensity = 0.18f;

	// the lens: the operator sharp, the far end of the decor soft
	Settings.bOverride_DepthOfFieldFocalDistance = true;
	Settings.DepthOfFieldFocalDistance = static_cast<float>(FVector::Dist(CameraLocation, OperatorLocation + FVector(0.0f, 0.0f, 130.0f)));
	Settings.bOverride_DepthOfFieldFstop = true;
	Settings.DepthOfFieldFstop = 2.4f;
}
