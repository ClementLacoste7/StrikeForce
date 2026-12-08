// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterAnimationEditorLibrary.h"
#include "Animation/BlendSpace.h"
#include "Animation/AnimSequence.h"
#include "StrikeForce.h"

#if WITH_EDITOR
#include "Animation/AnimBlueprint.h"
#include "AnimGraphNode_LinkedInputPose.h"
#include "AnimGraphNode_Root.h"
#include "EdGraph/EdGraph.h"
#include "EdGraphSchema_K2.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Animation/AnimData/IAnimationDataController.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "AnimGraphNode_RetargetPoseFromMesh.h"
#include "Retargeter/IKRetargeter.h"
#endif

bool UShooterAnimationEditorLibrary::SetupLocomotionBlendSpace(UBlendSpace* BlendSpace, const TArray<FShooterBlendSpaceSample>& Samples, float MaxSpeed, int32 DirectionDivisions, int32 SpeedDivisions)
{
#if WITH_EDITOR
	if (!BlendSpace)
	{
		return false;
	}

	BlendSpace->Modify();

	// the axes are protected: set them through reflection, as the details panel does
	if (FStructProperty* AxesProperty = FindFProperty<FStructProperty>(UBlendSpace::StaticClass(), TEXT("BlendParameters")))
	{
		FBlendParameter* Axes = AxesProperty->ContainerPtrToValuePtr<FBlendParameter>(BlendSpace);

		Axes[0].DisplayName = TEXT("Direction");
		Axes[0].Min = -180.0f;
		Axes[0].Max = 180.0f;
		Axes[0].GridNum = FMath::Max(DirectionDivisions, 1);
		Axes[0].bSnapToGrid = false;
		Axes[0].bWrapInput = true;

		Axes[1].DisplayName = TEXT("Speed");
		Axes[1].Min = 0.0f;
		Axes[1].Max = MaxSpeed;
		Axes[1].GridNum = FMath::Max(SpeedDivisions, 1);
		Axes[1].bSnapToGrid = false;
		Axes[1].bWrapInput = false;
	}
	else
	{
		UE_LOG(LogStrikeForce, Error, TEXT("SetupLocomotionBlendSpace: the BlendParameters property of UBlendSpace was not found."));
		return false;
	}

	for (int32 Index = BlendSpace->GetBlendSamples().Num() - 1; Index >= 0; --Index)
	{
		BlendSpace->DeleteSample(Index);
	}

	bool bAllAdded = true;

	for (const FShooterBlendSpaceSample& Sample : Samples)
	{
		if (BlendSpace->AddSample(Sample.Animation, FVector(Sample.Direction, Sample.Speed, 0.0f)) == INDEX_NONE)
		{
			UE_LOG(LogStrikeForce, Error, TEXT("SetupLocomotionBlendSpace: '%s' refused the sample '%s' at (%.0f, %.0f)."), *GetNameSafe(BlendSpace), *GetNameSafe(Sample.Animation), Sample.Direction, Sample.Speed);
			bAllAdded = false;
		}
	}

	BlendSpace->ValidateSampleData();
	BlendSpace->ResampleData();
	BlendSpace->PostEditChange();
	BlendSpace->MarkPackageDirty();

	return bAllAdded;
#else
	return false;
#endif
}

