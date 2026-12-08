// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterGlassPane.generated.h"

class UStaticMeshComponent;
class UStaticMesh;
class UBoxComponent;
class USoundBase;
class USoundAttenuation;

/**
 *  Lot 22: the panes of a window. Whole and dirty until a bullet goes through them or a blast shakes them, then only what
 *  stays in the frame. The panes stop nothing: neither the bullets, nor the eyes of the bots, nor the traces of the game
 *  (only a volume the bullets cross tells them to break), so a window plays the same with or without its glass
 */
UCLASS()
class STRIKEFORCE_API AShooterGlassPane : public AActor
{
	GENERATED_BODY()

public:

	AShooterGlassPane();

	/** The two looks of the panes (set by the map builder) */
	UFUNCTION(BlueprintCallable, Category="Glass")
	void SetMeshes(UStaticMesh* WholeMesh, UStaticMesh* BrokenMesh);

	/** Breaks the panes; From: where the blow came from (the shards fly the other way) */
	UFUNCTION(BlueprintCallable, Category="Glass")
	void Break(FVector From);

	UFUNCTION(BlueprintPure, Category="Glass")
	bool IsBroken() const { return bBroken; }

	/** Breaks every pane within Radius of a blast. Returns how many broke */
	UFUNCTION(BlueprintCallable, Category="Glass", meta = (WorldContext = "WorldContextObject"))
	static int32 BreakNear(const UObject* WorldContextObject, FVector Center, float Radius);

protected:

	UPROPERTY(VisibleAnywhere, Category="Glass")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category="Glass")
	TObjectPtr<UStaticMeshComponent> Whole;

	UPROPERTY(VisibleAnywhere, Category="Glass")
	TObjectPtr<UStaticMeshComponent> Broken;

	/** What the bullets cross */
	UPROPERTY(VisibleAnywhere, Category="Glass")
	TObjectPtr<UBoxComponent> Trigger;

	/** Sound of the panes breaking, and how far it carries */
	UPROPERTY(EditAnywhere, Category="Glass")
	TSoftObjectPtr<USoundBase> BreakSound;

	UPROPERTY(EditAnywhere, Category="Glass")
	TSoftObjectPtr<USoundAttenuation> BreakAttenuation;

	/** Starts broken (a share of the windows of a map: set by the builder) */
	UPROPERTY(EditAnywhere, Category="Glass")
	bool bStartBroken = false;

	bool bBroken = false;

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

	/** Fits the volume to the panes */
	void FitTrigger();

	UFUNCTION()
	void HandleOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};
