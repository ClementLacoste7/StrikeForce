// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterMatchTypes.h"
#include "ShooterClassSelectUI.generated.h"

class UBorder;
class UTextBlock;
class UShooterUIButton;
class UVerticalBox;

DECLARE_MULTICAST_DELEGATE(FOnShooterClassSelectAction);

/** Lot 16: a class card of the class screen and the class it stands for */
UCLASS()
class STRIKEFORCE_API UShooterClassChoiceProxy : public UObject
{
	GENERATED_BODY()

public:

	TWeakObjectPtr<class UShooterClassSelectUI> Owner;
	int32 Index = 0;

	/** Lot 17: a weapon choice of the class card (INDEX_NONE: the card itself) */
	int32 OptionIndex = INDEX_NONE;

	UFUNCTION()
	void HandleClicked();
};

/**
 *  Lot 16: class screen. A card per class of the balance data asset: name, role, primary weapon and sidearm with their real data
 *  (damage by zone, shots to eliminate a 100 HP combatant, rate of fire, magazine, range). Clicking a card selects the class
 *  in the game instance at once: it is used at the next spawn.
 *  - Before the match (main menu, after LANCER of the setup screen): RETOUR and LANCER LA PARTIE.
 *  - In the match, when the player dies: who eliminated him, the time before the respawn and the cards; the respawn uses the
 *    class chosen. The match goes on meanwhile (no pause, the bots keep playing)
 */
UCLASS()
class STRIKEFORCE_API UShooterClassSelectUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** Confirm (LANCER LA PARTIE before the match, CONFIRMER in the match) */
	FOnShooterClassSelectAction OnConfirmed;

	/** RETOUR (before the match), Escape or gamepad B */
	FOnShooterClassSelectAction OnBack;

	/** False: before the match (main menu). True: the death screen of the match (UShooterDeathScreenUI) */
	virtual bool IsDeathScreen() const { return false; }

	/** Death screen: who eliminated the player, and how */
	void SetDeathInfo(const FText& KillerName, bool bHeadshot);

	/** Reads the classes and the selected class again */
	UFUNCTION(BlueprintCallable, Category="Class Select")
	void Refresh();

	/** Selects the class of this index of the class list (as a click on its card does) */
	UFUNCTION(BlueprintCallable, Category="Class Select")
	void SelectClass(int32 ClassIndex);

	/** Lot 17: chooses the primary weapon of a class (index in its options), selects the class and saves the profile */
	UFUNCTION(BlueprintCallable, Category="Class Select")
	void SelectPrimary(int32 ClassIndex, int32 OptionIndex);

	/** Identifier of the class selected on the screen */
	UFUNCTION(BlueprintPure, Category="Class Select")
	FName GetSelectedClassId() const;

	/** Returns a widget by name (ClassCard_0, ClassConfirmButton, ClassBackButton...). For tests */
	UFUNCTION(BlueprintPure, Category="Class Select")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

	/** Gives the focus to the confirm button */
	void FocusDefault();

protected:

	bool bInMatchMode = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> ClassButtons;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> ClassFrames;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterClassChoiceProxy>> ChoiceProxies;

	/** Lot 17: holder of the primary weapon block of each card (rebuilt when the weapon changes) */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UVerticalBox>> PrimaryHolders;

	/** Lot 17: weapon choice buttons and their card and option */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UShooterUIButton>> OptionButtons;

	TArray<FIntPoint> OptionKeys;

	/** Lot 17: weapon shown in each card's primary block */
	TArray<int32> ShownPrimary;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> ConfirmButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> BackButton;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> DeathText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> RespawnText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> SelectedText;

	virtual void NativeOnInitialized() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	/** Card of a class */
	UWidget* BuildClassCard(const FShooterClassInfo& Info, int32 Index);

	/** Weapon block of a card: silhouette, name, data */
	UWidget* BuildWeaponBlock(const TSoftClassPtr<class AShooterWeapon>& WeaponClass, bool bPrimary);

	UFUNCTION()
	void HandleConfirmClicked();

	UFUNCTION()
	void HandleBackClicked();
};

/** Lot 16: the class screen shown when the player dies: who eliminated him, the respawn countdown and the class cards */
UCLASS()
class STRIKEFORCE_API UShooterDeathScreenUI : public UShooterClassSelectUI
{
	GENERATED_BODY()

public:

	virtual bool IsDeathScreen() const override { return true; }
};
