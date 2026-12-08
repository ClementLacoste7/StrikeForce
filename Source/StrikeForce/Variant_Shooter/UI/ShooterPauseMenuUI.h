// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "ShooterMenuUI.h"
#include "ShooterPauseMenuUI.generated.h"

class UShooterUIButton;
class UTextBlock;

/**
 *  Pause menu of a match: resume, settings, back to the main menu.
 *  Lot 13: side panel over the blurred, dimmed match, with the state of the match (scores, remaining time, objective).
 *  Opened and closed by AShooterPlayerController, which pauses the game: the match, its timer and the bots
 *  are frozen, and resume where they were. Escape, P, the gamepad Start or B buttons resume the match
 */
UCLASS()
class STRIKEFORCE_API UShooterPauseMenuUI : public UShooterMenuUI
{
	GENERATED_BODY()

protected:

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> ResumeButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> SettingsButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> MenuButton;

	/** State of the match: ALPHA 3 - 1 BRAVO · 03:12 */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> MatchStateText;

public:

	/** Closes the menu and resumes the match */
	UFUNCTION(BlueprintCallable, Category="Pause")
	void Resume();

	/** Leaves the match for the main menu, or quits the game when there is no main menu */
	UFUNCTION(BlueprintCallable, Category="Pause")
	void ReturnToMainMenu();

	/** Sets the label of the menu button, which depends on whether a main menu exists */
	void SetCanReturnToMenu(bool bCanReturnToMenu);

protected:

	/** Builds the layout and binds the buttons */
	virtual void NativeOnInitialized() override;

	/** Shows the state of the match */
	virtual void NativeConstruct() override;

	/** Escape, P, gamepad Start and B resume the match. Not while the settings are open: they handle these keys */
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UFUNCTION()
	void HandleResumeClicked();

	UFUNCTION()
	void HandleSettingsClicked();

	UFUNCTION()
	void HandleMenuClicked();
};