bool UShooterAnimationEditorLibrary::SetupRetargetAnimBlueprint(UAnimBlueprint* AnimBlueprint, UObject* IKRetargeter)
{
#if WITH_EDITOR
	UIKRetargeter* Retargeter = Cast<UIKRetargeter>(IKRetargeter);

	if (!AnimBlueprint || !Retargeter)
	{
		return false;
	}

	UEdGraph* AnimGraph = nullptr;

	for (UEdGraph* Graph : AnimBlueprint->FunctionGraphs)
	{
		if (Graph && Graph->GetFName() == UEdGraphSchema_K2::GN_AnimGraph)
		{
			AnimGraph = Graph;
			break;
		}
	}

	UAnimGraphNode_Root* Root = nullptr;
	UAnimGraphNode_RetargetPoseFromMesh* Retarget = nullptr;

	for (UEdGraphNode* Node : AnimGraph ? AnimGraph->Nodes : TArray<TObjectPtr<UEdGraphNode>>())
	{
		Root = Root ? Root : Cast<UAnimGraphNode_Root>(Node);
		Retarget = Retarget ? Retarget : Cast<UAnimGraphNode_RetargetPoseFromMesh>(Node);
	}

	if (!AnimGraph || !Root)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("SetupRetargetAnimBlueprint: '%s' has no AnimGraph or Output Pose."), *GetNameSafe(AnimBlueprint));
		return false;
	}

	AnimBlueprint->Modify();

	if (!Retarget)
	{
		FGraphNodeCreator<UAnimGraphNode_RetargetPoseFromMesh> Creator(*AnimGraph);
		Retarget = Creator.CreateNode();
		Retarget->NodePosX = Root->NodePosX - 420;
		Retarget->NodePosY = Root->NodePosY;
		Creator.Finalize();
	}

	// the pose of the attach parent (the mannequin of the combatant), through this retargeter
	// the node data is private to the graph node: reached through its reflected property
	const FStructProperty* NodeProperty = FindFProperty<FStructProperty>(UAnimGraphNode_RetargetPoseFromMesh::StaticClass(), TEXT("Node"));
	FAnimNode_RetargetPoseFromMesh* NodeData = NodeProperty ? NodeProperty->ContainerPtrToValuePtr<FAnimNode_RetargetPoseFromMesh>(Retarget) : nullptr;

	if (!NodeData)
	{
		return false;
	}

	NodeData->RetargetFrom = ERetargetSourceMode::ParentSkeletalMeshComponent;
	NodeData->IKRetargeterAsset = Retargeter;
	NodeData->bSuppressWarnings = true;

	UEdGraphPin* PoseOut = nullptr;
	UEdGraphPin* Result = nullptr;

	for (UEdGraphPin* Pin : Retarget->Pins)
	{
		PoseOut = (!PoseOut && Pin->Direction == EGPD_Output) ? Pin : PoseOut;
	}

	for (UEdGraphPin* Pin : Root->Pins)
	{
		Result = (!Result && Pin->Direction == EGPD_Input) ? Pin : Result;
	}

	if (!PoseOut || !Result)
	{
		return false;
	}

	Result->BreakAllPinLinks();
	if (!AnimGraph->GetSchema()->TryCreateConnection(PoseOut, Result))
	{
		UE_LOG(LogStrikeForce, Error, TEXT("SetupRetargetAnimBlueprint: could not link the retarget node in '%s'."), *GetNameSafe(AnimBlueprint));
		return false;
	}

	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(AnimBlueprint);
	FKismetEditorUtilities::CompileBlueprint(AnimBlueprint);

	return AnimBlueprint->Status != BS_Error;
#else
	return false;
#endif
}

