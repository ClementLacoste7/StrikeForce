// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterCharacter.h"
#include "Engine/DamageEvents.h"
#include "Components/PointLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "StrikeForceLookSettings.h"
#include "ShooterProgression.h"
#include "StrikeForceGameInstance.h"
#include "ShooterBalanceData.h"
#include "ShooterWeapon.h"
#include "ShooterAimComponent.h"
#include "ShooterWeaponFeelComponent.h"
#include "ShooterCharacterMovementComponent.h"
#include "ShooterFPArmsAnimInstance.h"
#include "ShooterFPAnimSet.h"
#include "StrikeForceUserSettings.h"
#include "StrikeForceFootstepComponent.h"
#include "Components/CapsuleComponent.h"
#include "CollisionQueryParams.h"
#include "InputModifiers.h"
#include "InputActionValue.h"
#include "Animation/AnimSequenceBase.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputCoreTypes.h"
#include "Components/InputComponent.h"
#include "Components/PawnNoiseEmitterComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "Camera/CameraComponent.h"
#include "TimerManager.h"
#include "ShooterGameMode.h"
#include "ShooterGameState.h"
#include "EngineUtils.h"
#include "Engine/SkinnedAsset.h"
#include "ShooterPlayerController.h"
#include "StrikeForceAudioSubsystem.h"
#include "ShooterAIController.h"
#include "ShooterOperatorComponent.h"
#include "ShooterHitReactionComponent.h"
#include "ShooterTraversalComponent.h"
#include "StrikeForce.h"
#include "HAL/IConsoleManager.h"

namespace ShooterCharacterPrivate
{
	/** Lot 24: a magazine reload started while aiming (the automatic player of the films aims while it reloads). The
	 *  rifle, the AK-47, the AKS-74 and the machine gun reload with a clip made for third person, framed back in the
	 *  view: aimed, the sight alignment kept pulling the weapon to the eye while the clip turned it, the weapon left the
	 *  screen and the sleeve of the left arm passed through the near plane of the camera. 0: as before (only the weapons
	 *  with a first person reload of the arms let the alignment go, the pistol); 1: every magazine reload lets the
	 *  alignment go, the zoom stays; 2: the aim lets go (zoom and sight) during the reload and comes back after it if the
	 *  key is still held, as a shotgun loaded shell by shell does. Read by UShooterWeaponFeelComponent too.
	 *  1 by default: filmed in the three modes (probe motion, step adsreload), 1 shows the magazine and the hand at the
	 *  zoom of the aim, 2 shows them from the hip but the field of view jumps twice in a reload (65 to 99 degrees and back) */
	TAutoConsoleVariable<int32> CVarAimReload(TEXT("sf.Weapon.AimReload"), 1,
		TEXT("Reload started while aiming. 0: as before, 1: the sight alignment lets go, the zoom stays, 2: the aim lets go and comes back after"));

	/** Ease in and out */
	float SmoothBlend(float Alpha)
	{
		Alpha = FMath::Clamp(Alpha, 0.0f, 1.0f);
		return Alpha * Alpha * (3.0f - 2.0f * Alpha);
	}

	/** Landing camera spring: fast drop (about 0.06 s to the bottom), back in about 0.25 s, barely any rebound */
	constexpr float LandingDipStiffness = 300.0f;
	constexpr float LandingDipDamping = 28.0f;

	/** Initial speed of the spring giving a drop of about 1 (the full drop) */
	constexpr float LandingDipImpulse = 41.0f;

	/** Lot 20, view punch spring of the shots: at its peak 0.03 s after the shot, a quarter left 0.1 s after it, no rebound to speak of */
	constexpr float ShotPunchStiffness = 1100.0f;
	constexpr float ShotPunchDamping = 50.0f;

	/** Initial speed of that spring giving a peak of 1 */
	constexpr float ShotPunchImpulse = 75.0f;
}

AShooterCharacter::AShooterCharacter(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UShooterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	// the sprint and its camera effects are updated every frame
	PrimaryActorTick.bCanEverTick = true;

	// create the noise emitter component
	PawnNoiseEmitter = CreateDefaultSubobject<UPawnNoiseEmitterComponent>(TEXT("Pawn Noise Emitter"));

	// create the recoil and aim down sights component
	AimComponent = CreateDefaultSubobject<UShooterAimComponent>(TEXT("Aim Component"));

	// create the first person weapon feel component
	WeaponFeelComponent = CreateDefaultSubobject<UShooterWeaponFeelComponent>(TEXT("Weapon Feel Component"));

	// Lot 17: operator skin, vault / mantle / climb
	OperatorComponent = CreateDefaultSubobject<UShooterOperatorComponent>(TEXT("Operator"));
	TraversalComponent = CreateDefaultSubobject<UShooterTraversalComponent>(TEXT("Traversal"));
	HitReactionComponent = CreateDefaultSubobject<UShooterHitReactionComponent>(TEXT("HitReaction"));

	FirstPersonArmsAnimClass = UShooterFPArmsAnimInstance::StaticClass();

	// Lot 20: fill light of the arms and of the weapon. They also listen to the lighting channel 1, the light only to it
	GetFirstPersonMesh()->SetLightingChannels(true, true, false);

	ScopeViewMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(TEXT("/Game/Weapons/Shared/Materials/M_SF_ScopeView.M_SF_ScopeView")));

	ArmsFillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("Arms Fill Light"));
	ArmsFillLight->SetupAttachment(GetFirstPersonCameraComponent());
	// far enough behind the left shoulder to light the arms and the whole weapon evenly: about 1 lux on them, an eighth of the sun of the map
	ArmsFillLight->SetRelativeLocation(FVector(-60.0f, -70.0f, 80.0f));
	ArmsFillLight->SetIntensityUnits(ELightUnits::Candelas);
	ArmsFillLight->SetIntensity(1.4f);
	ArmsFillLight->SetAttenuationRadius(400.0f);
	ArmsFillLight->SetLightColor(FLinearColor(1.0f, 0.96f, 0.9f));
	ArmsFillLight->SetCastShadows(false);
	ArmsFillLight->SetVolumetricScatteringIntensity(0.0f);
	ArmsFillLight->SetLightingChannels(false, true, false);
	ArmsFillLight->SetVisibility(false);

	// Lot 21: key light, a soft panel to the left of the weapon and a little above it, turned toward it. Further to the side
	// than above: flat tops (turrets of a scope) no longer mirror it into the eye
	ArmsKeyLight = CreateDefaultSubobject<URectLightComponent>(TEXT("Arms Key Light"));
	ArmsKeyLight->SetupAttachment(GetFirstPersonCameraComponent());
	ArmsKeyLight->SetRelativeLocation(FVector(15.0f, -65.0f, 28.0f));
	ArmsKeyLight->SetRelativeRotation(FRotationMatrix::MakeFromX(FVector(38.0f, 8.0f, -18.0f) - FVector(15.0f, -65.0f, 28.0f)).Rotator());
	ArmsKeyLight->SetIntensityUnits(ELightUnits::Candelas);
	ArmsKeyLight->SetIntensity(1.2f);
	ArmsKeyLight->SetSourceWidth(100.0f);
	ArmsKeyLight->SetSourceHeight(70.0f);
	ArmsKeyLight->SetAttenuationRadius(250.0f);
	ArmsKeyLight->SetLightColor(FLinearColor(1.0f, 0.97f, 0.92f));
	ArmsKeyLight->SetCastShadows(false);
	ArmsKeyLight->SetVolumetricScatteringIntensity(0.0f);
	ArmsKeyLight->SetLightingChannels(false, true, false);
	ArmsKeyLight->SetVisibility(false);

	// Lot 21: rim light, ahead of the weapon and to its right
	ArmsRimLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("Arms Rim Light"));
	ArmsRimLight->SetupAttachment(GetFirstPersonCameraComponent());
	ArmsRimLight->SetRelativeLocation(FVector(95.0f, 40.0f, 12.0f));
	ArmsRimLight->SetIntensityUnits(ELightUnits::Candelas);
	ArmsRimLight->SetIntensity(0.5f);
	ArmsRimLight->SetAttenuationRadius(200.0f);
	ArmsRimLight->SetSourceRadius(4.0f);
	ArmsRimLight->SetLightColor(FLinearColor(0.92f, 0.96f, 1.0f));
	ArmsRimLight->SetCastShadows(false);
	ArmsRimLight->SetVolumetricScatteringIntensity(0.0f);
	ArmsRimLight->SetLightingChannels(false, true, false);
	ArmsRimLight->SetVisibility(false);

	// the base character sets the air control of the template: the player commits more to the direction of a jump
	GetCharacterMovement()->AirControl = JumpAirControl;

	// configure movement
	GetCharacterMovement()->RotationRate = FRotator(0.0f, 600.0f, 0.0f);

	// default loadout: assault rifle as primary weapon, pistol as secondary. Editable in the character Blueprint
	DefaultLoadout.Add(TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(TEXT("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Rifle.BP_ShooterWeapon_Rifle_C"))));
	DefaultLoadout.Add(TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(TEXT("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Pistol.BP_ShooterWeapon_Pistol_C"))));

	// Lot 11: SMG on key 3, sniper on key 4
	DefaultLoadout.Add(TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(TEXT("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_SMG.BP_ShooterWeapon_SMG_C"))));
	DefaultLoadout.Add(TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(TEXT("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_SR96.BP_ShooterWeapon_SR96_C"))));
}

void AShooterCharacter::BeginPlay()
{
	Super::BeginPlay();

	// Lot 16: the same health for every combatant (balance data asset): 100 HP, as the bots
	MaxHP = UShooterBalanceData::Get()->CombatantMaxHP;
	RespawnTime = UShooterBalanceData::Get()->PlayerRespawnDelay;

	// reset HP to max
	CurrentHP = MaxHP;

	// first person arms animation, layered after the arms Anim Blueprint of each weapon
	GetFirstPersonMesh()->SetOverridePostProcessAnimBP(FirstPersonArmsAnimClass);

	// Lot 21: grade of the image shared by every map, applied by the camera of the player over the post process of the map
	if (UCameraComponent* GradeCamera = GetFirstPersonCameraComponent())
	{
		const UStrikeForceLookSettings* Look = UStrikeForceLookSettings::Get();

		if (Look->bApplyGrade)
		{
			Look->Apply(GradeCamera->PostProcessSettings);
			GradeCamera->PostProcessBlendWeight = 1.0f;
		}
	}

	// Lot 21: the scope view material is loaded now for the weapons that have a scope: no hitch on the first aim
	if (!ScopeViewMaterial.IsNull())
	{
		ScopeViewMaterial.LoadSynchronous();
	}

	// Lot 21: the intensities of the lights of the weapon as the Blueprint has them, before any factor
	ArmsFillBase = ArmsFillLight ? ArmsFillLight->Intensity : 0.0f;
	ArmsKeyBase = ArmsKeyLight ? ArmsKeyLight->Intensity : 0.0f;
	ArmsRimBase = ArmsRimLight ? ArmsRimLight->Intensity : 0.0f;
	HideFirstPersonHead();

	// Lot 11: the first person field of view of the camera, for the weapons that keep it
	if (const UCameraComponent* Camera = GetFirstPersonCameraComponent())
	{
		DefaultFirstPersonFieldOfView = Camera->FirstPersonFieldOfView;
	}

	// Lot 16: the class chosen by the player (game instance): its primary weapon and its sidearm only.
	// Without a class (no Strike Force game instance), the default loadout of the Blueprint.
	// Lot 17: the primary weapon chosen in the class (profile), the operator skin of the profile
	TArray<TSoftClassPtr<AShooterWeapon>> Loadout = DefaultLoadout;

	if (const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		if (const FShooterClassInfo* ClassInfo = GameInstance->GetSelectedClassInfo())
		{
			Loadout = { GameInstance->GetSelectedPrimary(ClassInfo->Id), ClassInfo->SecondaryWeapon };
			SpawnClassId = ClassInfo->Id;
			bClassLoadout = true;
		}

		if (OperatorComponent)
		{
			const AShooterGameMode* ShooterGameMode = GetWorld()->GetAuthGameMode<AShooterGameMode>();
			const int32 MarkerTeam = (ShooterGameMode && ShooterGameMode->IsTeamMatch()) ? static_cast<int32>(TeamByte) : 1;
			OperatorComponent->ApplySkin(GameInstance->GetSelectedSkinId(), MarkerTeam, true);
		}
	}

	// Lot 17: crouch and traversal layer of the third person body (ALS animations)
	if (UClass* TraversalLayer = LoadClass<UAnimInstance>(nullptr, TEXT("/Game/Characters/Traversal/ABP_SF_TP_Traversal.ABP_SF_TP_Traversal_C"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		GetMesh()->SetOverridePostProcessAnimBP(TraversalLayer);
	}

	// Lot 17: a short protection at spawn (ends as soon as the player shoots)
	SpawnProtectionEnd = GetWorld()->GetTimeSeconds() + UShooterBalanceData::Get()->SpawnProtection;

	// give the starting weapons, holstered, then bring up the primary weapon
	for (const TSoftClassPtr<AShooterWeapon>& LoadoutWeapon : Loadout)
	{
		if (LoadoutWeapon.IsNull())
		{
			continue;
		}

		if (UClass* WeaponClass = LoadoutWeapon.LoadSynchronous())
		{
			AShooterWeapon* Given = SpawnWeapon(WeaponClass);

			// Lot 21: the primary weapon of the player gets the attachments of his progression
			if (Given && OwnedWeapons.Num() == 1 && bClassLoadout)
			{
				if (const UShooterProgression* Progression = UShooterProgression::Get(this))
				{
					const FName Key = UShooterProgression::GetWeaponKey(WeaponClass);
					Given->ApplyAttachments(Progression->IsAttachmentMounted(Key, UShooterProgression::Grip), Progression->IsAttachmentMounted(Key, UShooterProgression::Suppressor),
						Progression->IsAttachmentMounted(Key, UShooterProgression::Sight));
				}
			}

		} else {

			UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not load the loadout weapon '%s'."), *GetNameSafe(this), *LoadoutWeapon.ToString());
		}
	}

	if (OwnedWeapons.Num() > 0)
	{
		EquipWeapon(OwnedWeapons[0]);
	}

	// update the HUD
	OnDamaged.Broadcast(1.0f);

	// player settings: applied now, and again each time they change
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		SettingsChangedHandle = Settings->OnSettingsChanged.AddUObject(this, &AShooterCharacter::ApplyUserSettings);
	}

	ApplyUserSettings();
}

void AShooterCharacter::EndPlay(EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);

	// Lot 24, cycle 35: the weapons of the others this player no longer saw come back into the view
	ReleaseNearWeapons();
	ReleaseNearBodies();

	// clear the respawn, sprint and holster timers
	GetWorld()->GetTimerManager().ClearTimer(RespawnTimer);
	GetWorld()->GetTimerManager().ClearTimer(SprintToFireTimer);
	GetWorld()->GetTimerManager().ClearTimer(HolsterTimer);

	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		Settings->OnSettingsChanged.Remove(SettingsChangedHandle);
	}
}

void AShooterCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Lot 22: out of the fire for a few seconds, the health comes back (the HUD reads it by itself)
	if (CurrentHP > 0.0f && CurrentHP < MaxHP)
	{
		const UShooterBalanceData* Balance = UShooterBalanceData::Get();

		if (Balance->RegenRate > 0.0f && GetWorld()->GetTimeSeconds() - LastDamageTime > Balance->RegenDelay)
		{
			CurrentHP = FMath::Min(MaxHP, CurrentHP + Balance->RegenRate * DeltaSeconds);
		}
	}

	UpdateSprint();
	UpdateSlide(DeltaSeconds);
	UpdateSprintCamera(DeltaSeconds);
	UpdateWeaponView();
	UpdateWeaponLights(DeltaSeconds);
	UpdateNearWeapons();
	UpdateNearBodies();

	// Lot 17: the weapon goes down during a vault, a mantle or a climb (both hands on the obstacle)
	if (WeaponFeelComponent && TraversalComponent)
	{
		WeaponFeelComponent->SetTraversalLower(TraversalComponent->GetWeaponLowerAlpha());
	}
}

void AShooterCharacter::DisableInput(APlayerController* PlayerController)
{
	Super::DisableInput(PlayerController);

	// no input means no sprint: the key release would never be received
	ResetSprint();
}

void AShooterCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	// base class handles move, aim and jump inputs
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	// weapon controls: use the mapping context set in the Blueprint, or build the default one
	if (!WeaponMappingContext)
	{
		CreateDefaultWeaponInput();
	}

	// movement, jump and sprint keys of the player settings
	CreatePlayerKeysInput();

	SetWeaponMappingContextActive(GetController(), true);

	// Set up action bindings
	if (UEnhancedInputComponent* EnhancedInputComponent = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		// Firing
		EnhancedInputComponent->BindAction(FireAction, ETriggerEvent::Started, this, &AShooterCharacter::DoStartFiring);
		EnhancedInputComponent->BindAction(FireAction, ETriggerEvent::Completed, this, &AShooterCharacter::DoStopFiring);

		// Switch weapon
		EnhancedInputComponent->BindAction(SwitchWeaponAction, ETriggerEvent::Triggered, this, &AShooterCharacter::DoSwitchWeapon);

		// Reload
		EnhancedInputComponent->BindAction(ReloadAction, ETriggerEvent::Started, this, &AShooterCharacter::DoReload);

		// Aim down sights, while held
		EnhancedInputComponent->BindAction(AimAction, ETriggerEvent::Started, this, &AShooterCharacter::DoStartAiming);
		EnhancedInputComponent->BindAction(AimAction, ETriggerEvent::Completed, this, &AShooterCharacter::DoStopAiming);

		// Sprint: held on the keyboard, latched on the gamepad
		EnhancedInputComponent->BindAction(SprintAction, ETriggerEvent::Started, this, &AShooterCharacter::DoStartSprint);
		EnhancedInputComponent->BindAction(SprintAction, ETriggerEvent::Completed, this, &AShooterCharacter::DoStopSprint);
		EnhancedInputComponent->BindAction(SprintToggleAction, ETriggerEvent::Started, this, &AShooterCharacter::DoToggleSprint);

		// Slide: one press, from a sprint
		EnhancedInputComponent->BindAction(SlideAction, ETriggerEvent::Started, this, &AShooterCharacter::DoSlide);

		// Lot 17: crouch on / off
		EnhancedInputComponent->BindAction(CrouchAction, ETriggerEvent::Started, this, &AShooterCharacter::DoToggleCrouch);

		// Weapon slots and mouse wheel
		EnhancedInputComponent->BindAction(EquipPrimaryAction, ETriggerEvent::Started, this, &AShooterCharacter::OnEquipPrimaryInput);
		EnhancedInputComponent->BindAction(EquipSecondaryAction, ETriggerEvent::Started, this, &AShooterCharacter::OnEquipSecondaryInput);
		EnhancedInputComponent->BindAction(NextWeaponAction, ETriggerEvent::Started, this, &AShooterCharacter::OnNextWeaponInput);
		EnhancedInputComponent->BindAction(PreviousWeaponAction, ETriggerEvent::Started, this, &AShooterCharacter::OnPreviousWeaponInput);

		// Lot 11: slots 3 and 4, scope zoom. Absent when a Blueprint mapping context doesn't provide them
		if (EquipThirdAction)
		{
			EnhancedInputComponent->BindAction(EquipThirdAction, ETriggerEvent::Started, this, &AShooterCharacter::OnEquipThirdInput);
		}

		if (EquipFourthAction)
		{
			EnhancedInputComponent->BindAction(EquipFourthAction, ETriggerEvent::Started, this, &AShooterCharacter::OnEquipFourthInput);
		}

		if (ZoomInAction)
		{
			EnhancedInputComponent->BindAction(ZoomInAction, ETriggerEvent::Started, this, &AShooterCharacter::OnZoomInInput);
		}

		if (ZoomOutAction)
		{
			EnhancedInputComponent->BindAction(ZoomOutAction, ETriggerEvent::Started, this, &AShooterCharacter::OnZoomOutInput);
		}

		// Lot 22: look at the weapon
		if (InspectAction)
		{
			EnhancedInputComponent->BindAction(InspectAction, ETriggerEvent::Started, this, &AShooterCharacter::DoInspect);
		}
	}

}

void AShooterCharacter::CreateDefaultWeaponInput()
{
	// digital actions owned by this character
	auto MakeAction = [this](const TCHAR* ActionName)
	{
		UInputAction* Action = NewObject<UInputAction>(this, ActionName);
		Action->ValueType = EInputActionValueType::Boolean;
		return Action;
	};

	ReloadAction = MakeAction(TEXT("IA_Reload_Default"));
	AimAction = MakeAction(TEXT("IA_Aim_Default"));
	EquipPrimaryAction = MakeAction(TEXT("IA_EquipPrimary_Default"));
	EquipSecondaryAction = MakeAction(TEXT("IA_EquipSecondary_Default"));
	NextWeaponAction = MakeAction(TEXT("IA_NextWeapon_Default"));
	PreviousWeaponAction = MakeAction(TEXT("IA_PreviousWeapon_Default"));
	EquipThirdAction = MakeAction(TEXT("IA_EquipThird_Default"));
	EquipFourthAction = MakeAction(TEXT("IA_EquipFourth_Default"));
	ZoomInAction = MakeAction(TEXT("IA_ZoomIn_Default"));
	ZoomOutAction = MakeAction(TEXT("IA_ZoomOut_Default"));
	InspectAction = MakeAction(TEXT("IA_Inspect_Default"));

	WeaponMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Weapons_Default"));
	bUsesDefaultWeaponInput = true;

	MapDefaultWeaponKeys();
}

void AShooterCharacter::MapDefaultWeaponKeys()
{
	if (!WeaponMappingContext || !bUsesDefaultWeaponInput)
	{
		return;
	}

	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();
	const FKey ReloadKey = Settings ? Settings->GetKey(EStrikeForceKeyAction::Reload) : EKeys::R;

	// keyboard and mouse. The reload key can be changed in the settings.
	// The number keys are mapped twice: QWERTY (1, 2) and AZERTY (&, é) top row
	if (ReloadKey.IsValid())
	{
		WeaponMappingContext->MapKey(ReloadAction, ReloadKey);
	}

	WeaponMappingContext->MapKey(AimAction, EKeys::RightMouseButton);
	WeaponMappingContext->MapKey(EquipPrimaryAction, EKeys::One);
	WeaponMappingContext->MapKey(EquipPrimaryAction, EKeys::Ampersand);
	WeaponMappingContext->MapKey(EquipSecondaryAction, EKeys::Two);
	WeaponMappingContext->MapKey(EquipSecondaryAction, EKeys::E_AccentAigu);

	// Lot 11: AZERTY reports the keys 3 and 4 of the top row as " and '
	WeaponMappingContext->MapKey(EquipThirdAction, EKeys::Three);
	WeaponMappingContext->MapKey(EquipThirdAction, EKeys::Quote);
	WeaponMappingContext->MapKey(EquipFourthAction, EKeys::Four);
	WeaponMappingContext->MapKey(EquipFourthAction, EKeys::Apostrophe);
	WeaponMappingContext->MapKey(NextWeaponAction, EKeys::MouseScrollUp);
	WeaponMappingContext->MapKey(PreviousWeaponAction, EKeys::MouseScrollDown);

	// gamepad
	WeaponMappingContext->MapKey(ReloadAction, EKeys::Gamepad_FaceButton_Left);
	WeaponMappingContext->MapKey(AimAction, EKeys::Gamepad_LeftTrigger);

	// Lot 11: scope zoom on the D-pad (free until now). The weapons keep cycling on Y (IA_SwapWeapon)
	WeaponMappingContext->MapKey(ZoomInAction, EKeys::Gamepad_DPad_Up);
	WeaponMappingContext->MapKey(ZoomOutAction, EKeys::Gamepad_DPad_Down);

	// Lot 22: look at the weapon (the left of the D-pad was free)
	WeaponMappingContext->MapKey(InspectAction, EKeys::I);
	WeaponMappingContext->MapKey(InspectAction, EKeys::Gamepad_DPad_Left);
}

