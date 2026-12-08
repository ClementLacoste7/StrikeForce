// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterOperatorSelectUI.generated.h"

class UImage;
class UTextBlock;
class UShooterUIButton;
class AShooterOperatorPreview;

DECLARE_MULTICAST_DELEGATE(FOnShooterOperatorScreenClosed);

/**
 *  Lot 17: operator screen of the main menu (a secondary panel, the three entries JOUER / PARAMÈTRES / QUITTER stay).
 *  The real skeletal mesh of the selected skin, in a studio light (AShooterOperatorPreview), its name, unit and outfit,
 *  PRÉCÉDENT / SUIVANT to browse the skins, CONFIRMER saves the choice in the profile (kept after a restart, used at every
 *  spawn), RETOUR leaves without changing it
 */
UCLASS()
class STRIKEFORCE_API UShooterOperatorSelectUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** CONFIRMER or RETOUR */
	FOnShooterOperatorScreenClosed OnClosed;

	/** Shows the saved skin and starts the preview */
	UFUNCTION(BlueprintCallable, Category="Operator")
	void Open();

	/** Stops the preview */
	void Close();

	/** Shows the next (1) or previous (-1) skin, not saved yet */
	UFUNCTION(BlueprintCallable, Category="Operator")
	void Browse(int32 Direction);

	/** Saves the skin shown */
	UFUNCTION(BlueprintCallable, Category="Operator")
	void Confirm();

	/** Skin shown on the screen */
	UFUNCTION(BlueprintPure, Category="Operator")
	FName GetShownSkin() const;

	/** Tests: a widget by name (OperatorPrevButton, OperatorNextButton, OperatorConfirmButton, OperatorBackButton) */
	UFUNCTION(BlueprintPure, Category="Operator")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

	void FocusDefault();

protected:

	UPROPERTY(Transient)
	TObjectPtr<UImage> PreviewImage;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> NameText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> FactionText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> DescriptionText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> CounterText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> CurrentText;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> ConfirmButton;

	UPROPERTY(Transient)
	TWeakObjectPtr<AShooterOperatorPreview> Preview;

	TArray<FName> Skins;
	int32 Index = 0;

	virtual void NativeOnInitialized() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	void Refresh();

	UFUNCTION()
	void HandlePrev();

	UFUNCTION()
	void HandleNext();

	UFUNCTION()
	void HandleConfirm();

	UFUNCTION()
	void HandleBack();
};
