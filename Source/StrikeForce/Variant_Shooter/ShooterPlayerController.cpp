// Copyright Epic Games, Inc. All Rights Reserved.


#include "Variant_Shooter/ShooterPlayerController.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "InputMappingContext.h"
#include "ShooterCharacter.h"
#include "ShooterGameMode.h"
#include "ShooterGameState.h"
#include "ShooterBulletCounterUI.h"
#include "ShooterMatchHUD.h"
#include "ShooterMatchIntroUI.h"
#include "ShooterMatchEndUI.h"
#include "ShooterWeaponHUD.h"
#include "ShooterClassSelectUI.h"
#include "ShooterWeapon.h"
#include "ShooterImpactFX.h"
#include "ShooterPauseMenuUI.h"
#include "ShooterScoreboardUI.h"
#include "StrikeForceUserSettings.h"
#include "StrikeForceAudioSubsystem.h"
#include "StrikeForceGameInstance.h"
#include "ShooterProgression.h"
#include "ShooterAirstrike.h"
#include "ShooterDrone.h"
#include "GameFramework/PlayerStart.h"
#include "EngineUtils.h"
#include "ShooterFlag.h"
#include "ShooterAutoPlayComponent.h"
#include "ShooterReplaySubsystem.h"
#include "StrikeForceAnnouncer.h"
#include "ShooterNPC.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "EnhancedInputComponent.h"
#include "InputAction.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "StrikeForce.h"
#include "Widgets/Input/SVirtualJoystick.h"

AShooterPlayerController::AShooterPlayerController()
{
	// default match UI, built in C++. Can be replaced by Blueprint subclasses
	MatchHUDClass = UShooterMatchHUD::StaticClass();
	MatchEndUIClass = UShooterMatchEndUI::StaticClass();
	WeaponHUDClass = UShooterWeaponHUD::StaticClass();
	PauseMenuUIClass = UShooterPauseMenuUI::StaticClass();
	ScoreboardUIClass = UShooterScoreboardUI::StaticClass();

	// main menu level, created in Lot 7
	MainMenuLevel = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/MainMenu.MainMenu")));

	// Lot 16: headshot confirmation sound (Sonniss metal ping, UI sound class)
	HeadshotSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/UI/Waves/SW_SF_UI_Headshot.SW_SF_UI_Headshot")));

	// Lot 20: hit and elimination sounds (synthesized, Tools/Audio/synth_lot20_gunfeel.py)
	HitSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/UI/Waves/SW_SF_UI_Hit.SW_SF_UI_Hit")));
	KillSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/UI/Waves/SW_SF_UI_Kill.SW_SF_UI_Kill")));

	// Lot 21: sound of a reward of a kill streak
	StreakSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Streaks/SW_SF_Streak_Ready.SW_SF_Streak_Ready")));
	FlagCapturedSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Objectives/SW_SF_Flag_Captured.SW_SF_Flag_Captured")));
	FlagLostSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Objectives/SW_SF_Flag_Lost.SW_SF_Flag_Lost")));
}

UShooterAutoPlayComponent* AShooterPlayerController::StartAutoPlay(const FString& Tag, float ShotInterval, bool bQuitAtEnd, float Skill, bool bIdle)
{
	if (!AutoPlay)
	{
		AutoPlay = NewObject<UShooterAutoPlayComponent>(this, TEXT("AutoPlay"));
		AutoPlay->RegisterComponent();
	}

	AutoPlay->SetSkill(Skill);
	AutoPlay->SetIdle(bIdle);
	AutoPlay->Start(Tag, ShotInterval, bQuitAtEnd);
	return AutoPlay;
}