void AShooterCharacter::CreatePlayerKeysInput()
{
	// sprint actions, unless the Blueprint provides them
	if (!SprintAction)
	{
		SprintAction = NewObject<UInputAction>(this, TEXT("IA_Sprint_Default"));
		SprintAction->ValueType = EInputActionValueType::Boolean;
	}

	if (!SprintToggleAction)
	{
		SprintToggleAction = NewObject<UInputAction>(this, TEXT("IA_SprintToggle_Default"));
		SprintToggleAction->ValueType = EInputActionValueType::Boolean;
	}

	if (!SlideAction)
	{
		SlideAction = NewObject<UInputAction>(this, TEXT("IA_Slide"));
		SlideAction->ValueType = EInputActionValueType::Boolean;
	}

	if (!CrouchAction)
	{
		CrouchAction = NewObject<UInputAction>(this, TEXT("IA_Crouch"));
		CrouchAction->ValueType = EInputActionValueType::Boolean;
	}

	if (!PlayerKeysMappingContext)
	{
		PlayerKeysMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_PlayerKeys"));
		MapPlayerKeys();
	}
}

void AShooterCharacter::MapPlayerKeys()
{
	if (!PlayerKeysMappingContext)
	{
		return;
	}

	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	auto GetPlayerKey = [Settings](EStrikeForceKeyAction Action)
	{
		return Settings ? Settings->GetKey(Action) : UStrikeForceUserSettings::GetDefaultKey(Action, EStrikeForceKeyboardLayout::Azerty);
	};

	// the move action reads a 2D axis: X right, Y forward. Each key gives one direction, as in the template's IMC_Default
	auto MapMoveKey = [this](const FKey& Key, bool bForwardAxis, bool bNegative)
	{
		if (!Key.IsValid() || !MoveAction)
		{
			return;
		}

		FEnhancedActionKeyMapping& Mapping = PlayerKeysMappingContext->MapKey(MoveAction, Key);

		if (bForwardAxis)
		{
			// the key value goes on X: move it to Y
			Mapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(PlayerKeysMappingContext));
		}

		if (bNegative)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierNegate>(PlayerKeysMappingContext));
		}
	};

	struct FMoveKey
	{
		EStrikeForceKeyAction Action;
		FKey ArrowKey;
		bool bForwardAxis;
		bool bNegative;
	};

	const FMoveKey MoveKeys[] = {
		{ EStrikeForceKeyAction::MoveForward, EKeys::Up, true, false },
		{ EStrikeForceKeyAction::MoveBackward, EKeys::Down, true, true },
		{ EStrikeForceKeyAction::MoveLeft, EKeys::Left, false, true },
		{ EStrikeForceKeyAction::MoveRight, EKeys::Right, false, false },
	};

	for (const FMoveKey& MoveKey : MoveKeys)
	{
		const FKey PlayerKey = GetPlayerKey(MoveKey.Action);
		MapMoveKey(PlayerKey, MoveKey.bForwardAxis, MoveKey.bNegative);

		// the arrow keys always work as well
		if (PlayerKey != MoveKey.ArrowKey)
		{
			MapMoveKey(MoveKey.ArrowKey, MoveKey.bForwardAxis, MoveKey.bNegative);
		}
	}

	const FKey JumpKey = GetPlayerKey(EStrikeForceKeyAction::Jump);

	if (JumpAction && JumpKey.IsValid())
	{
		PlayerKeysMappingContext->MapKey(JumpAction, JumpKey);
	}

	const FKey SprintKey = GetPlayerKey(EStrikeForceKeyAction::Sprint);

	if (SprintAction && SprintKey.IsValid())
	{
		PlayerKeysMappingContext->MapKey(SprintAction, SprintKey);
	}

	// gamepad: left stick click
	if (SprintToggleAction)
	{
		PlayerKeysMappingContext->MapKey(SprintToggleAction, EKeys::Gamepad_LeftThumbstick);
	}

	const FKey SlideKey = GetPlayerKey(EStrikeForceKeyAction::Slide);

	if (SlideAction && SlideKey.IsValid())
	{
		PlayerKeysMappingContext->MapKey(SlideAction, SlideKey);
	}

	// gamepad: right face button, the usual crouch and slide button
	if (SlideAction)
	{
		PlayerKeysMappingContext->MapKey(SlideAction, EKeys::Gamepad_FaceButton_Right);
	}

	// Lot 17: crouch key of the player settings (C by default); gamepad: right stick click
	const FKey CrouchKey = GetPlayerKey(EStrikeForceKeyAction::Crouch);

	if (CrouchAction && CrouchKey.IsValid())
	{
		PlayerKeysMappingContext->MapKey(CrouchAction, CrouchKey);
	}

	if (CrouchAction)
	{
		PlayerKeysMappingContext->MapKey(CrouchAction, EKeys::Gamepad_RightThumbstick);
	}
}

void AShooterCharacter::RefreshPlayerKeyMappings()
{
	if (PlayerKeysMappingContext)
	{
		PlayerKeysMappingContext->UnmapAll();
		MapPlayerKeys();
	}

	if (WeaponMappingContext && bUsesDefaultWeaponInput)
	{
		WeaponMappingContext->UnmapAll();
		MapDefaultWeaponKeys();
	}

	// the subsystem rebuilds its key mappings from the active contexts
	const APlayerController* PlayerController = Cast<APlayerController>(GetController());
	const ULocalPlayer* LocalPlayer = PlayerController ? PlayerController->GetLocalPlayer() : nullptr;

	if (UEnhancedInputLocalPlayerSubsystem* Subsystem = LocalPlayer ? LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr)
	{
		Subsystem->RequestRebuildControlMappings();
	}
}

void AShooterCharacter::SetWeaponMappingContextActive(AController* InController, bool bActive) const
{
	const APlayerController* PlayerController = Cast<APlayerController>(InController);
	const ULocalPlayer* LocalPlayer = PlayerController ? PlayerController->GetLocalPlayer() : nullptr;

	if (!LocalPlayer)
	{
		return;
	}

	if (UEnhancedInputLocalPlayerSubsystem* Subsystem = LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
	{
		if (bActive)
		{
			if (WeaponMappingContext)
			{
				Subsystem->AddMappingContext(WeaponMappingContext, WeaponMappingPriority);
			}

			if (PlayerKeysMappingContext)
			{
				Subsystem->AddMappingContext(PlayerKeysMappingContext, PlayerKeysMappingPriority);
			}

		} else {

			if (WeaponMappingContext)
			{
				Subsystem->RemoveMappingContext(WeaponMappingContext);
			}

			if (PlayerKeysMappingContext)
			{
				Subsystem->RemoveMappingContext(PlayerKeysMappingContext);
			}
		}
	}
}

void AShooterCharacter::ApplyUserSettings()
{
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!Settings)
	{
		return;
	}

	MouseSensitivityX = Settings->GetMouseSensitivityX();
	MouseSensitivityY = Settings->GetMouseSensitivityY();
	bInvertMouseY = Settings->GetInvertMouseY();

	if (AimComponent)
	{
		AimComponent->SetAimLookSensitivityMultiplier(Settings->GetAimSensitivity());
		AimComponent->SetBaseFieldOfView(Settings->GetFieldOfView());
	}

	// keys: once the input is set up, and only if one changed (a slider sends many changes while dragged)
	TArray<FKey> PlayerKeys;

	for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceKeyAction::Count); ++Index)
	{
		PlayerKeys.Add(Settings->GetKey(static_cast<EStrikeForceKeyAction>(Index)));
	}

	if (PlayerKeysMappingContext && PlayerKeys != MappedPlayerKeys)
	{
		RefreshPlayerKeyMappings();
	}

	MappedPlayerKeys = MoveTemp(PlayerKeys);
}

void AShooterCharacter::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();

	if (bArmsAnimClassPending && GetController() && IsValid(CurrentWeapon))
	{
		bArmsAnimClassPending = false;
		GetFirstPersonMesh()->SetAnimInstanceClass(CurrentWeapon->GetFirstPersonAnimInstanceClass());
	}

	// the lights of the arms and of the weapon only exist in the view of the player who holds them
	const bool bOwnView = IsLocallyControlled() && IsPlayerControlled();

	if (ArmsFillLight)
	{
		ArmsFillLight->SetVisibility(bOwnView);
	}

	if (ArmsKeyLight)
	{
		ArmsKeyLight->SetVisibility(bOwnView);
	}

	if (ArmsRimLight)
	{
		ArmsRimLight->SetVisibility(bOwnView);
	}

	HideFirstPersonHead();
}

namespace
{
	// Lot 24, cycle 35: from the eye to the box of a third person weapon in the frame of the weapon (a long thin box that
	// follows the weapon, where the box of the world around a slanted rifle is half empty)
	float NearWeaponGap(const AShooterWeapon* Weapon, const FVector& Eye)
	{
		const USkeletalMeshComponent* Mesh = Weapon->GetThirdPersonMesh();
		const USkinnedAsset* Asset = Mesh ? Mesh->GetSkinnedAsset() : nullptr;

		if (!Asset)
		{
			return 1000.0f;
		}

		const FTransform& Transform = Mesh->GetComponentTransform();
		const FVector Closest = Asset->GetBounds().GetBox().GetClosestPointTo(Transform.InverseTransformPosition(Eye));
		return static_cast<float>(FVector::Dist(Transform.TransformPosition(Closest), Eye));
	}
}

void AShooterCharacter::UpdateNearWeapons()
{
	static const bool bHideOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_NEARGUN_HIDE")) == TEXT("0");
	const UCameraComponent* Camera = GetFirstPersonCameraComponent();

	if (!Camera || !IsLocallyControlled() || !IsPlayerControlled() || CurrentHP <= 0.0f)
	{
		ReleaseNearWeapons();
		return;
	}

	const FVector Eye = Camera->GetComponentLocation();
	NearWeaponDistance = 1000.0f;

	// those already out of the view come back past 40 cm, or when put away
	for (int32 Index = NearWeapons.Num() - 1; Index >= 0; --Index)
	{
		AShooterWeapon* Weapon = NearWeapons[Index].Get();
		const float Distance = (Weapon && !Weapon->IsHidden()) ? NearWeaponGap(Weapon, Eye) : 1000.0f;

		if (Distance > 40.0f)
		{
			if (Weapon)
			{
				DrawNearWeapon(Weapon, true);
			}

			NearWeapons.RemoveAt(Index);
		}
		else
		{
			NearWeaponDistance = FMath::Min(NearWeaponDistance, Distance);
		}
	}

	for (TActorIterator<AShooterWeapon> It(GetWorld()); It; ++It)
	{
		AShooterWeapon* Weapon = *It;
		const USkeletalMeshComponent* WeaponMesh = Weapon->GetThirdPersonMesh();

		if (Weapon->GetOwner() == this || Weapon->IsHidden() || !WeaponMesh || NearWeapons.Contains(Weapon)
			|| FVector::DistSquared(WeaponMesh->Bounds.Origin, Eye) > FMath::Square(WeaponMesh->Bounds.SphereRadius + 30.0f))
		{
			continue;
		}

		const float Distance = NearWeaponGap(Weapon, Eye);

		if (Distance < 30.0f)
		{
			NearWeapons.Add(Weapon);
			NearWeaponDistance = FMath::Min(NearWeaponDistance, Distance);

			if (!bHideOff)
			{
				DrawNearWeapon(Weapon, false);
			}
		}
	}
}

void AShooterCharacter::DrawNearWeapon(AShooterWeapon* Weapon, bool bDrawn) const
{
	USkeletalMeshComponent* WeaponMesh = Weapon->GetThirdPersonMesh();

	if (!WeaponMesh)
	{
		return;
	}

	// out of the main pass and of the depth pass: the weapon still casts its shadow, and its visibility stays to the code
	// that holsters it. Out of the main pass alone, it was still drawn in the depth pass and showed as a black barrel
	// across the corner of the picture, the scene behind it hidden and nothing lit in its place (film_dock_r, 43.6 s)
	WeaponMesh->SetRenderInMainPass(bDrawn);
	WeaponMesh->SetRenderInDepthPass(bDrawn);
	TArray<USceneComponent*> Attached;
	WeaponMesh->GetChildrenComponents(true, Attached);

	for (USceneComponent* Child : Attached)
	{
		if (UPrimitiveComponent* Primitive = Cast<UPrimitiveComponent>(Child))
		{
			Primitive->SetRenderInMainPass(bDrawn);
			Primitive->SetRenderInDepthPass(bDrawn);
		}
	}
}

