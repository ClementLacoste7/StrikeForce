// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterFlag.h"
#include "ShooterGameMode.h"
#include "ShooterGameState.h"
#include "ShooterPlayerController.h"
#include "ShooterWeather.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace ShooterFlagLook
{
	const FLinearColor Neutral(0.45f, 0.45f, 0.42f);
	const FLinearColor Ally(0.02f, 0.22f, 0.85f);
	const FLinearColor Enemy(0.80f, 0.035f, 0.02f);

	/** Seconds between two counts of the zone */
	constexpr float CountInterval = 0.1f;

	/** Dashes of the line of the zone */
	constexpr int32 RingSegments = 40;
}

AShooterFlag::AShooterFlag()
{
	PrimaryActorTick.bCanEverTick = true;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	auto Setup = [this](UStaticMeshComponent* Component, UStaticMesh* Mesh, bool bShadow)
	{
		Component->SetupAttachment(RootComponent);
		Component->SetStaticMesh(Mesh);
		Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Component->SetCanEverAffectNavigation(false);
		Component->SetCastShadow(bShadow);
		Component->bReceivesDecals = false;
	};

	// a pole 4.4 m high, its banner at the top, a plate at its foot
	Pole = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Pole"));
	Setup(Pole, CylinderMesh.Object, true);
	Pole->SetRelativeLocation(FVector(0.0f, 0.0f, 220.0f));
	Pole->SetRelativeScale3D(FVector(0.07f, 0.07f, 4.4f));

	Banner = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Banner"));
	Setup(Banner, CubeMesh.Object, true);
	Banner->SetRelativeLocation(FVector(0.0f, 0.0f, 378.0f));
	Banner->SetRelativeScale3D(FVector(0.035f, 1.7f, 1.05f));

	Base = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Base"));
	Setup(Base, CylinderMesh.Object, false);
	Base->SetRelativeLocation(FVector(0.0f, 0.0f, 5.0f));
	Base->SetRelativeScale3D(FVector(0.9f, 0.9f, 0.1f));

	Ring = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Ring"));
	Setup(Ring, CubeMesh.Object, false);

	RingTaken = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RingTaken"));
	Setup(RingTaken, CubeMesh.Object, false);
}

void AShooterFlag::BeginPlay()
{
	Super::BeginPlay();

	// Lot 23: the cloth banner, flying downwind from the top of the pole
	UStaticMesh* Cloth = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Environment/Shared/SM_SF_FlagBanner.SM_SF_FlagBanner"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	UMaterialInterface* ClothMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Shared/M_SF_FlagBanner.M_SF_FlagBanner"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	bClothBanner = Cloth != nullptr && ClothMaterial != nullptr;
	const FVector Wind = AShooterWeather::GetWorldWind(this);
	WindYaw = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Wind.Y, Wind.X)));
	SwingSeed = FMath::FRandRange(0.0f, 100.0f);

	if (bClothBanner)
	{
		Banner->SetStaticMesh(Cloth);
		Banner->SetRelativeScale3D(FVector(1.0f));
	}

	// one flat color for the whole flag, a little emissive: it reads in the shade and from far away
	if (UMaterialInterface* Marker = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Characters/Operators/Shared/M_SF_TeamMarker.M_SF_TeamMarker")))
	{
		for (UStaticMeshComponent* Component : { Banner.Get(), Base.Get(), static_cast<UStaticMeshComponent*>(Ring.Get()), static_cast<UStaticMeshComponent*>(RingTaken.Get()) })
		{
			UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create((bClothBanner && Component == Banner) ? ClothMaterial : Marker, this);

			if (bClothBanner && Component == Banner)
			{
				// each flag flutters in its own time
				Material->SetScalarParameterValue(TEXT("Phase"), FMath::FRandRange(0.0f, 6.28f));

				// Lot 24, cycle 41: the letter of its zone on the cloth, in the frame of the zone chips of the HUD (the
				// material keeps the A of its default when the texture is missing)
				const FString Letter = GetLetter().ToString();
				const FString LetterPath = FString::Printf(TEXT("/Game/Environment/Shared/T_SF_FlagMarks_%s.T_SF_FlagMarks_%s"), *Letter, *Letter);

				if (UTexture* LetterMap = LoadObject<UTexture>(nullptr, *LetterPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
				{
					Material->SetTextureParameterValue(TEXT("LetterMap"), LetterMap);
				}
			}

			// the banner keeps its hue in the sun (a strong glow washed it out); the line on the ground glows more, it lies in the shade
			Material->SetScalarParameterValue(TEXT("EmissiveStrength"), Component == Banner ? 0.25f : (Component == Base ? 0.5f : 1.0f));
			Component->SetMaterial(0, Material);
			Materials.Add(Material);
		}

		// the pole stays dark
		UMaterialInstanceDynamic* PoleMaterial = UMaterialInstanceDynamic::Create(Marker, this);
		PoleMaterial->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.03f, 0.03f, 0.03f));
		PoleMaterial->SetScalarParameterValue(TEXT("EmissiveStrength"), 0.0f);
		Pole->SetMaterial(0, PoleMaterial);
	}

	BuildRing();
	UpdateColor();
}

