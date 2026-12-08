// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "ShooterMenuUI.h"
#include "ShooterMainMenuUI.generated.h"

class UImage;
class USizeBox;
class UTextBlock;
class UVerticalBox;
class UShooterUIButton;
class UShooterMatchSetupUI;
class UShooterClassSelectUI;
class UShooterOperatorSelectUI;
class UShooterArmoryUI;
class UShooterCreditsUI;

/**
 *  Main menu (Lot 14, Lot 15): the background picture shown whole at its own aspect ratio (Lot 22: the 3D scene of
 *  AShooterMenuStage when it stands), the Strike Force identity, the entries on the right (JOUER, ARMURERIE, PARAMÈTRES,
 *  QUITTER), the settings of the next match, the match setup screen and the loading screen. Lot 25: the CRÉDITS entry at the
 *  bottom left opens the credits screen (UShooterCreditsUI, the text of Docs/CREDITS.md).
 *  JOUER opens the match setup screen (UShooterMatchSetupUI); its LANCER button launches the match through the game instance.
 *  Shown by AShooterMenuPlayerController in the MainMenu level, which also starts the menu music
 */
UCLASS()
class STRIKEFORCE_API UShooterMainMenuUI : public UShooterMenuUI
{
	GENERATED_BODY()

protected:

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> PlayButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> SettingsButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> QuitButton;

	/** Match setup screen, over the background */
	UPROPERTY(Transient)
	TObjectPtr<UShooterMatchSetupUI> MatchSetup;

	/** Lot 16: class screen, between the match setup and the launch */
	UPROPERTY(Transient)
	TObjectPtr<UShooterClassSelectUI> ClassSelect;

	/** Lot 17: operator screen (skin), a secondary panel opened from the operator card */
	UPROPERTY(Transient)
	TObjectPtr<UShooterOperatorSelectUI> OperatorSelect;

	/** Lot 17: the operator card under the next match card: current skin, PERSONNALISER */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> OperatorNameText;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> OperatorButton;

	/** Lot 22: armory screen (weapons in three dimensions, attachments), opened from its entry of the menu */
	UPROPERTY(Transient)
	TObjectPtr<UShooterArmoryUI> Armory;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> ArmoryButton;

	/** Lot 25: credits screen, opened from its entry at the bottom left of the home */
	UPROPERTY(Transient)
	TObjectPtr<UShooterCreditsUI> Credits;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> CreditsButton;

	/** Lines of the next match card */
	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> NextMatchLines;

	/** Background picture, faded in when the menu opens */
	UPROPERTY(Transient)
	TObjectPtr<UWidget> BackgroundLayer;

	/** Frame of the background picture, sized to fit the screen at the aspect ratio of the picture */
	UPROPERTY(Transient)
	TObjectPtr<USizeBox> BackgroundFrame;

	/** Width / height of the background picture */
	float BackgroundAspect = 16.0f / 9.0f;

	/** Screen size the background frame was last fitted to */
	FVector2D BackgroundFittedSize = FVector2D::ZeroVector;

	/** Loading screen, shown while the match level loads */
	UPROPERTY(Transient)
	TObjectPtr<UWidget> LoadingOverlay;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> LoadingMapText;

	/** Picture of the map being loaded, behind the loading screen */
	UPROPERTY(Transient)
	TObjectPtr<UImage> LoadingPreview;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> LoadingRulesText;

	/** Time since the menu opened, for the background transition */
	float IntroTime = 0.0f;

	/** Lot 22: the menu is drawn over the scene of AShooterMenuStage (no picture, a black veil that lifts when it opens) */
	bool bStageBackground = false;

	/** True once a match is launching: nothing else can be clicked */
	bool bLaunching = false;

	FTimerHandle OpenLevelTimer;

public:

	/** JOUER: opens the match setup screen */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void Play();

	/** Launches the match of the settings of the game instance: loading screen, music fade out, level load */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void LaunchMatch();

	/** Quits the game (ends the session when playing in the editor) */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void Quit();

	/** Shows the match setup screen, or the menu entries again */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void ShowSetup(bool bShow);

	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsSetupShown() const;

	/** The match setup screen */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	UShooterMatchSetupUI* GetMatchSetup() const { return MatchSetup; }

	/** Lot 17: shows the operator screen, or the home again */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void ShowOperatorSelect(bool bShow);

	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsOperatorSelectShown() const;

	/** Lot 17: the operator screen */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	UShooterOperatorSelectUI* GetOperatorSelect() const { return OperatorSelect; }

	/** Lot 22: shows the armory screen, or the home again */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void ShowArmory(bool bShow);

	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsArmoryShown() const;

	/** Lot 22: the armory screen */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	UShooterArmoryUI* GetArmory() const { return Armory; }

	/** Lot 25: shows the credits screen, or the home again */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void ShowCredits(bool bShow);

	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsCreditsShown() const;

	/** Lot 25: the credits screen */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	UShooterCreditsUI* GetCredits() const { return Credits; }

	/** Lot 22: true when the menu is drawn over its 3D scene, false over its picture */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsStageBackground() const { return bStageBackground; }

	/** Lot 16: shows the class screen (after LANCER of the setup screen), or the setup screen again */
	UFUNCTION(BlueprintCallable, Category="Main Menu")
	void ShowClassSelect(bool bShow);

	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsClassSelectShown() const;

	/** Lot 16: the class screen */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	UShooterClassSelectUI* GetClassSelect() const { return ClassSelect; }

	/** Size of the background picture on screen, in slate units (for the tests) */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	FVector2D GetBackgroundDisplaySize() const { return BackgroundFittedSize.IsZero() ? FVector2D::ZeroVector : FVector2D(FMath::Min(BackgroundFittedSize.X, BackgroundFittedSize.Y * BackgroundAspect), FMath::Min(BackgroundFittedSize.X, BackgroundFittedSize.Y * BackgroundAspect) / BackgroundAspect); }

	/** Width / height of the background picture */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	float GetBackgroundAspect() const { return BackgroundAspect; }

	/** Returns true once a match is launching (loading screen) */
	UFUNCTION(BlueprintPure, Category="Main Menu")
	bool IsLaunching() const { return bLaunching; }

protected:

	/** Builds the layout and binds the buttons */
	virtual void NativeOnInitialized() override;

	/** Fills the next match card, starts the background transition */
	virtual void NativeConstruct() override;

	/** Background fit and transition */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/** Escape and the gamepad B button leave the match setup screen */
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	/** Builders */
	UWidget* BuildBackground();
	UWidget* BuildNextMatchCard();
	UWidget* BuildLoadingOverlay();

	/** Shows the settings of the next match on its card */
	void RefreshNextMatchCard();

	/** Opens the match level, once the loading screen is drawn and the music faded out */
	void OpenMatchLevel();

	UFUNCTION()
	void HandlePlayClicked();

	UFUNCTION()
	void HandleSettingsClicked();

	UFUNCTION()
	void HandleQuitClicked();

	/** Lot 17 */
	UFUNCTION()
	void HandleOperatorClicked();

	void HandleOperatorClosed();

	/** Lot 22 */
	UFUNCTION()
	void HandleArmoryClicked();

	void HandleArmoryClosed();

	/** Lot 25 */
	UFUNCTION()
	void HandleCreditsClicked();

	void HandleCreditsClosed();

	/** Lot 17: operator card under the next match card */
	UWidget* BuildOperatorCard();
	void RefreshOperatorCard();

	void HandleSetupBack();
	void HandleSetupLaunch();
	void HandleClassConfirm();
	void HandleClassBack();
};
