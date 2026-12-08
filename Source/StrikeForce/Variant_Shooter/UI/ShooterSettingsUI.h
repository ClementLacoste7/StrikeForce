// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "StrikeForceUserSettings.h"
#include "ShooterUIStyle.h"
#include "ShooterSettingsUI.generated.h"

class UButton;
class UCheckBox;
class USlider;
class UTextBlock;
class UWidgetSwitcher;
class UShooterSettingsUI;
class UShooterUIButton;

DECLARE_MULTICAST_DELEGATE(FOnShooterSettingsClosed);

/** Forwards the click of a key button to the settings screen, with the action the button stands for */
UCLASS()
class UShooterRebindButtonProxy : public UObject
{
	GENERATED_BODY()

public:

	EStrikeForceKeyAction Action = EStrikeForceKeyAction::MoveForward;

	TWeakObjectPtr<UShooterSettingsUI> Owner;

	UFUNCTION()
	void HandleClicked();
};

/** Lot 13: forwards the click of a graphics selector arrow to the settings screen, with its option and direction */
UCLASS()
class UShooterGraphicsOptionProxy : public UObject
{
	GENERATED_BODY()

public:

	EStrikeForceGraphicsOption Option = EStrikeForceGraphicsOption::Resolution;

	int32 Delta = 1;

	TWeakObjectPtr<UShooterSettingsUI> Owner;

	UFUNCTION()
	void HandleClicked();
};

/**
 *  Lot 13: categories on the left (COMMANDES, GAMEPLAY, GRAPHISMES, AUDIO), the page on the right. GRAPHISMES holds the
 *  field of view and the engine video settings (resolution, display mode, quality levels, anti-aliasing, V-Sync, frame rate),
 *  pending and applied like the other settings.
 *  Settings screen, shared by the main menu and the pause menu. Four tabs:
 *  - COMMANDES: rebindable keys (movement, jump, sprint, reload) with conflict checks, AZERTY / QWERTY presets, fixed controls, gamepad
 *  - GAMEPLAY: horizontal and vertical mouse sensitivity, aim down sights sensitivity, vertical inversion
 *  - GRAPHISMES: field of view, resolution, display mode, quality levels, anti-aliasing, V-Sync, frame rate limit
 *  - AUDIO: volumes
 *  Every change goes to UStrikeForceUserSettings and is previewed right away, but stays pending:
 *  - APPLIQUER LES CHANGEMENTS saves the pending changes to GameUserSettings.ini;
 *  - ANNULER LES MODIFICATIONS goes back to the saved values, key bindings included;
 *  - RÉINITIALISER puts the defaults of the current tab, as a pending change.
 *  Both buttons are disabled while nothing is pending. Leaving with pending changes (RETOUR, Escape, gamepad B or Start)
 *  asks what to do with them: apply and leave, discard and leave, or stay.
 *  Builds its own layout in C++, like the other menus of the project.
 */
UCLASS()
class STRIKEFORCE_API UShooterSettingsUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** Called when the screen closes, so the menu behind it can take the focus back */
	FOnShooterSettingsClosed OnClosed;

	/** Shows a tab: 0 controls, 1 gameplay (mouse and aim), 2 graphics (field of view and video), 3 audio */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void ShowTab(int32 TabIndex);

	/** Lot 13: moves a graphics option to its previous (-1) or next (+1) value. Pending until applied */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void StepGraphicsOption(EStrikeForceGraphicsOption Option, int32 Delta);

	/** Returns the tab shown */
	UFUNCTION(BlueprintPure, Category="Settings")
	int32 GetCurrentTab() const { return CurrentTab; }

	/** Restores the defaults of the tab shown */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void ResetCurrentTab();

	/** Leaves the screen. With pending changes, asks first what to do with them */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void Close();

	/** Returns true if some changes are previewed but not applied */
	UFUNCTION(BlueprintPure, Category="Settings")
	bool HasPendingChanges() const;

	/** Saves the pending changes */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void ApplyChanges();

	/** Discards the pending changes: back to the saved values */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void RevertChanges();

	/** Returns true while the leave confirmation is shown */
	UFUNCTION(BlueprintPure, Category="Settings")
	bool IsConfirmationOpen() const { return bConfirmationOpen; }

	/** Leave confirmation: saves the pending changes and leaves */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void ApplyAndClose();

	/** Leave confirmation: discards the pending changes and leaves */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void DiscardAndClose();

	/** Leave confirmation: stays on the settings, the changes still pending */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void ContinueEditing();

	/** Waits for the next key press, to bind it to the action */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void StartRebind(EStrikeForceKeyAction Action);

	/** Stops waiting for a key */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void CancelRebind();

	/** Binds the key to the action waiting for one, and tells what happened */
	UFUNCTION(BlueprintCallable, Category="Settings")
	EStrikeForceRebindResult SubmitRebindKey(FKey Key);

	/** Returns true while waiting for a key */
	UFUNCTION(BlueprintPure, Category="Settings")
	bool IsWaitingForKey() const { return bWaitingForKey; }

	/** Returns the message shown under the controls, e.g. after a key conflict */
	UFUNCTION(BlueprintPure, Category="Settings")
	FText GetStatusMessage() const;

	/** Returns the pending state shown above APPLIQUER: MODIFICATIONS NON APPLIQUÉES, PARAMÈTRES APPLIQUÉS... */
	UFUNCTION(BlueprintPure, Category="Settings")
	FText GetPendingStateMessage() const;

	/** Returns a widget of the layout by name, e.g. BackButton, KeyButton_5, FieldOfViewSlider. For Blueprints and automated tests */
	UFUNCTION(BlueprintPure, Category="Settings")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

