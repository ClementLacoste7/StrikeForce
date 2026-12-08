// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterWeaponFeelComponent.h"
#include "ShooterWeapon.h"
#include "ShooterFPAnimSet.h"
#include "ShooterAimComponent.h"
#include "ShooterProgression.h"
#include "ShooterCharacterMovementComponent.h"
#include "StrikeForceCharacter.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace ShooterWeaponFeel
{
	/** Longest step of the kick spring, to keep it stable at low frame rates */
	constexpr float MaxSpringStep = 1.0f / 120.0f;

	/**
	 *  First person reload while aiming: share of the reload over which the sight alignment gives way at the start, and
	 *  reload progress at which it is back (the reload animations are back on the hold before their end)
	 */
	constexpr float ReloadSightRelease = 0.08f;
	constexpr float ReloadSightBack = 0.97f;
	constexpr float ReloadSightReturn = 0.12f;

	/** Lot 24: sf.Weapon.AimReload (ShooterCharacter.cpp): 1 or 2, every magazine reload lets the sight alignment go,
	 *  not only those of the weapons with a first person reload of the arms */
	int32 GetAimReloadMode()
	{
		static IConsoleVariable* Variable = IConsoleManager::Get().FindConsoleVariable(TEXT("sf.Weapon.AimReload"));
		return Variable ? Variable->GetInt() : 0;
	}

	/**
	 *  Lot 22, inspection: time to bring the weapon up, time each side is shown, time to roll from one side to the other
	 *  and time to go back. Camera space: location X forward, Y right, Z up (cm); rotation pitch, yaw, roll (degrees)
	 */
	constexpr float InspectIn = 0.45f;
	constexpr float InspectHold = 1.05f;
	constexpr float InspectTurn = 0.55f;
	constexpr float InspectOut = 0.5f;
	constexpr float InspectDuration = InspectIn + InspectHold + InspectTurn + InspectHold + InspectOut;
	const FVector InspectLocationA(-3.0f, -7.0f, 3.0f);
	const FRotator InspectRotationA(12.0f, 40.0f, -16.0f);
	const FVector InspectLocationB(-2.0f, -2.0f, 4.0f);
	const FRotator InspectRotationB(15.0f, -8.0f, 36.0f);

	/** Lot 24: a shotgun loaded round by round is turned so that its loading port, under the receiver, is seen and the
	 *  left hand pushing the shells too. Reached in 0.25 s. The first pose (1.5, -9, 9 cm, rolled 60 degrees) brought the
	 *  weapon across the left half of the screen, against the eye, in the films of the demo (aimed: the zoom stayed). Tried
	 *  in game from the hip in five poses: 1.5, -7, 7 cm, rolled 50 degrees shows the shell in the hand at the port without
	 *  the weapon against the eye; flatter poses hid the hand under the edge of the screen. The pose is read from
	 *  sf.Shotgun.LoadPose (X forward, Y right, Z up in cm, then pitch, yaw, roll in degrees) to be tried in game */
	TAutoConsoleVariable<FString> CVarRoundLoadPose(TEXT("sf.Shotgun.LoadPose"), TEXT("1.5 -7 7 8 12 50"),
		TEXT("Pose of a shotgun loaded shell by shell: X Y Z (cm) Pitch Yaw Roll (degrees), added to the hip pose"));
	constexpr float RoundLoadBlend = 0.25f;

	void ReadRoundLoadPose(FVector& OutLocation, FRotator& OutRotation)
	{
		static FString Cached;
		static FVector Location(1.5f, -7.0f, 7.0f);
		static FRotator Rotation(8.0f, 12.0f, 50.0f);
		const FString Text = CVarRoundLoadPose.GetValueOnGameThread();

		if (Text != Cached)
		{
			Cached = Text;
			TArray<FString> Parts;
			Text.ParseIntoArrayWS(Parts);

			if (Parts.Num() == 6)
			{
				Location = FVector(FCString::Atof(*Parts[0]), FCString::Atof(*Parts[1]), FCString::Atof(*Parts[2]));
				Rotation = FRotator(FCString::Atof(*Parts[3]), FCString::Atof(*Parts[4]), FCString::Atof(*Parts[5]));
			}
		}

		OutLocation = Location;
		OutRotation = Rotation;
	}

	/** Lot 24, cycle 19: the magazine reloads played by a clip made for third person (the rifle, the AK-47, the AKS-74,
	 *  the machine gun) kept 35 % of the tilts of the clip in the view: the weapon rose until its barrel pointed at the
	 *  sky on the right of the screen, or turned its left side to the eye in the middle of the screen when the reload
	 *  started aiming (review rev11, film_kc_a at 37 s). sf.Weapon.ReloadKeepTilt replaces that share (below 0: the
	 *  setting of the component, AnimationRotationCompensation), sf.Weapon.ReloadPose adds a pose to the hip pose while
	 *  the magazine is changed (X forward, Y right, Z up in cm, then pitch, yaw, roll in degrees), to be tried in game.
	 *  Five variants compared on the sheets of the probe motion (step adsreload, SF_RELOADPOSES), from the hip and aimed,
	 *  rifle, AKS-74 and machine gun: 10 % of the tilts kept and the weapon canted 22 degrees, raised 6, turned 8 toward
	 *  the middle, 3 cm lower and 2 cm to the left reads as the magazine change of the genre (the well of the magazine
	 *  seen, the left hand coming to it); canted the other way it looked like the clip again, more marked it filled the
	 *  middle of the screen. Lot 24, cycle 20: the machine gun, longer, kept its barrel 50 degrees up and to the left with
	 *  that pose (film_r4_g at 191 s); of four poses compared on its own (C20_lmgpose), lowered by 6 degrees instead of
	 *  raised by 6 and canted 26 holds the barrel level from the hip, the belt in view, without filling the screen */
	TAutoConsoleVariable<float> CVarReloadKeepTilt(TEXT("sf.Weapon.ReloadKeepTilt"), 0.1f,
		TEXT("Share of the tilts of a third person reload clip kept in the view (below 0: the setting of the component)"));
	TAutoConsoleVariable<FString> CVarReloadPose(TEXT("sf.Weapon.ReloadPose"), TEXT("0 -2 -3 6 -8 22, LMG 0 -2 -5 -6 -8 26"),
		TEXT("Pose added while a magazine is changed by a third person clip: X Y Z (cm) Pitch Yaw Roll (degrees); more entries after commas, a weapon key then six numbers, for that weapon"));
	constexpr float MagazinePoseIn = 0.15f;
	constexpr float MagazinePoseOut = 0.82f;
	constexpr float MagazinePoseReturn = 0.15f;

	/** The pose of sf.Weapon.ReloadPose for a weapon. Lot 24, cycle 20: entries separated by commas, six numbers for every
	 *  weapon, or the key of a weapon (its class name without BP_ShooterWeapon_ and _C) and six numbers for that one: the
	 *  machine gun, longer, kept its barrel 50 degrees up and to the left for 3 s of its magazine change with the pose of
	 *  the rifle (film_r4_g at 191 s) */
	bool ReadReloadPose(FName WeaponKey, FVector& OutLocation, FRotator& OutRotation)
	{
		struct FPose
		{
			FVector Location = FVector::ZeroVector;
			FRotator Rotation = FRotator::ZeroRotator;
		};
		static FString Cached;
		static bool bValid = false;
		static FPose Default;
		static TMap<FName, FPose> PerWeapon;
		const FString Text = CVarReloadPose.GetValueOnGameThread();

		if (Text != Cached)
		{
			Cached = Text;
			bValid = false;
			PerWeapon.Reset();
			TArray<FString> Entries;
			Text.ParseIntoArray(Entries, TEXT(","));

			for (const FString& Entry : Entries)
			{
				TArray<FString> Parts;
				Entry.ParseIntoArrayWS(Parts);
				const int32 First = Parts.Num() == 7 ? 1 : 0;

				if (Parts.Num() - First != 6)
				{
					continue;
				}

				FPose Pose;
				Pose.Location = FVector(FCString::Atof(*Parts[First]), FCString::Atof(*Parts[First + 1]), FCString::Atof(*Parts[First + 2]));
				Pose.Rotation = FRotator(FCString::Atof(*Parts[First + 3]), FCString::Atof(*Parts[First + 4]), FCString::Atof(*Parts[First + 5]));

				if (First == 1)
				{
					PerWeapon.Add(FName(*Parts[0]), Pose);
				}
				else
				{
					Default = Pose;
					bValid = true;
				}
			}
		}

		const FPose* Found = PerWeapon.Find(WeaponKey);
		OutLocation = Found ? Found->Location : (bValid ? Default.Location : FVector::ZeroVector);
		OutRotation = Found ? Found->Rotation : (bValid ? Default.Rotation : FRotator::ZeroRotator);
		return bValid || Found != nullptr;
	}

	/** Ease in and out, with a zero slope at both ends */
	float SmootherStep(float X)
	{
		X = FMath::Clamp(X, 0.0f, 1.0f);
		return X * X * X * (X * (X * 6.0f - 15.0f) + 10.0f);
	}
}