void AShooterCharacter::UpdateNearBodies()
{
	static const bool bHideOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_NEARBODY_HIDE")) == TEXT("0");
	const UCameraComponent* Camera = GetFirstPersonCameraComponent();

	if (!Camera || !IsLocallyControlled() || !IsPlayerControlled() || CurrentHP <= 0.0f)
	{
		ReleaseNearBodies();
		return;
	}

	const FVector Eye = Camera->GetComponentLocation();
	NearBodyDistance = 1000.0f;

	// from the eye to the nearest body of the physics asset of the other character, as animated (0 inside one)
	auto BodyGap = [&Eye](const AShooterCharacter* Other)
	{
		const USkeletalMeshComponent* Body = Other->GetMesh();
		FClosestPointOnPhysicsAsset Closest;
		return (Body && Body->GetPhysicsAsset() && Body->GetClosestPointOnPhysicsAsset(Eye, Closest, false)) ? Closest.Distance : 1000.0f;
	};

	// those already out of the view come back past 30 cm
	for (int32 Index = NearBodies.Num() - 1; Index >= 0; --Index)
	{
		AShooterCharacter* Other = NearBodies[Index].Get();
		const float Distance = Other ? BodyGap(Other) : 1000.0f;

		if (Distance > 30.0f)
		{
			if (Other)
			{
				DrawNearBody(Other, true);
			}

			NearBodies.RemoveAt(Index);
		}
		else
		{
			NearBodyDistance = FMath::Min(NearBodyDistance, Distance);
		}
	}

	for (TActorIterator<AShooterCharacter> It(GetWorld()); It; ++It)
	{
		AShooterCharacter* Other = *It;
		const USkeletalMeshComponent* Body = Other->GetMesh();

		if (Other == this || !Body || NearBodies.Contains(Other)
			|| FVector::DistSquared(Body->Bounds.Origin, Eye) > FMath::Square(Body->Bounds.SphereRadius + 20.0f))
		{
			continue;
		}

		const float Distance = BodyGap(Other);

		if (Distance < 20.0f)
		{
			NearBodies.Add(Other);
			NearBodyDistance = FMath::Min(NearBodyDistance, Distance);

			if (!bHideOff)
			{
				DrawNearBody(Other, false);
			}
		}
	}
}

void AShooterCharacter::DrawNearBody(AShooterCharacter* Other, bool bDrawn) const
{
	USkeletalMeshComponent* Body = Other->GetMesh();

	if (!Body)
	{
		return;
	}

	// out of the main and depth passes, as the near weapons; the components of other actors attached to the body (its
	// weapon) are left to UpdateNearWeapons
	Body->SetRenderInMainPass(bDrawn);
	Body->SetRenderInDepthPass(bDrawn);
	TArray<USceneComponent*> Attached;
	Body->GetChildrenComponents(true, Attached);

	for (USceneComponent* Child : Attached)
	{
		UPrimitiveComponent* Primitive = Cast<UPrimitiveComponent>(Child);

		if (Primitive && Primitive->GetOwner() == Other)
		{
			Primitive->SetRenderInMainPass(bDrawn);
			Primitive->SetRenderInDepthPass(bDrawn);
		}
	}
}

void AShooterCharacter::ReleaseNearBodies()
{
	for (const TWeakObjectPtr<AShooterCharacter>& Other : NearBodies)
	{
		if (Other.IsValid())
		{
			DrawNearBody(Other.Get(), true);
		}
	}

	NearBodies.Reset();
	NearBodyDistance = 1000.0f;
}

void AShooterCharacter::ReleaseNearWeapons()
{
	for (const TWeakObjectPtr<AShooterWeapon>& Weapon : NearWeapons)
	{
		if (Weapon.IsValid())
		{
			DrawNearWeapon(Weapon.Get(), true);
		}
	}

	NearWeapons.Reset();
	NearWeaponDistance = 1000.0f;
}

void AShooterCharacter::HideFirstPersonHead()
{
	USkeletalMeshComponent* Arms = GetFirstPersonMesh();

	if (Arms && !FirstPersonHiddenBone.IsNone() && Arms->GetBoneIndex(FirstPersonHiddenBone) != INDEX_NONE && !Arms->IsBoneHiddenByName(FirstPersonHiddenBone))
	{
		Arms->HideBoneByName(FirstPersonHiddenBone, EPhysBodyOp::PBO_None);
	}
}

void AShooterCharacter::TestSetLookGrade(bool bEnable)
{
	if (UCameraComponent* GradeCamera = GetFirstPersonCameraComponent())
	{
		GradeCamera->PostProcessBlendWeight = bEnable ? 1.0f : 0.0f;
	}
}

void AShooterCharacter::TestSetWeaponLights(float Fill, float Key, float Rim)
{
	ArmsFillBase = Fill;
	ArmsKeyBase = Key;
	ArmsRimBase = Rim;

	if (ArmsFillLight)
	{
		ArmsFillLight->SetIntensity(ArmsFillBase * WeaponLightScale);
	}

	if (ArmsKeyLight)
	{
		ArmsKeyLight->SetIntensity(ArmsKeyBase * WeaponLightScale);
	}

	if (ArmsRimLight)
	{
		ArmsRimLight->SetIntensity(ArmsRimBase * WeaponLightScale);
	}
}

void AShooterCharacter::UpdateWeaponLights(float DeltaSeconds)
{
	if (!ArmsKeyLight || !ArmsKeyLight->IsVisible() || !GetWorld())
	{
		return;
	}

	// a few times per second: is there a roof over the eye
	const double Now = GetWorld()->GetTimeSeconds();

	if (Now >= NextWeaponLightCheck)
	{
		NextWeaponLightCheck = Now + 0.2;

		const FVector Eye = GetFirstPersonCameraComponent()->GetComponentLocation();
		FCollisionQueryParams Params(SCENE_QUERY_STAT(WeaponLightRoof), false, this);
		FHitResult Hit;
		const bool bRoof = GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + FVector(0.0f, 0.0f, WeaponLightRoofHeight), ECC_Visibility, Params);
		WeaponLightTarget = bRoof ? IndoorWeaponLightScale : 1.0f;
	}

	const float NewScale = FMath::FInterpTo(WeaponLightScale, WeaponLightTarget, DeltaSeconds, 3.0f);

	if (!FMath::IsNearlyEqual(NewScale, WeaponLightScale, 0.0005f))
	{
		WeaponLightScale = NewScale;
		ArmsKeyLight->SetIntensity(ArmsKeyBase * WeaponLightScale);

		if (ArmsFillLight)
		{
			ArmsFillLight->SetIntensity(ArmsFillBase * WeaponLightScale);
		}

		if (ArmsRimLight)
		{
			ArmsRimLight->SetIntensity(ArmsRimBase * WeaponLightScale);
		}
	}
}

void AShooterCharacter::UnPossessed()
{
	// the controller is still set at this point: remove this character's weapon controls from it
	SetWeaponMappingContextActive(GetController(), false);

	ResetSprint();

	Super::UnPossessed();
}

void AShooterCharacter::MouseLookInput(const FInputActionValue& Value)
{
	// mouse sensitivity of the player settings. The gamepad look keeps its own tuning
	const FVector2D LookAxisVector = Value.Get<FVector2D>();

	DoAim(LookAxisVector.X * MouseSensitivityX, LookAxisVector.Y * MouseSensitivityY * (bInvertMouseY ? -1.0f : 1.0f));
}

void AShooterCharacter::DoAim(float Yaw, float Pitch)
{
	// lower look sensitivity while aiming down sights
	const float Sensitivity = AimComponent ? AimComponent->GetLookSensitivityMultiplier() : 1.0f;

	Super::DoAim(Yaw * Sensitivity, Pitch * Sensitivity);
}

float AShooterCharacter::TakeDamage(float Damage, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	// ignore if already dead
	if (CurrentHP <= 0.0f)
	{
		return 0.0f;
	}

	// Lot 14: no damage from an ally bot (team deathmatch)
	if (ShooterTeams::AreTeammates(EventInstigator ? EventInstigator->GetPawn() : nullptr, this))
	{
		return 0.0f;
	}

	// Lot 17, tests: counted, no damage
	if (bTestInvulnerable)
	{
		++TestHitsTaken;
		return 0.0f;
	}

	// Lot 17: spawn protection
	if (IsSpawnProtected())
	{
		return 0.0f;
	}

	// Lot 22: the match is over, its last instant plays slowed under the result: nobody is hurt in it anymore
	if (const AGameStateBase* EndState = GetWorld()->GetGameState(); EndState && EndState->HasMatchEnded())
	{
		return 0.0f;
	}

	// Reduce HP
	CurrentHP -= Damage;

	// Lot 18: short body reaction seen by the others (third person mesh)
	if (HitReactionComponent)
	{
		HitReactionComponent->RegisterHit(Damage, DamageEvent, DamageCauser);
	}

	// Lot 22: the view of who is hit jolts (a roll and a breath of the field of view, the aim is not moved), more for a
	// heavy hit
	if (IsLocallyControlled() && Damage > 0.0f)
	{
		AddViewShake(FMath::Clamp(Damage / 25.0f, 0.5f, 2.0f));

		// Lot 22: a blast deafens for a moment (dynamic mix). A blast: no bullet, and what did it is not a fighter
		if (IsPlayerControlled() && !DamageEvent.IsOfType(FPointDamageEvent::ClassID) && DamageCauser && !DamageCauser->IsA<APawn>())
		{
			UStrikeForceAudioSubsystem::NotifyBlast(this, Damage);
		}
	}

	// Lot 18: where it came from, for the damage direction indicator of the HUD: the shooter if known, else back along
	// the bullet
	{
		const APawn* Source = EventInstigator ? static_cast<const APawn*>(EventInstigator->GetPawn()) : (DamageCauser ? static_cast<const APawn*>(DamageCauser->GetInstigator()) : nullptr);
		FVector Toward = FVector::ZeroVector;
		if (Source && Source != this)
		{
			Toward = Source->GetActorLocation() - GetActorLocation();
		}
		else if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
		{
			Toward = -static_cast<const FPointDamageEvent&>(DamageEvent).ShotDirection;
		}
		Toward.Z = 0.0;
		LastDamageDirection = Toward.GetSafeNormal();
		LastDamageTime = GetWorld()->GetTimeSeconds();
	}

	// Lot 16: zone of the hit (point damage of a bullet: the bone of the physics asset)
	const bool bHeadshot = DamageEvent.IsOfType(FPointDamageEvent::ClassID)
		&& UShooterBalanceData::GetHitZone(static_cast<const FPointDamageEvent&>(DamageEvent).HitInfo.BoneName) == EShooterHitZone::Head;

	// Have we depleted HP?
	if (CurrentHP <= 0.0f)
	{
		// Lot 16: the death screen says who and how
		const APawn* KillerPawn_ = EventInstigator ? EventInstigator->GetPawn() : nullptr;
		if (!KillerPawn_ && DamageCauser)
		{
			KillerPawn_ = DamageCauser->GetInstigator();
		}
		bKilledByHeadshot = bHeadshot;
		KillerName = FText::GetEmpty();
		KillerPawn = const_cast<APawn*>(KillerPawn_);

		if (const AShooterGameState* GS = GetWorld()->GetGameState<AShooterGameState>())
		{
			const int32 KillerIndex = KillerPawn_ ? GS->FindParticipant(KillerPawn_) : INDEX_NONE;
			if (GS->GetParticipants().IsValidIndex(KillerIndex))
			{
				KillerName = GS->GetParticipants()[KillerIndex].DisplayName;
			}
		}

		// Lot 13: who eliminated whom, for the scoreboard and the kill feed
		if (AShooterGameMode* GM = Cast<AShooterGameMode>(GetWorld()->GetAuthGameMode()))
		{
			GM->NotifyElimination(this, EventInstigator, bHeadshot);
		}

		Die();
	}

	// update the HUD
	OnDamaged.Broadcast(FMath::Max(0.0f, CurrentHP / MaxHP));

	return Damage;
}

