// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterDrone.generated.h"

class UStaticMeshComponent;
class UPointLightComponent;
class AShooterProjectile;
class USoundBase;

/**
 *  Lot 22: the observation drone of the first kill streak, seen in the sky while it shows the enemies on the compass.
 *  It comes in from the edge of the map, circles over its middle, and leaves when its time is up. Nothing can hit it and
 *  it hits nothing: it is what the player looks up at to know his drone is still there
 */
UCLASS()
class STRIKEFORCE_API AShooterDrone : public AActor
{
	GENERATED_BODY()

public:

	AShooterDrone();

	virtual void Tick(float DeltaSeconds) override;

	/** Starts the watch: circles around Center for Seconds, then leaves */
	void StartWatch(const FVector& Center, float Seconds);

	/**
	 *  Lot 22, third kill streak: the armed drone. It circles lower and fires short bursts at the enemies of its gunner
	 *  that it sees from where it is. Its shots are bullets of the rifle fired for the gunner: the eliminations, the hit
	 *  markers and the experience are his. It holds its fire while the gunner is dead
	 */
	void StartArmedWatch(const FVector& Center, float Seconds, AController* InGunner);

	UFUNCTION(BlueprintPure, Category="Drone")
	bool IsArmed() const { return bArmed; }

	/** Shots fired and enemies taken as a target since the start of the watch (tests) */
	UFUNCTION(BlueprintPure, Category="Drone")
	int32 GetShotsFired() const { return ShotsFired; }

	UFUNCTION(BlueprintPure, Category="Drone")
	int32 GetTargetsEngaged() const { return TargetsEngaged; }

	/** True while it circles (tests) */
	UFUNCTION(BlueprintPure, Category="Drone")
	bool IsOnStation() const;

	/** Where the drone is (tests) */
	UFUNCTION(BlueprintPure, Category="Drone")
	FVector GetDroneLocation() const;

protected:

	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Body;

	/** Red light under the fuselage, blinking */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UPointLightComponent> Beacon;

	/** Flash of the gun of the armed drone */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UPointLightComponent> GunFlash;

	//~ Armed drone

	/** Height and radius of the circle of the armed drone: lower and tighter than the observation drone */
	UPROPERTY(EditAnywhere, Category="Drone|Armed", meta = (ClampMin = 1500, ClampMax = 20000, Units = "cm"))
	float ArmedHeight = 4200.0f;

	UPROPERTY(EditAnywhere, Category="Drone|Armed", meta = (ClampMin = 1000, ClampMax = 20000, Units = "cm"))
	float ArmedRadius = 3600.0f;

	/** Shots of a burst, time between two of them, and between two bursts */
	UPROPERTY(EditAnywhere, Category="Drone|Armed", meta = (ClampMin = 1, ClampMax = 12))
	int32 BurstShots = 4;

	UPROPERTY(EditAnywhere, Category="Drone|Armed", meta = (ClampMin = 0.05, ClampMax = 1, Units = "s"))
	float ShotInterval = 0.13f;

	UPROPERTY(EditAnywhere, Category="Drone|Armed", meta = (ClampMin = 0.3, ClampMax = 10, Units = "s"))
	float BurstInterval = 1.7f;

	/** Half angle of the cone its shots fall in: from 60 m up, a little under a meter around the point aimed at */
	UPROPERTY(EditAnywhere, Category="Drone|Armed", meta = (ClampMin = 0, ClampMax = 10, Units = "deg"))
	float ShotSpread = 0.8f;

	bool bArmed = false;
	TWeakObjectPtr<AController> Gunner;
	int32 GunnerTeam = INDEX_NONE;
	TWeakObjectPtr<AActor> BurstTarget;
	int32 BurstLeft = 0;
	double NextShotTime = 0.0;
	double FlashUntil = 0.0;
	int32 ShotsFired = 0;
	int32 TargetsEngaged = 0;

	UPROPERTY(Transient)
	TSubclassOf<AShooterProjectile> BulletClass;

	UPROPERTY(Transient)
	TObjectPtr<UClass> GunClass;

	UPROPERTY(Transient)
	TObjectPtr<USoundBase> ShotSound;

	/** The nearest living enemy of the gunner the drone sees from where it is */
	AActor* FindTarget() const;

	/** One shot toward a target, where it will be when the bullet arrives */
	void FireAt(const AActor* Target);

	/** Bursts of the armed drone while it is on station */
	void UpdateGun(double Now);

	/** Height over the center of the watch */
	UPROPERTY(EditAnywhere, Category="Drone", meta = (ClampMin = 2000, ClampMax = 30000, Units = "cm"))
	float Height = 7500.0f;

	/** Radius of its circle */
	UPROPERTY(EditAnywhere, Category="Drone", meta = (ClampMin = 1000, ClampMax = 20000, Units = "cm"))
	float Radius = 5200.0f;

	UPROPERTY(EditAnywhere, Category="Drone", meta = (ClampMin = 500, ClampMax = 10000, Units = "cm/s"))
	float Speed = 2600.0f;

	/** Time to come in from outside the map, and to leave it */
	UPROPERTY(EditAnywhere, Category="Drone", meta = (ClampMin = 0.5, ClampMax = 10, Units = "s"))
	float TransitTime = 3.0f;

	FVector WatchCenter = FVector::ZeroVector;
	double StartTime = 0.0;
	float WatchSeconds = 0.0f;
	float StartAngle = 0.0f;
};
