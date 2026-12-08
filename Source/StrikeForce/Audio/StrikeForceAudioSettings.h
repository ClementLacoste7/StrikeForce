// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "StrikeForceAudioSettings.generated.h"

class USoundBase;
class USoundClass;
class USoundMix;
class USoundEffectSubmixPreset;

/** Interface sounds of the menus and the match */
UENUM(BlueprintType)
enum class EStrikeForceUISound : uint8
{
	/** The focus moves to another button (mouse over, keyboard or gamepad navigation) */
	Navigate,

	/** A button is pressed */
	Select,

	/** A choice is confirmed: leave, quit, discard... */
	Confirm,

	/** Back, close, cancel */
	Cancel,

	/** Settings applied */
	Apply,

	/** End of the match */
	Victory,
	Defeat,
	Draw,

	Count UMETA(Hidden)
};

/**
 *  Where the audio assets of Strike Force are: the sound classes driven by the volume settings, the mix that holds
 *  their volumes, and the interface sounds. Project Settings > Game > Strike Force Audio. Defaults point to
 *  Content/Audio, made by Tools/AssetSetup/setup_audio.py
 */
UCLASS(config=Game, defaultconfig, meta=(DisplayName="Strike Force Audio"))
class STRIKEFORCE_API UStrikeForceAudioSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:

	UStrikeForceAudioSettings();

	static const UStrikeForceAudioSettings* Get() { return GetDefault<UStrikeForceAudioSettings>(); }

	/** Sound mix pushed at start: its class adjusters carry the volume settings */
	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundMix> SettingsMix;

	/**
	 *  Safety limiter added to the main output at start: a dense firefight never clips. Set just under full scale, it
	 *  only acts on the loudest peaks; the mix itself keeps its headroom
	 */
	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundEffectSubmixPreset> MasterLimiter;

	/** Sound class of each volume setting (Master, Effects, Ambience, Music) */
	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundClass> MasterClass;

	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundClass> EffectsClass;

	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundClass> AmbienceClass;

	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundClass> MusicClass;

	/** Lot 22: classes of the sounds of the world that the dynamic mix muffles (weapons, impacts, steps); the ambience class
	 *  above is muffled with them. The voice of the announcer and the interface are left clear */
	UPROPERTY(config, EditAnywhere, Category="Mix")
	TArray<TSoftObjectPtr<USoundClass>> WorldClasses;

	/** Lot 22: the heart heard while the health of the player is low (a loop of the interface class) */
	UPROPERTY(config, EditAnywhere, Category="Mix")
	TSoftObjectPtr<USoundBase> HeartbeatSound;

	/** Lot 14: music of the menus (main menu, match setup, settings, credits, results). Never played during a match */
	UPROPERTY(config, EditAnywhere, Category="Music")
	TSoftObjectPtr<USoundBase> MenuMusic;

	/** One sound per EStrikeForceUISound. Empty: silent */
	UPROPERTY(config, EditAnywhere, Category="Interface", meta=(ArraySizeEnum="/Script/StrikeForce.EStrikeForceUISound"))
	TSoftObjectPtr<USoundBase> InterfaceSounds[static_cast<int32>(EStrikeForceUISound::Count)];

	virtual FName GetCategoryName() const override { return FName("Game"); }
};