void AShooterCharacter::DoStartFiring()
{
	bFireHeld = true;

	// Lot 17: both hands on the obstacle; shooting ends the spawn protection
	if (!CurrentWeapon || IsTraversing())
	{
		return;
	}

	SpawnProtectionEnd = 0.0;

	// no shot during the main part of a slide: the trigger waits for it to end. After it, the shot ends the slide
	if (IsSliding())
	{
		if (!IsSlideActionUnlocked())
		{
			return;
		}

		GetShooterMovement()->StopSlide(false);
	}

	// firing ends the sprint. From a sprint, the shot waits for the weapon to come up
	UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	const float SprintAlpha = ShooterMovement ? ShooterMovement->GetSprintAlpha() : 0.0f;

	InterruptSprint(false);

	if (SprintAlpha > 0.05f && SprintToFireDelay > 0.0f && CanUseWeapon())
	{
		bFirePending = true;
		bStopFiringAfterPendingShot = false;
		GetWorld()->GetTimerManager().SetTimer(SprintToFireTimer, this, &AShooterCharacter::FirePendingShot, SprintToFireDelay * SprintAlpha, false);
		return;
	}

	// fire the current weapon
	CurrentWeapon->StartFiring();
}

void AShooterCharacter::FirePendingShot()
{
	bFirePending = false;

	if (IsValid(CurrentWeapon) && CanUseWeapon())
	{
		CurrentWeapon->StartFiring();

		// the trigger was already released: a single shot
		if (bStopFiringAfterPendingShot)
		{
			CurrentWeapon->StopFiring();
		}
	}

	bStopFiringAfterPendingShot = false;
}

void AShooterCharacter::DoStopFiring()
{
	bFireHeld = false;

	// the trigger was tapped while the weapon came up from the sprint: the shot still goes, then stops
	if (bFirePending)
	{
		bStopFiringAfterPendingShot = true;
		return;
	}

	// stop firing the current weapon
	if (CurrentWeapon)
	{
		CurrentWeapon->StopFiring();
	}
}

void AShooterCharacter::DoSwitchWeapon()
{
	DoCycleWeapon(1);
}

void AShooterCharacter::DoReload()
{
	if (IsTraversing())
	{
		return;
	}

	// no reload during the main part of a slide; after it, the reload ends the slide
	if (IsSliding())
	{
		if (!IsSlideActionUnlocked())
		{
			return;
		}

		GetShooterMovement()->StopSlide(false);
	}

	if (CanUseWeapon() && IsValid(CurrentWeapon))
	{
		// reloading ends the sprint. The sprint key has to be pressed again, which would interrupt the reload
		if (CurrentWeapon->StartReload())
		{
			InterruptSprint(true);
		}
	}
}

void AShooterCharacter::DoInspect()
{
	if (WeaponFeelComponent && CanUseWeapon() && IsValid(CurrentWeapon) && !IsTraversing() && !IsSliding() && !CurrentWeapon->IsFiring())
	{
		WeaponFeelComponent->StartInspect();
	}
}

bool AShooterCharacter::IsInspectingWeapon() const
{
	return WeaponFeelComponent && WeaponFeelComponent->IsInspecting();
}

bool AShooterCharacter::IsLoadingShells() const
{
	return IsValid(CurrentWeapon) && CurrentWeapon->IsReloading() && !CurrentWeapon->UsesArmsReloadAnimation();
}

bool AShooterCharacter::ReloadLeavesAim() const
{
	// Lot 24: a magazine changed leaves the eye too (sf.Weapon.AimReload 2)
	return IsLoadingShells() || (IsValid(CurrentWeapon) && CurrentWeapon->IsReloading() && ShooterCharacterPrivate::CVarAimReload.GetValueOnGameThread() >= 2);
}

void AShooterCharacter::DoStartAiming()
{
	bAimHeld = true;

	if (!CanUseWeapon() || IsTraversing())
	{
		return;
	}

	// Lot 24: no aiming while the shells go in one by one, or the magazine is changed: the aim comes after (UpdateWeaponView)
	if (ReloadLeavesAim())
	{
		bAimSuspendedForShells = true;
		return;
	}

	// no aim during the main part of a slide: it waits for it to end. After it, aiming ends the slide
	if (IsSliding())
	{
		if (!IsSlideActionUnlocked())
		{
			return;
		}

		GetShooterMovement()->StopSlide(false);
	}

	// no aiming while sprinting: aiming ends the sprint, which resumes when the aim is released if the key is still held
	InterruptSprint(false);

	if (AimComponent)
	{
		AimComponent->SetAiming(true);
	}

	if (IsValid(CurrentWeapon))
	{
		CurrentWeapon->SetAiming(true);
	}
}

void AShooterCharacter::DoStopAiming()
{
	bAimHeld = false;

	if (AimComponent)
	{
		AimComponent->SetAiming(false);
	}

	if (IsValid(CurrentWeapon))
	{
		CurrentWeapon->SetAiming(false);
	}
}

bool AShooterCharacter::IsAiming() const
{
	return AimComponent && AimComponent->IsAiming();
}

UShooterCharacterMovementComponent* AShooterCharacter::GetShooterMovement() const
{
	return Cast<UShooterCharacterMovementComponent>(GetCharacterMovement());
}

bool AShooterCharacter::IsSliding() const
{
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	return ShooterMovement && ShooterMovement->IsSliding();
}

void AShooterCharacter::DoSlide()
{
	// alive and in control. The movement checks the rest: sprinting, on the ground, fast enough, forward, cooldown
	if (!CanUseWeapon() || !Controller || IsTraversing())
	{
		return;
	}

	if (UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement())
	{
		ShooterMovement->RequestSlide();
	}
}

void AShooterCharacter::DoToggleCrouch()
{
	UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();

	if (!ShooterMovement || !CanUseWeapon() || IsTraversing() || ShooterMovement->IsSliding())
	{
		return;
	}

	const bool bCrouch = !ShooterMovement->WantsPlayerCrouch();

	// crouching ends the sprint (no sprint crouched)
	if (bCrouch)
	{
		InterruptSprint(false);
	}

	ShooterMovement->SetPlayerCrouch(bCrouch);
}

bool AShooterCharacter::IsPlayerCrouching() const
{
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	return ShooterMovement && ShooterMovement->IsCrouching() && !ShooterMovement->IsSliding();
}

bool AShooterCharacter::IsTraversing() const
{
	return TraversalComponent && TraversalComponent->IsTraversing();
}

bool AShooterCharacter::IsSpawnProtected() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() < SpawnProtectionEnd;
}

void AShooterCharacter::DoJumpStart()
{
	UShooterCharacterMovementComponent* CrouchMovement = GetShooterMovement();

	if (IsTraversing() || !CanUseWeapon())
	{
		return;
	}

	// Lot 17: crouched, the jump control stands up first (where there is room)
	if (CrouchMovement && CrouchMovement->WantsPlayerCrouch() && !CrouchMovement->IsSliding())
	{
		CrouchMovement->SetPlayerCrouch(false);
		return;
	}

	// Lot 17: an obstacle within reach in front: vault, mantle or climb instead of a jump
	if (TraversalComponent && !(CrouchMovement && CrouchMovement->IsSliding()) && TraversalComponent->TryTraverse())
	{
		bFirePending = false;
		GetWorld()->GetTimerManager().ClearTimer(SprintToFireTimer);
		InterruptSprint(false);

		if (IsValid(CurrentWeapon))
		{
			if (CurrentWeapon->IsReloading())
			{
				CurrentWeapon->CancelReload();
			}

			CurrentWeapon->StopFiring();
			CurrentWeapon->SetAiming(false);
		}

		if (AimComponent)
		{
			AimComponent->SetAiming(false);
		}

		return;
	}

	// a jump ends the slide, standing up at once where there is room. Under a low ceiling: no room, no jump
	if (UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement(); ShooterMovement && ShooterMovement->IsSliding())
	{
		ShooterMovement->StopSlide(true);

		if (bIsCrouched)
		{
			return;
		}
	}

	Super::DoJumpStart();
}

bool AShooterCharacter::IsSlideActionUnlocked() const
{
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	return !ShooterMovement || ShooterMovement->GetSlideTime() >= SlideActionLockTime;
}

float AShooterCharacter::GetCeilingViewDrop() const
{
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	const UCameraComponent* Camera = GetFirstPersonCameraComponent();
	const UCapsuleComponent* Capsule = GetCapsuleComponent();

	if (!ShooterMovement || !Camera || !Capsule || !(ShooterMovement->IsSliding() || ShooterMovement->IsCrouching()))
	{
		return 0.0f;
	}

	// heights from the feet: the eye without the drop, the top of the lowered capsule
	const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	const FVector Feet = GetActorLocation() - FVector(0.0f, 0.0f, HalfHeight);
	const FVector CameraLocation = Camera->GetComponentLocation();
	const float EyeHeight = static_cast<float>(CameraLocation.Z - Feet.Z) + ViewDrop;
	const float Top = HalfHeight * 2.0f;
	const float MinEyeHeight = Top - 8.0f;

	if (EyeHeight <= MinEyeHeight)
	{
		return 0.0f;
	}

	// the probes start where the camera is (the head is ahead of the capsule's axis) and go ahead in the direction of the
	// movement, as far as the camera travels in the time the view takes to go all the way down at its speed. A ceiling
	// ahead asks for its drop minus what the view can still do before getting there: the view goes down at its usual speed
	// and is down when the camera goes under, at any speed (Lot 10: a fixed 60 cm look ahead let the camera into a low
	// ceiling at the start of a slide)
	const FVector Velocity2D(GetVelocity().X, GetVelocity().Y, 0.0f);
	const float Speed = static_cast<float>(Velocity2D.Size());
	const FVector Direction = Velocity2D.GetSafeNormal();
	const float MaxDrop = EyeHeight - MinEyeHeight;
	const float DownSpeed = FMath::Max(ViewDropSpeedDown, 10.0f);
	const float LookAhead = FMath::Min(Speed * MaxDrop / DownSpeed, 300.0f);
	const int32 NumProbes = 1 + FMath::CeilToInt(LookAhead / 25.0f);
	const float Spacing = NumProbes > 1 ? LookAhead / (NumProbes - 1) : 0.0f;
	const FVector Base(CameraLocation.X, CameraLocation.Y, Feet.Z);

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterCeiling), false, this);
	const FCollisionShape Probe = FCollisionShape::MakeSphere(10.0f);
	float Drop = 0.0f;

	for (int32 Index = 0; Index < NumProbes; ++Index)
	{
		const float Distance = Spacing * Index;
		const FVector Point = Base + Direction * Distance;
		const FVector Start = Point + FVector(0.0f, 0.0f, Top);
		const FVector End = Point + FVector(0.0f, 0.0f, EyeHeight + CeilingClearance);
		FHitResult Hit;

		// a wall ahead starts inside the probe: not a ceiling
		if (GetWorld()->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_Camera, Probe, Params) && !Hit.bStartPenetrating)
		{
			const float Allowed = static_cast<float>(Hit.Location.Z - Feet.Z) - CeilingClearance;
			// the edge of the ceiling can be up to one probe spacing nearer than the probe that found it
			const float TimeLeft = Speed > 1.0f ? FMath::Max(Distance - Spacing, 0.0f) / Speed : 0.0f;

			// a margin of 20 % on the view's speed: down a little before
			Drop = FMath::Max(Drop, (EyeHeight - Allowed) - TimeLeft * DownSpeed * 0.8f);
		}
	}

	return FMath::Clamp(Drop, 0.0f, MaxDrop);
}

