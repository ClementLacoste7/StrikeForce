// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Components/Button.h"
#include "StrikeForceAudioSettings.h"
#include "ShooterUIButton.generated.h"

class UBorder;
class UImage;
class USizeBox;
class UTextBlock;
class UTexture2D;

/** Look of a Strike Force UI button */
UENUM(BlueprintType)
enum class EShooterUIButtonStyle : uint8
{
	/** Large menu entry (main menu, pause): chevron, label, optional caption; orange when active */
	MenuItem,
	/** Category of a screen (settings): icon and label, orange bar when selected */
	Tab,
	/** Main action (confirm, apply): orange */
	Primary,
	/** Secondary action (back, cancel): dark, outlined */
	Secondary,

	/** Lot 14: large entry of the main menu: icon cell, separator, big label; outlined, orange outline when active */
	Hero,

	/** Lot 14: main entry of the main menu (JOUER): orange, dark label */
	HeroPrimary,

	/** Lot 14: choice of a setup screen (map, mode, difficulty): label and caption, orange outline and bar when selected */
	Card
};

/**
 *  Reusable button of the Strike Force UI (Lot 13), built in C++.
 *  States: normal, hovered, focused (keyboard and gamepad), selected, disabled, each with a short animated transition of the
 *  background, the accent bar and the label. The inner UButton takes the focus and the clicks; OnClicked is forwarded, so
 *  the menus, Blueprints and tests bind to this widget as to a button (FindNamedWidget("PlayButton")->OnClicked).
 */
UCLASS()
class STRIKEFORCE_API UShooterUIButton : public UUserWidget
{
	GENERATED_BODY()

public:

	/** Clicked (mouse, Enter, gamepad A) */
	UPROPERTY(BlueprintAssignable, Category="Button")
	FOnButtonClickedEvent OnClicked;

	/** Sets the look, label, optional caption under the label, optional icon and size. Call once after creation */
	void Setup(EShooterUIButtonStyle InStyle, const FText& InLabel, const FText& InCaption = FText::GetEmpty(), UTexture2D* InIcon = nullptr, float Width = 0.0f, float Height = 0.0f);

	/** Changes the label */
	UFUNCTION(BlueprintCallable, Category="Button")
	void SetLabel(const FText& InLabel);

	/** Changes the caption */
	void SetCaption(const FText& InCaption);

	/** Lot 22: size and letter spacing of the label, for a button narrower than its style expects */
	void SetLabelFont(float Size, int32 LetterSpacing);

	/** Selected state: current tab, current page */
	UFUNCTION(BlueprintCallable, Category="Button")
	void SetSelected(bool bInSelected);

	UFUNCTION(BlueprintPure, Category="Button")
	bool IsSelected() const { return bSelected; }

	/** Sound played when the button is pressed */
	void SetPressSound(EStrikeForceUISound Sound);

	/** Gives the keyboard focus to the button */
	UFUNCTION(BlueprintCallable, Category="Button")
	void FocusButton();

	/** Returns the inner button (focus, navigation) */
	UButton* GetButton() const { return Button; }

	/** Simulates a click, as the mouse would. For the tests */
	UFUNCTION(BlueprintCallable, Category="Button")
	void Click();

protected:

	UPROPERTY(Transient)
	TObjectPtr<UButton> Button;

	UPROPERTY(Transient)
	TObjectPtr<USizeBox> RootBox;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> Background;

	UPROPERTY(Transient)
	TObjectPtr<USizeBox> AccentBox;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> Accent;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> LabelText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> CaptionText;

	UPROPERTY(Transient)
	TObjectPtr<UImage> IconImage;

	/** Lot 14: separator between the icon cell and the label (hero entries) */
	UPROPERTY(Transient)
	TObjectPtr<USizeBox> IconSeparator;

	EShooterUIButtonStyle ButtonStyle = EShooterUIButtonStyle::MenuItem;
	bool bSelected = false;
	bool bHovered = false;
	bool bFocused = false;

	/** 0 = rest, 1 = fully highlighted (hovered, focused or selected). Animated toward its target */
	float Highlight = 0.0f;

	/** Last applied values, to touch the widgets only when they change */
	float AppliedHighlight = -1.0f;
	bool bAppliedEnabled = true;

	virtual void NativeOnInitialized() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual void NativeOnAddedToFocusPath(const FFocusEvent& InFocusEvent) override;
	virtual void NativeOnRemovedFromFocusPath(const FFocusEvent& InFocusEvent) override;

	/** Applies the current highlight to the background, accent bar and label */
	void ApplyVisuals();

	UFUNCTION()
	void HandleClicked();

	UFUNCTION()
	void HandleHovered();

	UFUNCTION()
	void HandleUnhovered();
};