UShooterWeaponFeelComponent::UShooterWeaponFeelComponent()
{
	// runs after the arms animation and before the camera update, which happens after every tick group
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UShooterWeaponFeelComponent::BeginPlay()
{
	Super::BeginPlay();

	if (const AStrikeForceCharacter* Character = Cast<AStrikeForceCharacter>(GetOwner()))
	{
		ArmsMesh = Character->GetFirstPersonMesh();
		Camera = Character->GetFirstPersonCameraComponent();
	}

	AimComponent = GetOwner() ? GetOwner()->FindComponentByClass<UShooterAimComponent>() : nullptr;
	ShooterMovement = GetOwner() ? GetOwner()->FindComponentByClass<UShooterCharacterMovementComponent>() : nullptr;

	if (ArmsMesh && Camera)
	{
		ArmsBaseRelative = ArmsMesh->GetRelativeTransform();
		CameraBaseRelative = Camera->GetRelativeTransform();

		// the arms pose of the frame must be final before moving them
		AddTickPrerequisiteComponent(ArmsMesh);
	}
}

void UShooterWeaponFeelComponent::SetWeapon(AShooterWeapon* NewWeapon, float EquipTime)
{
	Weapon = NewWeapon;

	EquipStartTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	EquipDuration = EquipTime;
	StopInspect();

	// a new weapon starts from rest
	KickLocation = KickLocationVelocity = FVector::ZeroVector;
	KickRotation = KickRotationVelocity = FVector::ZeroVector;

	SetComponentTickEnabled(NewWeapon != nullptr && ArmsMesh != nullptr && Camera != nullptr);
}

void UShooterWeaponFeelComponent::AddFireKick(bool bAiming)
{
	const AShooterWeapon* CurrentWeapon = Weapon.Get();

	if (!CurrentWeapon)
	{
		return;
	}

	// a shot ends the inspection
	StopInspect();

	const FShooterWeaponFeelSettings& Settings = CurrentWeapon->GetFeelSettings();
	const float Scale = (bAiming ? Settings.AimKickMultiplier : 1.0f) * EffectsScale;

	// the weapon snaps back and up, then the spring brings it home
	KickLocation.X -= Settings.KickBack * Scale;
	KickLocation.Y += FMath::FRandRange(-1.0f, 1.0f) * Settings.KickSide * Scale;
	KickRotation.Y += Settings.KickPitch * Scale;
	KickRotation.X += FMath::FRandRange(-1.0f, 1.0f) * Settings.KickRoll * Scale;

	// long bursts stay readable
	const float MaxBack = Settings.KickBack * Settings.MaxKickAccumulation;
	const float MaxPitch = Settings.KickPitch * Settings.MaxKickAccumulation;
	const float MaxRoll = Settings.KickRoll * Settings.MaxKickAccumulation;

	KickLocation.X = FMath::Max(KickLocation.X, -MaxBack);
	KickRotation.Y = FMath::Min(KickRotation.Y, MaxPitch);
	KickRotation.X = FMath::Clamp(KickRotation.X, -MaxRoll, MaxRoll);
}

void UShooterWeaponFeelComponent::StartInspect()
{
	const AShooterWeapon* CurrentWeapon = Weapon.Get();
	const bool bBusy = !CurrentWeapon || CurrentWeapon->IsReloading() || CurrentWeapon->IsEquipping() || CurrentWeapon->IsHolstering() || CurrentWeapon->IsHidden()
		|| (AimComponent && AimComponent->GetAimAlpha() > 0.02f) || (ShooterMovement && ShooterMovement->GetSprintAlpha() > 0.05f) || TraversalLower > 0.0f;

	if (!bBusy && !IsInspecting() && GetWorld())
	{
		InspectStartTime = GetWorld()->GetTimeSeconds();

		// the weapon turned in the hands: heard by who holds it only
		if (USoundBase* Sound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Weapons/Waves/SW_SF_Weapon_Inspect.SW_SF_Weapon_Inspect"), nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			UGameplayStatics::PlaySound2D(this, Sound, 0.7f);
		}
	}
}

bool UShooterWeaponFeelComponent::IsInspecting() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() - InspectStartTime < ShooterWeaponFeel::InspectDuration;
}