void AShooterCharacter::UpdateSlide(float DeltaSeconds)
{
	UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();

	if (!ShooterMovement)
	{
		return;
	}

	UStrikeForceFootstepComponent* Footsteps = FindComponentByClass<UStrikeForceFootstepComponent>();

	// an action held from the start of the slide: once its main part is over, it ends the slide and takes effect below
	if (ShooterMovement->IsSliding() && IsSlideActionUnlocked() && (bFireHeld || bAimHeld))
	{
		ShooterMovement->StopSlide(false);
	}

	const bool bSliding = ShooterMovement->IsSliding();

	if (bSliding && !bWasSliding)
	{
		// the slide takes over from the sprint: the reload is interrupted (the ammo only moves at the end of a reload,
		// nothing is lost), the shot and the aim stop, a shot waiting for the end of the sprint is dropped
		bWasSprinting = false;
		bFirePending = false;
		bStopFiringAfterPendingShot = false;
		GetWorld()->GetTimerManager().ClearTimer(SprintToFireTimer);

		if (IsValid(CurrentWeapon))
		{
			if (CurrentWeapon->IsReloading())
			{
				CurrentWeapon->CancelReload();
			}

			CurrentWeapon->StopFiring();
			CurrentWeapon->SetAiming(false);
		}

		if (AimComponent)
		{
			AimComponent->SetAiming(false);
		}

		if (Footsteps)
		{
			Footsteps->PlaySlideStart();
		}
	}
	else if (!bSliding && bWasSliding)
	{
		if (Footsteps)
		{
			Footsteps->StopSlideSound();
		}

		// the controls held during the slide take effect now
		if (bAimHeld && CanUseWeapon())
		{
			DoStartAiming();
		}

		if (bFireHeld && CanUseWeapon())
		{
			DoStartFiring();
		}
	}

	bWasSliding = bSliding;

	// view drop: the slide's, eased by the slide blend, or more under a ceiling. That part goes down quickly so the camera
	// never enters the ceiling, and back up slowly
	if (!IsLocallyControlled())
	{
		ViewDrop = CeilingViewDrop = 0.0f;
		return;
	}

	const float CeilingTarget = GetCeilingViewDrop();
	CeilingViewDrop = FMath::FInterpConstantTo(CeilingViewDrop, CeilingTarget, DeltaSeconds, CeilingTarget > CeilingViewDrop ? ViewDropSpeedDown : ViewDropSpeedUp);

	const float SlideWeight = ShooterCharacterPrivate::SmoothBlend(ShooterMovement->GetSlideAlpha());

	// Lot 17: the crouch lowers the view as well (the camera follows the head of the arms mesh, not the capsule)
	const bool bCrouchedView = ShooterMovement->IsCrouching() && !ShooterMovement->IsSliding();
	CrouchViewAlpha = FMath::FInterpConstantTo(CrouchViewAlpha, bCrouchedView ? 1.0f : 0.0f, DeltaSeconds, bCrouchedView ? 5.5f : 4.0f);

	ViewDrop = FMath::Max3(SlideCameraDrop * SlideWeight, CrouchCameraDrop * ShooterCharacterPrivate::SmoothBlend(CrouchViewAlpha), CeilingViewDrop);
}

bool AShooterCharacter::IsSprinting() const
{
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	return ShooterMovement && ShooterMovement->IsSprinting();
}

float AShooterCharacter::GetSprintAlpha() const
{
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	return ShooterMovement ? ShooterMovement->GetSprintAlpha() : 0.0f;
}

void AShooterCharacter::DoStartSprint()
{
	bSprintHeld = true;

	// a new press always counts, even after a reload ended the previous sprint
	bSprintBlockedUntilPressed = false;

	// Lot 17: no sprint crouched: the sprint stands the player up (where there is room)
	if (UShooterCharacterMovementComponent* CrouchMovement = GetShooterMovement(); CrouchMovement && CrouchMovement->WantsPlayerCrouch())
	{
		CrouchMovement->SetPlayerCrouch(false);
	}
}

void AShooterCharacter::DoStopSprint()
{
	bSprintHeld = false;
}

void AShooterCharacter::DoToggleSprint()
{
	if (bSprintLatched)
	{
		bSprintLatched = false;
		return;
	}

	bSprintLatched = true;
	bSprintLatchStarted = false;
	SprintLatchTime = GetWorld()->GetTimeSeconds();
	bSprintBlockedUntilPressed = false;
}

bool AShooterCharacter::CanSprint() const
{
	if (!CanUseWeapon() || !Controller || IsAiming() || bFirePending || IsSliding() || IsTraversing())
	{
		return false;
	}

	// no sprint while the trigger is held, nor right after a shot
	if (IsValid(CurrentWeapon) && CurrentWeapon->IsFiring())
	{
		return false;
	}

	// Lot 11: nor while a bolt is worked, nor while the weapon is being put away
	if (IsValid(CurrentWeapon) && (CurrentWeapon->NeedsCycle() || CurrentWeapon->IsHolstering()))
	{
		return false;
	}

	return (GetWorld()->GetTimeSeconds() - LastShotTime) >= SprintAfterFireDelay;
}

void AShooterCharacter::UpdateSprint()
{
	UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();

	if (!ShooterMovement)
	{
		return;
	}

	const bool bRequested = (bSprintHeld && !bSprintBlockedUntilPressed) || bSprintLatched;
	ShooterMovement->SetWantsToSprint(bRequested && CanSprint());

	const bool bSprinting = ShooterMovement->IsSprinting();

	// a new sprint interrupts the reload in progress. The ammo only moves at the end of a reload: nothing is lost
	if (bSprinting && !bWasSprinting && IsValid(CurrentWeapon) && CurrentWeapon->IsReloading())
	{
		CurrentWeapon->CancelReload();
	}

	// the gamepad sprint lasts until the character stops sprinting
	if (bSprintLatched)
	{
		if (bSprinting)
		{
			bSprintLatchStarted = true;
		}
		else if (bSprintLatchStarted || (GetWorld()->GetTimeSeconds() - SprintLatchTime) > 0.5)
		{
			bSprintLatched = false;
		}
	}

	bWasSprinting = bSprinting;
}

void AShooterCharacter::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);

	// the velocity is still the falling one here
	const float FallSpeed = -static_cast<float>(GetVelocity().Z);
	const float Strength = FMath::Clamp((FallSpeed - LandingMinSpeed) / FMath::Max(LandingFullSpeed - LandingMinSpeed, 1.0f), 0.0f, 1.0f);

	if (Strength > 0.0f && IsLocallyControlled())
	{
		// a push down: the spring goes to about -Strength, then comes back with a hint of rebound
		LandingDipVelocity -= Strength * ShooterCharacterPrivate::LandingDipImpulse;
	}
}

void AShooterCharacter::UpdateSprintCamera(float DeltaSeconds)
{
	UCameraComponent* Camera = GetFirstPersonCameraComponent();

	if (!Camera)
	{
		return;
	}

	// Lot 22: the view goes with the body over an obstacle: it dips to the ledge and leans on the hand that takes it,
	// and the feet coming down behind it push the view down like a landing
	float TraversalPitch = 0.0f;
	float TraversalRoll = 0.0f;
	const bool bTraversingNow = TraversalComponent && TraversalComponent->IsTraversing();

	if (IsLocallyControlled())
	{
		if (bTraversingNow)
		{
			const float Arc = FMath::Sin(FMath::Clamp(TraversalComponent->GetProgress(), 0.0f, 1.0f) * UE_PI);
			const bool bVault = TraversalComponent->GetCurrentTraversal() == EShooterTraversal::Vault;
			TraversalPitch = -(bVault ? 6.0f : 10.0f) * Arc;
			TraversalRoll = -(bVault ? 4.5f : 2.0f) * Arc;
		}
		else if (bWasTraversing)
		{
			LandingDipVelocity -= 0.6f * ShooterCharacterPrivate::LandingDipImpulse;
		}
	}

	bWasTraversing = bTraversingNow;

	// landing spring, in small steps to stay stable
	float Remaining = FMath::Min(DeltaSeconds, 0.1f);

	while (Remaining > 0.0f)
	{
		const float Step = FMath::Min(Remaining, 1.0f / 120.0f);
		Remaining -= Step;

		LandingDipVelocity += (-ShooterCharacterPrivate::LandingDipStiffness * LandingDip - ShooterCharacterPrivate::LandingDipDamping * LandingDipVelocity) * Step;
		LandingDip += LandingDipVelocity * Step;

		// Lot 20: view punch of the shots
		ShotPunchVelocity += (-ShooterCharacterPrivate::ShotPunchStiffness * ShotPunch - ShooterCharacterPrivate::ShotPunchDamping * ShotPunchVelocity) * Step;
		ShotPunch += ShotPunchVelocity * Step;
	}

	const bool bPunchMotion = ShotPunch.SizeSquared() > 1.0e-6f || ShotPunchVelocity.SizeSquared() > 1.0e-4f;

	if (!bPunchMotion)
	{
		ShotPunch = ShotPunchVelocity = FVector2D::ZeroVector;
	}

	// the widening is given for a 90 degree view: in proportion on a zoomed one (aim, scope)
	const float PunchFieldOfView = static_cast<float>(ShotPunch.Y) * Camera->FieldOfView / 90.0f;

	const bool bLandingMotion = bPunchMotion || bTraversingNow || FMath::Abs(LandingDip) > 0.001f || FMath::Abs(LandingDipVelocity) > 0.01f;

	if (!bLandingMotion)
	{
		LandingDip = LandingDipVelocity = 0.0f;
	}

	// steady in aim down sights: half the landing motion
	const float AimDamping = AimComponent ? FMath::Lerp(1.0f, 0.5f, AimComponent->GetAimAlpha()) : 1.0f;
	const FVector LandingLocation(0.0f, 0.0f, LandingDip * LandingCameraDrop * AimDamping);
	const FRotator LandingRotation(LandingDip * LandingCameraPitch * AimDamping + TraversalPitch, 0.0f, static_cast<float>(ShotPunch.X) + TraversalRoll);

	const float Weight = IsLocallyControlled() ? ShooterCharacterPrivate::SmoothBlend(GetSprintAlpha()) : 0.0f;
	const UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement();
	const float SlideWeight = (IsLocallyControlled() && ShooterMovement) ? ShooterCharacterPrivate::SmoothBlend(ShooterMovement->GetSlideAlpha()) : 0.0f;

	if (Weight <= KINDA_SMALL_NUMBER && SlideWeight <= KINDA_SMALL_NUMBER)
	{
		SprintCameraPhase = 0.0f;

		if (bLandingMotion && IsLocallyControlled())
		{
			Camera->ClearAdditiveOffset();
			Camera->AddAdditiveOffset(FTransform(LandingRotation, LandingLocation), PunchFieldOfView);
			bSprintCameraOffsetApplied = true;
		}
		else if (bSprintCameraOffsetApplied)
		{
			Camera->ClearAdditiveOffset();
			bSprintCameraOffsetApplied = false;
		}

		return;
	}

	// steps follow the ground speed. None while sliding: the feet don't step
	const float SprintSpeed = ShooterMovement ? FMath::Max(ShooterMovement->GetSprintSpeed(), 1.0f) : 875.0f;
	const bool bStepping = ShooterMovement && ShooterMovement->IsMovingOnGround() && !ShooterMovement->IsSliding();
	const float SpeedRatio = bStepping ? FMath::Clamp(static_cast<float>(GetVelocity().Size2D()) / SprintSpeed, 0.0f, 1.0f) : 0.0f;

	// one phase cycle is two steps, in time with the step cycle of the arms: the camera is lowest at each foot plant.
	// Without the arms animation, at the step cadence of the footstep component
	if (const UShooterFPArmsAnimInstance* Arms = Cast<UShooterFPArmsAnimInstance>(GetFirstPersonMesh()->GetPostProcessInstance()))
	{
		SprintCameraPhase = FMath::Fmod(Arms->GetStepPhase() * UE_PI, UE_TWO_PI);
	}
	else if (const UStrikeForceFootstepComponent* Footsteps = FindComponentByClass<UStrikeForceFootstepComponent>())
	{
		SprintCameraPhase = FMath::Fmod(SprintCameraPhase + DeltaSeconds * UE_PI * Footsteps->GetStepRate(static_cast<float>(GetVelocity().Size2D())), UE_TWO_PI);
	}

	const float StepWeight = Weight * SpeedRatio;
	const float Side = FMath::Sin(SprintCameraPhase);
	const float Bounce = FMath::Cos(SprintCameraPhase * 2.0f);

	// camera space: X forward, Y right, Z up. Subtle: the view must stay readable while running
	const FVector Location = FVector(0.0f, Side * SprintCameraBobHorizontal * StepWeight, -Bounce * SprintCameraBobVertical * StepWeight) + LandingLocation;

	// slide: a slight lean to the left. Its drop goes through the arms animation, so the weapon goes down with the view
	const FRotator Rotation = FRotator(Bounce * SprintCameraRoll * 0.4f * StepWeight, 0.0f, Side * SprintCameraRoll * StepWeight - SlideCameraRoll * SlideWeight) + LandingRotation;

	// the sprint's wider view is kept through the slide, which widens it a little more
	const float FieldOfViewBoost = SprintFieldOfViewBoost * FMath::Max(Weight, SlideWeight) + SlideFieldOfViewBoost * SlideWeight + PunchFieldOfView;

	Camera->ClearAdditiveOffset();
	Camera->AddAdditiveOffset(FTransform(Rotation, Location), FieldOfViewBoost);
	bSprintCameraOffsetApplied = true;
}

