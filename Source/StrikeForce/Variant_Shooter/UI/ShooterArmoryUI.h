// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterArmoryUI.generated.h"

class UImage;
class UTextBlock;
class UVerticalBox;
class UShooterUIButton;
class AShooterWeapon;
class AShooterWeaponPreview;

DECLARE_MULTICAST_DELEGATE(FOnShooterArmoryClosed);

/**
 *  Lot 22: armory screen of the main menu. The weapons of the classes, one at a time, shown in three dimensions on a
 *  studio stage (AShooterWeaponPreview) with the attachments the player has mounted; PRÉCÉDENT / SUIVANT to browse, one
 *  button per attachment to mount it or take it off (kept by the progression, used at the next spawn), an attachment still
 *  locked says its level. RETOUR goes back to the menu
 */
UCLASS()
class STRIKEFORCE_API UShooterArmoryUI : public UUserWidget
{
	GENERATED_BODY()

public:

	FOnShooterArmoryClosed OnClosed;

	/** Shows the first weapon and starts the preview */
	UFUNCTION(BlueprintCallable, Category="Armory")
	void Open();

	/** Stops the preview */
	void Close();

	/** Shows the next (1) or previous (-1) weapon */
	UFUNCTION(BlueprintCallable, Category="Armory")
	void Browse(int32 Direction);

	/** Mounts or takes off an attachment (Grip, Suppressor, Sight) of the weapon shown. False when it cannot be mounted */
	UFUNCTION(BlueprintCallable, Category="Armory")
	bool ToggleAttachment(FName Attachment);

	/** Key of the weapon shown (AK47, Rifle...) */
	UFUNCTION(BlueprintPure, Category="Armory")
	FName GetShownWeapon() const;

	/** Number of weapons of the armory */
	UFUNCTION(BlueprintPure, Category="Armory")
	int32 GetWeaponCount() const { return Weapons.Num(); }

	/** Tests: what the stage shows, "weapon class: grip suppressor sight" */
	UFUNCTION(BlueprintPure, Category="Armory")
	FString DescribePreview() const;

	/** Tests: a widget by name (ArmoryPrevButton, ArmoryNextButton, ArmoryBackButton, ArmoryGripButton, ArmorySuppressorButton, ArmorySightButton) */
	UFUNCTION(BlueprintPure, Category="Armory")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

	void FocusDefault();

protected:

	struct FEntry
	{
		TSubclassOf<AShooterWeapon> Class;
		FName Key;
		FText ClassName;
		bool bPrimary = true;
	};

	TArray<FEntry> Weapons;
	int32 Index = 0;

	UPROPERTY(Transient)
	TObjectPtr<UImage> PreviewImage;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> NameText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ClassText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> CounterText;

	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> StatLines;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> GripButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> SuppressorButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> SightButton;

	UPROPERTY(Transient)
	TObjectPtr<UShooterUIButton> NextButton;

	UPROPERTY(Transient)
	TWeakObjectPtr<AShooterWeaponPreview> Preview;

	virtual void NativeOnInitialized() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	void BuildWeaponList();
	void Refresh();
	void RefreshAttachment(UShooterUIButton* Button, FName Attachment, const FText& Effect);

	UFUNCTION()
	void HandlePrev();

	UFUNCTION()
	void HandleNext();

	UFUNCTION()
	void HandleBack();

	UFUNCTION()
	void HandleGrip();

	UFUNCTION()
	void HandleSuppressor();

	UFUNCTION()
	void HandleSight();
};
