// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterMatchTypes.h"
#include "ShooterUIStyle.h"
#include "ShooterMatchSetupUI.generated.h"

class UBorder;
class UHorizontalBox;
class UImage;
class USlider;
class UTextBlock;
class UVerticalBox;
class UShooterUIButton;

DECLARE_MULTICAST_DELEGATE(FOnShooterMatchSetupAction);

/** Lot 14: a choice button of the setup screen and the value it stands for (map, mode, difficulty) */
UCLASS()
class STRIKEFORCE_API UShooterSetupChoiceProxy : public UObject
{
	GENERATED_BODY()

public:

	TWeakObjectPtr<class UShooterMatchSetupUI> Owner;

	/** 0: map, 1: mode, 2: difficulty */
	int32 Kind = 0;
	int32 Index = 0;

	UFUNCTION()
	void HandleClicked();
};

/**
 *  Lot 14: match setup screen, between JOUER and the match. Map, mode (deathmatch, team deathmatch), number of bots and how
 *  they split in teams, difficulty, score and time limits. Every change is written to the settings of the game instance at
 *  once, so the choices survive a return to the main menu and the match itself (replay).
 *  LANCER asks the main menu to launch the match (loading screen, music fade out); RETOUR asks it to show its entries again.
 *  Hosted by UShooterMainMenuUI, over the background of the main menu
 */
UCLASS()
class STRIKEFORCE_API UShooterMatchSetupUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** LANCER clicked: the settings are valid and saved in the game instance */
	FOnShooterMatchSetupAction OnLaunchRequested;

	/** RETOUR clicked, Escape or gamepad B */
	FOnShooterMatchSetupAction OnBackRequested;

	/** Reads the settings of the game instance again and shows them. Called each time the screen is shown */
	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void Refresh();

	/** Gives the focus to the launch button */
	void FocusDefault();

	/** Blocks the screen once the match launches (no second launch) */
	void SetLaunching(bool bInLaunching);

	//~ Changes, as the buttons do them. For Blueprints and the automated tests

	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void SelectMap(int32 MapIndex);

	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void SelectMode(EShooterMatchMode Mode);

	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void SetBotCount(int32 Count);

	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void SelectDifficulty(EShooterBotDifficulty Difficulty);

	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void SetScoreLimit(bool bEnabled, int32 Score);

	UFUNCTION(BlueprintCallable, Category="Match Setup")
	void SetTimeLimit(bool bEnabled, int32 Minutes);

	/** Settings shown on the screen */
	UFUNCTION(BlueprintPure, Category="Match Setup")
	FShooterMatchSettings GetShownSettings() const { return Draft; }

	/** Returns a widget by name (MapCard_0, Mode_0, BotsPlus, LaunchButton...). For tests */
	UFUNCTION(BlueprintPure, Category="Match Setup")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

protected:

	/** Settings shown and edited, copied to the game instance on each change */
	FShooterMatchSettings Draft;

	/** True once LANCER was clicked */
	bool bLaunching = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> MapButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> MapFrames;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> ModeButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> DifficultyButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterSetupChoiceProxy>> ChoiceProxies;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> BotCountText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> TeamSplitText;

	UPROPERTY(Transient)
	TObjectPtr<USlider> BotSlider;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> DifficultyText;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> ScoreToggle;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ScoreValueText;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> TimeToggle;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> TimeValueText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> SummaryText;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> LaunchButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> BackButton;

	/** Steppers of the limits, dimmed when their limit is off */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> ScoreSteppers;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> TimeSteppers;

	/** Entry transitions: running, and the ones replayed each time the screen is shown */
	TArray<ShooterUIStyle::FTween> Tweens;
	TArray<ShooterUIStyle::FTween> EnterTweenTemplates;

	/** True while Refresh moves the slider (not a change of the player) */
	bool bRefreshing = false;

	virtual void NativeOnInitialized() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	/** Validates and saves Draft in the game instance, then shows it */
	void Commit();

	/** Shows Draft */
	void UpdateView();

	/** Builders */
	UWidget* BuildMapSection();
	UWidget* BuildModeSection();
	UWidget* BuildBotSection();
	UWidget* BuildDifficultySection();
	UWidget* BuildLimitsSection();
	UWidget* BuildLimitRow(const FText& Label, FName Prefix, TObjectPtr<UShooterUIButton>& OutToggle, TObjectPtr<UTextBlock>& OutValue, TArray<TObjectPtr<UShooterUIButton>>& OutSteppers);
	UShooterUIButton* MakeChoice(const FText& Label, const FText& Caption, FName Name, float Width, float Height, int32 Kind, int32 Index);
	UShooterUIButton* MakeStepper(const FText& Label, FName Name);

	UFUNCTION()
	void HandleBotsMinus();

	UFUNCTION()
	void HandleBotsPlus();

	UFUNCTION()
	void HandleBotSliderChanged(float Value);

	UFUNCTION()
	void HandleScoreToggle();

	UFUNCTION()
	void HandleScoreMinus();

	UFUNCTION()
	void HandleScorePlus();

	UFUNCTION()
	void HandleTimeToggle();

	UFUNCTION()
	void HandleTimeMinus();

	UFUNCTION()
	void HandleTimePlus();

	UFUNCTION()
	void HandleLaunchClicked();

	UFUNCTION()
	void HandleBackClicked();

	friend class UShooterSetupChoiceProxy;
};
