// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ShooterMatchTypes.h"
#include "ShooterBalanceData.generated.h"

class AShooterWeapon;

/** Lot 16: balance of one weapon: damage by hit zone, falloff with distance, speed of its projectiles */
USTRUCT(BlueprintType)
struct FShooterWeaponBalance
{
	GENERATED_BODY()

	/** Weapon Blueprint (and its children) these values apply to */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weapon")
	TSoftClassPtr<AShooterWeapon> Weapon;

	/** Damage by hit zone and falloff */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weapon")
	FShooterShotDamage Damage;

	/** Speed of the projectiles of this weapon (0 keeps the projectile Blueprint's speed) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weapon", meta = (ClampMin = 0, Units = "cm/s"))
	float ProjectileSpeed = 0.0f;

	/** Combat range shown on the class screen (where the weapon is at its best) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weapon")
	FText RangeLabel;
};

/**
 *  Lot 16: the single place of the gameplay balance of Strike Force (asset /Game/Variant_Shooter/Data/DA_SF_Balance):
 *  - health of every combatant (player and bots: the same rules for everyone);
 *  - damage of each weapon by hit zone (head, body, limbs), falloff, projectile speed;
 *  - the classes the player and the bots choose from (primary weapon + sidearm);
 *  - the three bot difficulties.
 *  The defaults below are the values of the lot; the asset is created with them and can be edited in the editor.
 *  Without the asset (or before it is created), the game uses these defaults
 */
UCLASS(BlueprintType)
class STRIKEFORCE_API UShooterBalanceData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:

	UShooterBalanceData();

	/** Health of the player and of the bots */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Health", meta = (ClampMin = 1))
	float CombatantMaxHP = 100.0f;

	/** Lot 22: seconds without being hit before the health of a combatant starts to come back (player and bots alike) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Health", meta = (ClampMin = 0, Units = "s"))
	float RegenDelay = 4.5f;

	/** Lot 22: health that comes back each second once it has started (0: no regeneration) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Health", meta = (ClampMin = 0))
	float RegenRate = 22.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Weapons")
	TArray<FShooterWeaponBalance> Weapons;

	/** Classes, in the order of the class screen. The first one is the default class */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Classes")
	TArray<FShooterClassInfo> Classes;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Bots")
	FShooterBotDifficultyParams EasyBots;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Bots")
	FShooterBotDifficultyParams NormalBots;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Bots")
	FShooterBotDifficultyParams HardBots;

	/** Lot 17 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Bots")
	FShooterBotDifficultyParams EliteBots;

	/** Lot 17: seconds a spawned combatant is protected (ends as soon as it shoots). 0: none */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Respawn", meta = (ClampMin = 0, ClampMax = 5, Units = "s"))
	float SpawnProtection = 1.5f;

	/** Seconds between the death of the player and the respawn (time to change class) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Respawn", meta = (ClampMin = 1, Units = "s"))
	float PlayerRespawnDelay = 5.0f;

	/** The balance in use: the asset, or the defaults of this class without it */
	static const UShooterBalanceData* Get();

	/** Balance of a weapon class, nullptr if the table has none */
	const FShooterWeaponBalance* FindWeapon(const UClass* WeaponClass) const;

	/** Class of an identifier, nullptr if unknown */
	const FShooterClassInfo* FindClass(FName ClassId) const;

	/** Lot 17: primary weapons a class may take (PrimaryOptions, or PrimaryWeapon alone) */
	static TArray<TSoftClassPtr<AShooterWeapon>> GetPrimaryOptions(const FShooterClassInfo& Info);

	const FShooterBotDifficultyParams& GetDifficulty(EShooterBotDifficulty Difficulty) const;

	/** Zone of a bone of the characters' physics asset (UE5 mannequin skeleton) */
	static EShooterHitZone GetHitZone(FName BoneName);

	/** Path of the asset */
	static const TCHAR* AssetPath;
};
