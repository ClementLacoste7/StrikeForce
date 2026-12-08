// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterMenuStage.generated.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;
class USpotLightComponent;
class UPointLightComponent;
class UExponentialHeightFogComponent;
class UShooterOperatorComponent;

/**
 *  Lot 22: the scene behind the main menu. The operator the player chose stands at night in a corner of an outpost, the
 *  primary weapon of his class at the shoulder, under a lamp post: the view of the menu is the camera of this stage, the
 *  menu is drawn over it. Built far under the menu level from the pieces of the maps (walls, container, sandbags, crates),
 *  lit by its own lamps in a light mist. The view breathes slowly; nothing else moves. The class and operator screens
 *  are drawn over it: what the player picks there shows on the stage at once (the 3D preview of his choice).
 *  The menu keeps its picture as a fallback when the stage cannot be built (IsStageReady).
 */
UCLASS()
class STRIKEFORCE_API AShooterMenuStage : public AActor
{
	GENERATED_BODY()

public:

	AShooterMenuStage();

	virtual void Tick(float DeltaSeconds) override;
	virtual void CalcCamera(float DeltaTime, struct FMinimalViewInfo& OutResult) override;

	/** The stage of this world, spawned at the first call */
	static AShooterMenuStage* GetOrSpawn(UWorld* World);

	/** Shows the operator and the weapon chosen in the profile (called when the menu comes back to its first screen) */
	UFUNCTION(BlueprintCallable, Category="Menu Stage")
	void Refresh();

	/** True when the operator stands on the stage with its decor */
	UFUNCTION(BlueprintPure, Category="Menu Stage")
	bool IsStageReady() const;

	UFUNCTION(BlueprintPure, Category="Menu Stage")
	FName GetShownSkin() const { return ShownSkin; }

	/** Name of the weapon mesh in the hands of the operator (empty without one) */
	UFUNCTION(BlueprintPure, Category="Menu Stage")
	FString GetShownWeapon() const;

	/** Static parts of the weapon in the hands of the operator (tests) */
	UFUNCTION(BlueprintPure, Category="Menu Stage")
	int32 GetWeaponPartCount() const { return WeaponParts.Num(); }

	/** Pieces of the decor that were found and placed */
	UFUNCTION(BlueprintPure, Category="Menu Stage")
	int32 GetPropCount() const { return Props.Num(); }

protected:

	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<USkeletalMeshComponent> Mannequin;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<USkeletalMeshComponent> WeaponMesh;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<UShooterOperatorComponent> Operator;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<USpotLightComponent> KeyLight;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<USpotLightComponent> RimLight;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<UPointLightComponent> LampLight;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<UPointLightComponent> FillLight;

	UPROPERTY(VisibleAnywhere, Category="Menu Stage")
	TObjectPtr<UExponentialHeightFogComponent> Mist;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Props;

	/** The static parts of the weapon shown (magazine, sights, a weapon remodelled as parts), on its mesh as in play */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> WeaponParts;

	/** Field of view of the camera of the menu */
	UPROPERTY(EditAnywhere, Category="Menu Stage", meta = (ClampMin = 10, ClampMax = 90, Units = "deg"))
	float FieldOfView = 34.0f;

	/** Exposure of the view (manual, as on the maps) */
	UPROPERTY(EditAnywhere, Category="Menu Stage")
	float ExposureBias = 1.0f;

	FName ShownSkin;
	float Age = 0.0f;
	float NextRefresh = 0.5f;

	/** Adds a piece of the decor (nothing when its mesh is missing) */
	UStaticMeshComponent* AddProp(const TCHAR* MeshPath, const FVector& Location, float Yaw, const TCHAR* MaterialPath = nullptr, const FVector& Scale = FVector(1.0f));
};
