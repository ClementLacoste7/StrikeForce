// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimNotifies/AnimNotify.h"
#include "StrikeForceFootstepComponent.h"
#include "AnimNotify_StrikeForceFootstep.generated.h"

/**
 *  A foot touches the ground. Placed on the locomotion animations (Tools/AssetSetup/setup_audio.py, at the foot plants
 *  measured on the bones). Sends the step to the UStrikeForceFootstepComponent of the owner, which plays the sound.
 *  On the first person arms animations, the arms layer reads these notifies to time the local player's steps.
 */
UCLASS(meta=(DisplayName="Strike Force Footstep"))
class STRIKEFORCE_API UAnimNotify_StrikeForceFootstep : public UAnimNotify
{
	GENERATED_BODY()

public:

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Footstep")
	EStrikeForceFoot Foot = EStrikeForceFoot::Left;

	virtual void Notify(USkeletalMeshComponent* MeshComp, UAnimSequenceBase* Animation, const FAnimNotifyEventReference& EventReference) override;

	virtual FString GetNotifyName_Implementation() const override;
};
