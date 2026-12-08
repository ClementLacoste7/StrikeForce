// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterWeaponTypes.h"
#include "ShooterImpactFX.generated.h"

class UStaticMeshComponent;
class USoundAttenuation;

/**
 *  Short-lived puff of dust or burst of sparks at a bullet impact.
 *  A camera-facing quad animated by its material (growth and fade from the custom primitive data):
 *  no Tick and no particle system, it destroys itself at the end of its life.
 *  SpawnImpact also leaves the decal and plays the sound of the surface.
 *  Lot 20: dust is lit by the scene (dark in the shade, bright in the sun), and an impact also throws a jet along the
 *  normal of the surface (dust, splinters, sparks), drawn on a second quad standing on the surface
 *  Lot 23: a puff moves (SetMotion): it leaves the surface along its normal, rises and drifts with the wind of the map;
 *  a long one keeps facing the camera. Sparks fly out of metal and fall, each one a short streak along its velocity
 */
UCLASS()
class STRIKEFORCE_API AShooterImpactFX : public AActor
{
	GENERATED_BODY()

	/** Quad drawing the puff */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Quad;

public:

	/** Material of the glowing puffs (sparks). Reads its spawn time, duration, growth and color from the custom primitive data */
	UPROPERTY(EditAnywhere, Category="Impact")
	TSoftObjectPtr<UMaterialInterface> PuffMaterial;

	/** Lot 20: material of the dust puffs, lit by the scene. Same custom primitive data. None: Puff Material is used */
	UPROPERTY(EditAnywhere, Category="Impact")
	TSoftObjectPtr<UMaterialInterface> DustMaterial;

	/** Lot 20: material of the jets: spawn time, duration, streaks, color and a random seed in the custom primitive data */
	UPROPERTY(EditAnywhere, Category="Impact")
	TSoftObjectPtr<UMaterialInterface> SprayMaterial;

	/** Constructor */
	AShooterImpactFX();

	/** Starts the puff: color (alpha is the opacity), size in cm, growth as a multiple of the size, duration in s */
	void StartPuff(const FLinearColor& Color, float Size, float Growth, float Duration);

	/** Lot 20: starts a jet along the X axis of the actor: color, length in cm, duration in s, 0 dust to 1 sparks */
	void StartSpray(const FLinearColor& Color, float Length, float Duration, float Streaks);

	/** Lot 20: drawn with the first person weapon of the owner and only seen by it (smoke of the muzzle) */
	void SetFirstPerson();

	/**
	 *  Lot 23: sets the puff moving. Burst (cm/s) is thrown at the start and slowed as 1 / (1 + Slowdown x age), Drift (cm/s)
	 *  is kept (the wind, the rise of smoke), Gravity (cm/s2) pulls it down. bAlongVelocity: the quad lies along its
	 *  velocity (a spark), else a puff that lasts keeps its face to the camera
	 */
	void SetMotion(const FVector& Burst, float Slowdown, const FVector& Drift, float Gravity = 0.0f, bool bAlongVelocity = false);

	/** Lot 23, tests: kind of effect (0 puff, 1 jet, 2 spark), its spawn time, its velocity at the start and now */
	UFUNCTION(BlueprintPure, Category="Impact|Test")
	int32 GetEffectKind() const { return EffectKind; }

	UFUNCTION(BlueprintPure, Category="Impact|Test")
	float GetSpawnTime() const { return SpawnTime; }

	UFUNCTION(BlueprintPure, Category="Impact|Test")
	FVector GetStartVelocity() const { return Burst + Drift; }

	UFUNCTION(BlueprintPure, Category="Impact|Test")
	FVector GetCurrentVelocity() const { return CurrentVelocity; }

	/** Lot 23, tests: the normal of the surface the effect came out of */
	UFUNCTION(BlueprintPure, Category="Impact|Test")
	FVector GetSurfaceNormal() const { return SurfaceNormal; }

	virtual void Tick(float DeltaSeconds) override;

	/**
	 *  Lot 20: loads the three materials and returns them, for a caller that keeps them during the match (the local player
	 *  controller): the first impact then never waits for the disk
	 */
	static TArray<UObject*> LoadMaterials();

	/** Spawns the full impact of a bullet: decal (if bLeaveDecal), puff, jet and sound */
	static void SpawnImpact(UWorld* World, const FShooterImpactEffect& Effect, const FVector& Location, const FVector& Normal, USoundAttenuation* Attenuation, bool bLeaveDecal);

	/**
	 *  Lot 23: SpawnImpact with the motion of the puff given by the caller (an explosion): Burst, Slowdown and the share of
	 *  the wind it drifts with, plus a rise (cm/s). Returns the puff
	 */
	static AShooterImpactFX* SpawnMovingPuff(UWorld* World, const FShooterImpactEffect& Effect, const FVector& Location, const FVector& Burst, float Slowdown, float WindShare, float Rise);

private:

	int32 EffectKind = 0;
	float SpawnTime = 0.0f;
	float Age = 0.0f;
	float Slowdown = 0.0f;
	float Gravity = 0.0f;
	bool bAlongVelocity = false;
	bool bFaceCamera = false;
	FVector Burst = FVector::ZeroVector;
	FVector Drift = FVector::ZeroVector;
	FVector Fall = FVector::ZeroVector;
	FVector CurrentVelocity = FVector::ZeroVector;
	FVector SurfaceNormal = FVector::UpVector;
};
