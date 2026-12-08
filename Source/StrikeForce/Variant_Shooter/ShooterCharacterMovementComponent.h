// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "ShooterCharacterMovementComponent.generated.h"

/**
 *  Movement of the player character, with a sprint state.
 *  - The character asks for the sprint (SetWantsToSprint) when its gameplay rules allow it: not aiming, not firing...
 *  - This component decides if the sprint can actually happen: on the ground, moving forward, with enough speed.
 *    Moving backward or sideways cancels it. The input vector is clamped to a length of 1, so moving diagonally
 *    never goes faster than SprintSpeed.
 *  - The speed limit blends from the walk speed to the sprint speed over SprintBlendInTime, so the character
 *    accelerates progressively, and slows down over SprintBlendOutTime when the sprint stops.
 *  - GetSprintAlpha() is the blend, used for the camera field of view, the camera motion and the weapon pose.
 *  Also applies the walk speed multiplier of aim down sights (SetAimSpeedMultiplier), so the sprint and aim speeds don't fight.
 *
 *  Slide (Lot 10): a movement state of its own, on top of the walking physics, so the floor, the slopes, the steps and
 *  the walls are handled by the engine's own sweeps.
 *  - The character asks for it (RequestSlide) when its rules allow it; it starts here only from a sprint, on the ground,
 *    fast enough, moving mostly forward, and not right after the previous one (SlideCooldown).
 *  - It keeps the speed the character had, then bleeds it off: the deceleration grows over SlideDuration, so the slide
 *    carries its momentum before slowing down to SlideExitSpeed. The direction can be steered a little. A downhill slope
 *    adds a share of the gravity, capped: the slide never goes faster than SlideMaxSpeed, nor gains more than
 *    SlideMaxSlopeGain over its entry speed. A wall or an uphill slope ends it early.
 *  - The capsule is lowered through the engine's crouch, which only stands back up when there is room (an overlap test
 *    of the standing capsule). Under a low ceiling the character stays crouched, at MaxWalkSpeedCrouched, until it can stand.
 *  - GetSlideAlpha() is the blend of the slide, for the camera and the arms pose.
 *
 *  Single player for now. For multiplayer, bWantsToSprint and the slide request will have to go through the saved
 *  moves (compressed flags) like the engine does for crouching.
 */
UCLASS(ClassGroup=(Shooter))
class STRIKEFORCE_API UShooterCharacterMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()