void AShooterPlayerController::BeginPlay()
{
	Super::BeginPlay();

	// Lot 22: the automatic player, when the URL of the match asked for it
	if (const UStrikeForceGameInstance* AutoInstance = Cast<UStrikeForceGameInstance>(GetGameInstance()); AutoInstance && AutoInstance->bAutoPlay && IsLocalPlayerController())
	{
		// an endurance run: each match of the loop keeps its own journal
		const FString AutoTag = AutoInstance->AutoPlayMatchIndex > 0 ? FString::Printf(TEXT("%s_%d"), *AutoInstance->AutoPlayTag, AutoInstance->AutoPlayMatchIndex) : AutoInstance->AutoPlayTag;
		UShooterAutoPlayComponent* Started = StartAutoPlay(AutoTag, AutoInstance->AutoPlayShotInterval, AutoInstance->bAutoPlayQuit, AutoInstance->AutoPlaySkill, AutoInstance->bAutoPlayIdle);

		if (Started && !AutoInstance->AutoPlayProfile.IsEmpty())
		{
			Started->SetProfile(AutoInstance->AutoPlayProfile);
		}
	}

	// Lot 20: hit, elimination and headshot sounds ready before the first hit, impact materials before the first impact
	if (IsLocalPlayerController())
	{
		LoadedFeedbackAssets = { HitSound.LoadSynchronous(), KillSound.LoadSynchronous(), HeadshotSound.LoadSynchronous() };
		LoadedFeedbackAssets.Append(AShooterImpactFX::LoadMaterials());
	}

	// Lot 14: a match level opened without a match goes straight to the main menu: no HUD, nothing shown
	if (const AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>())
	{
		if (GM->IsRedirectingToMenu())
		{
			return;
		}
	}

	// only spawn touch controls on local player controllers
	if (IsLocalPlayerController())
	{
		// Lot 14: no menu music during a match (it fades out if it still plays after the loading)
		UStrikeForceAudioSubsystem::StopMenuMusic(this, 1.0f);

		// Lot 25: the words of each radio line on screen
		if (UStrikeForceAnnouncer* Announcer = UStrikeForceAnnouncer::Get(this))
		{
			Announcer->OnLineStarted.AddUObject(this, &AShooterPlayerController::HandleRadioLine);
		}

		if (SVirtualJoystick::ShouldDisplayTouchInterface())
		{
			// spawn the mobile controls widget
			MobileControlsWidget = CreateWidget<UUserWidget>(this, MobileControlsWidgetClass);

			if (MobileControlsWidget)
			{
				// add the controls to the player screen
				MobileControlsWidget->AddToPlayerScreen(0);

			} else {

				UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn mobile controls widget."));

			}
		}

		// create the weapon HUD: ammo, reload, crosshair and hit marker. Lot 11: added first, so it is drawn under the other
		// widgets of the same layer and the scope of a sniper rifle doesn't cover the health and the score (a negative
		// Z-order had no effect in the tests). Its crosshair, hit marker and ammo panel overlap none of them
		WeaponHUD = CreateWidget<UShooterWeaponHUD>(this, WeaponHUDClass);

		if (WeaponHUD)
		{
			WeaponHUD->AddToPlayerScreen(0);

		} else {

			UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn weapon HUD widget."));

		}

		// create the bullet counter widget of the template, only if asked (Lot 13: the weapon HUD shows health and ammo)
		if (bShowTemplateBulletCounter && BulletCounterUIClass)
		{
			BulletCounterUI = CreateWidget<UShooterBulletCounterUI>(this, BulletCounterUIClass);

			if (BulletCounterUI)
			{
				BulletCounterUI->AddToPlayerScreen(0);

			} else {

				UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn bullet counter widget."));

			}
		}

		// create the match HUD: scores and remaining time
		MatchHUD = CreateWidget<UShooterMatchHUD>(this, MatchHUDClass);

		// Lot 21: the sounds of the streaks and of the objectives are loaded now and kept, not when they first play
		for (const TCHAR* Path : { TEXT("/Game/Audio/Streaks/SW_SF_Airstrike_Approach.SW_SF_Airstrike_Approach"), TEXT("/Game/Audio/Streaks/SW_SF_Explosion.SW_SF_Explosion") })
		{
			PreloadedSounds.Add(LoadObject<USoundBase>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
		}

		for (const TSoftObjectPtr<USoundBase>& Sound : { StreakSound, FlagCapturedSound, FlagLostSound })
		{
			PreloadedSounds.Add(Sound.LoadSynchronous());
		}

		// Lot 21: the experience earned in the match shows on the HUD
		if (UShooterProgression* Progression = UShooterProgression::Get(this))
		{
			Progression->OnXPAwarded.AddUObject(this, &AShooterPlayerController::HandleXPAwarded);
		}

		if (MatchHUD)
		{
			MatchHUD->AddToPlayerScreen(0);

			// Lot 22: a match launched from the menu opens on its title (the quick matches of the tests start at once)
			const UStrikeForceGameInstance* IntroInstance = UStrikeForceGameInstance::Get(this);

			if (IntroInstance && IntroInstance->IsMatchRequested())
			{
				ShowMatchIntro();
			}

		} else {

			UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn match HUD widget."));

		}

	}
}

void AShooterPlayerController::ShowMatchIntro()
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);

	if (!GameInstance || !IsLocalPlayerController())
	{
		return;
	}

	if (UShooterMatchIntroUI* Old = MatchIntro.Get())
	{
		Old->RemoveFromParent();
	}

	UShooterMatchIntroUI* Intro = CreateWidget<UShooterMatchIntroUI>(this, UShooterMatchIntroUI::StaticClass());

	if (!Intro)
	{
		return;
	}

	const FShooterMatchSettings& Settings = GameInstance->GetMatchSettings();
	const FShooterMapInfo* Map = GameInstance->FindMap(Settings.MapId);

	// the rules: the mode and what ends the match
	FText Rules = UStrikeForceGameInstance::GetModeName(Settings.Mode).ToUpper();

	if (Settings.bUseScoreLimit)
	{
		Rules = FText::Format(NSLOCTEXT("ShooterMatchIntro", "RulesScore", "{0}  ·  OBJECTIF {1}"), Rules, FText::AsNumber(Settings.ScoreLimit));
	}
	else
	{
		Rules = FText::Format(NSLOCTEXT("ShooterMatchIntro", "RulesTime", "{0}  ·  {1} MIN"), Rules, FText::AsNumber(Settings.TimeLimitMinutes));
	}

	int32 Allies = 0;
	int32 Enemies = 0;
	Settings.GetTeamSizes(Allies, Enemies);
	const FText Teams = Settings.Mode == EShooterMatchMode::Deathmatch
		? FText::Format(NSLOCTEXT("ShooterMatchIntro", "TeamsAlone", "{0} COMBATTANTS  ·  CHACUN POUR SOI"), FText::AsNumber(Enemies + 1))
		: FText::Format(NSLOCTEXT("ShooterMatchIntro", "TeamsSizes", "{0} CONTRE {1}"), FText::AsNumber(Allies + 1), FText::AsNumber(Enemies));

	Intro->Setup(Map ? Map->DisplayName : FText::GetEmpty(), Rules, Teams);

	// over the HUD
	Intro->AddToPlayerScreen(50);
	MatchIntro = Intro;
}

void AShooterPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();

	// only add IMCs for local player controllers
	if (IsLocalPlayerController())
	{
		// add the input mapping contexts: mouse and gamepad from the assets, the keyboard keys come from the player settings
		if (UEnhancedInputLocalPlayerSubsystem* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
		{
			for (UInputMappingContext* CurrentContext : DefaultMappingContexts)
			{
				if (UInputMappingContext* RuntimeContext = MakeMouseAndGamepadContext(CurrentContext))
				{
					Subsystem->AddMappingContext(RuntimeContext, 0);
				}
			}

			// only add these IMCs if we're not using mobile touch input
			if (!SVirtualJoystick::ShouldDisplayTouchInterface())
			{
				for (UInputMappingContext* CurrentContext : MobileExcludedMappingContexts)
				{
					if (UInputMappingContext* RuntimeContext = MakeMouseAndGamepadContext(CurrentContext))
					{
						Subsystem->AddMappingContext(RuntimeContext, 0);
					}
				}
			}

			// pause menu
			if (!PauseAction)
			{
				PauseAction = NewObject<UInputAction>(this, TEXT("IA_Pause_Default"));
				PauseAction->ValueType = EInputActionValueType::Boolean;

				PauseMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Pause_Default"));
				PauseMappingContext->MapKey(PauseAction, EKeys::Escape);
				PauseMappingContext->MapKey(PauseAction, EKeys::P);
				PauseMappingContext->MapKey(PauseAction, EKeys::Gamepad_Special_Right);
			}

			Subsystem->AddMappingContext(PauseMappingContext, 2);

			// Lot 13: scoreboard, held. Tab is a fixed control of the settings (it can't be bound to another action)
			if (!ScoreboardAction)
			{
				ScoreboardAction = NewObject<UInputAction>(this, TEXT("IA_Scoreboard_Default"));
				ScoreboardAction->ValueType = EInputActionValueType::Boolean;

				ScoreboardMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Scoreboard_Default"));
				ScoreboardMappingContext->MapKey(ScoreboardAction, EKeys::Tab);
				ScoreboardMappingContext->MapKey(ScoreboardAction, EKeys::Gamepad_Special_Left);

				// Lot 21: reward of a kill streak, a fixed control like the scoreboard
				StreakAction = NewObject<UInputAction>(this, TEXT("IA_Streak_Default"));
				StreakAction->ValueType = EInputActionValueType::Boolean;
				ScoreboardMappingContext->MapKey(StreakAction, EKeys::G);
				ScoreboardMappingContext->MapKey(StreakAction, EKeys::Gamepad_DPad_Right);
			}

			Subsystem->AddMappingContext(ScoreboardMappingContext, 2);
		}

		if (UEnhancedInputComponent* EnhancedInputComponent = Cast<UEnhancedInputComponent>(InputComponent))
		{
			EnhancedInputComponent->BindAction(PauseAction, ETriggerEvent::Started, this, &AShooterPlayerController::OnPauseInput);
			EnhancedInputComponent->BindAction(ScoreboardAction, ETriggerEvent::Started, this, &AShooterPlayerController::OnScoreboardPressed);
			EnhancedInputComponent->BindAction(ScoreboardAction, ETriggerEvent::Completed, this, &AShooterPlayerController::OnScoreboardReleased);

			if (StreakAction)
			{
				EnhancedInputComponent->BindAction(StreakAction, ETriggerEvent::Started, this, &AShooterPlayerController::OnStreakInput);
			}
		}
	}
}

