// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterShellCasing.generated.h"

class UStaticMeshComponent;
class UProjectileMovementComponent;
class URotatingMovementComponent;
class UMaterialInterface;
class USoundBase;
class UStaticMesh;

/**
 *  Spent casing ejected by a weapon. Purely cosmetic: no collision, moved by its movement components, short life.
 *  Casings of the local player are drawn as first person primitives, like the weapon they come from
 */
UCLASS()
class STRIKEFORCE_API AShooterShellCasing : public AActor
{
	GENERATED_BODY()

	/** Root moved by the movement components */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<USceneComponent> Root;

	/** Casing mesh, centered on the root */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Mesh;

	/** Ballistic flight */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UProjectileMovementComponent> Movement;

	/** Tumbling */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<URotatingMovementComponent> Spin;

public:

	/** Casing material */
	UPROPERTY(EditAnywhere, Category="Casing")
	TSoftObjectPtr<UMaterialInterface> CasingMaterial;

	/** Casing diameter */
	UPROPERTY(EditAnywhere, Category="Casing", meta = (ClampMin = 0.1, ClampMax = 5, Units = "cm"))
	float Diameter = 1.0f;

	/** Casing length */
	UPROPERTY(EditAnywhere, Category="Casing", meta = (ClampMin = 0.1, ClampMax = 15, Units = "cm"))
	float Length = 4.5f;

	/** Sound of the casing hitting a hard floor (concrete, wood) and a metal floor */
	UPROPERTY(EditAnywhere, Category="Casing")
	TObjectPtr<USoundBase> FloorSound;

	UPROPERTY(EditAnywhere, Category="Casing")
	TObjectPtr<USoundBase> MetalFloorSound;

	/** Volume of the casing sounds */
	UPROPERTY(EditAnywhere, Category="Casing", meta = (ClampMin = 0, ClampMax = 2))
	float FloorSoundVolume = 0.7f;

	/** Constructor */
	AShooterShellCasing();

	/** Throws the casing with the given world velocity */
	void Launch(const FVector& Velocity, bool bFirstPerson, float LifeTime);

	/** Lot 24: a modelled casing (axis along Z, centered, real size, its own materials) instead of the cylinder */
	void SetCasingMesh(UStaticMesh* InMesh, float InDiameter);

	/** Lot 24: the modelled casing, if any */
	UPROPERTY(EditAnywhere, Category="Casing")
	TObjectPtr<UStaticMesh> CasingMesh;

	/** Lot 23: time a casing lies on the floor after its bounce */
	UPROPERTY(EditAnywhere, Category="Casing", meta = (ClampMin = 0, ClampMax = 10, Units = "s"))
	float RestTime = 1.6f;

	/** Lot 23, tests: velocity it was thrown with, the floor under it, its hits on the floor (0 in the air, 2 lying) */
	UFUNCTION(BlueprintPure, Category="Casing|Test")
	FVector GetLaunchVelocity() const { return LaunchVelocity; }

	UFUNCTION(BlueprintPure, Category="Casing|Test")
	float GetFloorZ() const { return FloorZ; }

	UFUNCTION(BlueprintPure, Category="Casing|Test")
	int32 GetFloorHits() const { return FloorHits; }

	/** Lot 24, cycle 41: a casing of the player that comes within this distance of the eye, nearer than where it was
	 *  thrown, is not drawn until it is out of it again (0: always drawn). Passing the cheek a few cm from the camera it
	 *  covered a third of the picture for two frames */
	UPROPERTY(EditAnywhere, Category="Casing", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float NearEyeDistance = 20.0f;

	/** Lot 24, tests: distance to the eye when thrown, the nearest since, frames not drawn near the eye */
	UFUNCTION(BlueprintPure, Category="Casing|Test")
	float GetLaunchEyeDistance() const { return LaunchEyeDistance; }

	UFUNCTION(BlueprintPure, Category="Casing|Test")
	float GetNearestEyeDistance() const { return NearestEyeDistance; }

	UFUNCTION(BlueprintPure, Category="Casing|Test")
	int32 GetEyeHiddenFrames() const { return EyeHiddenFrames; }

	virtual void Tick(float DeltaSeconds) override;

protected:

	/** Lot 24: where the eye of the player who threw it is, false without a player camera */
	bool GetEyeLocation(FVector& OutEye) const;

	/** The casing reaches the floor: tinkle on its surface (physical surface type of the floor) */
	void PlayFloorSound(FVector Location, int32 Surface);

	/** Lot 23: the casing hits the floor: a low bounce the first time, then it lies there */
	void HitFloor();

	FTimerHandle FloorSoundTimer;
	FTimerHandle FloorTimer;
	FVector LaunchVelocity = FVector::ZeroVector;
	float FloorZ = -1.0e6f;
	int32 FloorHits = 0;
	float LaunchEyeDistance = 0.0f;
	float NearestEyeDistance = 0.0f;
	int32 EyeHiddenFrames = 0;
	bool bEyeHidden = false;
};