protected:

	/**
	 *  Gravity multiplier once the jump stops rising (vertical speed under Falling Gravity Speed Threshold), and for falls.
	 *  The top of the jump is short and the way down quick, without raising the jump height. Player only: the bots and the
	 *  world gravity keep their values
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 1, ClampMax = 3))
	float FallingGravityMultiplier = 1.7f;

	/** Vertical speed under which the falling gravity applies. Above 0, it already shortens the top of the jump */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = -500, ClampMax = 500, Units = "cm/s"))
	float FallingGravitySpeedThreshold = 60.0f;

	/**
	 *  Jump speed of a standing jump, instead of JumpZVelocity, when the character jumps from a standstill on the ground
	 *  (Lot 10.1): about 55 cm instead of 50. The jumps on the move keep JumpZVelocity. Never lower than JumpZVelocity
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 0, ClampMax = 1000, Units = "cm/s"))
	float StandingJumpZVelocity = 397.0f;

	/** Largest ground speed of a standing jump: a character still sliding to a stop is not standing */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Jump", meta = (ClampMin = 0, ClampMax = 200, Units = "cm/s"))
	float StandingJumpMaxSpeed = 20.0f;

	/** Ground speed while sprinting. The walk speed is MaxWalkSpeed. The footstep component has a copy, for its sounds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0, ClampMax = 3000, Units = "cm/s"))
	float SprintSpeed = 875.0f;

	/** Time for the speed limit to go from the walk speed to the sprint speed */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0.01, ClampMax = 2, Units = "s"))
	float SprintBlendInTime = 0.35f;

	/** Time to come back to the walk speed and pose when the sprint stops. Short: firing or aiming is responsive */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0.01, ClampMax = 2, Units = "s"))
	float SprintBlendOutTime = 0.18f;

	/** Largest angle between the movement input and the facing direction that allows the sprint. 45 is a diagonal */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0, ClampMax = 89, Units = "Degrees"))
	float MaxSprintAngle = 50.0f;

	/** Smallest analog input (gamepad stick) that allows the sprint */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0, ClampMax = 1))
	float MinSprintInput = 0.5f;

	/** The sprint stops below this ground speed, e.g. when running into a wall. The sprint starts once this speed is reached */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Sprint", meta = (ClampMin = 0, ClampMax = 1000, Units = "cm/s"))
	float MinSprintSpeed = 150.0f;

	/** True while the character wants to sprint */
	bool bWantsToSprint = false;

	/** True while sprinting */
	bool bIsSprinting = false;

	/** Sprint blend, from 0 (walking) to 1 (full sprint) */
	float SprintAlpha = 0.0f;

	/** Walk speed multiplier, lowered while aiming down sights */
	float AimSpeedMultiplier = 1.0f;

	/** Lot 24: walk and sprint speed multiplier of the weapon in hand (a machine gun is heavy) */
	float WeaponSpeedMultiplier = 1.0f;

	//~ Slide

	/** Smallest ground speed that starts a slide. The sprint must be on */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 2000, Units = "cm/s"))
	float MinSlideSpeed = 550.0f;

	/** Speed limit of the slide, whatever the slope */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 3000, Units = "cm/s"))
	float SlideMaxSpeed = 900.0f;

	/** Length of a slide on flat ground */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0.2, ClampMax = 3, Units = "s"))
	float SlideDuration = 0.75f;

	/** Speed at the end of a slide on flat ground. The walk (or the sprint) takes over from there */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 2000, Units = "cm/s"))
	float SlideExitSpeed = 350.0f;

	/** The slide ends below this speed, e.g. against a wall or up a slope */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 1000, Units = "cm/s"))
	float SlideStopSpeed = 220.0f;

	/** Largest angle between the velocity and the facing direction that allows a slide. Never backward */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 89, Units = "Degrees"))
	float SlideMaxEntryAngle = 50.0f;

	/** Share of the speed kept by a slide started at the largest angle: sliding sideways is less efficient */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 1))
	float SlideAngledEfficiency = 0.8f;

	/** How fast the movement input can turn the slide, degrees per second. Low: a slide commits to its direction */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 360, Units = "Degrees"))
	float SlideSteering = 40.0f;

	/** Share of the gravity along the slope applied to the slide: speeds it up downhill, slows it down uphill */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 1))
	float SlideSlopeGravityScale = 0.5f;

	/** Most speed a downhill slope can add over the entry speed of the slide */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 1000, Units = "cm/s"))
	float SlideMaxSlopeGain = 100.0f;

	/** Time after a slide before the next one: slides can't be chained to cross the map */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 5, Units = "s"))
	float SlideCooldown = 0.6f;

	/** A slide request waits this long for the conditions, e.g. the slide key pressed with the sprint key */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 0.5, Units = "s"))
	float SlideRequestBuffer = 0.12f;

	/**
	 *  Half height of the capsule while sliding (and while it can't stand back up). A capsule can't be lower than its
	 *  radius: with the 34 cm radius, the slide capsule is 68 cm tall
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float SlideHalfHeight = 34.0f;

	/** Time for the slide blend (camera, arms pose) to come in, and to go back out when the slide ends */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0.01, ClampMax = 1, Units = "s"))
	float SlideBlendInTime = 0.1f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Slide", meta = (ClampMin = 0.01, ClampMax = 1, Units = "s"))
	float SlideBlendOutTime = 0.3f;

	/** Game time of the last slide request, waiting for its conditions */
	double SlideRequestTime = -1000.0;

	bool bIsSliding = false;

	/** Lot 17: crouch of the player and the capsule half height it uses */
	bool bWantsPlayerCrouch = false;

	UPROPERTY(EditAnywhere, Category="Character Movement: Crouch", meta = (ClampMin = 30, Units = "cm"))
	float PlayerCrouchHalfHeight = 60.0f;

	/** Time since the slide started */
	float SlideTime = 0.0f;

	/** Speed the slide started at, and the speed it slows down to on flat ground */
	float SlideEntrySpeed = 0.0f;
	float SlideTargetExitSpeed = 0.0f;

	/** Game time of the end of the last slide, for the cooldown */
	double LastSlideEndTime = -1000.0;

	/** Slide blend, 0 to 1 */
	float SlideAlpha = 0.0f;

	/** Number of slides since the start, for tests */
	int32 SlideCount = 0;

	/** Number of standing jumps since the start, for tests */
	int32 StandingJumpCount = 0;