UInputMappingContext* AShooterPlayerController::MakeMouseAndGamepadContext(UInputMappingContext* Context)
{
	if (!Context)
	{
		return nullptr;
	}

	// the asset is left untouched: the copy lives as long as this controller
	UInputMappingContext* RuntimeContext = DuplicateObject<UInputMappingContext>(Context, this);

	TArray<TPair<const UInputAction*, FKey>> KeyboardMappings;

	for (const FEnhancedActionKeyMapping& Mapping : RuntimeContext->GetMappings())
	{
		if (UStrikeForceUserSettings::IsKeyboardKey(Mapping.Key))
		{
			KeyboardMappings.Emplace(Mapping.Action, Mapping.Key);
		}
	}

	for (const TPair<const UInputAction*, FKey>& KeyboardMapping : KeyboardMappings)
	{
		RuntimeContext->UnmapKey(KeyboardMapping.Key, KeyboardMapping.Value);
	}

	RuntimeMappingContexts.Add(RuntimeContext);

	return RuntimeContext;
}

void AShooterPlayerController::OnPauseInput()
{
	OpenPauseMenu();
}

void AShooterPlayerController::OnScoreboardPressed()
{
	SetScoreboardVisible(true);
}

void AShooterPlayerController::OnScoreboardReleased()
{
	SetScoreboardVisible(false);
}

void AShooterPlayerController::SetScoreboardVisible(bool bVisible)
{
	if (!IsLocalPlayerController())
	{
		return;
	}

	if (!bVisible)
	{
		if (ScoreboardUI)
		{
			ScoreboardUI->RemoveFromParent();
			ScoreboardUI = nullptr;
		}

		return;
	}

	// during the match only: the pause menu and the end screen have the screen
	if (ScoreboardUI || PauseMenuUI || MatchEndUI || !ScoreboardUIClass)
	{
		return;
	}

	ScoreboardUI = CreateWidget<UShooterScoreboardUI>(this, ScoreboardUIClass);

	if (ScoreboardUI)
	{
		// over the HUD, under the pause menu. Hit test invisible: the game keeps the mouse and the keys
		ScoreboardUI->AddToPlayerScreen(5);
	}
}

bool AShooterPlayerController::IsScoreboardVisible() const
{
	return ScoreboardUI != nullptr;
}

void AShooterPlayerController::OpenPauseMenu()
{
	if (!IsLocalPlayerController() || PauseMenuUI || MatchEndUI || !PauseMenuUIClass)
	{
		return;
	}

	// only during the match: the end of match screen has its own buttons
	const AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>();

	if (!GM || !GM->IsMatchInProgress())
	{
		return;
	}

	// the keys held now would never be released for the game: stop firing, aiming and sprinting
	if (AShooterCharacter* ShooterCharacter = Cast<AShooterCharacter>(GetPawn()))
	{
		ShooterCharacter->ReleaseHeldInputs();
	}

	// Lot 13: the scoreboard key will not be released for the game while the menu has the input
	SetScoreboardVisible(false);

	PauseMenuUI = CreateWidget<UShooterPauseMenuUI>(this, PauseMenuUIClass);

	if (!PauseMenuUI)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn the pause menu widget."));
		return;
	}

	// single player: the whole match is frozen, timer and bots included. In multiplayer the menu will open without pausing
	SetPause(true);

	PauseMenuUI->SetCanReturnToMenu(!MainMenuLevel.IsNull());
	PauseMenuUI->AddToPlayerScreen(20);

	FInputModeUIOnly InputMode;
	InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	SetInputMode(InputMode);

	SetShowMouseCursor(true);
	PauseMenuUI->FocusMenu();
}

void AShooterPlayerController::ClosePauseMenu()
{
	if (!PauseMenuUI)
	{
		return;
	}

	PauseMenuUI->RemoveFromParent();
	PauseMenuUI = nullptr;

	RestoreGameInput();

	// resumes the match where it was
	SetPause(false);
}