void UShooterWeaponFeelComponent::TestSetHipPose(bool bEnable, FVector Location, FRotator Rotation, float SprintShare)
{
	bTestHipPose = bEnable;
	TestHipLocation = Location;
	TestHipRotation = Rotation;
	TestHipSprintShare = SprintShare;
}

void UShooterWeaponFeelComponent::TestSetSprintLift(bool bEnable, FVector Location, FRotator Rotation)
{
	bTestSprintLift = bEnable;
	TestSprintLiftLocation = Location;
	TestSprintLiftRotation = Rotation;
}

void UShooterWeaponFeelComponent::ResetFeel()
{
	KickLocation = KickLocationVelocity = FVector::ZeroVector;
	KickRotation = KickRotationVelocity = FVector::ZeroVector;
	SwayRotation = FRotator::ZeroRotator;
	bHasLastControlRotation = false;
	Weapon = nullptr;

	if (bOffsetApplied && ArmsMesh && Camera)
	{
		ArmsMesh->SetRelativeTransform(ArmsBaseRelative);
		Camera->SetRelativeTransform(CameraBaseRelative);
	}

	bOffsetApplied = false;
	SetComponentTickEnabled(false);
}

void UShooterWeaponFeelComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	const APawn* PawnOwner = Cast<APawn>(GetOwner());
	const AShooterWeapon* CurrentWeapon = Weapon.Get();

	// only the local player sees the first person arms. Hidden weapon: switching or dead
	if (!PawnOwner || !PawnOwner->IsLocallyControlled() || !CurrentWeapon || CurrentWeapon->IsHidden() || DeltaTime <= 0.0f)
	{
		if (bOffsetApplied)
		{
			ArmsMesh->SetRelativeTransform(ArmsBaseRelative);
			Camera->SetRelativeTransform(CameraBaseRelative);
			bOffsetApplied = false;
		}

		return;
	}

	const FShooterWeaponFeelSettings& Settings = CurrentWeapon->GetFeelSettings();

	UpdateKick(Settings, DeltaTime);

	// sprint blend, eased like the aim blend
	const float SprintAlpha = ShooterMovement ? ShooterWeaponFeel::SmootherStep(ShooterMovement->GetSprintAlpha()) : 0.0f;
	LastSprintAlpha = SprintAlpha;

	FVector SwayLocation;
	FRotator SwayLocalRotation;
	UpdateSway(Settings, DeltaTime, SprintAlpha, SwayLocation, SwayLocalRotation);

	// aim down sights blend, eased so the weapon accelerates then settles on the eye
	const float RawAimAlpha = AimComponent ? AimComponent->GetAimAlpha() : 0.0f;
	const float AimAlpha = ShooterWeaponFeel::SmootherStep(RawAimAlpha);

	// equip raise: the weapon comes up from below, barrel down
	float EquipDrop = 0.0f;

	if (EquipDuration > 0.0f)
	{
		const float EquipAlpha = FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - EquipStartTime) / EquipDuration, 0.0f, 1.0f);
		EquipDrop = FMath::Pow(1.0f - EquipAlpha, 3.0f);
	}

	// the weapon dips halfway through the aim transition: it has some weight
	const float AimDip = FMath::Sin(RawAimAlpha * UE_PI) * Settings.AimTransitionDip * EffectsScale;

	// sprint pose: barrel down and across the body. Animated by the arms when the weapon has first person animations
	const float ProceduralSprint = bLocomotionAnimated ? 0.0f : SprintAlpha;
	// Lot 21: when the arms animate the sprint, the weapon may be brought back into the view (the sprint of the AK-47 and
	// of the AKS-74 carried them under the screen)
	const float AnimatedSprint = bLocomotionAnimated ? SprintAlpha : 0.0f;
	const FVector SprintLocation = Settings.SprintLocation * ProceduralSprint
		+ (bTestSprintLift ? TestSprintLiftLocation : Settings.AnimatedSprintLocation) * AnimatedSprint;
	const FRotator SprintRotation = Settings.SprintRotation * ProceduralSprint
		+ (bTestSprintLift ? TestSprintLiftRotation : Settings.AnimatedSprintRotation) * AnimatedSprint;

	// Lot 17: vault, mantle, climb: the weapon goes down and across, out of the view, the hands are on the obstacle
	const float Lower = ShooterWeaponFeel::SmootherStep(TraversalLower);
	const FVector TraversalLocation(-6.0f * Lower, 4.0f * Lower, -26.0f * Lower);
	const FRotator TraversalRotation(-38.0f * Lower, 12.0f * Lower, 18.0f * Lower);

	// Lot 21: place of the weapon at the hip, given up as the weapon comes to the eye
	const float HipSprintShare = bTestHipPose ? TestHipSprintShare : Settings.HipSprintShare;
	const float HipAlpha = (1.0f - AimAlpha) * FMath::Lerp(1.0f, HipSprintShare, SprintAlpha);
	const FVector HipLocation = (bTestHipPose ? TestHipLocation : Settings.HipLocation) * HipAlpha;
	const FRotator HipRotation = (bTestHipPose ? TestHipRotation : Settings.HipRotation) * HipAlpha;

	// Lot 22: inspection: up in front of the eyes on one side, rolled over on the other, back to the hip
	FVector InspectLocation = FVector::ZeroVector;
	FRotator InspectRotation = FRotator::ZeroRotator;

	if (IsInspecting())
	{
		using namespace ShooterWeaponFeel;

		if (RawAimAlpha > 0.02f || SprintAlpha > 0.05f || CurrentWeapon->IsReloading() || CurrentWeapon->IsEquipping() || CurrentWeapon->IsHolstering() || TraversalLower > 0.0f)
		{
			StopInspect();
		}
		else
		{
			const float Time = static_cast<float>(GetWorld()->GetTimeSeconds() - InspectStartTime);
			const float Shown = SmootherStep(Time / InspectIn) * (1.0f - SmootherStep((Time - (InspectDuration - InspectOut)) / InspectOut));
			const float Turn = SmootherStep((Time - InspectIn - InspectHold) / InspectTurn);

			// a slow drift while a side is shown: a hand never holds still
			const float Drift = FMath::Sin(Time * 1.7f) * 1.5f;
			InspectLocation = FMath::Lerp(InspectLocationA, InspectLocationB, Turn) * Shown;
			InspectRotation = (InspectRotationA * (1.0f - Turn) + InspectRotationB * Turn + FRotator(Drift * 0.5f, Drift, 0.0f)) * Shown;
		}
	}

	// Lot 22: the reload of an empty weapon ends with its bolt sent home: the weapon jolts in the hands, back and rolled,
	// between 86 and 96 % of the reload (the sound of the bolt is at 88 %)
	FVector BoltLocation = FVector::ZeroVector;
	FRotator BoltRotation = FRotator::ZeroRotator;

	if (CurrentWeapon->IsReloading() && CurrentWeapon->IsEmptyReload())
	{
		const float Jolt = FMath::Square(FMath::Sin(UE_PI * FMath::Clamp((CurrentWeapon->GetReloadProgress() - 0.86f) / 0.1f, 0.0f, 1.0f))) * EffectsScale;
		BoltLocation = FVector(-1.8f, 0.0f, -0.6f) * Jolt;
		BoltRotation = FRotator(2.4f, 0.0f, -5.5f) * Jolt;
	}

	// Lot 24: the loading port of a shotgun turned toward the eye while the shells go in (eased in and out: a shot that
	// stops the reload brings the weapon back in the same time)
	// Lot 24, cycle 33: and turned back as soon as the last shell is in, while the left hand goes back to the pump. Turned
	// back after the end of the reload, the hand went to the forend of a weapon still rolled toward the eye, and the left
	// arm in its black sleeve crossed the bottom left of the screen for 0.2 to 0.3 s at the end of every reload of the PA-12
	// (Varnovo film film_town_m). SF_SHOTGUN_ENDUNROLL=0: as before
	static const bool bUnrollAfter = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_SHOTGUN_ENDUNROLL")) == TEXT("0");
	const bool bRoundLoading = CurrentWeapon->IsReloading() && !CurrentWeapon->UsesArmsReloadAnimation()
		&& (bUnrollAfter || !CurrentWeapon->IsRoundReloadEnding());
	RoundLoadAlpha = FMath::FInterpConstantTo(RoundLoadAlpha, bRoundLoading ? 1.0f : 0.0f, FMath::Min(DeltaTime, 1.0f / 30.0f), 1.0f / ShooterWeaponFeel::RoundLoadBlend);
	const float RoundShown = ShooterWeaponFeel::SmootherStep(RoundLoadAlpha);
	FVector RoundPoseLocation;
	FRotator RoundPoseRotation;
	ShooterWeaponFeel::ReadRoundLoadPose(RoundPoseLocation, RoundPoseRotation);
	const FVector RoundLocation = RoundPoseLocation * RoundShown;
	const FRotator RoundRotation = RoundPoseRotation * RoundShown;

	// first person reload of the arms: the animation takes the weapon off the sight line to change the magazine. The sight
	// alignment would pull it back to the eye: it gives way meanwhile, and the zoom stays
	const UShooterFPAnimSet* AnimSet = CurrentWeapon->GetFirstPersonAnimSet();
	float ReloadTarget = 0.0f;

	// Lot 24: the weapons reloaded by a clip made for third person (the rifle and its kin) too, with sf.Weapon.AimReload 1 or 2
	const bool bArmsReload = bLocomotionAnimated && AnimSet && AnimSet->Reload;

	// Lot 24, cycle 19: the pose of a magazine changed by a third person clip (sf.Weapon.ReloadPose), in after the start of
	// the reload and out before its end, by its progress
	FVector MagazinePoseLocation;
	FRotator MagazinePoseRotation;
	float MagazineTarget = 0.0f;

	if (ShooterWeaponFeel::ReadReloadPose(UShooterProgression::GetWeaponKey(CurrentWeapon->GetClass()), MagazinePoseLocation, MagazinePoseRotation) && !bArmsReload && CurrentWeapon->IsReloading() && CurrentWeapon->UsesArmsReloadAnimation())
	{
		const float Progress = CurrentWeapon->GetReloadProgress();
		MagazineTarget = ShooterWeaponFeel::SmootherStep(Progress / ShooterWeaponFeel::MagazinePoseIn)
			* ShooterWeaponFeel::SmootherStep((ShooterWeaponFeel::MagazinePoseOut + ShooterWeaponFeel::MagazinePoseReturn - Progress) / ShooterWeaponFeel::MagazinePoseReturn);
	}

	MagazinePoseAlpha = FMath::FInterpConstantTo(MagazinePoseAlpha, MagazineTarget, FMath::Min(DeltaTime, 1.0f / 30.0f), 1.0f / ShooterWeaponFeel::MagazinePoseReturn);
	const FVector MagazineLocation = MagazinePoseLocation * MagazinePoseAlpha;
	const FRotator MagazineRotation = MagazinePoseRotation * MagazinePoseAlpha;

	const FVector LocalLocation = KickLocation + SwayLocation + SprintLocation + TraversalLocation + HipLocation + InspectLocation + BoltLocation + RoundLocation
		+ MagazineLocation + FVector(0.0f, 0.0f, -Settings.EquipDrop * EquipDrop - AimDip);
	const FRotator LocalRotation = FRotator(KickRotation.Y, KickRotation.Z, KickRotation.X) + SwayLocalRotation + SprintRotation + TraversalRotation + HipRotation + InspectRotation
		+ BoltRotation + RoundRotation + MagazineRotation + FRotator(-Settings.EquipPitch * EquipDrop, 0.0f, 0.0f);

	if ((bArmsReload || ShooterWeaponFeel::GetAimReloadMode() >= 1) && CurrentWeapon->IsReloading() && CurrentWeapon->UsesArmsReloadAnimation())
	{
		const float Progress = CurrentWeapon->GetReloadProgress();

		// Lot 24, cycle 33: let go from the start, eased at its end only. Eased at both ends, the weapon stayed at the eye
		// for the first 4 to 5 frames of a reload begun aiming while the clip opened the top cover of the machine gun: the
		// cover crossed the bottom of the view (probes C33_fine at 1.4 to 1.9 % of the reload). The speed of the pose
		// (ReloadBlendTime) still bounds the start. SF_RELOAD_RELEASEFAST=0: eased at both ends as before
		static const bool bReleaseEased = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_RELOAD_RELEASEFAST")) == TEXT("0");
		const float Released = FMath::Clamp(Progress / ShooterWeaponFeel::ReloadSightRelease, 0.0f, 1.0f);
		const float Release = bReleaseEased ? ShooterWeaponFeel::SmootherStep(Released) : 1.0f - FMath::Cube(1.0f - Released);
		ReloadTarget = Release * ShooterWeaponFeel::SmootherStep((ShooterWeaponFeel::ReloadSightBack - Progress) / ShooterWeaponFeel::ReloadSightReturn);
	}

	// Lot 24: the shells of a shotgun go in away from the sight too. Aiming down the sights, the alignment kept the sight on
	// the eye and the loading pose turned the weapon around it: the weapon lay across the top of the screen and the left
	// hand, sent to the pouch, passed in front of the eye with its arm twisted (seen in the films of the demo, the
	// automatic player aims while it reloads; the probes reloaded from the hip)
	ReloadTarget = FMath::Max(ReloadTarget, RoundShown);

	ReloadPoseAlpha = FMath::FInterpConstantTo(ReloadPoseAlpha, ReloadTarget, FMath::Min(DeltaTime, 1.0f / 30.0f), 1.0f / (AnimSet ? AnimSet->ReloadBlendTime : 0.12f));

	// Lot 24, cycle 32: the place at the hip is given up as the weapon comes to the eye, but a reload takes the weapon off
	// the sight line: there it stays. Aiming during a reload dropped it while the alignment that replaces it gave way, and
	// the weapon came 16 cm back toward the eye and 11 cm up in its reload pose (the open top cover of the machine gun
	// filled the right third of the screen for 2 s, R4 film at 36 s and 91 s). The share given back is the one of the aim
	// the reload holds off. SF_RELOAD_HIPKEEP=0: dropped as before
	static const bool bReloadHipOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_RELOAD_HIPKEEP")) == TEXT("0");
	const float ReloadHipAlpha = bReloadHipOff ? 0.0f : AimAlpha * ReloadPoseAlpha * FMath::Lerp(1.0f, HipSprintShare, SprintAlpha);
	const FVector ReloadHipLocation = (bTestHipPose ? TestHipLocation : Settings.HipLocation) * ReloadHipAlpha;
	const FRotator ReloadHipRotation = (bTestHipPose ? TestHipRotation : Settings.HipRotation) * ReloadHipAlpha;
	LastReloadHipState = FVector(AimAlpha, ReloadPoseAlpha, ReloadHipAlpha);

	ApplyOffsets(Settings, Settings.bAlignSightsWhenAiming ? AimAlpha * (1.0f - ReloadPoseAlpha) : 0.0f, LocalLocation + ReloadHipLocation, LocalRotation + ReloadHipRotation,
		DeltaTime, Settings.bAlignSightsWhenAiming ? 0.0f : AimAlpha * (1.0f - ReloadPoseAlpha));

	// Lot 24, cycle 47: every frame around the start of a reload begun aiming, written to the log (SF_FEEL_FRAMELOG=1). On
	// the first picture of such a reload the rifle comes back through the eye, pitched up, its sight high on the screen
	// (film_r4_o at 170.00 s, and since cycle 33 in most reloads begun aiming), one or two frames that the probes, filming
	// one frame in three, never caught: the place of the weapon in the view once the offsets of this frame are applied,
	// what makes it, and the pose of the weapon mesh (its animation, the position in it, its root bone)
	static const bool bFrameLog = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_FEEL_FRAMELOG")) == TEXT("1");
	if (bFrameLog && RawAimAlpha > 0.5f && (CurrentWeapon->IsReloading() ? CurrentWeapon->GetReloadProgress() < 0.08f : CurrentWeapon->GetBulletCount() <= 1))
	{
		USkeletalMeshComponent* WeaponMesh = CurrentWeapon->GetFirstPersonMesh();
		// the view of the picture, kept by the camera manager (the camera component has moved with the arms since)
		const APlayerController* Player = Cast<APlayerController>(PawnOwner->GetController());
		const FTransform ViewWorld = (Player && Player->PlayerCameraManager)
			? FTransform(Player->PlayerCameraManager->GetCameraCacheView().Rotation, Player->PlayerCameraManager->GetCameraCacheView().Location)
			: Camera->GetComponentTransform();
		const FTransform WeaponView = WeaponMesh ? WeaponMesh->GetComponentTransform().GetRelativeTransform(ViewWorld) : FTransform::Identity;
		const FRotator WeaponTurn = WeaponView.Rotator();
		const FTransform Root = (WeaponMesh && WeaponMesh->GetNumBones() > 0) ? WeaponMesh->GetSocketTransform(WeaponMesh->GetBoneName(0), RTS_Component) : FTransform::Identity;
		const FTransform Body = (WeaponMesh && WeaponMesh->GetNumBones() > 1) ? WeaponMesh->GetSocketTransform(WeaponMesh->GetBoneName(1), RTS_Component) : FTransform::Identity;
		const UAnimSingleNodeInstance* Single = WeaponMesh ? WeaponMesh->GetSingleNodeInstance() : nullptr;
		const FVector Hand = ArmsMesh ? ViewWorld.InverseTransformPosition(ArmsMesh->GetSocketLocation(FName("hand_r"))) : FVector::ZeroVector;
		UE_LOG(LogTemp, Display, TEXT("[SFFrame] frame %llu t %.4f dt %.4f bullets %d reload %d progress %.4f aim %.3f pose %.3f clip %.3f %.1f %.1f weapon %.1f %.1f %.1f turn %.1f %.1f %.1f hand %.1f %.1f %.1f mode %d anim %s at %.3f root %.1f %.1f %.1f %.1f bone1 %s %.1f %.1f %.1f %.1f eye %.2f %.2f %.2f"),
			static_cast<uint64>(GFrameCounter), GetWorld()->GetTimeSeconds(), DeltaTime, CurrentWeapon->GetBulletCount(), CurrentWeapon->IsReloading() ? 1 : 0,
			CurrentWeapon->IsReloading() ? CurrentWeapon->GetReloadProgress() : -1.0f, RawAimAlpha, ReloadPoseAlpha,
			LastAnimationCorrection.X, LastAnimationCorrection.Y, LastAnimationCorrection.Z,
			WeaponView.GetLocation().X, WeaponView.GetLocation().Y, WeaponView.GetLocation().Z, WeaponTurn.Pitch, WeaponTurn.Yaw, WeaponTurn.Roll,
			Hand.X, Hand.Y, Hand.Z, WeaponMesh ? static_cast<int32>(WeaponMesh->GetAnimationMode()) : -1,
			Single && Single->GetAnimationAsset() ? *Single->GetAnimationAsset()->GetName() : TEXT("none"), Single ? Single->GetCurrentTime() : -1.0f,
			Root.GetLocation().Size(), FMath::RadiansToDegrees(Root.GetRotation().GetAngle()), Root.GetLocation().X, Root.GetLocation().Z,
			(WeaponMesh && WeaponMesh->GetNumBones() > 1) ? *WeaponMesh->GetBoneName(1).ToString() : TEXT("none"),
			Body.GetLocation().Size(), FMath::RadiansToDegrees(Body.GetRotation().GetAngle()), Body.GetLocation().X, Body.GetLocation().Z,
			LastEyeShift.X, LastEyeShift.Y, LastEyeShift.Z);
	}
}