void AShooterFlag::BuildRing()
{
	using namespace ShooterFlagLook;

	Ring->ClearInstances();
	RingTaken->ClearInstances();
	RingDashes.Reset();
	RingTakenCount = -1;

	const FVector Center = GetActorLocation();
	const float Step = 2.0f * PI / RingSegments;
	const float DashLength = ZoneRadius * Step * 0.62f;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterFlagRing), false, this);

	for (int32 Index = 0; Index < RingSegments; ++Index)
	{
		const float Angle = Index * Step;
		FVector Point = Center + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0f) * ZoneRadius;

		// each dash lies on the ground under it; a dash that would land on a wall or a crate is left out
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Point + FVector(0.0f, 0.0f, 150.0f), Point - FVector(0.0f, 0.0f, 300.0f), ECC_Visibility, Params)
			|| Hit.ImpactNormal.Z < 0.7f || Hit.ImpactPoint.Z > Center.Z + 60.0f)
		{
			continue;
		}

		Point.Z = Hit.ImpactPoint.Z + 2.5f;

		RingDashes.Add(FTransform(FRotator(0.0f, FMath::RadiansToDegrees(Angle) + 90.0f, 0.0f), Point, FVector(DashLength / 100.0f, 0.09f, 0.03f)));
	}

	SplitRing(0);
}

void AShooterFlag::SplitRing(int32 Count)
{
	Count = FMath::Clamp(Count, 0, RingDashes.Num());

	if (Count == RingTakenCount)
	{
		return;
	}

	// at most one change per dash in a capture (40 dashes over 5 s or more): both lines are laid again
	RingTakenCount = Count;
	Ring->ClearInstances();
	RingTaken->ClearInstances();

	if (Count > 0)
	{
		RingTaken->AddInstances(TArray<FTransform>(RingDashes.GetData(), Count), false, true, false);
	}

	if (Count < RingDashes.Num())
	{
		Ring->AddInstances(TArray<FTransform>(RingDashes.GetData() + Count, RingDashes.Num() - Count), false, true, false);
	}
}

FText AShooterFlag::GetLetter() const
{
	static const TCHAR* Letters[] = { TEXT("A"), TEXT("B"), TEXT("C"), TEXT("D"), TEXT("E") };
	return FText::FromString(Letters[FMath::Clamp(FlagIndex, 0, 4)]);
}

FVector AShooterFlag::GetBannerDirection() const
{
	return Banner ? Banner->GetForwardVector() : FVector::ZeroVector;
}

FVector AShooterFlag::GetBannerLocation() const
{
	return Banner ? Banner->GetComponentLocation() : FVector::ZeroVector;
}