void AShooterCharacter::InterruptSprint(bool bRequirePressAgain)
{
	bSprintLatched = false;

	if (bRequirePressAgain && bSprintHeld)
	{
		bSprintBlockedUntilPressed = true;
	}

	// out of the sprint right away. The pose and the speed blend out over the movement's blend out time
	if (UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement())
	{
		ShooterMovement->StopSprinting();
	}

	bWasSprinting = false;
}

void AShooterCharacter::ResetSprint()
{
	bSprintHeld = false;
	bSprintLatched = false;
	bSprintBlockedUntilPressed = false;
	bWasSprinting = false;

	bFirePending = false;
	bStopFiringAfterPendingShot = false;

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(SprintToFireTimer);
	}

	if (UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement())
	{
		ShooterMovement->ResetSprint();
	}

	if (bSprintCameraOffsetApplied && GetFirstPersonCameraComponent())
	{
		GetFirstPersonCameraComponent()->ClearAdditiveOffset();
	}

	bSprintCameraOffsetApplied = false;
	SprintCameraPhase = 0.0f;

	// the slide too: physics, sound, view
	if (UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement())
	{
		ShooterMovement->ResetSlide();
	}

	if (UStrikeForceFootstepComponent* Footsteps = FindComponentByClass<UStrikeForceFootstepComponent>())
	{
		Footsteps->StopSlideSound();
	}

	bWasSliding = false;
	ViewDrop = 0.0f;
	CeilingViewDrop = 0.0f;
}

void AShooterCharacter::ReleaseHeldInputs()
{
	// a pending shot from the sprint is dropped
	bFirePending = false;
	bStopFiringAfterPendingShot = false;
	GetWorld()->GetTimerManager().ClearTimer(SprintToFireTimer);

	DoStopFiring();
	DoStopAiming();

	bSprintHeld = false;
	bSprintLatched = false;
	bFireHeld = false;
	bAimHeld = false;
}

void AShooterCharacter::DoEquipWeaponSlot(int32 SlotIndex)
{
	if (OwnedWeapons.IsValidIndex(SlotIndex))
	{
		EquipWeapon(OwnedWeapons[SlotIndex]);
	}
}

void AShooterCharacter::DoCycleWeapon(int32 Direction)
{
	// ensure we have at least two weapons to switch between
	if (OwnedWeapons.Num() < 2 || Direction == 0)
	{
		return;
	}

	// find the next weapon in the given direction, looping around the inventory. While a weapon is being put away, from
	// the one waiting to come up
	AShooterWeapon* FromWeapon = IsValid(PendingWeapon) ? PendingWeapon.Get() : CurrentWeapon.Get();
	const int32 CurrentIndex = FMath::Max(0, OwnedWeapons.Find(FromWeapon));
	const int32 NextIndex = (CurrentIndex + (Direction > 0 ? 1 : -1) + OwnedWeapons.Num()) % OwnedWeapons.Num();

	EquipWeapon(OwnedWeapons[NextIndex]);
}

void AShooterCharacter::EquipWeapon(AShooterWeapon* Weapon)
{
	// nothing to switch to, or dead. Lot 17: not with both hands on an obstacle
	if (!IsValid(Weapon) || !CanUseWeapon() || IsTraversing())
	{
		return;
	}

	// Lot 11: a weapon is being put away. The choice can change until it is down; the current weapon chosen again comes
	// back up at the end
	if (IsValid(CurrentWeapon) && CurrentWeapon->IsHolstering())
	{
		PendingWeapon = Weapon;
		return;
	}

	// no switching to the same weapon
	if (Weapon == CurrentWeapon)
	{
		return;
	}

	// Lot 11: put the current weapon away first if it takes time. Its reload is cancelled without losing ammo
	if (IsValid(CurrentWeapon) && CurrentWeapon->GetHolsterTime() > 0.0f && !CurrentWeapon->IsHidden())
	{
		PendingWeapon = Weapon;
		CurrentWeapon->StartHolster();
		GetWorld()->GetTimerManager().SetTimer(HolsterTimer, this, &AShooterCharacter::FinishHolster, CurrentWeapon->GetHolsterTime(), false);
		return;
	}

	SwitchToWeapon(Weapon);
}

void AShooterCharacter::SwitchToWeapon(AShooterWeapon* Weapon)
{
	// holster the current weapon. Its reload is cancelled without losing ammo
	if (IsValid(CurrentWeapon))
	{
		CurrentWeapon->DeactivateWeapon();
	}

	// bring up the new weapon. It is ready to fire after its equip time
	CurrentWeapon = Weapon;
	CurrentWeapon->ActivateWeapon();
}

void AShooterCharacter::FinishHolster()
{
	AShooterWeapon* NextWeapon = PendingWeapon;
	PendingWeapon = nullptr;

	if (!IsValid(NextWeapon) || !CanUseWeapon())
	{
		return;
	}

	// the same weapon chosen again: it comes back up
	if (NextWeapon == CurrentWeapon)
	{
		CurrentWeapon->DeactivateWeapon();
		CurrentWeapon->ActivateWeapon();
		return;
	}

	SwitchToWeapon(NextWeapon);
}

bool AShooterCharacter::DoAdjustAimZoom(int32 Direction)
{
	if (!IsAiming() || !IsValid(CurrentWeapon) || !CurrentWeapon->HasAimZoomLevels())
	{
		return false;
	}

	// the zoom glides to the new level in UpdateWeaponView
	return CurrentWeapon->ChangeAimZoom(Direction);
}

void AShooterCharacter::OnNextWeaponInput()
{
	// wheel up while aiming with a scope: zoom in
	if (IsAiming() && IsValid(CurrentWeapon) && CurrentWeapon->HasAimZoomLevels())
	{
		DoAdjustAimZoom(1);
		return;
	}

	DoCycleWeapon(1);
}

void AShooterCharacter::OnPreviousWeaponInput()
{
	if (IsAiming() && IsValid(CurrentWeapon) && CurrentWeapon->HasAimZoomLevels())
	{
		DoAdjustAimZoom(-1);
		return;
	}

	DoCycleWeapon(-1);
}

void AShooterCharacter::UpdateWeaponView()
{
	// Lot 24: a shotgun loaded shell by shell leaves the eye: the aim (zoom and sight) lets go while the shells go in and
	// comes back after if the key is still held. Kept aimed, the zoom magnified the weapon turned to show its loading port
	// until it filled half the screen (films of the demo). A magazine changed does the same (ReloadLeavesAim)
	if (ReloadLeavesAim())
	{
		if (AimComponent && AimComponent->IsAiming())
		{
			AimComponent->SetAiming(false);
			CurrentWeapon->SetAiming(false);
			bAimSuspendedForShells = true;
		}
	}
	else if (bAimSuspendedForShells)
	{
		bAimSuspendedForShells = false;

		if (bAimHeld && CanUseWeapon() && !IsTraversing() && !IsSliding())
		{
			DoStartAiming();
		}
	}

	// zoom of the weapon: a new scope level, or the eye off the scope during a reload or a bolt cycle
	if (IsValid(CurrentWeapon) && AimComponent)
	{
		const float WeaponFieldOfView = CurrentWeapon->GetAimFieldOfView();

		if (!FMath::IsNearlyEqual(WeaponFieldOfView, AppliedWeaponAimFieldOfView))
		{
			AppliedWeaponAimFieldOfView = WeaponFieldOfView;
			AimComponent->SetWeaponAimFieldOfView(WeaponFieldOfView, true);
		}
	}

	// scope view: once the scope is at the eye, the HUD draws it and the arms and the weapon are hidden. Not while the
	// bolt is worked, the magazine changed or the weapon switched
	bool bScopeView = false;

	if (IsLocallyControlled() && IsValid(CurrentWeapon) && CurrentWeapon->HasScopeOverlay() && CurrentWeapon->IsAiming() && AimComponent && !IsDead())
	{
		bScopeView = AimComponent->GetAimAlpha() >= ScopeViewAimAlpha && !CurrentWeapon->IsReloading() && !CurrentWeapon->IsCycling()
			&& !CurrentWeapon->IsEquipping() && !CurrentWeapon->IsHolstering() && !IsSliding();
	}

	if (bScopeView != bScopeViewActive)
	{
		bScopeViewActive = bScopeView;

		// the weapon meshes are attached to the arms and follow them
		GetFirstPersonMesh()->SetVisibility(!bScopeView, true);
		ApplyScopeViewBlend();
	}
}

void AShooterCharacter::SetScopeLensRadius(float Radius)
{
	if (!FMath::IsNearlyEqual(Radius, ScopeLensRadius))
	{
		ScopeLensRadius = Radius;

		if (ScopeViewInstance)
		{
			ScopeViewInstance->SetScalarParameterValue(TEXT("LensRadius"), ScopeLensRadius);
		}
	}
}

void AShooterCharacter::ApplyScopeViewBlend()
{
	UCameraComponent* Camera = GetFirstPersonCameraComponent();

	if (!Camera)
	{
		return;
	}

	// made on the first use by the local player, then kept in the blendables of the camera with a weight of 0 or 1
	if (!ScopeViewInstance && bScopeViewActive && !ScopeViewMaterial.IsNull())
	{
		if (UMaterialInterface* Material = ScopeViewMaterial.LoadSynchronous())
		{
			ScopeViewInstance = UMaterialInstanceDynamic::Create(Material, this);
			ScopeViewInstance->SetScalarParameterValue(TEXT("LensRadius"), ScopeLensRadius);
		}
	}

	if (ScopeViewInstance)
	{
		Camera->AddOrUpdateBlendable(ScopeViewInstance, bScopeViewActive ? 1.0f : 0.0f);
	}
}

AShooterWeapon* AShooterCharacter::SpawnWeapon(TSubclassOf<AShooterWeapon> WeaponClass)
{
	if (!WeaponClass)
	{
		return nullptr;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = this;
	SpawnParams.Instigator = this;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnParams.TransformScaleMethod = ESpawnActorScaleMethod::MultiplyWithRoot;

	AShooterWeapon* SpawnedWeapon = GetWorld()->SpawnActor<AShooterWeapon>(WeaponClass, GetActorTransform(), SpawnParams);

	if (SpawnedWeapon)
	{
		// holstered until equipped
		SpawnedWeapon->SetActorHiddenInGame(true);
		OwnedWeapons.Add(SpawnedWeapon);
	}

	return SpawnedWeapon;
}

void AShooterCharacter::AttachWeaponMeshes(AShooterWeapon* Weapon)
{
	const FAttachmentTransformRules AttachmentRule(EAttachmentRule::SnapToTarget, false);

	// attach the weapon actor
	Weapon->AttachToActor(this, AttachmentRule);

	// attach the weapon meshes. Lot 11: a weapon can ask for its own bone or socket and offset, e.g. the hand that carries
	// it in its first person animations
	const FName FirstPersonSocket = Weapon->GetFirstPersonAttachSocket().IsNone() ? FirstPersonWeaponSocket : Weapon->GetFirstPersonAttachSocket();
	const FName ThirdPersonSocket = Weapon->GetThirdPersonAttachSocket().IsNone() ? ThirdPersonWeaponSocket : Weapon->GetThirdPersonAttachSocket();

	Weapon->GetFirstPersonMesh()->AttachToComponent(GetFirstPersonMesh(), AttachmentRule, FirstPersonSocket);
	Weapon->GetFirstPersonMesh()->SetRelativeTransform(Weapon->GetFirstPersonAttachOffset());

	Weapon->GetThirdPersonMesh()->AttachToComponent(GetMesh(), AttachmentRule, ThirdPersonSocket);
	Weapon->GetThirdPersonMesh()->SetRelativeTransform(Weapon->GetThirdPersonAttachOffset());

}

void AShooterCharacter::PlayFiringMontage(UAnimMontage* Montage)
{
	// weapon kick, reload or equip animation on the first person arms
	if (!Montage)
	{
		return;
	}

	if (UAnimInstance* AnimInstance = GetFirstPersonMesh()->GetAnimInstance())
	{
		AnimInstance->Montage_Play(Montage);
	}
}

void AShooterCharacter::AddWeaponRecoil(float PitchDegrees, float YawDegrees)
{
	if (AimComponent)
	{
		AimComponent->AddRecoil(PitchDegrees, YawDegrees);
	}
}

bool AShooterCharacter::CanUseWeapon() const
{
	return CurrentHP > 0.0f;
}

void AShooterCharacter::UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize)
{
	OnBulletCountUpdated.Broadcast(MagazineSize, CurrentAmmo);
}