float UShooterWeaponFeelComponent::GetWeaponAnimationWeight() const
{
	const UAnimMontage* Montage = WeaponAnimation.Get();
	const UAnimInstance* AnimInstance = ArmsMesh ? ArmsMesh->GetAnimInstance() : nullptr;

	if (!Montage || !AnimInstance)
	{
		return 0.0f;
	}

	// Lot 24, cycle 29: a montage that blends out is no longer an active instance (GetActiveInstanceForMontage misses it),
	// so the weight fell from 1 to 0 at once 0.2 s before the end of the clip: the correction stopped there and the clip
	// came through as it blended out, the rifle turned, its rail toward the eye (probe adsreload, 90 % of the reload).
	// The weight is read from every instance of the montage, the ones blending out too. SF_RELOAD_BLENDOUT=0: as before
	static const bool bActiveOnly = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_RELOAD_BLENDOUT")) == TEXT("0");

	if (bActiveOnly)
	{
		const FAnimMontageInstance* MontageInstance = AnimInstance->GetActiveInstanceForMontage(Montage);
		return MontageInstance ? MontageInstance->GetWeight() : 0.0f;
	}

	float Weight = 0.0f;

	for (const FAnimMontageInstance* Instance : AnimInstance->MontageInstances)
	{
		if (Instance && Instance->Montage.Get() == Montage)
		{
			Weight = FMath::Max(Weight, Instance->GetWeight());
		}
	}

	return Weight;
}

