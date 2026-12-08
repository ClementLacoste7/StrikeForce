// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ShooterAimComponent.generated.h"

class UCameraComponent;
class UCharacterMovementComponent;
class AController;

/**
 *  First person aim feel of a player character
 *  - Weapon recoil: smooth view kick on each shot, then progressive return towards the initial aim.
 *    Pulling the mouse against the recoil compensates it: the compensated part is never recovered
 *  - Aim down sights: field of view zoom, lower look sensitivity and walk speed
 *  Owns the camera field of view outside the sprint: the base value comes from the player settings (SetBaseFieldOfView),
 *  the zoom blends from it to the weapon's aim field of view. The sprint widens the view on top of it, through the camera additive offset
 *  Only ticks while a kick, a recovery or an aim transition is in progress
 */
UCLASS(ClassGroup=(Shooter), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UShooterAimComponent : public UActorComponent
{
	GENERATED_BODY()

protected:

	/** Time over which each recoil kick is applied. Short values feel snappier */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0.01, ClampMax = 0.5, Units = "s"))
	float RecoilKickDuration = 0.06f;

	/** Time after the last kick before the view starts returning to its initial aim */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0, ClampMax = 2, Units = "s"))
	float RecoilRecoveryDelay = 0.15f;

	/** Speed at which the view returns to its initial aim, in degrees per second */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0, ClampMax = 100))
	float RecoilRecoverySpeed = 8.0f;

	/** Part of the recoil that is recovered automatically. The rest has to be compensated by the player */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0, ClampMax = 1))
	float RecoilRecoveryRatio = 0.8f;

	/** Field of view while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 10, ClampMax = 120, Units = "Degrees"))
	float AimFieldOfView = 65.0f;

	/** Time to go in or out of aim down sights */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 0.01, ClampMax = 1, Units = "s"))
	float AimTransitionTime = 0.15f;

	/** Look sensitivity multiplier while aiming down sights. Replaced by the player's setting when it exists */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 0.1, ClampMax = 2))
	float AimLookSensitivityMultiplier = 0.7f;

	/** Walk speed multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 0.1, ClampMax = 1))
	float AimWalkSpeedMultiplier = 0.65f;

	/** Lot 11: speed at which the zoom follows a new zoom level of the weapon (scope), per second. Higher is quicker */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights", meta = (ClampMin = 1, ClampMax = 60))
	float ZoomChangeSpeed = 14.0f;

	/**
	 *  Lot 11: when the weapon zooms in more than Aim Field Of View (scope), the look sensitivity goes down in proportion,
	 *  so the aim moves across the screen at the speed set by the player's aim sensitivity. Off: same sensitivity at any zoom
	 */
	UPROPERTY(EditAnywhere, Category="Aim Down Sights")
	bool bScaleSensitivityWithZoom = true;

	/** Owner's camera, zoomed while aiming */
	UPROPERTY(Transient)
	TObjectPtr<UCameraComponent> Camera;

	/** Owner's movement, slowed while aiming */
	UPROPERTY(Transient)
	TObjectPtr<UCharacterMovementComponent> Movement;

	/** Kick still to be applied to the view */
	FRotator PendingKick = FRotator::ZeroRotator;

	/** Recoil the view still has to recover from. Reduced when the player compensates */
	FRotator RecoverableRecoil = FRotator::ZeroRotator;

	/** Control rotation at the end of the last update, used to detect the player's own mouse movement */
	FRotator LastControlRotation = FRotator::ZeroRotator;

	/** True when LastControlRotation holds a valid value */
	bool bHasLastControlRotation = false;

	/** Game time of the last kick */
	double LastKickTime = 0.0;

	/** True while the owner wants to aim down sights */
	bool bWantsToAim = false;

	/** Aim down sights blend, from 0 (hip) to 1 (aiming) */
	float AimAlpha = 0.0f;

	/** Values restored when not aiming */
	float DefaultFieldOfView = 90.0f;
	float DefaultMaxWalkSpeed = 600.0f;

	/** Aim field of view requested by the equipped weapon. 0 uses AimFieldOfView */
	float WeaponAimFieldOfView = 0.0f;

	/** Lot 11: aim field of view in use, following the requested one at Zoom Change Speed. 0 until first set */
	float ZoomFieldOfView = 0.0f;

	/** Aim transition time requested by the equipped weapon. 0 uses AimTransitionTime */
	float WeaponAimTransitionTime = 0.0f;

public:

	/** Constructor */
	UShooterAimComponent();

	/** Adds a recoil kick to the view, in degrees. Positive pitch kicks the view up */
	void AddRecoil(float PitchDegrees, float YawDegrees);

	/** Starts or stops aiming down sights */
	void SetAiming(bool bNewAiming);

	/** Returns true while aiming down sights is requested */
	UFUNCTION(BlueprintPure, Category="Aim")
	bool IsAiming() const { return bWantsToAim; }

	/** Returns the aim down sights blend, from 0 (hip) to 1 (aiming). Useful for animation Blueprints */
	UFUNCTION(BlueprintPure, Category="Aim")
	float GetAimAlpha() const { return AimAlpha; }

	/** Returns the look sensitivity multiplier for the current aim state */
	float GetLookSensitivityMultiplier() const;

	/** Stops aiming instantly and drops the pending recoil. Used on death */
	void ResetAim();

	/**
	 *  Sets the aim field of view of the equipped weapon. 0 uses the default aim field of view.
	 *  bSmooth (Lot 11): the zoom moves to it at Zoom Change Speed instead of at once, e.g. a scope zoom level
	 */
	void SetWeaponAimFieldOfView(float InFieldOfView, bool bSmooth = false);

	/** Lot 11: aim field of view in use, as zoomed by the weapon */
	UFUNCTION(BlueprintPure, Category="Aim")
	float GetCurrentAimFieldOfView() const;

	/** Sets the aim transition time of the equipped weapon. 0 uses the default transition time */
	void SetWeaponAimTransitionTime(float InTransitionTime) { WeaponAimTransitionTime = InTransitionTime; }

	/** Sets the field of view outside aiming, from the player settings. Applied right away */
	void SetBaseFieldOfView(float InFieldOfView);

	/** Returns the field of view outside aiming */
	float GetBaseFieldOfView() const { return DefaultFieldOfView; }

	/** Sets the look sensitivity multiplier while aiming down sights, from the player settings */
	void SetAimLookSensitivityMultiplier(float InMultiplier) { AimLookSensitivityMultiplier = FMath::Clamp(InMultiplier, 0.1f, 2.0f); }

protected:

	/** Finds the owner's camera and movement */
	virtual void BeginPlay() override;

	/** Applies the recoil and the aim transition */
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Returns the controller driving the owner's view */
	AController* GetOwnerController() const;

	/** Applies the aim down sights blend to the camera and movement */
	void ApplyAimAlpha();

	/** Returns true while there is something to update */
	bool NeedsUpdate() const;
};
