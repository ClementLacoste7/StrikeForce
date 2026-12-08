// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "StrikeForceAudioSettings.h"
#include "StrikeForceUserSettings.h"
#include "StrikeForceAudioSubsystem.generated.h"

class UWorld;
class UAudioComponent;
class USoundMix;

/**
 *  Applies the volume settings of the player to the sound mix, at once, whether they are only previewed in the
 *  settings menu or applied: the settings object decides what is saved, this only follows the values in use.
 *  Also plays the interface sounds. One per game instance: from the main menu to the match, across map changes.
 */
UCLASS()
class STRIKEFORCE_API UStrikeForceAudioSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Plays an interface sound, not spatialized. Safe to call from any widget */
	UFUNCTION(BlueprintCallable, Category="Audio", meta=(WorldContext="WorldContextObject"))
	static void PlayInterfaceSound(const UObject* WorldContextObject, EStrikeForceUISound Sound);

	/** Volume currently applied to a channel, 0 to 1. For tests */
	UFUNCTION(BlueprintPure, Category="Audio")
	float GetAppliedVolume(EStrikeForceVolume Channel) const;

	/** Pushes the mix (once per world) and sets the volume of each class */
	void ApplyVolumes();

	/**
	 *  Lot 14: plays the music of the menus, fading in. One single audio component for the whole game, kept across map loads:
	 *  a call while it plays only cancels a fade out, it never starts a second instance. In the Music sound class, so the
	 *  Music and General volumes apply to it
	 */
	UFUNCTION(BlueprintCallable, Category="Audio", meta=(WorldContext="WorldContextObject"))
	static void PlayMenuMusic(const UObject* WorldContextObject, float FadeInTime = 1.5f);

	/** Lot 14: fades the music of the menus out (launch of a match) */
	UFUNCTION(BlueprintCallable, Category="Audio", meta=(WorldContext="WorldContextObject"))
	static void StopMenuMusic(const UObject* WorldContextObject, float FadeOutTime = 1.0f);

	/** True while the music of the menus is wanted (playing or fading in) */
	UFUNCTION(BlueprintPure, Category="Audio")
	bool IsMenuMusicWanted() const { return bMenuMusicWanted; }

	/** True while the audio component of the music plays (also during a fade out). For tests */
	UFUNCTION(BlueprintPure, Category="Audio")
	bool IsMenuMusicPlaying() const;

	/** Number of audio components created for the music since the start: 1 for the whole game. For tests */
	UFUNCTION(BlueprintPure, Category="Audio")
	int32 GetMenuMusicComponentCount() const { return MenuMusicComponentCount; }

	/** Number of times the music started from silence. For tests */
	UFUNCTION(BlueprintPure, Category="Audio")
	int32 GetMenuMusicStartCount() const { return MenuMusicStartCount; }

	/** Lot 25: path of the sound of the music component, empty before the first start. For tests */
	UFUNCTION(BlueprintPure, Category="Audio")
	FString GetMenuMusicSoundPath() const;

	//~ Lot 22: dynamic mix

	/**
	 *  The state of the local player, given by its controller a few times a second: the mix follows it. Under
	 *  LowHealthOn of its health the world is muffled (a low pass and less level on the weapons, the impacts, the steps
	 *  and the ambience) and the heart is heard, until the health is back over LowHealthOff or the player dies
	 */
	UFUNCTION(BlueprintCallable, Category="Audio", meta=(WorldContext="WorldContextObject"))
	static void SetPlayerState(const UObject* WorldContextObject, float HealthRatio, bool bAlive);

	/** A blast hurt the player: the world is deafened for a moment, then comes back (the mix ends by itself) */
	UFUNCTION(BlueprintCallable, Category="Audio", meta=(WorldContext="WorldContextObject"))
	static void NotifyBlast(const UObject* WorldContextObject, float Damage);

	/**
	 *  A shot was fired within earshot of the player (its own or one of a fighter close by). The voice of the announcer
	 *  speaks louder for a moment after it: a line said in a firefight is heard as well as one said in the calm
	 */
	UFUNCTION(BlueprintCallable, Category="Audio", meta=(WorldContext="WorldContextObject"))
	static void NotifyLoudMoment(const UObject* WorldContextObject);

	/** Real seconds since the last loud moment (a large number before the first one) */
	UFUNCTION(BlueprintPure, Category="Audio")
	float GetSecondsSinceLoud() const;

	/** For tests: the low health mix is on, the heart plays, times each mix was pushed */
	UFUNCTION(BlueprintPure, Category="Audio")
	bool IsLowHealthMixOn() const { return bLowHealthMix; }

	UFUNCTION(BlueprintPure, Category="Audio")
	bool IsHeartbeatPlaying() const;

	UFUNCTION(BlueprintPure, Category="Audio")
	int32 GetLowHealthMixCount() const { return LowHealthMixCount; }

	UFUNCTION(BlueprintPure, Category="Audio")
	int32 GetBlastMixCount() const { return BlastMixCount; }

	/** For tests: the low pass and the volume the low health mix and the blast mix put on the weapons */
	UFUNCTION(BlueprintPure, Category="Audio")
	FVector4 GetDynamicMixValues() const { return FVector4(LowHealthCutoff, LowHealthVolume, BlastCutoff, BlastVolume); }