bool UShooterAnimationEditorLibrary::SetupInputPoseAnimBlueprint(UAnimBlueprint* AnimBlueprint)
{
#if WITH_EDITOR
	if (!AnimBlueprint)
	{
		return false;
	}

	UEdGraph* AnimGraph = nullptr;

	for (UEdGraph* Graph : AnimBlueprint->FunctionGraphs)
	{
		if (Graph && Graph->GetFName() == UEdGraphSchema_K2::GN_AnimGraph)
		{
			AnimGraph = Graph;
			break;
		}
	}

	if (!AnimGraph)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("SetupInputPoseAnimBlueprint: '%s' has no AnimGraph."), *GetNameSafe(AnimBlueprint));
		return false;
	}

	UAnimGraphNode_Root* Root = nullptr;
	UAnimGraphNode_LinkedInputPose* Input = nullptr;

	for (UEdGraphNode* Node : AnimGraph->Nodes)
	{
		Root = Root ? Root : Cast<UAnimGraphNode_Root>(Node);
		Input = Input ? Input : Cast<UAnimGraphNode_LinkedInputPose>(Node);
	}

	if (!Root)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("SetupInputPoseAnimBlueprint: '%s' has no Output Pose node."), *GetNameSafe(AnimBlueprint));
		return false;
	}

	AnimBlueprint->Modify();

	if (!Input)
	{
		FGraphNodeCreator<UAnimGraphNode_LinkedInputPose> Creator(*AnimGraph);
		Input = Creator.CreateNode();
		Input->NodePosX = Root->NodePosX - 400;
		Input->NodePosY = Root->NodePosY;
		Creator.Finalize();
	}

	// pose output of the input node into the result of the output node
	UEdGraphPin* PoseOut = nullptr;
	UEdGraphPin* Result = nullptr;

	for (UEdGraphPin* Pin : Input->Pins)
	{
		PoseOut = (!PoseOut && Pin->Direction == EGPD_Output) ? Pin : PoseOut;
	}

	for (UEdGraphPin* Pin : Root->Pins)
	{
		Result = (!Result && Pin->Direction == EGPD_Input) ? Pin : Result;
	}

	if (!PoseOut || !Result || !AnimGraph->GetSchema()->TryCreateConnection(PoseOut, Result))
	{
		UE_LOG(LogStrikeForce, Error, TEXT("SetupInputPoseAnimBlueprint: could not link Input Pose to Output Pose in '%s'."), *GetNameSafe(AnimBlueprint));
		return false;
	}

	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(AnimBlueprint);
	FKismetEditorUtilities::CompileBlueprint(AnimBlueprint);

	return AnimBlueprint->Status != BS_Error;
#else
	return false;
#endif
}

int32 UShooterAnimationEditorLibrary::GetBlendSpaceSampleCount(const UBlendSpace* BlendSpace)
{
	return BlendSpace ? BlendSpace->GetBlendSamples().Num() : 0;
}

bool UShooterAnimationEditorLibrary::WriteAnimationKeys(UAnimSequence* Sequence, int32 FrameRate, int32 NumKeys, const TArray<FName>& BoneNames, const TArray<FTransform>& LocalTransforms)
{
#if WITH_EDITOR
	if (!Sequence || FrameRate <= 0 || NumKeys < 2 || LocalTransforms.Num() != BoneNames.Num() * NumKeys)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("WriteAnimationKeys: bad arguments for '%s' (%d bones, %d keys, %d transforms)."), *GetNameSafe(Sequence), BoneNames.Num(), NumKeys, LocalTransforms.Num());
		return false;
	}

	Sequence->Modify();

	IAnimationDataController& Controller = Sequence->GetController();
	Controller.InitializeModel();
	Controller.OpenBracket(NSLOCTEXT("ShooterAnimationEditorLibrary", "WriteAnimationKeys", "Write animation keys"));
	Controller.SetFrameRate(FFrameRate(FrameRate, 1));
	Controller.SetNumberOfFrames(FFrameNumber(NumKeys - 1));
	Controller.RemoveAllBoneTracks();

	bool bAllWritten = true;

	for (int32 BoneIndex = 0; BoneIndex < BoneNames.Num(); ++BoneIndex)
	{
		TArray<FVector3f> Positions;
		TArray<FQuat4f> Rotations;
		TArray<FVector3f> Scales;
		Positions.Reserve(NumKeys);
		Rotations.Reserve(NumKeys);
		Scales.Reserve(NumKeys);

		for (int32 Key = 0; Key < NumKeys; ++Key)
		{
			const FTransform& Transform = LocalTransforms[BoneIndex * NumKeys + Key];
			Positions.Add(FVector3f(Transform.GetTranslation()));
			Rotations.Add(FQuat4f(Transform.GetRotation().GetNormalized()));
			Scales.Add(FVector3f(Transform.GetScale3D()));
		}

		if (!Controller.AddBoneCurve(BoneNames[BoneIndex]) || !Controller.SetBoneTrackKeys(BoneNames[BoneIndex], Positions, Rotations, Scales))
		{
			UE_LOG(LogStrikeForce, Error, TEXT("WriteAnimationKeys: could not write the track of '%s' in '%s'."), *BoneNames[BoneIndex].ToString(), *GetNameSafe(Sequence));
			bAllWritten = false;
		}
	}

	Controller.NotifyPopulated();
	Controller.CloseBracket();

	Sequence->PostEditChange();
	Sequence->MarkPackageDirty();

	return bAllWritten;