void UShooterWeaponFeelComponent::UpdateKick(const FShooterWeaponFeelSettings& Settings, float DeltaTime)
{
	// damped spring toward rest, in small steps to stay stable
	const float Stiffness = Settings.KickStiffness;
	const float Damping = Settings.KickDamping;

	float Remaining = FMath::Min(DeltaTime, 0.1f);

	while (Remaining > 0.0f)
	{
		const float Step = FMath::Min(Remaining, ShooterWeaponFeel::MaxSpringStep);
		Remaining -= Step;

		KickLocationVelocity += (-Stiffness * KickLocation - Damping * KickLocationVelocity) * Step;
		KickLocation += KickLocationVelocity * Step;

		KickRotationVelocity += (-Stiffness * KickRotation - Damping * KickRotationVelocity) * Step;
		KickRotation += KickRotationVelocity * Step;
	}
}

void UShooterWeaponFeelComponent::UpdateSway(const FShooterWeaponFeelSettings& Settings, float DeltaTime, float SprintAlpha, FVector& OutLocation, FRotator& OutRotation)
{
	const APawn* PawnOwner = Cast<APawn>(GetOwner());
	const float AimAlpha = AimComponent ? AimComponent->GetAimAlpha() : 0.0f;
	const float Scale = FMath::Lerp(1.0f, Settings.AimSwayMultiplier, AimAlpha) * EffectsScale;

	// look sway: the weapon lags behind the view
	const FRotator ControlRotation = PawnOwner->GetControlRotation();
	FRotator TargetSway = FRotator::ZeroRotator;

	if (bHasLastControlRotation)
	{
		const FRotator Delta = (ControlRotation - LastControlRotation).GetNormalized();
		const float YawSpeed = Delta.Yaw / DeltaTime;
		const float PitchSpeed = Delta.Pitch / DeltaTime;

		TargetSway.Yaw = FMath::Clamp(-YawSpeed * Settings.LookSway, -Settings.MaxLookSway, Settings.MaxLookSway);
		TargetSway.Pitch = FMath::Clamp(-PitchSpeed * Settings.LookSway, -Settings.MaxLookSway, Settings.MaxLookSway);
		TargetSway.Roll = TargetSway.Yaw * 0.6f;
	}

	LastControlRotation = ControlRotation;
	bHasLastControlRotation = true;

	SwayRotation = FMath::RInterpTo(SwayRotation, TargetSway, DeltaTime, Settings.SwaySmoothing);

	// movement bob: a figure of eight following the steps, faded in and out with the speed.
	// Off when the arms animation brings the steps
	const UCharacterMovementComponent* Movement = PawnOwner->FindComponentByClass<UCharacterMovementComponent>();
	const bool bOnGround = Movement && Movement->IsMovingOnGround() && !bLocomotionAnimated;
	const float GroundSpeed = bOnGround ? static_cast<float>(PawnOwner->GetVelocity().Size2D()) : 0.0f;
	const float SpeedRatio = FMath::Clamp(GroundSpeed / FullBobSpeed, 0.0f, 1.0f);

	// the steps get faster above the walk speed, while sprinting
	const float StepRatio = FMath::Clamp(GroundSpeed / FullBobSpeed, 0.35f, 1.6f);

	BobWeight = FMath::FInterpTo(BobWeight, SpeedRatio, DeltaTime, 6.0f);
	BobPhase = FMath::Fmod(BobPhase + DeltaTime * UE_TWO_PI * Settings.BobFrequency * StepRatio * 0.5f, UE_TWO_PI);

	// heavier strides while sprinting
	const float BobScale = FMath::Lerp(1.0f, Settings.SprintBobMultiplier, SprintAlpha);

	const FVector Bob = FVector(0.0f, FMath::Sin(BobPhase) * Settings.BobHorizontal, -FMath::Abs(FMath::Sin(BobPhase)) * Settings.BobVertical * 2.0f + Settings.BobVertical) * BobScale;

	// idle breathing, slow and small. The idle animation breathes when the arms are animated
	BreathTime += DeltaTime;
	const float BreathAmount = bLocomotionAnimated ? 0.0f : Settings.BreathAmount;
	const FRotator Breath(FMath::Sin(BreathTime * UE_TWO_PI * 0.25f) * BreathAmount, FMath::Sin(BreathTime * UE_TWO_PI * 0.12f) * BreathAmount * 0.6f, 0.0f);

	OutLocation = Bob * BobWeight * Scale;
	OutRotation = (SwayRotation + Breath + FRotator(0.0f, 0.0f, FMath::Sin(BobPhase) * 0.8f * BobWeight * BobScale)) * Scale;
}

