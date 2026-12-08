// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceAudioEditorLibrary.h"
#include "StrikeForce.h"
#include "Sound/SoundCue.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundNodeDelay.h"
#include "Sound/SoundNodeDistanceCrossFade.h"
#include "Sound/SoundNodeLooping.h"
#include "Sound/SoundNodeMixer.h"
#include "Sound/SoundNodeModulator.h"
#include "Sound/SoundNodeRandom.h"
#include "Sound/SoundNodeWavePlayer.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNode.h"
#include "UObject/Package.h"
#include "UObject/UObjectHash.h"

#if WITH_EDITOR
namespace StrikeForceAudioEditor
{
	/**
	 *  A sound node of the cue, without its graph node yet: the graph node is made once the children are known, as it
	 *  gets one input pin per child
	 */
	template<typename T>
	T* NewSoundNode(USoundCue* Cue)
	{
		T* Node = NewObject<T>(Cue, NAME_None, RF_Transactional);
		Cue->AllNodes.Add(Node);
		return Node;
	}
}
#endif

bool UStrikeForceAudioEditorLibrary::BuildSoundCue(USoundCue* Cue, const TArray<FStrikeForceCueLayer>& Layers, float VolumeMin, float VolumeMax,
	float PitchMin, float PitchMax, bool bLoopWaves, float DelayMin, float DelayMax)
{
#if WITH_EDITOR
	if (!Cue)
	{
		return false;
	}

	using namespace StrikeForceAudioEditor;

	TArray<const FStrikeForceCueLayer*> UsedLayers;

	for (const FStrikeForceCueLayer& Layer : Layers)
	{
		if (Layer.Waves.ContainsByPredicate([](const TObjectPtr<USoundWave>& Wave) { return Wave != nullptr; }))
		{
			UsedLayers.Add(&Layer);
		}
	}

	if (UsedLayers.Num() == 0)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("BuildSoundCue: '%s' has no sound to play."), *GetNameSafe(Cue));
		return false;
	}

	Cue->Modify();

	// start from an empty graph: the script can be run again
	Cue->FirstNode = nullptr;
	Cue->AllNodes.Reset();
	Cue->ResetGraph();

	// one random pick per layer, never the same wave twice in a row
	TArray<USoundNode*> LayerNodes;

	for (const FStrikeForceCueLayer* Layer : UsedLayers)
	{
		TArray<USoundNode*> Players;

		for (USoundWave* Wave : Layer->Waves)
		{
			if (!Wave)
			{
				continue;
			}

			USoundNodeWavePlayer* Player = NewSoundNode<USoundNodeWavePlayer>(Cue);
			Player->SetSoundWave(Wave);
			Player->bLooping = bLoopWaves;
			Players.Add(Player);
		}

		if (Players.Num() == 1)
		{
			LayerNodes.Add(Players[0]);
			continue;
		}

		USoundNodeRandom* Random = NewSoundNode<USoundNodeRandom>(Cue);
		Random->bRandomizeWithoutReplacement = true;
		Random->SetChildNodes(Players);
		LayerNodes.Add(Random);
	}

	USoundNode* Top = LayerNodes[0];

	const bool bDistanceLayers = UsedLayers.ContainsByPredicate([](const FStrikeForceCueLayer* Layer) { return Layer->HasDistances(); });

	if (bDistanceLayers)
	{
		// each layer heard over its own range of distances
		USoundNodeDistanceCrossFade* CrossFade = NewSoundNode<USoundNodeDistanceCrossFade>(Cue);
		CrossFade->SetChildNodes(LayerNodes);

		for (int32 Index = 0; Index < UsedLayers.Num() && Index < CrossFade->CrossFadeInput.Num(); ++Index)
		{
			const FStrikeForceCueLayer& Layer = *UsedLayers[Index];
			FDistanceDatum& Datum = CrossFade->CrossFadeInput[Index];
			Datum.FadeInDistanceStart = Layer.FadeInStart;
			Datum.FadeInDistanceEnd = Layer.FadeInEnd;
			Datum.FadeOutDistanceStart = Layer.FadeOutEnd > 0.0f ? Layer.FadeOutStart : 1.0e7f;
			Datum.FadeOutDistanceEnd = Layer.FadeOutEnd > 0.0f ? Layer.FadeOutEnd : 1.0e7f;
			Datum.Volume = Layer.Volume;
		}

		Top = CrossFade;
	}
	else if (LayerNodes.Num() > 1)
	{
		USoundNodeMixer* Mixer = NewSoundNode<USoundNodeMixer>(Cue);
		Mixer->SetChildNodes(LayerNodes);

		for (int32 Index = 0; Index < UsedLayers.Num() && Index < Mixer->InputVolume.Num(); ++Index)
		{
			Mixer->InputVolume[Index] = UsedLayers[Index]->Volume;
		}

		Top = Mixer;
	}
	else if (!FMath::IsNearlyEqual(UsedLayers[0]->Volume, 1.0f))
	{
		VolumeMin *= UsedLayers[0]->Volume;
		VolumeMax *= UsedLayers[0]->Volume;
	}

	// a little variation on every play
	USoundNodeModulator* Modulator = NewSoundNode<USoundNodeModulator>(Cue);
	Modulator->VolumeMin = VolumeMin;
	Modulator->VolumeMax = FMath::Max(VolumeMin, VolumeMax);
	Modulator->PitchMin = PitchMin;
	Modulator->PitchMax = FMath::Max(PitchMin, PitchMax);
	TArray<USoundNode*> ModulatorChildren = { Top };
	Modulator->SetChildNodes(ModulatorChildren);
	Top = Modulator;

	// spaced events: wait, play one, start again
	if (DelayMax > 0.0f)
	{
		USoundNodeDelay* Delay = NewSoundNode<USoundNodeDelay>(Cue);
		Delay->DelayMin = DelayMin;
		Delay->DelayMax = FMath::Max(DelayMin, DelayMax);
		TArray<USoundNode*> DelayChildren = { Top };
		Delay->SetChildNodes(DelayChildren);

		USoundNodeLooping* Looping = NewSoundNode<USoundNodeLooping>(Cue);
		Looping->bLoopIndefinitely = true;
		TArray<USoundNode*> LoopingChildren = { Delay };
		Looping->SetChildNodes(LoopingChildren);
		Top = Looping;
	}

	Cue->FirstNode = Top;

	for (USoundNode* Node : Cue->AllNodes)
	{
		Cue->SetupSoundNode(Node, false);
	}

	Cue->LinkGraphNodesFromSoundNodes();
	// the nodes of the graph replaced above are still inside the cue: out of the package, or they are saved with it
	PurgeOrphanCueNodes(Cue);
	Cue->CacheAggregateValues();
	Cue->PostEditChange();
	Cue->MarkPackageDirty();

	return true;