public:

	/** Asks for the sprint or stops it. The sprint only happens when the movement allows it */
	void SetWantsToSprint(bool bNewWantsToSprint) { bWantsToSprint = bNewWantsToSprint; }

	/** Returns true while the character wants to sprint */
	bool WantsToSprint() const { return bWantsToSprint; }

	/** Returns true while sprinting */
	UFUNCTION(BlueprintPure, Category="Sprint")
	bool IsSprinting() const { return bIsSprinting; }

	/** Returns the sprint blend, from 0 (walking) to 1 (full sprint). Useful for animation Blueprints */
	UFUNCTION(BlueprintPure, Category="Sprint")
	float GetSprintAlpha() const { return SprintAlpha; }

	/** Returns the sprint speed */
	float GetSprintSpeed() const { return SprintSpeed; }

	/** Stops the sprint now, e.g. to fire. The speed and the pose blend out over SprintBlendOutTime */
	void StopSprinting() { bWantsToSprint = false; bIsSprinting = false; }

	/** Stops the sprint instantly, without blending out, e.g. on death */
	void ResetSprint();

	/** Sets the walk speed multiplier of aim down sights */
	void SetAimSpeedMultiplier(float Multiplier) { AimSpeedMultiplier = FMath::Clamp(Multiplier, 0.0f, 1.0f); }

	/** Lot 24: speed multiplier of the weapon in hand, set when a weapon is equipped */
	void SetWeaponSpeedMultiplier(float Multiplier) { WeaponSpeedMultiplier = FMath::Clamp(Multiplier, 0.3f, 1.0f); }

	/** Lot 24, tests: speed multiplier of the weapon in hand */
	UFUNCTION(BlueprintPure, Category="Movement|Test")
	float GetWeaponSpeedMultiplier() const { return WeaponSpeedMultiplier; }

	/** Asks for a slide. It starts at the next movement update if the movement allows it, or within SlideRequestBuffer */
	void RequestSlide();

	/**
	 *  Lot 17: crouch of the player (crouch key), on its own capsule height. Not during a slide (the slide has its own,
	 *  lower one): asked during a slide, it takes effect when the slide ends. Standing up waits for room, like after a slide
	 */
	void SetPlayerCrouch(bool bCrouch);

	/** Lot 17: the player asked to be crouched */
	bool WantsPlayerCrouch() const { return bWantsPlayerCrouch; }

	/**
	 *  Ends the slide now. bStandNow: stands back up at once if there is room (before a jump), else at the next update.
	 *  Under a low ceiling the character stays crouched until it can stand
	 */
	void StopSlide(bool bStandNow);

	/** Ends the slide instantly, without blending out, e.g. on death */
	void ResetSlide();

	/** Returns true while sliding */
	UFUNCTION(BlueprintPure, Category="Slide")
	bool IsSliding() const { return bIsSliding; }

	/** Returns the slide blend, from 0 to 1, for the camera and the arms pose */
	UFUNCTION(BlueprintPure, Category="Slide")
	float GetSlideAlpha() const { return SlideAlpha; }

	/** Time since the slide started, 0 when not sliding */
	UFUNCTION(BlueprintPure, Category="Slide")
	float GetSlideTime() const { return bIsSliding ? SlideTime : 0.0f; }

	/** Share of the slide done, 0 to 1 */
	float GetSlideProgress() const { return bIsSliding ? FMath::Clamp(SlideTime / FMath::Max(SlideDuration, 0.01f), 0.0f, 1.0f) : 0.0f; }

	/** Number of slides since the start, for tests */
	UFUNCTION(BlueprintPure, Category="Slide")
	int32 GetSlideCount() const { return SlideCount; }

	/** Speed limit, blended between the walk and the sprint speeds */
	virtual float GetMaxSpeed() const override;

	/** Slide velocity: momentum, growing deceleration, slope, light steering. Walking and falling otherwise */
	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;

	/** Gravity, heavier once the jump stops rising */
	virtual float GetGravityZ() const override;

	/** Jump, a little higher from a standstill (StandingJumpZVelocity) */
	virtual bool DoJump(bool bReplayingMoves, float DeltaTime) override;

	/** Number of standing jumps since the start, for tests */
	UFUNCTION(BlueprintPure, Category="Jump")
	int32 GetStandingJumpCount() const { return StandingJumpCount; }

	/** Player jump: short and firm, see the defaults in the constructor */
	UShooterCharacterMovementComponent();

protected:

	/** Updates the sprint state from the input of this frame, before moving */
	virtual void UpdateCharacterStateBeforeMovement(float DeltaSeconds) override;

	/** Returns true if the movement input of this frame allows the sprint */
	bool IsSprintInputValid() const;

	/** Starts, advances and ends the slide, before moving */
	void UpdateSlide(float DeltaSeconds);

	/** Returns true if a slide can start now */
	bool CanStartSlide() const;
};