bool AShooterFlag::IsLocationInZone(const FVector& Location) const
{
	const FVector Center = GetActorLocation();
	return FVector::DistSquared2D(Location, Center) <= FMath::Square(ZoneRadius) && FMath::Abs(Location.Z - (Center.Z + 90.0f)) <= ZoneHalfHeight;
}

bool AShooterFlag::IsActorInZone(const AActor* Actor) const
{
	return Actor && IsLocationInZone(Actor->GetActorLocation());
}

void AShooterFlag::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Lot 23: the cloth flies downwind from the top of the pole, swinging slowly a few degrees around the wind
	if (bClothBanner)
	{
		const float Time = static_cast<float>(GetWorld()->GetTimeSeconds()) + SwingSeed;
		const float Yaw = WindYaw + 9.0f * FMath::Sin(Time * 0.45f) + 4.0f * FMath::Sin(Time * 1.3f + 1.0f);
		Banner->SetWorldLocationAndRotation(GetActorLocation() + FVector(0.0f, 0.0f, 378.0f) + FRotator(0.0f, Yaw, 0.0f).RotateVector(FVector(6.0f, 0.0f, 0.0f)),
			FRotator(0.0f, Yaw, 0.0f));
	}
	// the banner shows its face to the view of the local player, hanging beside the pole: a flag seen edge on is a line
	else if (const APlayerController* LocalPlayer = GetWorld()->GetFirstPlayerController(); LocalPlayer && LocalPlayer->PlayerCameraManager)
	{
		const FVector ToView = LocalPlayer->PlayerCameraManager->GetCameraLocation() - GetActorLocation();
		const float Yaw = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(ToView.Y, ToView.X)));
		Banner->SetWorldRotation(FRotator(0.0f, Yaw, 0.0f));
		Banner->SetWorldLocation(GetActorLocation() + FRotator(0.0f, Yaw, 0.0f).RotateVector(FVector(0.0f, 88.0f, 378.0f)));
	}

	CountElapsed += DeltaSeconds;

	if (CountElapsed >= ShooterFlagLook::CountInterval)
	{
		UpdateCapture(CountElapsed);
		CountElapsed = 0.0f;
	}
}

void AShooterFlag::UpdateCapture(float DeltaSeconds)
{
	const AShooterGameState* GameState = GetWorld()->GetGameState<AShooterGameState>();

	if (!GameState || !GameState->IsMatchInProgress() || bTestHold)
	{
		return;
	}

	// the living fighters of each team in the zone
	TeamCounts[0] = TeamCounts[1] = 0;
	Occupants.Reset();

	for (const FShooterParticipant& Participant : GameState->GetParticipants())
	{
		APawn* Pawn = Participant.Pawn.Get();

		if (Pawn && Participant.Team < 2 && ShooterTeams::IsActorAlive(Pawn) && IsActorInZone(Pawn))
		{
			++TeamCounts[Participant.Team];
			Occupants.Add(Pawn);
		}
	}

	const int32 PreviousCapturing = CapturingTeam;
	const float PreviousProgress = Progress;

	if (IsContested())
	{
		// both teams in the zone: nothing moves until one of them is alone
	}
	else if (const int32 Team = TeamCounts[0] > 0 ? 0 : (TeamCounts[1] > 0 ? 1 : INDEX_NONE); Team != INDEX_NONE && Team != OwnerTeam)
	{
		// a team alone on a flag that is not its own: it takes it. The capture of the other team is lost first
		if (CapturingTeam != Team)
		{
			CapturingTeam = Team;
			Progress = 0.0f;
		}

		const float Speed = FMath::Min(1.0f + ExtraFighterSpeed * (TeamCounts[Team] - 1), 2.0f);
		Progress += DeltaSeconds * Speed / (OwnerTeam == INDEX_NONE ? NeutralCaptureTime : EnemyCaptureTime);

		if (Progress >= 1.0f)
		{
			const int32 PreviousOwner = OwnerTeam;
			OwnerTeam = Team;
			CapturingTeam = INDEX_NONE;
			Progress = 0.0f;
			++CaptureCount;

			TArray<APawn*> Capturers;
			for (const TWeakObjectPtr<APawn>& Occupant : Occupants)
			{
				if (APawn* Pawn = Occupant.Get(); Pawn && ShooterTeams::GetActorTeam(Pawn) == Team)
				{
					Capturers.Add(Pawn);
				}
			}

			UpdateColor();

			if (AShooterGameMode* GameMode = GetWorld()->GetAuthGameMode<AShooterGameMode>())
			{
				GameMode->NotifyFlagCaptured(this, PreviousOwner, Capturers);
			}

			return;
		}
	}
	else if (Progress > 0.0f)
	{
		// left alone, or back in the hands of its owner: the capture falls back
		Progress = FMath::Max(0.0f, Progress - DeltaSeconds / DecayTime);

		if (Progress <= 0.0f)
		{
			CapturingTeam = INDEX_NONE;
		}
	}

	if (CapturingTeam != PreviousCapturing || Progress != PreviousProgress)
	{
		UpdateColor();
	}
}

