// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "StrikeForceLookSettings.generated.h"

struct FPostProcessSettings;

/**
 *  Lot 21: grade of the image shared by every map (Project Settings > Game > Strike Force Look).
 *  The camera of the player applies it over the post process of the map: colors pulled toward grey, a film curve with
 *  dense blacks, cool shadows and warm highlights, a vignette and a little grain. The exposure, the white balance, the fog
 *  and the lights stay with each map, which keeps its own mood
 */
UCLASS(Config=Game, defaultconfig, meta = (DisplayName = "Strike Force Look"))
class STRIKEFORCE_API UStrikeForceLookSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:

	/** If false the maps keep their own colors: nothing is applied by the camera */
	UPROPERTY(Config, EditAnywhere, Category="Grade")
	bool bApplyGrade = true;

	/** Saturation of the whole image, 1 leaves it as it is */
	UPROPERTY(Config, EditAnywhere, Category="Grade", meta = (ClampMin = 0, ClampMax = 2))
	float Saturation = 0.84f;

	/** Contrast of the whole image, 1 leaves it as it is */
	UPROPERTY(Config, EditAnywhere, Category="Grade", meta = (ClampMin = 0.5, ClampMax = 2))
	float Contrast = 1.12f;

	/** Saturation of the shadows */
	UPROPERTY(Config, EditAnywhere, Category="Grade", meta = (ClampMin = 0, ClampMax = 2))
	float ShadowSaturation = 0.88f;

	/** Tint of the shadows (a little blue) */
	UPROPERTY(Config, EditAnywhere, Category="Grade")
	FLinearColor ShadowGain = FLinearColor(0.94f, 0.99f, 1.06f, 1.0f);

	/** Tint of the highlights (a little warm) */
	UPROPERTY(Config, EditAnywhere, Category="Grade")
	FLinearColor HighlightGain = FLinearColor(1.03f, 1.0f, 0.96f, 1.0f);

	/** Film curve: slope of its straight part, toe (how the blacks roll off) and shoulder (how the whites roll off) */
	UPROPERTY(Config, EditAnywhere, Category="Film", meta = (ClampMin = 0, ClampMax = 1))
	float FilmSlope = 0.94f;

	UPROPERTY(Config, EditAnywhere, Category="Film", meta = (ClampMin = 0, ClampMax = 1))
	float FilmToe = 0.6f;

	UPROPERTY(Config, EditAnywhere, Category="Film", meta = (ClampMin = 0, ClampMax = 1))
	float FilmShoulder = 0.26f;

	/** Darkening of the corners of the image */
	UPROPERTY(Config, EditAnywhere, Category="Lens", meta = (ClampMin = 0, ClampMax = 1))
	float Vignette = 0.36f;

	/** Film grain */
	UPROPERTY(Config, EditAnywhere, Category="Lens", meta = (ClampMin = 0, ClampMax = 1))
	float Grain = 0.12f;

	/** Color fringes toward the edges of the image */
	UPROPERTY(Config, EditAnywhere, Category="Lens", meta = (ClampMin = 0, ClampMax = 2))
	float Fringe = 0.14f;

	/** Glow of the bright parts */
	UPROPERTY(Config, EditAnywhere, Category="Lens", meta = (ClampMin = 0, ClampMax = 2))
	float Bloom = 0.35f;

	/** Writes the grade into post process settings (those of a camera): only the values of the grade are overridden */
	void Apply(FPostProcessSettings& Settings) const;

	static const UStrikeForceLookSettings* Get() { return GetDefault<UStrikeForceLookSettings>(); }

	virtual FName GetCategoryName() const override { return FName("Game"); }
};
