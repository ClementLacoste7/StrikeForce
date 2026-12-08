// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ShooterProjectilePool.generated.h"

class AShooterProjectile;

/** Free bullets of one projectile class */
USTRUCT()
struct FShooterProjectileFreeList
{
	GENERATED_BODY()

	UPROPERTY()
	TArray<TObjectPtr<AShooterProjectile>> Projectiles;
};

/**
 *  Lot 16: pool of the bullets of a world. The automatic weapons of ten bots fire well over a hundred bullets a second:
 *  instead of spawning and destroying an actor for each, a bullet that hit something (or flew its whole range) goes back to
 *  the pool, hidden and inert, and the next shot takes it again. Explosive projectiles are never pooled
 */
UCLASS()
class STRIKEFORCE_API UShooterProjectilePool : public UWorldSubsystem
{
	GENERATED_BODY()

public:

	/** A bullet of this class, at this transform, for this shooter: taken from the pool, or spawned */
	static AShooterProjectile* AcquireProjectile(UWorld* World, TSubclassOf<AShooterProjectile> ProjectileClass, const FTransform& Transform, AActor* Owner, APawn* Instigator);

	/** A bullet back in the pool (destroyed if the pool of its class is full) */
	static void ReleaseProjectile(AShooterProjectile* Projectile);

	/** Bullets spawned since the start of the level */
	UFUNCTION(BlueprintPure, Category="Projectile Pool")
	int32 GetSpawnedCount() const { return SpawnedCount; }

	/** Shots served by a bullet of the pool */
	UFUNCTION(BlueprintPure, Category="Projectile Pool")
	int32 GetReusedCount() const { return ReusedCount; }

	/** Bullets waiting in the pool */
	UFUNCTION(BlueprintPure, Category="Projectile Pool")
	int32 GetFreeCount() const;

	/** Bullets in flight */
	UFUNCTION(BlueprintPure, Category="Projectile Pool")
	int32 GetActiveCount() const { return ActiveCount; }

	/** Most free bullets kept per class */
	static constexpr int32 MaxFreePerClass = 128;

protected:

	UPROPERTY(Transient)
	TMap<TObjectPtr<UClass>, FShooterProjectileFreeList> Free;

	int32 SpawnedCount = 0;
	int32 ReusedCount = 0;
	int32 ActiveCount = 0;
};