void AShooterPlayerController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	// subscribe to the pawn's OnDestroyed delegate
	InPawn->OnDestroyed.AddDynamic(this, &AShooterPlayerController::OnPawnDestroyed);

	// Lot 16: a new character: the death screen leaves. Lot 21: so does the killcam
	EndKillcam(false);
	HideDeathScreen();

	// is this a shooter character?
	if (AShooterCharacter* ShooterCharacter = Cast<AShooterCharacter>(InPawn))
	{
		// add the player tag
		ShooterCharacter->Tags.Add(PlayerPawnTag);

		// remember the player's team for the match UI
		PlayerTeamByte = ShooterCharacter->GetTeamByte();

		// Lot 13: the player is a participant of the match (scoreboard); a respawn keeps its statistics
		if (AShooterGameState* ShooterGameState = GetWorld()->GetGameState<AShooterGameState>())
		{
			ShooterGameState->RegisterParticipant(ShooterCharacter, PlayerTeamByte, true);
		}

		// subscribe to the pawn's delegates
		ShooterCharacter->OnBulletCountUpdated.AddDynamic(this, &AShooterPlayerController::OnBulletCountUpdated);
		ShooterCharacter->OnDamaged.AddDynamic(this, &AShooterPlayerController::OnPawnDamaged);

		// force update the life bar
		ShooterCharacter->OnDamaged.Broadcast(1.0f);

		// a respawned character equips its weapon before being possessed: show its ammo now
		if (const AShooterWeapon* Weapon = ShooterCharacter->GetCurrentWeapon())
		{
			OnBulletCountUpdated(Weapon->GetMagazineSize(), Weapon->GetBulletCount());
		}
	}
}

void AShooterPlayerController::OnPawnDestroyed(AActor* DestroyedActor)
{
	// reset the bullet counter HUD
	if (BulletCounterUI)
	{
		BulletCounterUI->BP_UpdateBulletCounter(0, 0);
	}

	// respawning is run by the game mode: no respawn once the match is over
	AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>();

	if (!GM || !GM->IsMatchInProgress())
	{
		return;
	}

	// spawn a character at a free player start
	// Lot 18: with this controller (rotation of the player's own points) and its team
	if (AShooterCharacter* RespawnedCharacter = Cast<AShooterCharacter>(GM->SpawnPawnAtPlayerStart(CharacterClass, this, GM->IsTeamMatch() ? static_cast<int32>(GetPlayerTeamByte()) : INDEX_NONE)))
	{
		// possess the character
		Possess(RespawnedCharacter);

	} else {

		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not respawn the player character. Check that CharacterClass is set."), *GetNameSafe(this));
	}
}

void AShooterPlayerController::OnBulletCountUpdated(int32 MagazineSize, int32 Bullets)
{
	// update the UI
	if (BulletCounterUI)
	{
		BulletCounterUI->BP_UpdateBulletCounter(MagazineSize, Bullets);
	}
}

void AShooterPlayerController::OnPawnDamaged(float LifePercent)
{
	if (IsValid(BulletCounterUI))
	{
		BulletCounterUI->BP_Damaged(LifePercent);
	}

	// Lot 16: the player died: death screen with the class cards until the respawn.
	// Lot 21: first the view of who eliminated him, for a moment
	if (LifePercent <= 0.0f && !StartKillcam())
	{
		ShowDeathScreen();
	}
}

//~ Lot 21: experience, kill streaks, killcam

void AShooterPlayerController::HandleXPAwarded(const FText& Label, int32 Amount)
{
	if (MatchHUD)
	{
		MatchHUD->ShowXP(Label, Amount);
	}
}

void AShooterPlayerController::HandleMatchElimination(APawn* Victim, AController* KillerController, bool bHeadshot)
{
	UShooterProgression* Progression = UShooterProgression::Get(this);

	if (!IsLocalPlayerController() || !Progression || !Victim)
	{
		return;
	}

	if (Victim == GetPawn())
	{
		// the streak ends with the life; the rewards already earned stay
		KillStreak = 0;
		return;
	}

	if (KillerController == this)
	{
		Progression->AwardXP(EShooterXPReason::Elimination, UShooterProgression::GetXPValue(EShooterXPReason::Elimination));

		if (bHeadshot)
		{
			Progression->AwardXP(EShooterXPReason::Headshot, UShooterProgression::GetXPValue(EShooterXPReason::Headshot));
		}

		// Lot 21, Domination: the enemy stood on a flag of the team, or the player stood on one: a defense
		if (const AShooterGameState* FlagState = GetWorld()->GetGameState<AShooterGameState>(); FlagState && FlagState->IsDomination())
		{
			const AShooterFlag* VictimFlag = FlagState->GetFlagAt(Victim);
			const AShooterFlag* PlayerFlag = FlagState->GetFlagAt(GetPawn());
			const int32 MyTeam = static_cast<int32>(PlayerTeamByte);

			if ((VictimFlag && VictimFlag->GetOwnerTeam() == MyTeam) || (PlayerFlag && PlayerFlag->GetOwnerTeam() == MyTeam))
			{
				Progression->AwardXP(EShooterXPReason::Defense, UShooterProgression::GetXPValue(EShooterXPReason::Defense));
			}
		}

		++KillStreak;
		MatchStats.BestStreak = FMath::Max(MatchStats.BestStreak, KillStreak);
		LastVictimLocation = Victim->GetActorLocation();
		LastVictimFrame = GFrameCounter;

		const bool bUav = KillStreak == UavStreak;
		const bool bStrike = KillStreak == AirstrikeStreak;

		// Lot 22: the third streak, the armed drone
		if (KillStreak == ArmedDroneStreak)
		{
			bArmedDroneReady = true;

			if (MatchHUD)
			{
				MatchHUD->Notify(NSLOCTEXT("ShooterStreaks", "ArmedDroneReady", "SÉRIE DE 7 · DRONE ARMÉ PRÊT · G"), FLinearColor(0.95f, 0.55f, 0.09f));
			}

			if (USoundBase* Sound = StreakSound.LoadSynchronous())
			{
				UGameplayStatics::PlaySound2D(this, Sound, 0.8f);
			}
		}

		if (bUav || bStrike || (KillStreak > AirstrikeStreak && KillStreak % 2 == 1))
		{
			// the bonus grows with the streak: 50, 100, then 150 every two more
			Progression->AwardXP(EShooterXPReason::Streak, UShooterProgression::GetXPValue(EShooterXPReason::Streak) * (bUav ? 1 : (bStrike ? 2 : 3)));
		}

		if (bUav || bStrike)
		{
			bUavReady |= bUav;
			bAirstrikeReady |= bStrike;

			if (MatchHUD)
			{
				MatchHUD->Notify(bStrike ? NSLOCTEXT("ShooterStreaks", "StrikeReady", "SÉRIE DE 5 · FRAPPE AÉRIENNE PRÊTE · G")
					: NSLOCTEXT("ShooterStreaks", "UavReady", "SÉRIE DE 3 · DRONE PRÊT · G"), FLinearColor(0.95f, 0.55f, 0.09f));
			}

			if (USoundBase* Sound = StreakSound.LoadSynchronous())
			{
				UGameplayStatics::PlaySound2D(this, Sound, 0.8f);
			}

			UStrikeForceAnnouncer::Say(this, bStrike ? EStrikeForceAnnouncerLine::AirstrikeReady : EStrikeForceAnnouncerLine::UavReady);
		}

		return;
	}

	// assist: a team mate finished an enemy this player hurt a moment ago
	const AShooterNPC* VictimNPC = Cast<AShooterNPC>(Victim);
	const APawn* KillerPawn = KillerController ? KillerController->GetPawn() : nullptr;

	if (VictimNPC && VictimNPC->GetLastPlayerDamager() == this && GetWorld()->GetTimeSeconds() - VictimNPC->GetLastPlayerDamageTime() <= AssistWindow
		&& KillerPawn && GetPawn() && ShooterTeams::AreTeammates(KillerPawn, GetPawn()))
	{
		Progression->AwardXP(EShooterXPReason::Assist, UShooterProgression::GetXPValue(EShooterXPReason::Assist));
	}
}

