// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterCreditsUI.generated.h"

class UScrollBox;
class UShooterUIButton;

DECLARE_MULTICAST_DELEGATE(FOnShooterCreditsClosed);

/**
 *  Lot 25: credits screen of the main menu, opened from its CRÉDITS entry.
 *  Shows the text file Content/Credits/CREDITS.txt, made from Docs/CREDITS.md by Tools/Publish/make_credits.py and staged
 *  as a plain file next to the packaged game (DirectoriesToAlwaysStageAsNonUFS), so the legal mentions of the assets are
 *  both on screen and readable in the folder of the game. Lines starting with "# " are titles, "## " section headers,
 *  the other lines body text, an empty line a gap. RETOUR, Escape or the gamepad B button close it, the arrows and the
 *  stick scroll it
 */
UCLASS()
class STRIKEFORCE_API UShooterCreditsUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** RETOUR */
	FOnShooterCreditsClosed OnClosed;

	/** Reads the credits file (again) and fills the list, back at its top */
	UFUNCTION(BlueprintCallable, Category="Credits")
	void Open();

	void FocusDefault();

	/** Lines read from the credits file (0 when the file is missing) */
	UFUNCTION(BlueprintPure, Category="Credits")
	int32 GetLineCount() const { return LineCount; }

	/** Full path of the credits file */
	UFUNCTION(BlueprintPure, Category="Credits")
	static FString GetCreditsFilePath();

	/** Tests: a widget by name (CreditsBackButton, CreditsList) */
	UFUNCTION(BlueprintPure, Category="Credits")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

protected:

	UPROPERTY(Transient)
	TObjectPtr<UScrollBox> List;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> BackButton;

	int32 LineCount = 0;

	virtual void NativeOnInitialized() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	/** Fills the list from the lines of the file */
	void Fill(const TArray<FString>& Lines);

	UFUNCTION()
	void HandleBack();
};
