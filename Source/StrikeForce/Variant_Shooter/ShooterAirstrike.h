// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterAirstrike.generated.h"

class UPointLightComponent;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class USoundBase;
class USoundAttenuation;

/**
 *  Lot 21: air strike of a kill streak. Called on a point of the ground: after the time of the approach, a line of blasts
 *  crosses it. Each blast hurts the enemies of who called it that it can see, within its radius, less with the distance.
 *  The eliminations go to who called the strike.
 *  Lot 22: the aircraft is seen. It crosses the sky along the line of the blasts, low, a moment before them, drops what
 *  falls on each of them, and its shadow runs over the ground. Each blast throws debris and shakes the view of the
 *  player nearby
 */
UCLASS()
class STRIKEFORCE_API AShooterAirstrike : public AActor
{
	GENERATED_BODY()

protected:

	/** Flash of each blast */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UPointLightComponent> Flash;

	/** Lot 22: the aircraft, moved along the line of the strike */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Aircraft;

	/** Lot 22: what the aircraft drops, one per blast */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Bombs;

	/** Lot 22: debris thrown by the blasts */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UInstancedStaticMeshComponent> Debris;

	/** Height of the pass over the point of the strike */
	UPROPERTY(EditAnywhere, Category="Airstrike|Aircraft", meta = (ClampMin = 2000, ClampMax = 30000, Units = "cm"))
	float AircraftHeight = 6500.0f;

	UPROPERTY(EditAnywhere, Category="Airstrike|Aircraft", meta = (ClampMin = 3000, ClampMax = 40000, Units = "cm/s"))
	float AircraftSpeed = 15000.0f;

	/** Time what it drops takes to reach the ground. Lot 23: 1.2 s (0.75 before), it falls faster and faster from the
	 *  aircraft instead of sliding down at one speed */
	UPROPERTY(EditAnywhere, Category="Airstrike|Aircraft", meta = (ClampMin = 0.2, ClampMax = 3, Units = "s"))
	float BombFallTime = 1.2f;

	/** Distance up to which a blast shakes the view of the player */
	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 0, Units = "cm"))
	float ShakeRadius = 3200.0f;

	/** Time between the call and the first blast */
	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 0.5, ClampMax = 10, Units = "s"))
	float ApproachTime = 2.6f;

	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 1, ClampMax = 12))
	int32 BlastCount = 5;

	/** Distance between two blasts along the line */
	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 50, ClampMax = 1000, Units = "cm"))
	float BlastSpacing = 330.0f;

	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 0.05, ClampMax = 1, Units = "s"))
	float BlastInterval = 0.2f;

	/** Damage at the center of a blast, and at the edge of its radius */
	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 1))
	float Damage = 240.0f;

	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 0))
	float EdgeDamage = 35.0f;

	/** Full damage within the inner radius, none beyond the outer one */
	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 50, Units = "cm"))
	float InnerRadius = 230.0f;

	UPROPERTY(EditAnywhere, Category="Airstrike", meta = (ClampMin = 100, Units = "cm"))
	float OuterRadius = 640.0f;

	/** Pass of the aircraft, played for everyone when the strike is called */
	UPROPERTY(EditAnywhere, Category="Airstrike")
	TSoftObjectPtr<USoundBase> ApproachSound;

	UPROPERTY(EditAnywhere, Category="Airstrike")
	TSoftObjectPtr<USoundBase> BlastSound;

	UPROPERTY(EditAnywhere, Category="Airstrike")
	TSoftObjectPtr<USoundAttenuation> BlastAttenuation;

	/** Who called the strike: its enemies are hurt, the eliminations are its own */
	TWeakObjectPtr<AController> Caller;

	/** Direction of the line of blasts (horizontal) */
	FVector LineDirection = FVector::ForwardVector;

	int32 BlastsDone = 0;
	int32 Hits = 0;
	FTimerHandle BlastTimer;

	/** Light of the flash, fading */
	float FlashLeft = 0.0f;

	//~ Lot 22
	double LaunchTime = 0.0;

	/** The whistle of the load was played */
	bool bWhistled = false;
	FVector StrikeCenter = FVector::ZeroVector;

	struct FChunk
	{
		FVector Location = FVector::ZeroVector;
		FVector Velocity = FVector::ZeroVector;
		FRotator Spin = FRotator::ZeroRotator;
		FRotator Rotation = FRotator::ZeroRotator;
		float Size = 1.0f;
		float Life = 0.0f;
		/** Lot 23: height of the ground where it comes down, and how many times it has hit it */
		float GroundZ = -1.0e6f;
		int32 Bounces = 0;
	};

	TArray<FChunk> Chunks;

	/** Where the aircraft is, a time after the call */
	FVector GetAircraftLocation(float Time) const;

	/** Where a blast falls along the line (before the ground is found) */
	FVector GetBlastPoint(int32 Index) const;

	void UpdateAircraft(float Time);
	void UpdateChunks(float DeltaSeconds);

	void NextBlast();

public:

	AShooterAirstrike();

	virtual void Tick(float DeltaSeconds) override;

	/** Starts the strike where this actor stands, for this controller, the blasts along this direction */
	void Launch(AController* InCaller, const FVector& InLineDirection);

	/** Enemies hurt by the blasts so far (tests) */
	UFUNCTION(BlueprintPure, Category="Airstrike")
	int32 GetHits() const { return Hits; }

	UFUNCTION(BlueprintPure, Category="Airstrike")
	int32 GetBlastsDone() const { return BlastsDone; }

	/** Lot 22, tests: true while the aircraft is shown, and where it is */
	UFUNCTION(BlueprintPure, Category="Airstrike")
	bool IsAircraftVisible() const;

	UFUNCTION(BlueprintPure, Category="Airstrike")
	FVector GetAircraftWorldLocation() const;

	/** Lot 22, tests: debris in the air right now */
	UFUNCTION(BlueprintPure, Category="Airstrike")
	int32 GetDebrisCount() const { return Chunks.Num(); }

	/** Lot 23, tests: where a piece of debris is, its velocity, the ground under it */
	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	FVector GetDebrisLocation(int32 Index) const { return Chunks.IsValidIndex(Index) ? Chunks[Index].Location : FVector::ZeroVector; }

	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	FVector GetDebrisVelocity(int32 Index) const { return Chunks.IsValidIndex(Index) ? Chunks[Index].Velocity : FVector::ZeroVector; }

	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	float GetDebrisGround(int32 Index) const { return Chunks.IsValidIndex(Index) ? Chunks[Index].GroundZ : 0.0f; }

	/** Lot 23, tests: the loads of the aircraft, falling or not, where they are and where their nose points */
	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	int32 GetBombCount() const { return Bombs.Num(); }

	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	bool IsBombFalling(int32 Index) const;

	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	FVector GetBombLocation(int32 Index) const;

	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	FVector GetBombForward(int32 Index) const;

	UFUNCTION(BlueprintPure, Category="Airstrike|Test")
	FVector GetAircraftForward() const;

	/** Lot 22, tests: seconds between the call and the first blast */
	UFUNCTION(BlueprintPure, Category="Airstrike")
	float GetApproachTime() const { return ApproachTime; }
};
