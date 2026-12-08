// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "ShooterMenuGameMode.generated.h"

class UShooterMainMenuUI;
class AShooterMenuStage;

/**
 *  Game mode of the MainMenu level: no match, no character. The player controller shows the main menu
 */
UCLASS()
class STRIKEFORCE_API AShooterMenuGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:

	/** Constructor */
	AShooterMenuGameMode();
};

/**
 *  Player controller of the main menu: shows the main menu, mouse driven
 */
UCLASS()
class STRIKEFORCE_API AShooterMenuPlayerController : public APlayerController
{
	GENERATED_BODY()

protected:

	/** Main menu widget to show */
	UPROPERTY(EditAnywhere, Category="Menu")
	TSubclassOf<UShooterMainMenuUI> MainMenuUIClass;

	/** Main menu widget */
	UPROPERTY(Transient)
	TObjectPtr<UShooterMainMenuUI> MainMenuUI;

public:

	/** Constructor */
	AShooterMenuPlayerController();

	/** Returns the main menu widget */
	UFUNCTION(BlueprintPure, Category="Menu")
	UShooterMainMenuUI* GetMainMenuUI() const { return MainMenuUI; }

	/** Lot 22: the scene behind the menu (null when it could not be built: the menu shows its picture) */
	UFUNCTION(BlueprintPure, Category="Menu")
	AShooterMenuStage* GetMenuStage() const { return MenuStage; }

	/** Lot 22: the view stays on the stage, whatever the pawn of the menu does */
	virtual void PlayerTick(float DeltaTime) override;

protected:

	/** Shows the main menu */
	virtual void BeginPlay() override;

	UPROPERTY(Transient)
	TObjectPtr<AShooterMenuStage> MenuStage;
};
