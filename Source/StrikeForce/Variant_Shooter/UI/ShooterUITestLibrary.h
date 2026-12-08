// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ShooterUITestLibrary.generated.h"

class UWidget;

/**
 *  Helpers for automated UI tests (Python scripts, functional tests) that click the menus like a player.
 *  FGeometry has no reflected properties: scripts receive it empty, so the screen position of a widget is computed here
 */
UCLASS()
class STRIKEFORCE_API UShooterUITestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:

	/**
	 *  Returns the desktop position, in pixels, of a point of a widget as it was last drawn, and true if the widget has been drawn.
	 *  Fraction (0, 0) is the top left corner of the widget, (0.5, 0.5) its center
	 */
	UFUNCTION(BlueprintCallable, Category="UI|Tests")
	static bool GetWidgetDesktopPosition(const UWidget* Widget, FVector2D Fraction, FVector2D& OutPosition);

	/**
	 *  Lot 22: a key or a gamepad button pressed or released, given to the game viewport exactly as the window gives it: the
	 *  key goes through the input mappings of the player, not straight to an action. True if the viewport took it
	 */
	UFUNCTION(BlueprintCallable, Category="UI|Tests", meta=(WorldContext="WorldContextObject"))
	static bool SendKey(const UObject* WorldContextObject, FKey Key, bool bPressed);

	/** Lot 22: the value of a stick or of a trigger for this frame, given to the game viewport as the window gives it. To be
	 *  sent every frame while the stick is held */
	UFUNCTION(BlueprintCallable, Category="UI|Tests", meta=(WorldContext="WorldContextObject"))
	static bool SendAxis(const UObject* WorldContextObject, FKey Key, float Value);
};
