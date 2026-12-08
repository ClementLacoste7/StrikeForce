// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceLookSettings.h"
#include "Engine/Scene.h"

void UStrikeForceLookSettings::Apply(FPostProcessSettings& Settings) const
{
	Settings.bOverride_ColorSaturation = true;
	Settings.ColorSaturation = FVector4(Saturation, Saturation, Saturation, 1.0);

	Settings.bOverride_ColorContrast = true;
	Settings.ColorContrast = FVector4(Contrast, Contrast, Contrast, 1.0);

	Settings.bOverride_ColorSaturationShadows = true;
	Settings.ColorSaturationShadows = FVector4(ShadowSaturation, ShadowSaturation, ShadowSaturation, 1.0);

	Settings.bOverride_ColorGainShadows = true;
	Settings.ColorGainShadows = FVector4(ShadowGain.R, ShadowGain.G, ShadowGain.B, 1.0);

	Settings.bOverride_ColorGainHighlights = true;
	Settings.ColorGainHighlights = FVector4(HighlightGain.R, HighlightGain.G, HighlightGain.B, 1.0);

	Settings.bOverride_FilmSlope = true;
	Settings.FilmSlope = FilmSlope;

	Settings.bOverride_FilmToe = true;
	Settings.FilmToe = FilmToe;

	Settings.bOverride_FilmShoulder = true;
	Settings.FilmShoulder = FilmShoulder;

	Settings.bOverride_VignetteIntensity = true;
	Settings.VignetteIntensity = Vignette;

	Settings.bOverride_FilmGrainIntensity = true;
	Settings.FilmGrainIntensity = Grain;

	Settings.bOverride_SceneFringeIntensity = true;
	Settings.SceneFringeIntensity = Fringe;

	Settings.bOverride_BloomIntensity = true;
	Settings.BloomIntensity = Bloom;
}
