// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ShooterMovementTestLibrary.generated.h"

class AActor;
class ACharacter;
class UPhysicalMaterial;

/**
 *  Helpers for the automated movement tests (Python probes in -game, Lot 10): test geometry spawned in the game world
 *  only (walls, low ceilings, ramps), never in a saved map, and what blocks the character where it stands.
 */
UCLASS()
class STRIKEFORCE_API UShooterMovementTestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:

	/** Spawns a blocking box (engine cube) of Size cm, centered on Location, pitched by Pitch degrees. Optional physical material */
	UFUNCTION(BlueprintCallable, Category="Movement|Tests", meta=(WorldContext="WorldContextObject"))
	static AActor* SpawnTestBox(const UObject* WorldContextObject, FVector Location, FVector Size, float Pitch, UPhysicalMaterial* PhysicalMaterial);

	/**
	 *  Names of what blocks a capsule of the character's standing size where the character stands (feet kept in place):
	 *  why it can't stand up. "actor/component", the character itself excluded
	 */
	UFUNCTION(BlueprintCallable, Category="Movement|Tests")
	static TArray<FString> GetStandingBlockers(ACharacter* Character);
};