void AShooterFlag::UpdateColor()
{
	using namespace ShooterFlagLook;

	// the colors are those of the local player: its team in blue, the other one in red
	const AShooterPlayerController* LocalPlayer = Cast<AShooterPlayerController>(GetWorld()->GetFirstPlayerController());
	const int32 AllyTeam = LocalPlayer ? static_cast<int32>(LocalPlayer->GetPlayerTeamByte()) : 0;

	auto ColorOf = [AllyTeam](int32 Team)
	{
		return Team == INDEX_NONE ? Neutral : (Team == AllyTeam ? Ally : Enemy);
	};

	const FLinearColor OwnerColor = ColorOf(OwnerTeam);
	const bool bTaking = CapturingTeam != INDEX_NONE;

	// Lot 24, cycle 43: the line of the zone fills dash by dash with the color of the team taking the flag, the plate
	// and the rest of the line keep the color of the owner. The line and the plate used to blend the two colors as the
	// capture went, and red into blue read as a third team, pink or purple. SF_FLAG_MIX=1 gives the blend back
	static const bool bMix = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_FLAG_MIX")) == TEXT("1");
	const FLinearColor MixColor = bTaking ? FMath::Lerp(OwnerColor, ColorOf(CapturingTeam), 0.3f + 0.7f * Progress) : OwnerColor;
	const FLinearColor TakerColor = bTaking ? ColorOf(CapturingTeam) : OwnerColor;

	if (Materials.Num() == 4)
	{
		Materials[0]->SetVectorParameterValue(TEXT("Color"), OwnerColor);
		Materials[1]->SetVectorParameterValue(TEXT("Color"), bMix ? MixColor : OwnerColor);
		Materials[2]->SetVectorParameterValue(TEXT("Color"), bMix ? MixColor : OwnerColor);
		Materials[3]->SetVectorParameterValue(TEXT("Color"), TakerColor);
	}

	SplitRing((bTaking && !bMix) ? FMath::CeilToInt(Progress * RingDashes.Num()) : 0);
}

void AShooterFlag::TestSetCapture(int32 Team, float InProgress)
{
	bTestHold = Team == 0 || Team == 1;
	CapturingTeam = (bTestHold && Team != OwnerTeam) ? Team : INDEX_NONE;
	Progress = CapturingTeam != INDEX_NONE ? FMath::Clamp(InProgress, 0.0f, 0.999f) : 0.0f;
	UpdateColor();
}

void AShooterFlag::TestSetOwner(int32 Team)
{
	OwnerTeam = (Team == 0 || Team == 1) ? Team : INDEX_NONE;
	CapturingTeam = INDEX_NONE;
	Progress = 0.0f;
	UpdateColor();
}