#else
	return false;
#endif
}

bool UStrikeForceAudioEditorLibrary::SetMeshSocket(USkeletalMesh* Mesh, FName SocketName, FName BoneName, FVector Location, FRotator Rotation)
{
#if WITH_EDITOR
	if (!Mesh || SocketName.IsNone())
	{
		return false;
	}

	// the socket of the mesh if it has one by that name (those of the skeleton are left alone)
	USkeletalMeshSocket* Socket = nullptr;

	for (USkeletalMeshSocket* Existing : Mesh->GetMeshOnlySocketList())
	{
		if (Existing && Existing->SocketName == SocketName)
		{
			Socket = Existing;
			break;
		}
	}

	Mesh->Modify();

	if (!Socket)
	{
		Socket = NewObject<USkeletalMeshSocket>(Mesh, NAME_None, RF_Transactional);
		Socket->SocketName = SocketName;
		Mesh->AddSocket(Socket, false);
	}

	Socket->BoneName = BoneName;
	Socket->RelativeLocation = Location;
	Socket->RelativeRotation = Rotation;
	Mesh->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

int32 UStrikeForceAudioEditorLibrary::ReplaceCueWaves(USoundCue* Cue, const TArray<USoundWave*>& From, const TArray<USoundWave*>& To)
{
#if WITH_EDITOR
	if (!Cue || From.Num() != To.Num())
	{
		return 0;
	}

	int32 Changed = 0;
	Cue->Modify();

	for (USoundNode* Node : Cue->AllNodes)
	{
		USoundNodeWavePlayer* Player = Cast<USoundNodeWavePlayer>(Node);
		const int32 Index = Player ? From.IndexOfByKey(Player->GetSoundWave()) : INDEX_NONE;

		if (Index != INDEX_NONE && To[Index])
		{
			Player->Modify();
			Player->SetSoundWave(To[Index]);
			++Changed;
		}
	}

	if (Changed > 0)
	{
		Cue->CacheAggregateValues();
		Cue->MarkPackageDirty();
	}

	return Changed;
#else
	return 0;
#endif
}

TArray<USoundWave*> UStrikeForceAudioEditorLibrary::GetCueWaves(USoundCue* Cue)
{
	TArray<USoundWave*> Waves;
#if WITH_EDITOR
	if (Cue)
	{
		for (USoundNode* Node : Cue->AllNodes)
		{
			if (const USoundNodeWavePlayer* Player = Cast<USoundNodeWavePlayer>(Node))
			{
				Waves.Add(Player->GetSoundWave());
			}
		}
	}
#endif
	return Waves;
}

int32 UStrikeForceAudioEditorLibrary::PurgeOrphanCueNodes(USoundCue* Cue)
{
#if WITH_EDITOR
	if (!Cue)
	{
		return 0;
	}

	TSet<const UObject*> Live;

	for (const USoundNode* Node : Cue->AllNodes)
	{
		Live.Add(Node);
	}

	if (const UEdGraph* Graph = Cue->GetGraph())
	{
		Live.Add(Graph);

		for (const UEdGraphNode* GraphNode : Graph->Nodes)
		{
			Live.Add(GraphNode);
		}
	}

	TArray<UObject*> Inner;
	GetObjectsWithOuter(Cue, Inner, true);
	int32 Purged = 0;

	for (UObject* Object : Inner)
	{
		// a node moved out with its outer is not looked at again
		if (!Object || Object->GetOutermost() != Cue->GetOutermost() || Live.Contains(Object))
		{
			continue;
		}

		if (Object->IsA<USoundNode>() || Object->IsA<UEdGraphNode>())
		{
			// out of the package is enough for it not to be saved; a node kept in the root set (commandlet loads) stays alive
			Object->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional | REN_DoNotDirty);

			if (!Object->IsRooted())
			{
				Object->MarkAsGarbage();
			}
			++Purged;
		}
	}

	if (Purged > 0)
	{
		Cue->MarkPackageDirty();
	}

	return Purged;
#else
	return 0;
#endif
}

