// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterWeaponDrop.generated.h"

class USphereComponent;
class USkeletalMeshComponent;
class AShooterWeapon;

/**
 *  Lot 24, cycle 29: the weapon an eliminated bot lets go. It falls from its hands to the ground and lies there for a
 *  while, drawn as the weapon was (its mesh, its materials and its parts). A player who walks over it takes the ammo it
 *  holds: the reserve of the weapons the player carries is full again, as with the weapons left on the ground in Call of
 *  Duty. Made by AShooterNPC::Die
 */
UCLASS()
class STRIKEFORCE_API AShooterWeaponDrop : public AActor
{
	GENERATED_BODY()

	/** The ground a player walks over to take the ammo */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<USphereComponent> PickupSphere;

	/** The weapon, a copy of the third person mesh of the bot's weapon */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<USkeletalMeshComponent> Mesh;

public:

	AShooterWeaponDrop();

	/** Lets the third person weapon of a bot fall from where it is, pushed along Push (cm/s), and hides the weapon itself.
	 *  The oldest drop goes when there are already MaxDrops in the world */
	static AShooterWeaponDrop* DropFrom(AShooterWeapon* Weapon, const FVector& Push);

	/** True once it lies on the ground, its ammo ready to take */
	UFUNCTION(BlueprintPure, Category="Drop")
	bool HasLanded() const { return bLanded; }

	/** The middle of the drawn weapon, and half its thickness (the height of that middle above the ground once it lies) */
	UFUNCTION(BlueprintPure, Category="Drop")
	FVector GetBoxCenter() const { return Center; }

	UFUNCTION(BlueprintPure, Category="Drop")
	float GetHalfThickness() const { return static_cast<float>(BoxExtent[ThinAxis]); }

	virtual void Tick(float DeltaSeconds) override;

protected:

	virtual void BeginPlay() override;

	/** Copies the look of the weapon: its mesh, its materials and the static parts on it */
	void CopyLook(const AShooterWeapon* Weapon);

	/** The box of what is drawn, in the space of this actor */
	FBox GetLocalBox() const;

	/** The pose it lies in: its thinnest side down, its length along the ground as it was in the air */
	void FindRestRotation();

	/** The actor location that puts the middle of the drawn box at Center with the rotation Rotation */
	FVector ActorLocationFor(const FVector& Center, const FQuat& Rotation) const;

	/** Gives the ammo to a player standing on it, then goes */
	void GiveAmmo();

	/** One step of the fall or of the last instant on the ground. False once it lies or is gone */
	bool Advance(float Step);

	/** Seconds it lies on the ground before it goes */
	UPROPERTY(EditAnywhere, Category="Drop", meta = (ClampMin = 1, Units = "s"))
	float LifeTime = 25.0f;

	/** The drops at most in the world at once */
	static constexpr int32 MaxDrops = 8;

	/** Middle and half size of the drawn box in the space of this actor, and the axis (0, 1, 2) that is thinnest */
	FVector BoxCenter = FVector::ZeroVector;
	FVector BoxExtent = FVector(10.0f);
	int32 ThinAxis = 1;

	/** The fall: speed of the middle of the box, the rotation it starts from and the one it lies in */
	FVector Velocity = FVector::ZeroVector;
	FVector Center = FVector::ZeroVector;
	FQuat StartRotation = FQuat::Identity;
	FQuat RestRotation = FQuat::Identity;
	float FallTime = 0.0f;
	float ExpectedFall = 0.5f;

	/** The last instant of the fall: from where it touched the ground to the pose it lies in */
	bool bSettling = false;
	float SettleTime = 0.0f;
	FVector LandCenter = FVector::ZeroVector;
	FVector RestCenter = FVector::ZeroVector;
	FQuat LandRotation = FQuat::Identity;

	bool bLanded = false;
};
