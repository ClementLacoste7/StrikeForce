// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/EngineSubsystem.h"
#include "StrikeForceContentCheck.generated.h"

/**
 *  Lot 25: the content that the public repository does not carry (Epic template content and the Fab, Megascans and
 *  Sonniss packs, see README.md, "Build it yourself").
 *
 *  At engine start (editor, game or commandlet) one asset of each pack is looked for. When some are missing, one warning
 *  lists them and says what to expect: the project opens and runs, the engine draws its default material in place of a
 *  missing one, a missing mesh is not drawn and a missing sound is silent. The code that loads assets by path checks what
 *  it gets back, so a missing pack never stops the game.
 */
UCLASS()
class STRIKEFORCE_API UStrikeForceContentCheck : public UEngineSubsystem
{
	GENERATED_BODY()

public:

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** The display names of the packs whose sample asset is not in the project (empty when everything is there) */
	UFUNCTION(BlueprintPure, Category="StrikeForce|Content")
	static TArray<FString> GetMissingPacks();

	/** Number of packs looked for */
	UFUNCTION(BlueprintPure, Category="StrikeForce|Content")
	static int32 GetPackCount();
};