FVector AShooterCharacter::GetWeaponTargetLocation()
{
	// trace ahead from the camera viewpoint, as far as the weapon can shoot
	FHitResult OutHit;

	const float AimDistance = IsValid(CurrentWeapon) ? CurrentWeapon->GetMaxRange() : MaxAimDistance;

	const FVector Start = GetFirstPersonCameraComponent()->GetComponentLocation();
	const FVector End = Start + (GetFirstPersonCameraComponent()->GetForwardVector() * AimDistance);

	FCollisionQueryParams QueryParams;
	QueryParams.AddIgnoredActor(this);

	GetWorld()->LineTraceSingleByChannel(OutHit, Start, End, ECC_Visibility, QueryParams);

	// return either the impact point or the trace end
	return OutHit.bBlockingHit ? OutHit.ImpactPoint : OutHit.TraceEnd;
}

bool AShooterCharacter::TakeDroppedAmmo()
{
	bool bTaken = false;

	for (AShooterWeapon* Weapon : OwnedWeapons)
	{
		// the sound once, from the weapon in hand
		bTaken |= IsValid(Weapon) && Weapon->TakeDroppedAmmo(Weapon == CurrentWeapon);
	}

	DroppedAmmoTaken += bTaken ? 1 : 0;
	return bTaken;
}

void AShooterCharacter::AddWeaponClass(const TSubclassOf<AShooterWeapon>& WeaponClass)
{
	// already owned: the pickup refills its ammo
	if (AShooterWeapon* OwnedWeapon = FindWeaponOfType(WeaponClass))
	{
		OwnedWeapon->RefillAmmo();
		return;
	}

	// Lot 16: a class carries its two weapons only: another weapon on the ground resupplies them instead
	if (bClassLoadout)
	{
		for (AShooterWeapon* Weapon : OwnedWeapons)
		{
			if (IsValid(Weapon))
			{
				Weapon->RefillAmmo();
			}
		}
		return;
	}

	// new weapon: add it to the inventory and switch to it
	if (AShooterWeapon* AddedWeapon = SpawnWeapon(WeaponClass))
	{
		EquipWeapon(AddedWeapon);
	}
}

void AShooterCharacter::OnWeaponActivated(AShooterWeapon* Weapon)
{
	// update the bullet counter
	OnBulletCountUpdated.Broadcast(Weapon->GetMagazineSize(), Weapon->GetBulletCount());

	// set the character mesh AnimInstances.
	// Lot 20: the arms wait for the controller. The first weapon comes up in BeginPlay, before the possession, and the
	// arms Anim Blueprints read the controller on their first update: two "Accessed None" warnings at every spawn.
	// NotifyControllerChanged gives them their class a moment later, in the same frame
	if (GetController())
	{
		GetFirstPersonMesh()->SetAnimInstanceClass(Weapon->GetFirstPersonAnimInstanceClass());
		bArmsAnimClassPending = false;
		HideFirstPersonHead();
	}
	else
	{
		bArmsAnimClassPending = true;
	}

	GetMesh()->SetAnimInstanceClass(Weapon->GetThirdPersonAnimInstanceClass());

	// keep aiming down sights across weapon switches, with the zoom of the new weapon
	Weapon->SetAiming(IsAiming());

	if (AimComponent)
	{
		AppliedWeaponAimFieldOfView = Weapon->GetAimFieldOfView();
		AimComponent->SetWeaponAimFieldOfView(AppliedWeaponAimFieldOfView);
		AimComponent->SetWeaponAimTransitionTime(Weapon->GetFeelSettings().AimTransitionTime);
	}

	// Lot 24: a heavy weapon slows its holder
	if (UShooterCharacterMovementComponent* ShooterMovement = GetShooterMovement())
	{
		ShooterMovement->SetWeaponSpeedMultiplier(Weapon->GetMovementSpeedScale());
	}

	// Lot 11: the arms and the weapon are drawn with the field of view the weapon's animations were made for
	if (UCameraComponent* Camera = GetFirstPersonCameraComponent())
	{
		Camera->FirstPersonFieldOfView = (Weapon->GetFirstPersonFieldOfView() > 0.0f) ? Weapon->GetFirstPersonFieldOfView() : DefaultFirstPersonFieldOfView;
	}

	// the new weapon comes up while it is being equipped
	if (WeaponFeelComponent)
	{
		WeaponFeelComponent->SetWeapon(Weapon, Weapon->GetEquipTime());

		// with first person animations, the steps, breathing and sprint pose come from them instead of the procedural motion
		WeaponFeelComponent->SetLocomotionAnimated(FirstPersonArmsAnimClass && Weapon->GetFirstPersonAnimSet());
	}
}

void AShooterCharacter::OnWeaponDeactivated(AShooterWeapon* Weapon)
{
	Weapon->SetAiming(false);
}

void AShooterCharacter::OnSemiWeaponRefire()
{
	// unused: the player has to press the trigger again
}

void AShooterCharacter::PlayWeaponAnimation(UAnimSequenceBase* Animation, FName SlotName, float PlayRate)
{
	// reload or dry fire on the first person arms, in the slot of the arms Anim Blueprint
	if (!Animation)
	{
		return;
	}

	if (UAnimInstance* AnimInstance = GetFirstPersonMesh()->GetAnimInstance())
	{
		// Lot 24, cycle 33: started at once when aiming. Faded in from the aimed pose over 0.15 s, the blend of the two poses
		// turned the weapon hand up to 172 degrees from its hold for 2 to 5 frames: the sights stay on the eye, so the body
		// of the arms went around them, the sleeve over the sights and the left glove at the top of the screen (probes
		// C33_fine, reload of the machine gun begun aiming at the end of a burst; the black arm across the view in the R4
		// film at 178.9 s). The clip starts on the hold, so starting it at once does not jump. SF_RELOAD_AIMBLENDIN: the
		// fade in seconds at full aim (0.15 as before)
		static const float AimBlendIn = []()
		{
			const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_RELOAD_AIMBLENDIN"));
			return Value.IsEmpty() ? 0.0f : FMath::Max(0.0f, FCString::Atof(*Value));
		}();
		const float AimShare = AimComponent ? FMath::Clamp(AimComponent->GetAimAlpha(), 0.0f, 1.0f) : 0.0f;
		const float BlendIn = FMath::Lerp(0.15f, AimBlendIn, AimShare);
		UAnimMontage* Montage = AnimInstance->PlaySlotAnimationAsDynamicMontage(Animation, SlotName, BlendIn, 0.2f, FMath::Max(PlayRate, 0.01f));

		// these animations come from the third person mannequin: the feel component keeps the weapon in view
		if (WeaponFeelComponent)
		{
			WeaponFeelComponent->SetWeaponAnimation(Montage);
		}
	}
}

void AShooterCharacter::StopWeaponAnimation(FName SlotName)
{
	if (UAnimInstance* AnimInstance = GetFirstPersonMesh()->GetAnimInstance())
	{
		AnimInstance->StopSlotAnimation(0.15f, SlotName);
	}
}

void AShooterCharacter::OnWeaponFired(AShooterWeapon* Weapon)
{
	// the sprint can't resume right after a shot
	LastShotTime = GetWorld()->GetTimeSeconds();

	if (WeaponFeelComponent)
	{
		WeaponFeelComponent->AddFireKick(IsAiming());
	}

	// Lot 20: punch of the view. The view widens and rolls around its own axis: the center of the screen stays on the aim
	if (Weapon && IsLocallyControlled() && IsPlayerControlled())
	{
		const FShooterWeaponFeelSettings& Feel = Weapon->GetFeelSettings();
		const float Scale = (IsAiming() ? Feel.AimViewPunchMultiplier : 1.0f) * ShooterCharacterPrivate::ShotPunchImpulse;

		ShotPunchVelocity.X += (FMath::RandBool() ? 1.0f : -1.0f) * Feel.ViewPunchRoll * FMath::FRandRange(0.6f, 1.0f) * Scale;
		ShotPunchVelocity.Y += Feel.ViewPunchFieldOfView * Scale;

		// Lot 22: counted for the accuracy shown at the end of the match
		if (AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetController()))
		{
			ShooterPC->NotifyShotFired();
		}
	}
}

void AShooterCharacter::AddViewShake(float Strength)
{
	// the same spring as the punch of the shots: a roll one way or the other and a breath of the field of view
	ShotPunchVelocity.X += (FMath::RandBool() ? 1.0f : -1.0f) * Strength * 55.0f;
	ShotPunchVelocity.Y += Strength * 90.0f;
}

AShooterWeapon* AShooterCharacter::FindWeaponOfType(TSubclassOf<AShooterWeapon> WeaponClass) const
{
	// check each owned weapon
	for (AShooterWeapon* Weapon : OwnedWeapons)
	{
		if (IsValid(Weapon) && Weapon->IsA(WeaponClass))
		{
			return Weapon;
		}
	}

	// weapon not found
	return nullptr;

}

void AShooterCharacter::Die()
{
	// Lot 14: the bots shooting at this character look for another target
	AShooterAIController::ForgetEliminatedActor(this);

	// no weapon comes up any more
	GetWorld()->GetTimerManager().ClearTimer(HolsterTimer);
	PendingWeapon = nullptr;

	// Lot 17: no vault nor crouch left over
	if (TraversalComponent)
	{
		TraversalComponent->CancelTraversal();
	}

	if (UShooterCharacterMovementComponent* CrouchMovement = GetShooterMovement())
	{
		CrouchMovement->SetPlayerCrouch(false);
	}

	// deactivate the weapon. Cancels any reload
	if (IsValid(CurrentWeapon))
	{
		CurrentWeapon->DeactivateWeapon();
	}

	// the arms show again if the scope view was on
	if (bScopeViewActive)
	{
		bScopeViewActive = false;
		GetFirstPersonMesh()->SetVisibility(true, true);
		ApplyScopeViewBlend();
	}

	// stop aiming and drop the pending recoil
	if (AimComponent)
	{
		AimComponent->ResetAim();
	}

	// arms and camera back to their base transforms
	if (WeaponFeelComponent)
	{
		WeaponFeelComponent->ResetFeel();
	}

	// out of the sprint, field of view back to normal
	ResetSprint();

	// increment the team score
	if (AShooterGameMode* GM = Cast<AShooterGameMode>(GetWorld()->GetAuthGameMode()))
	{
		GM->IncrementTeamScore(TeamByte);
	}

	// stop character movement
	GetCharacterMovement()->StopMovementImmediately();

	// disable controls
	DisableInput(nullptr);

	// reset the bullet counter UI
	OnBulletCountUpdated.Broadcast(0, 0);

	// call the BP handler
	BP_OnDeath();

	// schedule character respawn
	GetWorld()->GetTimerManager().SetTimer(RespawnTimer, this, &AShooterCharacter::OnRespawn, RespawnTime, false);
}

void AShooterCharacter::OnRespawn()
{
	// destroy the character to force the PC to respawn
	Destroy();
}

UClass* AShooterCharacter::GetWeaponClassInSlot(int32 Slot) const
{
	return OwnedWeapons.IsValidIndex(Slot) && IsValid(OwnedWeapons[Slot]) ? OwnedWeapons[Slot]->GetClass() : nullptr;
}

float AShooterCharacter::GetRespawnTimeLeft() const
{
	return GetWorld() ? FMath::Max(0.0f, GetWorld()->GetTimerManager().GetTimerRemaining(RespawnTimer)) : 0.0f;
}

FString AShooterCharacter::DescribeInputMappings() const
{
	TMap<FString, TArray<FString>> Keys;

	for (const UInputMappingContext* Context : { WeaponMappingContext.Get(), PlayerKeysMappingContext.Get() })
	{
		if (!Context)
		{
			continue;
		}

		for (const FEnhancedActionKeyMapping& Mapping : Context->GetMappings())
		{
			if (Mapping.Action)
			{
				Keys.FindOrAdd(Mapping.Action->GetName()).AddUnique(Mapping.Key.GetFName().ToString());
			}
		}
	}

	FString Out;

	for (const TPair<FString, TArray<FString>>& Pair : Keys)
	{
		Out += (Out.IsEmpty() ? TEXT("") : TEXT(";")) + Pair.Key + TEXT("=") + FString::Join(Pair.Value, TEXT("|"));
	}

	return Out;
}
