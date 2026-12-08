// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "ShooterWeaponHolder.generated.h"

class AShooterWeapon;
class UAnimMontage;
class UAnimSequenceBase;


// This class does not need to be modified.
UINTERFACE(MinimalAPI)
class UShooterWeaponHolder : public UInterface
{
	GENERATED_BODY()
};

/**
 *  Common interface for Shooter Game weapon holder classes
 */
class STRIKEFORCE_API IShooterWeaponHolder
{
	GENERATED_BODY()

public:

	/** Attaches a weapon's meshes to the owner */
	virtual void AttachWeaponMeshes(AShooterWeapon* Weapon) = 0;

	/** Plays a weapon montage (firing, reloading, equipping) on the owner's meshes */
	virtual void PlayFiringMontage(UAnimMontage* Montage) = 0;

	/** Applies weapon recoil to the owner's view, in degrees. Positive pitch kicks the view up */
	virtual void AddWeaponRecoil(float PitchDegrees, float YawDegrees) = 0;

	/** Returns true if the owner is currently able to use its weapon (alive, not frozen) */
	virtual bool CanUseWeapon() const = 0;

	/** Updates the weapon's HUD with the current ammo count */
	virtual void UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize) = 0;

	/** Calculates and returns the aim location for the weapon */
	virtual FVector GetWeaponTargetLocation() = 0;

	/** Gives a weapon of this class to the owner */
	virtual void AddWeaponClass(const TSubclassOf<AShooterWeapon>& WeaponClass) = 0;

	/** Activates the passed weapon */
	virtual void OnWeaponActivated(AShooterWeapon* Weapon) = 0;

	/** Deactivates the passed weapon */
	virtual void OnWeaponDeactivated(AShooterWeapon* Weapon) = 0;

	/** Notifies the owner that the weapon cooldown has expired and it's ready to shoot again */
	virtual void OnSemiWeaponRefire() = 0;

	/** Plays an animation of the weapon (reload, dry fire) in a slot of the owner's first person arms. Optional */
	virtual void PlayWeaponAnimation(UAnimSequenceBase* Animation, FName SlotName, float PlayRate) {}

	/** Stops the animation playing in a slot of the owner's arms, e.g. a cancelled reload. Optional */
	virtual void StopWeaponAnimation(FName SlotName) {}

	/** Notifies the owner that the weapon just fired a shot, for its visual feedback. Optional */
	virtual void OnWeaponFired(AShooterWeapon* Weapon) {}
};