FString UStrikeForceAudioEditorLibrary::DescribeCueGraph(USoundCue* Cue)
{
#if WITH_EDITOR
	if (!Cue)
	{
		return TEXT("no cue");
	}

	// what is played: the nodes reached from the first one, the empty inputs met on the way, the wave players with a wave
	TArray<USoundNode*> Reached;

	if (Cue->FirstNode)
	{
		Cue->RecursiveFindAllNodes(Cue->FirstNode, Reached);
	}

	int32 EmptyInputs = 0;
	int32 Players = 0;
	int32 PlayersWithWave = 0;
	int32 OutsideCue = 0;

	for (const USoundNode* Node : Reached)
	{
		if (!Node)
		{
			continue;
		}

		if (Node->GetOutermost() != Cue->GetOutermost())
		{
			++OutsideCue;
		}

		for (const USoundNode* Child : Node->ChildNodes)
		{
			EmptyInputs += Child ? 0 : 1;
		}

		if (const USoundNodeWavePlayer* Player = Cast<USoundNodeWavePlayer>(Node))
		{
			++Players;
			PlayersWithWave += Player->GetSoundWave() ? 1 : 0;
		}
	}

	int32 Listed = 0;

	for (const USoundNode* Node : Cue->AllNodes)
	{
		Listed += Node ? 1 : 0;
	}

	return FString::Printf(TEXT("first=%d reached=%d listed=%d empty_inputs=%d players=%d with_wave=%d outside=%d"),
		Cue->FirstNode ? 1 : 0, Reached.Num(), Listed, EmptyInputs, Players, PlayersWithWave, OutsideCue);
#else
	return FString();
#endif
}
