// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterMatchIntroUI.generated.h"

class UBorder;
class UTextBlock;
class UVerticalBox;

/**
 *  Lot 22: the opening of a match launched from the menu. The picture comes out of black between two bands, the name of
 *  the map, the rules and the size of the teams stand at the bottom left for three seconds, then the bands slide away
 *  and the widget removes itself. The match is already running under it: nothing is blocked, nothing waits for it.
 */
UCLASS()
class STRIKEFORCE_API UShooterMatchIntroUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** What the title says: the map, the rules ("MATCH À MORT PAR ÉQUIPE  ·  PREMIER À 30"), the teams */
	UFUNCTION(BlueprintCallable, Category="Match Intro")
	void Setup(const FText& MapName, const FText& RulesLine, const FText& TeamsLine);

	/** Seconds since the intro started */
	UFUNCTION(BlueprintPure, Category="Match Intro")
	float GetAge() const { return Age; }

	/** How much of the title is shown now, 0 to 1 */
	UFUNCTION(BlueprintPure, Category="Match Intro")
	float GetTitleOpacity() const;

	/** The name of the map as it is written */
	UFUNCTION(BlueprintPure, Category="Match Intro")
	FText GetMapText() const;

	/** Whole duration, s */
	static constexpr float Duration = 4.1f;

protected:

	virtual void NativeOnInitialized() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> Veil;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> TopBand;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> BottomBand;

	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> Title;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> MapText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> RulesText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> TeamsText;

	float Age = 0.0f;
};