bool AShooterPlayerController::IsUavActive() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() < UavEndTime;
}

float AShooterPlayerController::GetUavTimeLeft() const
{
	return GetWorld() ? FMath::Max(0.0f, static_cast<float>(UavEndTime - GetWorld()->GetTimeSeconds())) : 0.0f;
}

void AShooterPlayerController::OnStreakInput()
{
	UseStreak();
}

bool AShooterPlayerController::UseStreak()
{
	const AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>();
	APawn* MyPawn = GetPawn();

	if (!GM || !GM->IsMatchInProgress() || !MyPawn || !ShooterTeams::IsActorAlive(MyPawn))
	{
		return false;
	}

	// Lot 22: the armed drone first, it is the hardest to earn. Over the middle of the map, as the observation drone
	if (bArmedDroneReady)
	{
		FVector Center = MyPawn->GetActorLocation();
		FVector Sum = FVector::ZeroVector;
		int32 Starts = 0;

		for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
		{
			Sum += It->GetActorLocation();
			++Starts;
		}

		if (Starts > 0)
		{
			Center = FVector(Sum.X / Starts, Sum.Y / Starts, MyPawn->GetActorLocation().Z);
		}

		FActorSpawnParameters DroneParams;
		DroneParams.Owner = this;
		DroneParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		if (AShooterDrone* Drone = GetWorld()->SpawnActor<AShooterDrone>(AShooterDrone::StaticClass(), Center + FVector(0.0, 0.0, 9000.0), FRotator::ZeroRotator, DroneParams))
		{
			Drone->StartArmedWatch(Center, ArmedDroneDuration, this);
			LastDrone = Drone;
			bArmedDroneReady = false;

			if (MatchHUD)
			{
				MatchHUD->Notify(NSLOCTEXT("ShooterStreaks", "ArmedDroneOnline", "DRONE ARMÉ EN VOL"), FLinearColor(0.92f, 0.4f, 0.3f));
			}

			if (USoundBase* Sound = StreakSound.LoadSynchronous())
			{
				UGameplayStatics::PlaySound2D(this, Sound, 0.8f, 1.1f);
			}

			return true;
		}
	}

	if (bAirstrikeReady)
	{
		// where the player aims, up to 90 m; the ground under the end of the line if nothing is hit
		FVector Eye;
		FRotator Aim;
		GetPlayerViewPoint(Eye, Aim);

		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(AirstrikeAim), false, MyPawn);
		FVector Target = Eye + Aim.Vector() * 9000.0;

		if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, Target, ECC_Visibility, Params))
		{
			Target = Hit.ImpactPoint;
		}
		else if (GetWorld()->LineTraceSingleByChannel(Hit, Target, Target - FVector(0.0, 0.0, 6000.0), ECC_Visibility, Params))
		{
			Target = Hit.ImpactPoint;
		}

		FActorSpawnParameters SpawnParams;
		SpawnParams.Owner = this;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		if (AShooterAirstrike* Strike = GetWorld()->SpawnActor<AShooterAirstrike>(AShooterAirstrike::StaticClass(), Target, FRotator::ZeroRotator, SpawnParams))
		{
			// the line of blasts runs across the view of who calls it
			Strike->Launch(this, FRotationMatrix(FRotator(0.0f, Aim.Yaw, 0.0f)).GetUnitAxis(EAxis::Y));
			LastAirstrike = Strike;
			bAirstrikeReady = false;

			if (MatchHUD)
			{
				MatchHUD->Notify(NSLOCTEXT("ShooterStreaks", "StrikeCalled", "FRAPPE AÉRIENNE EN APPROCHE"), FLinearColor(0.92f, 0.4f, 0.3f));
			}

			UStrikeForceAnnouncer::Say(this, EStrikeForceAnnouncerLine::AirstrikeInbound);
			return true;
		}
	}

	if (bUavReady)
	{
		bUavReady = false;
		UavEndTime = GetWorld()->GetTimeSeconds() + UavDuration;

		// Lot 22: the drone itself, circling over the middle of the map (the middle of the starts of the two teams)
		FVector Center = MyPawn->GetActorLocation();
		FVector Sum = FVector::ZeroVector;
		int32 Starts = 0;

		for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
		{
			Sum += It->GetActorLocation();
			++Starts;
		}

		if (Starts > 0)
		{
			Center = FVector(Sum.X / Starts, Sum.Y / Starts, MyPawn->GetActorLocation().Z);
		}

		FActorSpawnParameters DroneParams;
		DroneParams.Owner = this;
		DroneParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		if (AShooterDrone* Drone = GetWorld()->SpawnActor<AShooterDrone>(AShooterDrone::StaticClass(), Center + FVector(0.0, 0.0, 9000.0), FRotator::ZeroRotator, DroneParams))
		{
			Drone->StartWatch(Center, UavDuration);
			LastDrone = Drone;
		}

		if (MatchHUD)
		{
			MatchHUD->Notify(NSLOCTEXT("ShooterStreaks", "UavOnline", "DRONE EN LIGNE · ENNEMIS SUR LA BOUSSOLE"), FLinearColor(0.33f, 0.72f, 0.94f));
		}

		if (USoundBase* Sound = StreakSound.LoadSynchronous())
		{
			UGameplayStatics::PlaySound2D(this, Sound, 0.8f, 1.2f);
		}

		UStrikeForceAnnouncer::Say(this, EStrikeForceAnnouncerLine::UavOnline);
		return true;
	}

	return false;
}

