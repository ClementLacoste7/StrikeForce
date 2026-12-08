// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ShooterAnimationEditorLibrary.generated.h"

class UBlendSpace;
class UAnimSequence;
class UAnimBlueprint;
class USkeletalMesh;

/** A sample of a locomotion blend space: an animation at a direction and a speed */
USTRUCT(BlueprintType)
struct FShooterBlendSpaceSample
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Animation")
	TObjectPtr<UAnimSequence> Animation;

	/** Movement direction relative to the view, -180 to 180 degrees */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Animation")
	float Direction = 0.0f;

	/** Ground speed of the animation, cm/s */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Animation")
	float Speed = 0.0f;
};

/**
 *  Editor helpers for the asset setup scripts (Tools/AssetSetup/create_fp_animations.py).
 *  The axes and the samples of a blend space can't be set from Python: this fills them through the engine's own editor
 *  functions. Does nothing outside the editor.
 */
UCLASS()
class STRIKEFORCE_API UShooterAnimationEditorLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:

	/**
	 *  Sets up a 2D locomotion blend space: X = direction (-180 to 180, wrapped), Y = speed (0 to MaxSpeed).
	 *  Replaces all the samples. Returns false if a sample was refused (wrong skeleton, mixed additive types...)
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|Editor")
	static bool SetupLocomotionBlendSpace(UBlendSpace* BlendSpace, const TArray<FShooterBlendSpaceSample>& Samples, float MaxSpeed = 600.0f, int32 DirectionDivisions = 8, int32 SpeedDivisions = 4);

	/**
	 *  Makes the graph of an Anim Blueprint a pass-through: Input Pose -> Output Pose, then compiles it.
	 *  Used for post process Anim Blueprints whose parent class does the work in C++ (UShooterFPArmsAnimInstance):
	 *  the Input Pose node is what receives the pose of the main Anim Blueprint. Returns false if the compile failed
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|Editor")
	static bool SetupInputPoseAnimBlueprint(UAnimBlueprint* AnimBlueprint);

	/**
	 *  Lot 17: makes the graph of an Anim Blueprint of an operator skin: Retarget Pose From Mesh (source: the parent skeletal
	 *  mesh component, the hidden mannequin) -> Output Pose, with this IK Retargeter, then compiles it.
	 *  Returns false if the compile failed
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|Editor")
	static bool SetupRetargetAnimBlueprint(UAnimBlueprint* AnimBlueprint, UObject* IKRetargeter);

	/** Number of samples of a blend space, to check a setup */
	UFUNCTION(BlueprintPure, Category="Shooter|Editor")
	static int32 GetBlendSpaceSampleCount(const UBlendSpace* BlendSpace);

	/**
	 *  Replaces all the keys of an animation sequence: NumKeys frames at FrameRate, one track per bone of BoneNames.
	 *  LocalTransforms holds the keys bone after bone (NumKeys transforms per bone), in the space of the parent bone.
	 *  Used by Tools/AssetSetup/create_fp_pistol_reload.py to write a keyframed animation. Returns false on bad sizes
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|Editor")
	static bool WriteAnimationKeys(UAnimSequence* Sequence, int32 FrameRate, int32 NumKeys, const TArray<FName>& BoneNames, const TArray<FTransform>& LocalTransforms);

	/**
	 *  Bounds of the vertices of a skeletal mesh mostly skinned to a bone (LOD 0, reference pose), in the space of that
	 *  bone. Used to measure a part of a weapon, e.g. its magazine. Returns the number of vertices found
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|Editor")
	static int32 GetBoneVertexBounds(USkeletalMesh* Mesh, FName BoneName, FVector& OutMin, FVector& OutMax);

	/**
	 *  Lot 11: adds a socket to a skeletal mesh (not its skeleton), or moves it if it exists. The name and the bone of a
	 *  socket can't be set from Python. Returns false if the bone doesn't exist
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|Editor")
	static bool AddMeshSocket(USkeletalMesh* Mesh, FName SocketName, FName BoneName, FVector RelativeLocation, FRotator RelativeRotation);
};
