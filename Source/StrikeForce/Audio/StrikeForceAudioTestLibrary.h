// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "StrikeForceAudioTestLibrary.generated.h"

class USoundAttenuation;

/**
 *  Helpers for the automated audio tests (Python probes in -game): record what the game outputs, count the voices.
 */
UCLASS()
class STRIKEFORCE_API UStrikeForceAudioTestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:

	/** Starts recording the main output of the audio device of this world */
	UFUNCTION(BlueprintCallable, Category="Audio|Tests", meta=(WorldContext="WorldContextObject"))
	static void StartOutputRecording(const UObject* WorldContextObject, float ExpectedDuration);

	/** Stops the recording and writes it as <Folder>/<Name>.wav. Returns false without a recording */
	UFUNCTION(BlueprintCallable, Category="Audio|Tests", meta=(WorldContext="WorldContextObject"))
	static bool StopOutputRecording(const UObject* WorldContextObject, const FString& Name, const FString& Folder);

	/** Number of sounds playing on the audio device of this world (virtual ones included), as counted on the audio thread one frame ago */
	UFUNCTION(BlueprintPure, Category="Audio|Tests", meta=(WorldContext="WorldContextObject"))
	static int32 GetActiveSoundCount(const UObject* WorldContextObject);

	/** Number of playing sounds whose name contains Filter, e.g. SCUE_Rifle_Fire_3P, as counted one frame ago */
	UFUNCTION(BlueprintPure, Category="Audio|Tests", meta=(WorldContext="WorldContextObject"))
	static int32 CountActiveSounds(const UObject* WorldContextObject, const FString& Filter);

	/**
	 *  Starts listing every sound that starts on the audio device of this world: its name, the waves it chose, the
	 *  actor that played it, where, how loud. For the diagnosis of a sound heard in game (Lot 9.1)
	 */
	UFUNCTION(BlueprintCallable, Category="Audio|Tests", meta=(WorldContext="WorldContextObject"))
	static void StartSoundLog(const UObject* WorldContextObject);

	/**
	 *  Sounds started since the last call, oldest first: "start|sound|waves|owner|x y z|volume|class", start on the
	 *  clock of GetSoundLogClock. Call it every frame: a sound shorter than the time between two calls can be missed
	 */
	UFUNCTION(BlueprintCallable, Category="Audio|Tests", meta=(WorldContext="WorldContextObject"))
	static TArray<FString> ReadSoundLog(const UObject* WorldContextObject);

	/** Clock of the sound log, in seconds */
	UFUNCTION(BlueprintPure, Category="Audio|Tests")
	static double GetSoundLogClock();

	/**
	 *  Mutes or unmutes every sound cue whose name contains Name, for A/B comparisons in game. Audio debugger of the
	 *  development builds: nothing saved, no asset or mix changed. Returns false where the debugger is compiled out
	 */
	UFUNCTION(BlueprintCallable, Category="Audio|Tests")
	static bool SetDebugMuteSoundCue(const FString& Name, bool bMute);

	/** Removes every debug mute and solo */
	UFUNCTION(BlueprintCallable, Category="Audio|Tests")
	static void ClearDebugMutes();

	/**
	 *  Lot 21: volume a sound keeps at this distance of the listener with this attenuation (1: full volume), as the engine
	 *  computes it from the settings of the asset. For the measures of the mix: a shot near and far, a step near and far
	 */
	UFUNCTION(BlueprintPure, Category="Audio|Test")
	static float EvaluateAttenuation(const USoundAttenuation* Attenuation, float Distance);

	/**
	 *  Lot 24: with -DeterministicAudio on the command line, the engine replaces the sound card by the non real time
	 *  audio device of Movie Render Queue. This renders, at the end of every frame, as much sound as the frame lasted in
	 *  game time: a match filmed frame by frame at a fixed time step keeps its sound in step with the images, however
	 *  slowly the frames are drawn. Does nothing without the flag. Called once by the game instance
	 */
	static void InstallDeterministicAudio();
};