void AShooterPlayerController::HandleFlagCaptured(AShooterFlag* Flag, int32 PreviousOwner, bool bPlayerCaptured)
{
	const AShooterGameState* FlagState = GetWorld()->GetGameState<AShooterGameState>();

	if (!IsLocalPlayerController() || !Flag || !FlagState)
	{
		return;
	}

	const int32 MyTeam = static_cast<int32>(PlayerTeamByte);
	const bool bOurs = Flag->GetOwnerTeam() == MyTeam;
	const int32 Index = FMath::Clamp(Flag->GetFlagIndex(), 0, 2);

	if (MatchHUD)
	{
		const FText Message = bOurs
			? FText::Format(NSLOCTEXT("ShooterDomination", "Captured", "OBJECTIF {0} CAPTURÉ"), Flag->GetLetter())
			: (PreviousOwner == MyTeam ? FText::Format(NSLOCTEXT("ShooterDomination", "Lost", "OBJECTIF {0} PERDU"), Flag->GetLetter())
				: FText::Format(NSLOCTEXT("ShooterDomination", "EnemyHolds", "L'ENNEMI TIENT L'OBJECTIF {0}"), Flag->GetLetter()));

		MatchHUD->Notify(Message, bOurs ? FLinearColor(0.33f, 0.72f, 0.94f) : FLinearColor(0.92f, 0.3f, 0.25f));
	}

	if (USoundBase* Sound = (bOurs ? FlagCapturedSound : FlagLostSound).LoadSynchronous())
	{
		UGameplayStatics::PlaySound2D(this, Sound, 0.8f);
	}

	// the voice: the flag by its name, or the three of them at once
	if (bOurs && FlagState->GetFlagCount() >= 3 && FlagState->GetFlagsHeld(PlayerTeamByte) == FlagState->GetFlagCount())
	{
		UStrikeForceAnnouncer::Say(this, EStrikeForceAnnouncerLine::AllFlagsHeld);
	}
	else
	{
		const int32 First = static_cast<int32>(bOurs ? EStrikeForceAnnouncerLine::FlagCapturedA : EStrikeForceAnnouncerLine::FlagLostA);
		UStrikeForceAnnouncer::Say(this, static_cast<EStrikeForceAnnouncerLine>(First + Index));
	}

	if (bOurs && bPlayerCaptured && AutoPlay)
	{
		AutoPlay->NotifyFlagTaken(Flag);
	}

	if (bOurs && bPlayerCaptured)
	{
		if (UShooterProgression* Progression = UShooterProgression::Get(this))
		{
			Progression->AwardXP(EShooterXPReason::Capture, UShooterProgression::GetXPValue(EShooterXPReason::Capture));
		}
	}
}

bool AShooterPlayerController::StartKillcam()
{
	const AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>();
	const AShooterCharacter* Dead = Cast<AShooterCharacter>(GetPawn());
	APawn* Killer = Dead ? Dead->GetKillerPawn() : nullptr;

	if (!IsLocalPlayerController() || KillcamDuration <= 0.0f || !GM || !GM->IsMatchInProgress() || !Killer || Killer == Dead)
	{
		return false;
	}

	// it ends a little before the respawn, which takes the view back
	const float TimeLeft = Dead->GetRespawnTimeLeft() - 0.5f;

	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = this;
	KillcamCamera = GetWorld()->SpawnActor<ACameraActor>(Killer->GetActorLocation(), Killer->GetActorRotation(), SpawnParams);

	if (!KillcamCamera)
	{
		return false;
	}

	// Lot 22: the elimination shown again, from over the shoulder of who did it. The seconds after it are those of the fall
	UShooterReplaySubsystem* Replay = UShooterReplaySubsystem::Get(this);
	const float After = FMath::Min(KillcamReplayAfter, TimeLeft * 0.25f);
	const float Before = FMath::Min(KillcamReplayBefore, TimeLeft - After);
	float Duration = 0.0f;
	bKillcamReplay = Replay && Before >= 1.2f && Replay->StartReplay(Killer, this, KillcamCamera, Before, After);

	if (bKillcamReplay)
	{
		Duration = FMath::Min(Before, Replay->GetRecordedSeconds(Killer)) + After;
		SetViewTargetWithBlend(KillcamCamera, 0.0f);
	}
	else
	{
		// nothing recorded: the live view of who eliminated the player, when it still stands
		Duration = FMath::Min(KillcamDuration, TimeLeft);

		if (Duration < 0.8f || !ShooterTeams::IsActorAlive(Killer))
		{
			ACameraActor* Unused = KillcamCamera;
			KillcamCamera = nullptr;
			Unused->Destroy();
			return false;
		}

		KillcamCamera->GetCameraComponent()->SetConstraintAspectRatio(false);
		KillcamCamera->GetCameraComponent()->SetFieldOfView(72.0f);
	}

	KillcamKiller = Killer;
	KillcamSide = 1.0f;
	KillcamVictimLocation = Dead->GetActorLocation();
	KillcamEndTime = GetWorld()->GetTimeSeconds() + Duration;

	if (!bKillcamReplay)
	{
		PlayerTick(0.0f);
		SetViewTargetWithBlend(KillcamCamera, 0.3f, VTBlend_Cubic);
	}

	if (MatchHUD)
	{
		const AShooterNPC* KillerNPC = Cast<AShooterNPC>(Killer);
		const AShooterWeapon* Weapon = KillerNPC ? KillerNPC->GetWeapon() : nullptr;
		MatchHUD->ShowKillcam(Dead->GetKillerName(), Weapon ? Weapon->GetWeaponName() : FText::GetEmpty(), KillerNPC ? FMath::RoundToInt(KillerNPC->GetCurrentHealth()) : 0, Duration);
	}

	return true;
}

void AShooterPlayerController::EndKillcam(bool bThenDeathScreen)
{
	if (!KillcamCamera)
	{
		return;
	}

	ACameraActor* Camera = KillcamCamera;
	KillcamCamera = nullptr;
	KillcamKiller = nullptr;

	if (bKillcamReplay)
	{
		bKillcamReplay = false;

		if (UShooterReplaySubsystem* Replay = UShooterReplaySubsystem::Get(this))
		{
			Replay->StopReplay();
		}
	}

	if (GetPawn())
	{
		SetViewTargetWithBlend(GetPawn(), 0.0f);
	}

	Camera->Destroy();

	if (MatchHUD)
	{
		MatchHUD->HideKillcam();
	}

	if (bThenDeathScreen)
	{
		ShowDeathScreen();
	}
}