protected:

	void HandleSettingsChanged();
	void HandlePostLoadMap(UWorld* World);

	/** Volumes last applied, per channel */
	float AppliedVolumes[static_cast<int32>(EStrikeForceVolume::Count)] = { 1.0f, 1.0f, 1.0f, 1.0f };

	/** World the mix was pushed in */
	TWeakObjectPtr<UWorld> MixWorld;

	/** The limiter is on the main output of the audio device, which outlives the maps: added once */
	bool bLimiterAdded = false;

	FDelegateHandle SettingsChangedHandle;
	FDelegateHandle PostLoadMapHandle;

	/** Lot 14: the music of the menus, persistent across map loads */
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> MenuMusicComponent;

	bool bMenuMusicWanted = false;
	int32 MenuMusicComponentCount = 0;
	int32 MenuMusicStartCount = 0;

	/** Returns the audio subsystem of the game instance of an object */
	static UStrikeForceAudioSubsystem* GetFrom(const UObject* WorldContextObject);

	/** Interface sounds, loaded on first use */
	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundBase>> LoadedInterfaceSounds;

	//~ Lot 22: dynamic mix

	/** Share of the health under which the low health mix comes, and over which it leaves */
	float LowHealthOn = 0.35f;
	float LowHealthOff = 0.6f;

	/** Low pass (Hz) and volume put on the weapons, the impacts and the steps; the ambience goes lower */
	float LowHealthCutoff = 2200.0f;
	float LowHealthVolume = 0.75f;
	float BlastCutoff = 700.0f;
	float BlastVolume = 0.5f;

	/** A blast deafens from this damage; the mix holds this long, then fades out */
	float BlastMinDamage = 15.0f;
	float BlastHold = 0.8f;
	float BlastFadeOut = 1.8f;

	/** Made at the first use, kept for the whole game */
	UPROPERTY(Transient)
	TObjectPtr<USoundMix> LowHealthMix;

	UPROPERTY(Transient)
	TObjectPtr<USoundMix> BlastMix;

	/** The heart, one component per world */
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> Heartbeat;

	TWeakObjectPtr<UWorld> HeartbeatWorld;

	bool bLowHealthMix = false;
	double LastLoudTime = -1000.0;
	int32 LowHealthMixCount = 0;
	int32 BlastMixCount = 0;

	/** Builds the two mixes from the classes of the settings (false when the classes are missing) */
	bool EnsureDynamicMixes();

	/** Takes the low health mix and the heart off */
	void EndLowHealth(UWorld* World, float FadeOutTime);
};
