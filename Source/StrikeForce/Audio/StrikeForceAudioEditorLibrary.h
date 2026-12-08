// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "StrikeForceAudioEditorLibrary.generated.h"

class USoundCue;
class USoundWave;
class USkeletalMesh;

/** One layer of a sound cue: one of its waves is picked at random each time, at this volume */
USTRUCT(BlueprintType)
struct FStrikeForceCueLayer
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Audio")
	TArray<TObjectPtr<USoundWave>> Waves;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Audio")
	float Volume = 1.0f;

	/**
	 *  Distance to the listener over which the layer fades in, then fades out (cm). All 0: heard at any distance.
	 *  When a layer of the cue has distances, the layers are blended by a Distance Crossfade node instead of a Mixer:
	 *  e.g. the close shot fades out as the distant one fades in
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Audio")
	float FadeInStart = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Audio")
	float FadeInEnd = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Audio")
	float FadeOutStart = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Audio")
	float FadeOutEnd = 0.0f;

	bool HasDistances() const { return FadeInEnd > 0.0f || FadeOutEnd > 0.0f; }
};

/**
 *  Editor helpers for Tools/AssetSetup/setup_audio.py: the graph of a sound cue can't be built from Python.
 *  Does nothing outside the editor.
 */
UCLASS()
class STRIKEFORCE_API UStrikeForceAudioEditorLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:

	/**
	 *  Replaces the graph of a sound cue:
	 *    [Looping <- Delay (DelayMin..DelayMax)] <- Modulator (volume and pitch ranges) <- Mixer of the layers
	 *  (Distance Crossfade instead of the Mixer when a layer has fade distances)
	 *  Each layer is a Random node (no immediate repeat) over its waves. bLoopWaves loops the waves themselves (ambience
	 *  beds). A delay > 0 makes a cue that plays one random sound every DelayMin..DelayMax seconds, forever (spaced
	 *  ambience events). Returns false on empty input
	 */
	UFUNCTION(BlueprintCallable, Category="StrikeForce|Editor")
	static bool BuildSoundCue(USoundCue* Cue, const TArray<FStrikeForceCueLayer>& Layers, float VolumeMin = 1.0f, float VolumeMax = 1.0f,
		float PitchMin = 1.0f, float PitchMax = 1.0f, bool bLoopWaves = false, float DelayMin = 0.0f, float DelayMax = 0.0f);

	/**
	 *  Lot 24: a socket of the skeletal mesh itself (not of its skeleton), made or moved: the meshes of the shotgun and
	 *  the machine gun share the skeleton of the rifle but put their muzzle elsewhere. Python can't name a socket.
	 *  Returns false outside the editor or without a mesh
	 */
	UFUNCTION(BlueprintCallable, Category="StrikeForce|Editor")
	static bool SetMeshSocket(USkeletalMesh* Mesh, FName SocketName, FName BoneName, FVector Location, FRotator Rotation);

	/**
	 *  Lot 25: every wave player of the cue that plays one of the waves From plays the wave To of the same index instead.
	 *  The graph, its layers, distances and volumes are kept. Returns the number of wave players changed (0 outside the
	 *  editor)
	 */
	UFUNCTION(BlueprintCallable, Category="StrikeForce|Editor")
	static int32 ReplaceCueWaves(USoundCue* Cue, const TArray<USoundWave*>& From, const TArray<USoundWave*>& To);

	/** Lot 25: the waves played by the wave players of the cue (empty outside the editor) */
	UFUNCTION(BlueprintCallable, Category="StrikeForce|Editor")
	static TArray<USoundWave*> GetCueWaves(USoundCue* Cue);

	/**
	 *  Lot 25: the sound nodes and graph nodes left inside the cue by an earlier graph (not in its list of nodes) are moved
	 *  out of the package. They play nothing but were saved with the cue, holding a reference to the waves they used to
	 *  play. Returns the number of nodes moved out (0 outside the editor)
	 */
	UFUNCTION(BlueprintCallable, Category="StrikeForce|Editor")
	static int32 PurgeOrphanCueNodes(USoundCue* Cue);

	/**
	 *  Lot 25: the graph played by the cue, in one line: whether it has a first node, the nodes reached from it, the nodes of
	 *  its list, the empty inputs met, the wave players reached and those with a wave, the reached nodes found outside the
	 *  cue's package (a broken link). Empty outside the editor
	 */
	UFUNCTION(BlueprintCallable, Category="StrikeForce|Editor")
	static FString DescribeCueGraph(USoundCue* Cue);
};