#else
	return false;
#endif
}

int32 UShooterAnimationEditorLibrary::GetBoneVertexBounds(USkeletalMesh* Mesh, FName BoneName, FVector& OutMin, FVector& OutMax)
{
	OutMin = OutMax = FVector::ZeroVector;

#if WITH_EDITOR
	const FSkeletalMeshModel* Model = Mesh ? Mesh->GetImportedModel() : nullptr;

	if (!Model || Model->LODModels.Num() == 0)
	{
		return 0;
	}

	const FReferenceSkeleton& RefSkeleton = Mesh->GetRefSkeleton();
	const int32 BoneIndex = RefSkeleton.FindBoneIndex(BoneName);

	if (BoneIndex == INDEX_NONE)
	{
		return 0;
	}

	// reference pose of the bone, in the space of the mesh: the vertices are stored in that space
	FTransform BoneTransform = RefSkeleton.GetRefBonePose()[BoneIndex];

	for (int32 Parent = RefSkeleton.GetParentIndex(BoneIndex); Parent != INDEX_NONE; Parent = RefSkeleton.GetParentIndex(Parent))
	{
		BoneTransform = BoneTransform * RefSkeleton.GetRefBonePose()[Parent];
	}

	FBox Bounds(ForceInit);
	int32 Count = 0;

	for (const FSkelMeshSection& Section : Model->LODModels[0].Sections)
	{
		for (const FSoftSkinVertex& Vertex : Section.SoftVertices)
		{
			// the influence with the largest weight decides which part the vertex belongs to
			int32 Best = 0;

			for (int32 Influence = 1; Influence < MAX_TOTAL_INFLUENCES; ++Influence)
			{
				Best = (Vertex.InfluenceWeights[Influence] > Vertex.InfluenceWeights[Best]) ? Influence : Best;
			}

			const int32 LocalBone = Vertex.InfluenceBones[Best];

			if (Section.BoneMap.IsValidIndex(LocalBone) && Section.BoneMap[LocalBone] == BoneIndex)
			{
				Bounds += BoneTransform.InverseTransformPosition(FVector(Vertex.Position));
				++Count;
			}
		}
	}

	if (Count > 0)
	{
		OutMin = Bounds.Min;
		OutMax = Bounds.Max;
	}

	return Count;
#else
	return 0;
#endif
}

bool UShooterAnimationEditorLibrary::AddMeshSocket(USkeletalMesh* Mesh, FName SocketName, FName BoneName, FVector RelativeLocation, FRotator RelativeRotation)
{
#if WITH_EDITOR
	if (!Mesh || SocketName.IsNone() || Mesh->GetRefSkeleton().FindBoneIndex(BoneName) == INDEX_NONE)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("AddMeshSocket: bad arguments for '%s' (socket '%s', bone '%s')."), *GetNameSafe(Mesh), *SocketName.ToString(), *BoneName.ToString());
		return false;
	}

	Mesh->Modify();

	// the mesh's own sockets only: the skeleton is shared with the animations of the pack
	USkeletalMeshSocket* Socket = nullptr;

	for (USkeletalMeshSocket* Existing : Mesh->GetMeshOnlySocketList())
	{
		if (Existing && Existing->SocketName == SocketName)
		{
			Socket = Existing;
			break;
		}
	}

	if (!Socket)
	{
		Socket = NewObject<USkeletalMeshSocket>(Mesh);
		Socket->SocketName = SocketName;
		Mesh->GetMeshOnlySocketList().Add(Socket);
	}

	Socket->BoneName = BoneName;
	Socket->RelativeLocation = RelativeLocation;
	Socket->RelativeRotation = RelativeRotation;

	Mesh->RebuildSocketMap();
	Mesh->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}
