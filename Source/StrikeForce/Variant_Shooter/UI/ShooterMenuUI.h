// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterUIStyle.h"
#include "ShooterMenuUI.generated.h"

class UButton;
class UOverlay;
class UTextBlock;
class UVerticalBox;
class UShooterSettingsUI;
class UShooterUIButton;

/**
 *  Base of the menus that open the settings screen: main menu and pause menu.
 *  Lot 13: builds the side panel of the menus (title, caption, column of UShooterUIButton entries), plays the short entry
 *  transitions, and shows the settings screen over its buttons.
 *  Keeps the keyboard focus, so Escape and the gamepad keep working with the mouse cursor visible
 */
UCLASS(abstract)
class STRIKEFORCE_API UShooterMenuUI : public UUserWidget
{
	GENERATED_BODY()

protected:

	/** Settings screen to open */
	UPROPERTY(EditAnywhere, Category="Menu")
	TSubclassOf<UShooterSettingsUI> SettingsUIClass;

	/** Settings screen, while open */
	UPROPERTY(Transient)
	TObjectPtr<UShooterSettingsUI> SettingsUI;

	/** Root of the layout, the settings screen goes over the rest */
	UPROPERTY(Transient)
	TObjectPtr<UOverlay> RootOverlay;

	/** Title and buttons, hidden while the settings are open */
	UPROPERTY(Transient)
	TObjectPtr<UWidget> MenuContent;

	/** First button, focused for the gamepad */
	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> FirstButton;

	/** Widgets that slide in when the menu appears, in order */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UWidget>> EnterWidgets;

	/** Running transitions */
	TArray<ShooterUIStyle::FTween> Tweens;

public:

	/** Constructor */
	UShooterMenuUI(const FObjectInitializer& ObjectInitializer);

	/** Opens the settings screen over the menu */
	UFUNCTION(BlueprintCallable, Category="Menu")
	void OpenSettings();

	/** Returns true while the settings screen is open */
	UFUNCTION(BlueprintPure, Category="Menu")
	bool IsSettingsOpen() const;

	/** Returns the settings screen while it is open */
	UFUNCTION(BlueprintPure, Category="Menu")
	UShooterSettingsUI* GetSettingsUI() const { return SettingsUI; }

	/** Gives the keyboard focus to the first button, or to the menu. Call once the menu is on screen */
	void FocusMenu();

	/** Returns a widget of the layout by name, e.g. PlayButton, SettingsButton. For Blueprints and automated tests */
	UFUNCTION(BlueprintPure, Category="Menu")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

protected:

	/** Makes the menu focusable */
	virtual void NativeOnInitialized() override;

	/** Takes the focus, plays the entry transitions */
	virtual void NativeConstruct() override;

	/** Runs the transitions */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/** Keeps the focus on the menu when clicking an empty area */
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

	/**
	 *  Builds a side panel menu over the frozen game: blurred and dimmed backdrop, panel on the left with the emblem, the title
	 *  and a caption, and an empty column for the buttons, returned. Used by the pause menu
	 */
	UVerticalBox* BuildMenuLayout(const FText& Title, const FText& Subtitle);

	/** Adds a menu entry to the column. Its name lets Blueprints and tests find it (FindNamedWidget) */
	UShooterUIButton* AddMenuButton(UVerticalBox* Column, const FText& Label, FName WidgetName, const FText& Caption = FText::GetEmpty());

	/** Plays the entry transitions of EnterWidgets, one after the other */
	void PlayEnterTransitions();

	/** Shows the menu again when the settings screen closes */
	void HandleSettingsClosed();
};