AShooterDrone* AShooterPlayerController::GetLastDrone() const
{
	return LastDrone.Get();
}

void AShooterPlayerController::SkipKillcam()
{
	EndKillcam(true);
}

void AShooterPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);

	// Lot 22: the mix follows the health of the player (muffled world and heart when it is low)
	if (IsLocalPlayerController())
	{
		const AShooterCharacter* Mine = Cast<AShooterCharacter>(GetPawn());
		const bool bAlive = Mine && !Mine->IsDead() && !MatchEndUI;
		UStrikeForceAudioSubsystem::SetPlayerState(this, (bAlive && Mine->GetMaxHP() > 0.0f) ? Mine->GetCurrentHP() / Mine->GetMaxHP() : 1.0f, bAlive);
	}

	// Lot 22: a player without a character in a running match (its spawn failed) gets one: nothing else would give it
	const AShooterGameMode* GameMode = GetWorld()->GetAuthGameMode<AShooterGameMode>();
	NoPawnTime = (!GetPawn() && GameMode && GameMode->IsMatchInProgress() && IsLocalPlayerController()) ? NoPawnTime + DeltaTime : 0.0f;

	if (NoPawnTime > 1.5f)
	{
		NoPawnTime = 0.0f;
		UE_LOG(LogStrikeForce, Warning, TEXT("'%s' had no character in a running match: spawning one."), *GetNameSafe(this));
		OnPawnDestroyed(nullptr);
	}

	if (!KillcamCamera)
	{
		return;
	}

	// Lot 22: skipped by the player: the death screen and its class cards come at once
	if (DeltaTime > 0.0f && (WasInputKeyJustPressed(EKeys::SpaceBar) || WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Bottom)))
	{
		EndKillcam(true);
		return;
	}

	// Lot 22: the replay moves the camera itself, and does not need who it shows to be still there
	if (bKillcamReplay)
	{
		if (GetWorld()->GetTimeSeconds() >= KillcamEndTime)
		{
			EndKillcam(true);
		}

		return;
	}

	const APawn* Killer = KillcamKiller.Get();

	if (!Killer || GetWorld()->GetTimeSeconds() >= KillcamEndTime)
	{
		EndKillcam(true);
		return;
	}

	// over the shoulder of who eliminated the player, looking the way it looks; pulled in when a wall is behind it. Lot 24:
	// over the shoulder away from the walls, with the camera of the replay
	const FVector Head = Killer->GetActorLocation() + FVector(0.0, 0.0, 62.0);
	FVector Forward = Killer->GetActorForwardVector();
	Forward.Z = 0.0;
	Forward = Forward.GetSafeNormal();
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Forward);
	const FVector Wanted = UShooterReplaySubsystem::PlaceShoulderCamera(GetWorld(), Head, Forward, Right, 210.0f, 62.0f, 46.0f, KillcamSide);

	// Lot 24, cycle 28: the place may now go from one height over the shoulder to another as the killer walks by a wall: the
	// camera glides there (as the camera of the replay does), except at its first placement
	const FVector Current = KillcamCamera->GetActorLocation();
	const FVector Placed = FVector::Dist(Current, Wanted) < 150.0 ? FMath::VInterpTo(Current, Wanted, GetWorld()->GetDeltaSeconds(), 14.0f) : Wanted;
	const FVector LookAt = Head + Forward * 600.0 - FVector(0.0, 0.0, 30.0);
	KillcamCamera->SetActorLocationAndRotation(Placed, (LookAt - Placed).Rotation());
}

void AShooterPlayerController::ShowDeathScreen()
{
	AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>();

	if (!IsLocalPlayerController() || DeathScreen || (GM && !GM->IsMatchInProgress()))
	{
		return;
	}

	DeathScreen = CreateWidget<UShooterDeathScreenUI>(this, UShooterDeathScreenUI::StaticClass());

	if (!DeathScreen)
	{
		return;
	}

	if (const AShooterCharacter* Dead = Cast<AShooterCharacter>(GetPawn()))
	{
		DeathScreen->SetDeathInfo(Dead->GetKillerName(), Dead->WasKilledByHeadshot());
	}

	DeathScreen->OnConfirmed.AddUObject(this, &AShooterPlayerController::HandleDeathScreenConfirm);
	DeathScreen->OnBack.AddUObject(this, &AShooterPlayerController::HandleDeathScreenConfirm);
	DeathScreen->AddToPlayerScreen(5);

	// the mouse picks a class; the match goes on (no pause), the other players and the bots keep playing
	FInputModeGameAndUI InputMode;
	InputMode.SetWidgetToFocus(DeathScreen->TakeWidget());
	InputMode.SetHideCursorDuringCapture(false);
	SetInputMode(InputMode);
	SetShowMouseCursor(true);
}

void AShooterPlayerController::HideDeathScreen()
{
	if (DeathScreen)
	{
		DeathScreen->RemoveFromParent();
		DeathScreen = nullptr;
		RestoreGameInput();
	}
}

void AShooterPlayerController::HandleDeathScreenConfirm()
{
	// the class is kept for the respawn; the screen leaves
	HideDeathScreen();
}

