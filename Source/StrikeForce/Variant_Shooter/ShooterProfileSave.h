// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "ShooterProfileSave.generated.h"

/**
 *  Lot 17: the player's profile, kept between two launches of the game (slot "SF_Profile", Saved/SaveGames):
 *  - the operator skin chosen in the main menu;
 *  - the class chosen by default and the primary weapon chosen in each class.
 *  Only choices of the player: nothing of a match (score, eliminations, position) is ever saved here.
 *  Read and written by UStrikeForceGameInstance
 */
UCLASS()
class STRIKEFORCE_API UShooterProfileSave : public USaveGame
{
	GENERATED_BODY()

public:

	/** Name of the save slot */
	static const TCHAR* SlotName;

	/** Version of the layout below, for future changes */
	UPROPERTY(SaveGame)
	int32 Version = 1;

	/** Identifier of the operator skin (UShooterOperatorData) */
	UPROPERTY(SaveGame)
	FName SkinId;

	/** Class chosen last (UShooterBalanceData::Classes) */
	UPROPERTY(SaveGame)
	FName ClassId;

	/** Primary weapon chosen in each class: class identifier -> path of the weapon class */
	UPROPERTY(SaveGame)
	TMap<FName, FSoftClassPath> PrimaryByClass;
};
