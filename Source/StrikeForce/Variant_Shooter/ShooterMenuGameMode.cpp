// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterMenuGameMode.h"
#include "ShooterMainMenuUI.h"
#include "ShooterMenuStage.h"
#include "GameFramework/SpectatorPawn.h"
#include "StrikeForce.h"
#include "StrikeForceAudioSubsystem.h"

AShooterMenuGameMode::AShooterMenuGameMode()
{
	PlayerControllerClass = AShooterMenuPlayerController::StaticClass();

	// nothing to control in the menu: a spectator pawn, without any input since the menu takes it all
	DefaultPawnClass = ASpectatorPawn::StaticClass();
	bStartPlayersAsSpectators = true;
}

AShooterMenuPlayerController::AShooterMenuPlayerController()
{
	MainMenuUIClass = UShooterMainMenuUI::StaticClass();
}

void AShooterMenuPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);

	if (MenuStage && GetViewTarget() != MenuStage)
	{
		SetViewTarget(MenuStage);
	}
}

void AShooterMenuPlayerController::BeginPlay()
{
	Super::BeginPlay();

	if (!IsLocalPlayerController())
	{
		return;
	}

	// Lot 22: the scene of the menu first: the menu is drawn over the view of its camera
	MenuStage = AShooterMenuStage::GetOrSpawn(GetWorld());

	if (MenuStage && !MenuStage->IsStageReady())
	{
		MenuStage = nullptr;
	}

	if (MenuStage)
	{
		SetViewTarget(MenuStage);
	}

	MainMenuUI = CreateWidget<UShooterMainMenuUI>(this, MainMenuUIClass);

	if (!MainMenuUI)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("Could not spawn the main menu widget."));
		return;
	}

	MainMenuUI->AddToPlayerScreen(0);

	// Lot 14: the music of the menus. Already playing when coming back from a result screen: it simply goes on
	UStrikeForceAudioSubsystem::PlayMenuMusic(this, 2.0f);

	// mouse driven menu. The menu takes the keyboard focus on its first button, for Escape and the gamepad
	FInputModeUIOnly InputMode;
	InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	SetInputMode(InputMode);

	SetShowMouseCursor(true);
	MainMenuUI->FocusMenu();
}