void UShooterWeaponFeelComponent::ApplyOffsets(const FShooterWeaponFeelSettings& Settings, float AimAlpha, const FVector& LocalLocation, const FRotator& LocalRotation, float DeltaTime, float ViewCorrectionAlpha)
{
	const AShooterWeapon* CurrentWeapon = Weapon.Get();
	const USkeletalMeshComponent* WeaponMesh = CurrentWeapon ? CurrentWeapon->GetFirstPersonMesh() : nullptr;
	const USceneComponent* ArmsParent = ArmsMesh->GetAttachParent();
	const APawn* PawnOwner = Cast<APawn>(GetOwner());

	if (!WeaponMesh || !ArmsParent)
	{
		return;
	}

	// transforms without any offset: the arms at their base transform, with the pose of this frame
	const FTransform ParentWorld = ArmsParent->GetSocketTransform(ArmsMesh->GetAttachSocketName());
	const FTransform ArmsWorld0 = ArmsBaseRelative * ParentWorld;
	const FTransform HeadInArms = ArmsMesh->GetSocketTransform(CameraBone, RTS_Component);
	const FVector CameraLocation0 = (CameraBaseRelative * HeadInArms * ArmsWorld0).GetLocation();
	const FQuat CameraRotation = PawnOwner->GetControlRotation().Quaternion();
	const FTransform WeaponInArms = WeaponMesh->GetComponentTransform().GetRelativeTransform(ArmsMesh->GetComponentTransform());
	FTransform WeaponWorld0 = WeaponInArms * ArmsWorld0;

	// weapon animation made for third person (reload, dry fire): bring the weapon back where it rests in the view
	const FTransform ViewFrame(CameraRotation, CameraLocation0);
	const FTransform WeaponInView = WeaponWorld0.GetRelativeTransform(ViewFrame);
	const float AnimationWeight = bKeepWeaponInViewDuringAnimations ? GetWeaponAnimationWeight() : 0.0f;
	FTransform AnimationDelta = FTransform::Identity;

	// Lot 24: learned from the hip only. Learned while aiming, the rest was the weapon raised to the eye, and a reload
	// started aiming kept it there once the sight alignment gave way (sf.Weapon.AimReload 1 or 2): the stock, the sling
	// and the sleeve filled the screen for the whole reload of the rifle and the machine gun (probe motion, adsreload)
	const bool bAimRaised = AimComponent && AimComponent->GetAimAlpha() > 0.02f;

	// Lot 24, cycle 32: nor while sprinting. The automatic player sees an enemy at the end of a sprint, raises the sights at
	// once and fires the magazine dry through them: the rest was the weapon in the sprint pose of the arms, and the reload
	// brought the machine gun there, 9 to 22 cm ahead of the eye, its open top cover across the lower right of the screen
	// (review rev25b). Learned while sprinting only for a weapon that has none yet. SF_REST_SPRINTLEARN=1: as before
	static const bool bSprintLearn = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_REST_SPRINTLEARN")) == TEXT("1");
	const bool bSprintPose = !bSprintLearn && LastSprintAlpha > 0.05f && RestWeapon.Get() == CurrentWeapon;

	if (AnimationWeight <= UE_KINDA_SMALL_NUMBER)
	{
		if ((!bAimRaised && !bSprintPose) || !bHasRestWeaponInView)
		{
			// learn the rest position, smoothed so the idle animation and the firing kicks don't make it shake
			const float LearnAlpha = bHasRestWeaponInView ? FMath::Clamp(DeltaTime * 8.0f, 0.0f, 1.0f) : 1.0f;

			RestWeaponInView.SetLocation(FMath::Lerp(RestWeaponInView.GetLocation(), WeaponInView.GetLocation(), LearnAlpha));
			RestWeaponInView.SetRotation(FQuat::Slerp(RestWeaponInView.GetRotation(), WeaponInView.GetRotation(), LearnAlpha).GetNormalized());
			bHasRestWeaponInView = true;
			RestWeapon = CurrentWeapon;
		}

	} else if (bHasRestWeaponInView) {

		// target: the rest position, keeping part of the animation's tilts. Rotates around the weapon itself
		// (Lot 24, cycle 19: the share kept can be tried in game, sf.Weapon.ReloadKeepTilt)
		const float KeepTilt = ShooterWeaponFeel::CVarReloadKeepTilt.GetValueOnGameThread();
		const float Compensation = KeepTilt >= 0.0f ? FMath::Clamp(1.0f - KeepTilt, 0.0f, 1.0f) : AnimationRotationCompensation;
		const FQuat TargetRotationInView = FQuat::Slerp(WeaponInView.GetRotation(), RestWeaponInView.GetRotation(), Compensation);
		const FQuat WorldRotationDelta = (CameraRotation * TargetRotationInView) * WeaponWorld0.GetRotation().Inverse();
		const FVector WeaponLocation = WeaponWorld0.GetLocation();
		const FVector TargetLocation = ViewFrame.TransformPosition(RestWeaponInView.GetLocation());

		// Lot 24, cycle 28: the correction was weighted by the weight of the montage, so while the montage faded in and
		// out a share of the clip came through, a quarter of it halfway (the pose is half the clip, the correction half of
		// that): at the end of a magazine change the rifle turned upright in the middle of the screen, its rail toward the
		// eye, for 0.15 s (film_dock_rl at 65.7 s, probe adsreload at 90 % of the reload). The pose of the frame, already
		// blended, is now brought back in full while the montage plays at all; at a weight near zero it is the rest pose
		// already. SF_RELOAD_FULLCOMP=0: weighted, as before
		static const bool bWeighted = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_RELOAD_FULLCOMP")) == TEXT("0");
		const float CorrectionWeight = bWeighted ? AnimationWeight : 1.0f;
		const FQuat BlendedRotation = FQuat::Slerp(FQuat::Identity, WorldRotationDelta, CorrectionWeight);
		const FVector BlendedLocation = FMath::Lerp(WeaponLocation, TargetLocation, CorrectionWeight);

		AnimationDelta = FTransform(-WeaponLocation) * FTransform(BlendedRotation) * FTransform(BlendedLocation);
		WeaponWorld0 = WeaponWorld0 * AnimationDelta;
	}

	// Lot 24, cycle 29: what the probe reads (weight of the animation, angle to the rest before and after)
	if (bHasRestWeaponInView)
	{
		const FQuat RestRotation = RestWeaponInView.GetRotation();
		LastAnimationCorrection = FVector(AnimationWeight,
			FMath::RadiansToDegrees(WeaponInView.GetRotation().AngularDistance(RestRotation)),
			FMath::RadiansToDegrees(WeaponWorld0.GetRelativeTransform(ViewFrame).GetRotation().AngularDistance(RestRotation)));
	}

	// sight alignment: the rear sight goes on the view axis, the sight line along it, the weapon upright
	const FVector Rear = WeaponWorld0.TransformPosition(Settings.SightRear);
	FTransform AimDelta = FTransform::Identity;

	if (AimAlpha > 0.0f)
	{
		const FVector Front = WeaponWorld0.TransformPosition(Settings.SightFront);
		const FVector SightForward = (Front - Rear).GetSafeNormal();
		const FVector SightUp = WeaponWorld0.TransformVectorNoScale(FVector::UpVector);

		if (!SightForward.IsNearlyZero())
		{
			const FQuat SightRotation = FRotationMatrix::MakeFromXZ(SightForward, SightUp).ToQuat();
			const FQuat AlignRotation = FQuat::Slerp(FQuat::Identity, CameraRotation * SightRotation.Inverse(), AimAlpha);
			const FVector EyeTarget = CameraLocation0 + CameraRotation.GetForwardVector() * (TestAimEyeDistance > 0.0f ? TestAimEyeDistance : Settings.AimEyeDistance);
			const FVector RearTarget = FMath::Lerp(Rear, EyeTarget, AimAlpha);

			AimDelta = FTransform(-Rear) * FTransform(AlignRotation) * FTransform(RearTarget);
		}
	}

	// procedural offsets, in camera space, around the (aligned) rear sight
	const FVector Pivot = AimDelta.TransformPosition(Rear);
	const FQuat WorldRotation = CameraRotation * LocalRotation.Quaternion() * CameraRotation.Inverse();
	const FTransform ProceduralDelta = FTransform(-Pivot) * FTransform(WorldRotation) * FTransform(Pivot + CameraRotation.RotateVector(LocalLocation));

	// Lot 18: weapons aimed by their animations: a small rotation around the eye puts their sight picture on the center
	FTransform CorrectionDelta = FTransform::Identity;
	if (ViewCorrectionAlpha > 0.0f && !Settings.AimViewCorrection.IsNearlyZero())
	{
		const FQuat Correction = FQuat::Slerp(FQuat::Identity, Settings.AimViewCorrection.Quaternion(), ViewCorrectionAlpha);
		CorrectionDelta = FTransform(-CameraLocation0) * FTransform(CameraRotation * Correction * CameraRotation.Inverse()) * FTransform(CameraLocation0);
	}

	// Lot 24, cycle 48: the picture of this frame is taken from the eye of the camera as it was before this tick (the
	// cameras are updated between the post physics and post update work groups), where the head bone of the new pose puts it
	// with the arms still placed as in the last frame. While the head bone holds still that eye is CameraLocation0; when it
	// jumps, on the first frame of a reload clip begun aiming (blended in at once since cycle 33), the arms, carried 10 to
	// 20 cm by the sight alignment, swing it by centimetres, and the weapon placed for CameraLocation0 was seen from beside
	// it: the rifle pitched up through the eye on that one frame (film_r4_o at 170.00 s, frame log of film_r4_p and
	// C47d_dockdom, 15 degrees on the first frame of the clip only; the eyes 7.6 cm apart there for the rifle, 21.6 cm for
	// the machine gun). The arms follow the eye of the picture; the camera is still set back on CameraLocation0 for the next
	// frame. Beyond 60 cm the gap is not taken (a camera moved by something else). SF_FEEL_SHOWNEYE=0: as before
	static const bool bShownEyeOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_FEEL_SHOWNEYE")) == TEXT("0");
	const FVector EyeShift = Camera->GetComponentLocation() - CameraLocation0;
	LastEyeShift = CameraRotation.UnrotateVector(EyeShift);
	const bool bFollowShownEye = !bShownEyeOff && EyeShift.SizeSquared() < FMath::Square(60.0f);

	// move the arms
	const FTransform ArmsWorld = ArmsWorld0 * AnimationDelta * AimDelta * ProceduralDelta * CorrectionDelta * FTransform(bFollowShownEye ? EyeShift : FVector::ZeroVector);
	ArmsMesh->SetRelativeTransform(ArmsWorld.GetRelativeTransform(ParentWorld));

	// keep the camera where the head would be without the offsets: only the weapon moves
	const FTransform HeadWorld = HeadInArms * ArmsMesh->GetComponentTransform();
	Camera->SetRelativeLocation(HeadWorld.InverseTransformPosition(CameraLocation0));

	bOffsetApplied = true;
}
