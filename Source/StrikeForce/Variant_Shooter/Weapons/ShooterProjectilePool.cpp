// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterProjectilePool.h"
#include "ShooterProjectile.h"
#include "Engine/World.h"

AShooterProjectile* UShooterProjectilePool::AcquireProjectile(UWorld* World, TSubclassOf<AShooterProjectile> ProjectileClass, const FTransform& Transform, AActor* Owner, APawn* Instigator)
{
	if (!World || !ProjectileClass)
	{
		return nullptr;
	}

	UShooterProjectilePool* Pool = World->GetSubsystem<UShooterProjectilePool>();

	if (Pool)
	{
		if (FShooterProjectileFreeList* List = Pool->Free.Find(ProjectileClass.Get()))
		{
			while (List->Projectiles.Num() > 0)
			{
				AShooterProjectile* Projectile = List->Projectiles.Pop(EAllowShrinking::No);

				if (IsValid(Projectile))
				{
					Projectile->ActivateFromPool(Transform, Owner, Instigator);
					++Pool->ReusedCount;
					++Pool->ActiveCount;
					return Projectile;
				}
			}
		}
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnParams.TransformScaleMethod = ESpawnActorScaleMethod::OverrideRootScale;
	SpawnParams.Owner = Owner;
	SpawnParams.Instigator = Instigator;

	AShooterProjectile* Projectile = World->SpawnActor<AShooterProjectile>(ProjectileClass, Transform, SpawnParams);

	if (Projectile && Pool)
	{
		Projectile->SetPooled();
		++Pool->SpawnedCount;
		++Pool->ActiveCount;
	}

	return Projectile;
}

void UShooterProjectilePool::ReleaseProjectile(AShooterProjectile* Projectile)
{
	if (!IsValid(Projectile))
	{
		return;
	}

	UWorld* World = Projectile->GetWorld();
	UShooterProjectilePool* Pool = World ? World->GetSubsystem<UShooterProjectilePool>() : nullptr;

	if (!Pool)
	{
		Projectile->Destroy();
		return;
	}

	Pool->ActiveCount = FMath::Max(0, Pool->ActiveCount - 1);

	FShooterProjectileFreeList& List = Pool->Free.FindOrAdd(Projectile->GetClass());

	if (List.Projectiles.Num() >= MaxFreePerClass)
	{
		Projectile->Destroy();
		return;
	}

	List.Projectiles.Add(Projectile);
}

int32 UShooterProjectilePool::GetFreeCount() const
{
	int32 Count = 0;

	for (const TPair<TObjectPtr<UClass>, FShooterProjectileFreeList>& Pair : Free)
	{
		Count += Pair.Value.Projectiles.Num();
	}

	return Count;
}