protected:

	/** Builds the layout and binds the widgets */
	virtual void NativeOnInitialized() override;

	/** Shows the current values and takes the focus */
	virtual void NativeConstruct() override;

	/** Stops listening to the settings. Pending changes are neither saved nor discarded: the screen shows them again when it reopens */
	virtual void NativeDestruct() override;

	/** Hides the PARAMÈTRES APPLIQUÉS message after a while */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/** Captures the key to bind, before the buttons can react to it. Escape goes back */
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	/** Gamepad back button */
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	/** Captures the mouse button to bind */
	virtual FReply NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

	/** Keeps the keyboard focus on the screen when clicking an empty area, so Escape keeps working */
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

	//~ Layout

	UWidget* BuildControlsPage();
	UWidget* BuildMousePage();
	UWidget* BuildDisplayPage();
	UWidget* BuildAudioPage();

	/** Footer: pending state, RÉINITIALISER, ANNULER LES MODIFICATIONS, APPLIQUER LES CHANGEMENTS, RETOUR */
	UWidget* BuildFooter();

	/** Leave confirmation, over the panel */
	UWidget* BuildConfirmation();

	/** Label, slider and numeric value on one line */
	UWidget* MakeSliderRow(const FText& Label, float MinValue, float MaxValue, float StepSize, FName SliderName, TObjectPtr<USlider>& OutSlider, TObjectPtr<UTextBlock>& OutValueText);

	//~ Refresh from the settings

	void RefreshAll();
	void RefreshKeys();
	void RefreshSliders();
	void RefreshTabs();

	/** Enables APPLIQUER and ANNULER when something is pending, and shows the pending state */
	void RefreshPendingState();

	/** Shows a message under the controls */
	void SetStatus(const FText& Message, const FLinearColor& Color);

	/** Shows the help of the current tab, or nothing */
	void ClearStatus();

	/** Shows or hides the leave confirmation */
	void SetConfirmationOpen(bool bOpen);

	/** Removes the screen */
	void CloseNow();

	/** Called by the settings after any change */
	void HandleSettingsChanged();

	//~ Widget handlers

	UFUNCTION()
	void HandleControlsTabClicked();

	UFUNCTION()
	void HandleMouseTabClicked();

	UFUNCTION()
	void HandleDisplayTabClicked();

	UFUNCTION()
	void HandleAudioTabClicked();

	UFUNCTION()
	void HandleResetClicked();

	UFUNCTION()
	void HandleBackClicked();

	UFUNCTION()
	void HandleApplyClicked();

	UFUNCTION()
	void HandleRevertClicked();

	UFUNCTION()
	void HandleConfirmApplyClicked();

	UFUNCTION()
	void HandleConfirmDiscardClicked();

	UFUNCTION()
	void HandleConfirmContinueClicked();

	UFUNCTION()
	void HandleAzertyClicked();

	UFUNCTION()
	void HandleQwertyClicked();

	UFUNCTION()
	void HandleSensitivityXChanged(float Value);

	UFUNCTION()
	void HandleSensitivityYChanged(float Value);

	UFUNCTION()
	void HandleAimSensitivityChanged(float Value);

	UFUNCTION()
	void HandleFieldOfViewChanged(float Value);

	UFUNCTION()
	void HandleMasterVolumeChanged(float Value);

	UFUNCTION()
	void HandleEffectsVolumeChanged(float Value);

	UFUNCTION()
	void HandleAmbienceVolumeChanged(float Value);

	UFUNCTION()
	void HandleMusicVolumeChanged(float Value);

	/** A volume slider moved */
	void SetVolumeFromSlider(EStrikeForceVolume Channel, float Value);

	UFUNCTION()
	void HandleInvertYChanged(bool bIsChecked);

	//~ Widgets

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> TabButtons;

	UPROPERTY(Transient)
	TObjectPtr<UWidgetSwitcher> PageSwitcher;

	/** Lot 14: big title of the current category, and the information panel on the right (settings reference) */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> PageTitleText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> InfoTitleText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> InfoBodyText;

	/** Key buttons and their labels, by action */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UButton>> KeyButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> KeyLabels;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterRebindButtonProxy>> RebindProxies;

	UPROPERTY(Transient)
	TObjectPtr<UButton> AzertyButton;

	UPROPERTY(Transient)
	TObjectPtr<UButton> QwertyButton;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> LayoutText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> StatusText;

	UPROPERTY(Transient)
	TObjectPtr<USlider> SensitivityXSlider;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> SensitivityXText;

	UPROPERTY(Transient)
	TObjectPtr<USlider> SensitivityYSlider;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> SensitivityYText;

	UPROPERTY(Transient)
	TObjectPtr<USlider> AimSensitivitySlider;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> AimSensitivityText;

	UPROPERTY(Transient)
	TObjectPtr<UCheckBox> InvertYCheckBox;

	UPROPERTY(Transient)
	TObjectPtr<USlider> FieldOfViewSlider;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> FieldOfViewText;

	/** One slider and value per EStrikeForceVolume */
	UPROPERTY(Transient)
	TObjectPtr<USlider> VolumeSliders[static_cast<int32>(EStrikeForceVolume::Count)];

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> VolumeTexts[static_cast<int32>(EStrikeForceVolume::Count)];

	UPROPERTY(Transient)
	TObjectPtr<UButton> ResetButton;

	UPROPERTY(Transient)
	TObjectPtr<UButton> BackButton;

	UPROPERTY(Transient)
	TObjectPtr<UButton> ApplyButton;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ApplyLabel;

	UPROPERTY(Transient)
	TObjectPtr<UButton> RevertButton;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> RevertLabel;

	/** MODIFICATIONS NON APPLIQUÉES, or PARAMÈTRES APPLIQUÉS for a moment after applying */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> PendingText;

	/** Content of the panel, disabled while the confirmation is shown */
	UPROPERTY(Transient)
	TObjectPtr<UWidget> PanelContent;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> ConfirmationLayer;

	UPROPERTY(Transient)
	TObjectPtr<UButton> ConfirmApplyButton;

	UPROPERTY(Transient)
	TObjectPtr<UButton> ConfirmDiscardButton;

	UPROPERTY(Transient)
	TObjectPtr<UButton> ConfirmContinueButton;

	//~ State

	int32 CurrentTab = 0;

	bool bWaitingForKey = false;

	EStrikeForceKeyAction PendingAction = EStrikeForceKeyAction::MoveForward;

	/** Set while the sliders are moved by the code, to ignore their change events */
	bool bRefreshingSliders = false;

	/** Set once closed, so the screen closes only once */
	bool bClosed = false;

	bool bConfirmationOpen = false;

	/** Real time until which PARAMÈTRES APPLIQUÉS stays shown. Real time: the game may be paused behind the screen */
	double AppliedMessageEndTime = 0.0;

	/** How long PARAMÈTRES APPLIQUÉS stays shown, in seconds */
	static constexpr double AppliedMessageDuration = 2.5;

	FDelegateHandle SettingsChangedHandle;

	//~ Lot 13

	/** Graphics selectors: value text and arrows, by option */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> GraphicsValueTexts;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UButton>> GraphicsPrevButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UButton>> GraphicsNextButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterGraphicsOptionProxy>> GraphicsProxies;

	/** Gives the focused button the hovered look (keyboard, gamepad) */
	ShooterUIStyle::FFocusHighlighter FocusHighlighter;

	/** Entry transition of the panel */
	TArray<ShooterUIStyle::FTween> Tweens;

	/** Graphics page: field of view, display, quality */
	UWidget* BuildGraphicsPage();

	/** One graphics option: label, previous arrow, value, next arrow */
	UWidget* MakeGraphicsRow(EStrikeForceGraphicsOption Option);

	/** Shows the values of the graphics options */
	void RefreshGraphics();
};