void AShooterPlayerController::OnMatchEnded()
{
	// the match UI only exists on the local player
	if (!IsLocalPlayerController())
	{
		return;
	}

	// Lot 16: no death screen on the result screen. Lot 21: nor the killcam
	EndKillcam(false);
	HideDeathScreen();

	// the result screen replaces the pause menu and the scoreboard. The game mode keeps the game paused
	if (PauseMenuUI)
	{
		PauseMenuUI->RemoveFromParent();
		PauseMenuUI = nullptr;
	}

	SetScoreboardVisible(false);

	// hide the gameplay HUD behind the result screen
	if (BulletCounterUI)
	{
		BulletCounterUI->SetVisibility(ESlateVisibility::Collapsed);
	}

	if (MatchHUD)
	{
		MatchHUD->SetVisibility(ESlateVisibility::Collapsed);
	}

	if (WeaponHUD)
	{
		WeaponHUD->SetVisibility(ESlateVisibility::Collapsed);
	}

	const AShooterGameState* ShooterGameState = GetWorld()->GetGameState<AShooterGameState>();

	if (!ShooterGameState)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not show the match result: no AShooterGameState."), *GetNameSafe(this));
		return;
	}

	// result from the player's point of view
	EShooterMatchOutcome Outcome = EShooterMatchOutcome::Draw;
	int32 OwnScore = 0;
	int32 OtherScore = 0;

	if (ShooterGameState->IsTeamMode())
	{
		if (!ShooterGameState->IsDraw())
		{
			Outcome = (ShooterGameState->GetWinningTeam() == PlayerTeamByte) ? EShooterMatchOutcome::Victory : EShooterMatchOutcome::Defeat;
		}

		OwnScore = ShooterGameState->GetTeamScore(PlayerTeamByte);
		OtherScore = ShooterGameState->GetTeamScore(ShooterTeams::GetOpposingTeam(PlayerTeamByte));
	}
	else
	{
		// deathmatch: the player's eliminations against the best of the others
		const int32 LocalIndex = ShooterGameState->GetLocalParticipantIndex();
		OwnScore = ShooterGameState->GetParticipants().IsValidIndex(LocalIndex) ? ShooterGameState->GetParticipants()[LocalIndex].Kills : 0;
		OtherScore = ShooterGameState->GetTopKills(true);

		if (ShooterGameState->GetWinningParticipant() != INDEX_NONE)
		{
			Outcome = ShooterGameState->GetWinningParticipant() == LocalIndex ? EShooterMatchOutcome::Victory : EShooterMatchOutcome::Defeat;
		}
		else if (OwnScore < OtherScore)
		{
			// a draw between others, without the player
			Outcome = EShooterMatchOutcome::Defeat;
		}
	}

	MatchEndUI = CreateWidget<UShooterMatchEndUI>(this, MatchEndUIClass);

	if (!MatchEndUI)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn match end widget."));
		return;
	}

	MatchEndUI->ShowResult(Outcome, OwnScore, OtherScore, ShooterGameState->GetElapsedMatchTime(), !MainMenuLevel.IsNull());

	// Lot 14: the menu music comes back on the result screen
	UStrikeForceAudioSubsystem::PlayMenuMusic(this, 2.5f);

	MatchEndUI->AddToPlayerScreen(10);

	// mouse driven UI
	FInputModeUIOnly InputMode;
	InputMode.SetWidgetToFocus(MatchEndUI->TakeWidget());
	InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	SetInputMode(InputMode);

	SetShowMouseCursor(true);
}

void AShooterPlayerController::RequestRestartMatch()
{
	// the game mode only exists on the server. In multiplayer this will go through a server RPC
	AShooterGameMode* GM = GetWorld()->GetAuthGameMode<AShooterGameMode>();

	if (!GM)
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("'%s' can't restart the match: no shooter game mode on this machine."), *GetNameSafe(this));
		return;
	}

	RestoreGameInput();

	// Lot 14: the music of the result screen fades out with the new match
	UStrikeForceAudioSubsystem::StopMenuMusic(this, 0.8f);

	// native match restart: reloads the level, which resets the scores, timers, bots and match state. The match settings
	// stay in the game instance, so the new match has the same rules
	GM->RestartGame();
}

void AShooterPlayerController::RequestReturnToMainMenu()
{
	RestoreGameInput();

	// leaving from the pause menu: unpause, the next level must not start paused
	if (PauseMenuUI)
	{
		PauseMenuUI = nullptr;
		SetPause(false);
	}

	// Lot 14: the game instance forgets the match, so the match level won't start another one by itself
	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		GameInstance->ReturnToMainMenu();
		return;
	}

	if (!MainMenuLevel.IsNull())
	{
		UGameplayStatics::OpenLevelBySoftObjectPtr(this, MainMenuLevel);
		return;
	}

	// no main menu yet: leave the game. Ends the session when playing in the editor
	UE_LOG(LogStrikeForce, Log, TEXT("'%s' has no main menu level set, quitting the game."), *GetNameSafe(this));
	UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
}

void AShooterPlayerController::RestoreGameInput()
{
	// the UI only input mode is kept by the game viewport across level loads, so it has to be reset explicitly
	SetInputMode(FInputModeGameOnly());
	SetShowMouseCursor(false);
}

void AShooterPlayerController::NotifyHitConfirmed(bool bKilled, bool bHeadshot)
{
	// hit feedback only exists on the local player
	if (!IsLocalPlayerController())
	{
		return;
	}

	if (AutoPlay)
	{
		AutoPlay->NotifyHit(bKilled, bHeadshot);
	}

	if (bHeadshot)
	{
		++HeadshotCount;
	}

	// Lot 22: statistics of the match. The elimination was announced just before this confirmation, in the same frame
	++MatchStats.ShotsHit;

	if (bKilled)
	{
		MatchStats.HeadshotEliminations += bHeadshot ? 1 : 0;

		if (const APawn* Mine = GetPawn(); Mine && LastVictimFrame == GFrameCounter)
		{
			MatchStats.LongestElimination = FMath::Max(MatchStats.LongestElimination, static_cast<float>(FVector::Dist(Mine->GetActorLocation(), LastVictimLocation)) / 100.0f);
		}
	}

	if (WeaponHUD)
	{
		WeaponHUD->ShowHitMarker(bKilled, bHeadshot);
	}

	// Lot 16: a headshot has its own sound, a little quieter than the shot; otherwise the usual hit sound
	USoundBase* Headshot = bHeadshot ? HeadshotSound.LoadSynchronous() : nullptr;

	if (Headshot)
	{
		UGameplayStatics::PlaySound2D(this, Headshot, 0.8f);
	}
	else if (USoundBase* Hit = HitConfirmSound ? HitConfirmSound.Get() : HitSound.LoadSynchronous())
	{
		UGameplayStatics::PlaySound2D(this, Hit, 0.7f, FMath::FRandRange(0.97f, 1.03f));
	}

	// Lot 20: the shot that eliminates has its own sound on top
	if (bKilled)
	{
		if (USoundBase* Kill = KillSound.LoadSynchronous())
		{
			UGameplayStatics::PlaySound2D(this, Kill, 0.8f);
		}
	}
}

void AShooterPlayerController::HandleRadioLine(EStrikeForceAnnouncerLine Line)
{
	if (MatchHUD)
	{
		MatchHUD->ShowRadioLine(UStrikeForceAnnouncer::GetLineText(Line));
	}
}
