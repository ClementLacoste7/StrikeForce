// Copyright Epic Games, Inc. All Rights Reserved.

#include "AnimNotify_StrikeForceFootstep.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Actor.h"

void UAnimNotify_StrikeForceFootstep::Notify(USkeletalMeshComponent* MeshComp, UAnimSequenceBase* Animation, const FAnimNotifyEventReference& EventReference)
{
	Super::Notify(MeshComp, Animation, EventReference);

	AActor* Owner = MeshComp ? MeshComp->GetOwner() : nullptr;

	// no owner in the animation editor preview
	if (UStrikeForceFootstepComponent* Footsteps = Owner ? Owner->FindComponentByClass<UStrikeForceFootstepComponent>() : nullptr)
	{
		Footsteps->HandleFootstepNotify(Foot, MeshComp);
	}
}

FString UAnimNotify_StrikeForceFootstep::GetNotifyName_Implementation() const
{
	return Foot == EStrikeForceFoot::Left ? TEXT("Footstep L") : TEXT("Footstep R");
}
