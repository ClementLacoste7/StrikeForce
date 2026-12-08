// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterCharacterMovementComponent.h"
#include "GameFramework/Character.h"

UShooterCharacterMovementComponent::UShooterCharacterMovementComponent()
{
	// jump of an equipped soldier, Lot 8.1. The engine defaults (420 cm/s, gravity x1) gave a 90 cm jump with 0.86 s in
	// the air and a long float at the top. Now: about 50 cm, about 0.5 s in the air, a short top and a quick way down.
	// A standing jump goes a little higher, about 55 cm (StandingJumpZVelocity, Lot 10.1)
	JumpZVelocity = 380.0f;
	GravityScale = 1.45f;

	// the slide lowers the capsule through the engine's crouch (Lot 10). There is no crouch control: this is only
	// reached by a slide, and by the crouched walk that follows one under a low ceiling
	GetNavAgentPropertiesRef().bCanCrouch = true;
	SetCrouchedHalfHeight(SlideHalfHeight);
	// Lot 17: also the speed of the player crouch (crouch key)
	MaxWalkSpeedCrouched = 210.0f;

	// a slide can carry the character off a ledge, like a run
	bCanWalkOffLedgesWhenCrouching = true;
}

float UShooterCharacterMovementComponent::GetGravityZ() const
{
	const float Gravity = Super::GetGravityZ();

	// past the top of the jump, or falling off a ledge: heavier
	if (IsFalling() && Velocity.Z < FallingGravitySpeedThreshold)
	{
		return Gravity * FallingGravityMultiplier;
	}

	return Gravity;
}

bool UShooterCharacterMovementComponent::DoJump(bool bReplayingMoves, float DeltaTime)
{
	// a standing jump goes a little higher (Lot 10.1). Only from a real standstill on the ground, at the first frame of
	// the jump: a jump on the move, a sprint jump or a jump while still braking keeps JumpZVelocity
	const bool bStanding = CharacterOwner && CharacterOwner->JumpCurrentCountPreJump == 0 && IsMovingOnGround()
		&& Velocity.SizeSquared2D() <= FMath::Square(StandingJumpMaxSpeed);

	const float SavedJumpZVelocity = JumpZVelocity;

	if (bStanding)
	{
		JumpZVelocity = FMath::Max(JumpZVelocity, StandingJumpZVelocity);
	}

	const bool bJumped = Super::DoJump(bReplayingMoves, DeltaTime);
	JumpZVelocity = SavedJumpZVelocity;

	if (bJumped && bStanding && !bReplayingMoves)
	{
		++StandingJumpCount;
	}

	return bJumped;
}

namespace ShooterMovementPrivate
{
	/** Ease in and out */
	float SmoothBlend(float Alpha)
	{
		Alpha = FMath::Clamp(Alpha, 0.0f, 1.0f);
		return Alpha * Alpha * (3.0f - 2.0f * Alpha);
	}
}

void UShooterCharacterMovementComponent::ResetSprint()
{
	bWantsToSprint = false;
	bIsSprinting = false;
	SprintAlpha = 0.0f;
}

bool UShooterCharacterMovementComponent::IsSprintInputValid() const
{
	if (!UpdatedComponent || GetAnalogInputModifier() < MinSprintInput)
	{
		return false;
	}

	// movement input, in the horizontal plane: mostly forward, never backward or sideways
	const FVector InputDirection = GetCurrentAcceleration().GetSafeNormal2D();

	if (InputDirection.IsNearlyZero())
	{
		return false;
	}

	const FVector Forward = UpdatedComponent->GetForwardVector().GetSafeNormal2D();

	return FVector::DotProduct(InputDirection, Forward) >= FMath::Cos(FMath::DegreesToRadians(MaxSprintAngle));
}

void UShooterCharacterMovementComponent::RequestSlide()
{
	if (const UWorld* World = GetWorld())
	{
		SlideRequestTime = World->GetTimeSeconds();
	}
}

bool UShooterCharacterMovementComponent::CanStartSlide() const
{
	if (bIsSliding || !bIsSprinting || !UpdatedComponent || !IsMovingOnGround() || !CanEverCrouch() || IsCrouching())
	{
		return false;
	}

	const UWorld* World = GetWorld();

	if (!World || World->GetTimeSeconds() - LastSlideEndTime < SlideCooldown)
	{
		return false;
	}

	// fast enough, and moving mostly forward: never backward, a little sideways
	if (Velocity.Size2D() < MinSlideSpeed)
	{
		return false;
	}

	const FVector Direction = Velocity.GetSafeNormal2D();
	const FVector Forward = UpdatedComponent->GetForwardVector().GetSafeNormal2D();

	return FVector::DotProduct(Direction, Forward) >= FMath::Cos(FMath::DegreesToRadians(SlideMaxEntryAngle));
}

void UShooterCharacterMovementComponent::StopSlide(bool bStandNow)
{
	if (!bIsSliding)
	{
		return;
	}

	bIsSliding = false;
	SlideTime = 0.0f;

	if (const UWorld* World = GetWorld())
	{
		LastSlideEndTime = World->GetTimeSeconds();
	}

	// stands back up only where the standing capsule fits: the engine tests it, and keeps the character crouched
	// (and tries again at each update) while something is in the way. Lot 17: unless the player asked for the crouch
	bWantsToCrouch = bWantsPlayerCrouch;

	if (bStandNow && IsCrouching())
	{
		UnCrouch(false);
	}
}

void UShooterCharacterMovementComponent::SetPlayerCrouch(bool bCrouch)
{
	bWantsPlayerCrouch = bCrouch;

	if (bIsSliding)
	{
		return;
	}

	// the height of the player crouch, set before the engine crouches (it is read when the capsule shrinks)
	if (bCrouch && !IsCrouching())
	{
		SetCrouchedHalfHeight(PlayerCrouchHalfHeight);
	}

	bWantsToCrouch = bCrouch;
}

void UShooterCharacterMovementComponent::ResetSlide()
{
	StopSlide(true);
	SlideAlpha = 0.0f;
	SlideRequestTime = -1000.0;
}

void UShooterCharacterMovementComponent::UpdateSlide(float DeltaSeconds)
{
	const UWorld* World = GetWorld();

	if (!World)
	{
		return;
	}

	if (bIsSliding)
	{
		SlideTime += DeltaSeconds;

		// the end of the slide, the edge of a ledge, a wall or a slope too steep to go on
		const bool bBlocked = SlideTime > 0.05f && Velocity.Size2D() < SlideStopSpeed;

		if (SlideTime >= SlideDuration || !IsMovingOnGround() || bBlocked)
		{
			StopSlide(false);
		}
	}
	else if (World->GetTimeSeconds() - SlideRequestTime <= SlideRequestBuffer && CanStartSlide())
	{
		// the momentum of the sprint, a little less when sliding at an angle
		const FVector Direction = Velocity.GetSafeNormal2D();
		const FVector Forward = UpdatedComponent->GetForwardVector().GetSafeNormal2D();
		const float Angle = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Direction, Forward), -1.0f, 1.0f)));
		const float Efficiency = FMath::Lerp(1.0f, SlideAngledEfficiency, FMath::Clamp(Angle / FMath::Max(SlideMaxEntryAngle, 1.0f), 0.0f, 1.0f));

		SlideEntrySpeed = FMath::Min(static_cast<float>(Velocity.Size2D()) * Efficiency, SlideMaxSpeed);
		SlideTargetExitSpeed = FMath::Min(SlideExitSpeed, SlideEntrySpeed * 0.6f);
		Velocity = Direction * SlideEntrySpeed + FVector(0.0f, 0.0f, Velocity.Z);

		bIsSliding = true;
		SlideTime = 0.0f;
		SlideRequestTime = -1000.0;
		++SlideCount;

		// out of the sprint: the slide carries the speed now
		bWantsToSprint = false;
		bIsSprinting = false;

		// the engine crouch lowers the capsule in this update, before the move
		SetCrouchedHalfHeight(SlideHalfHeight);
		bWantsToCrouch = true;
	}

	SlideAlpha = FMath::FInterpConstantTo(SlideAlpha, bIsSliding ? 1.0f : 0.0f, DeltaSeconds, 1.0f / FMath::Max(bIsSliding ? SlideBlendInTime : SlideBlendOutTime, 0.01f));
}

void UShooterCharacterMovementComponent::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
	if (!bIsSliding || !IsMovingOnGround() || HasAnimRootMotion() || DeltaTime < MIN_TICK_TIME)
	{
		Super::CalcVelocity(DeltaTime, Friction, bFluid, BrakingDeceleration);
		return;
	}

	FVector Direction = Velocity.GetSafeNormal2D();

	if (Direction.IsNearlyZero())
	{
		Velocity = FVector::ZeroVector;
		return;
	}

	float Speed = static_cast<float>(Velocity.Size2D());

	// a light steering toward the movement input, never a turn back
	const FVector InputDirection = Acceleration.GetSafeNormal2D();

	if (!InputDirection.IsNearlyZero() && SlideSteering > 0.0f)
	{
		const float Angle = FMath::Atan2(static_cast<float>(FVector::CrossProduct(Direction, InputDirection).Z), static_cast<float>(FVector::DotProduct(Direction, InputDirection)));

		if (FMath::Abs(Angle) < UE_HALF_PI)
		{
			const float MaxTurn = FMath::DegreesToRadians(SlideSteering) * DeltaTime;
			Direction = Direction.RotateAngleAxis(FMath::RadiansToDegrees(FMath::Clamp(Angle, -MaxTurn, MaxTurn)), FVector::UpVector);
		}
	}

	// momentum first, then the slide bleeds off: the deceleration grows over the slide, so on flat ground the speed goes
	// from the entry speed to the exit speed over SlideDuration, slowing more and more toward the end
	const float Duration = FMath::Max(SlideDuration, 0.05f);
	const float Ramp = FMath::Clamp(SlideTime / Duration, 0.0f, 1.0f);
	const float Deceleration = 2.0f * FMath::Max(SlideEntrySpeed - SlideTargetExitSpeed, 0.0f) / Duration * Ramp;

	// slope: the share of the gravity along the floor, in the direction of the slide (positive downhill)
	float SlopeAcceleration = 0.0f;

	if (CurrentFloor.IsWalkableFloor())
	{
		const FVector Normal = CurrentFloor.HitResult.ImpactNormal;
		const FVector Gravity(0.0f, 0.0f, GetGravityZ());
		const FVector AlongFloor = Gravity - Normal * FVector::DotProduct(Gravity, Normal);
		SlopeAcceleration = static_cast<float>(FVector::DotProduct(AlongFloor, Direction)) * SlideSlopeGravityScale;
	}

	// never faster than the slide limit, nor much faster than the entry: no speed gained by sliding down a ramp
	const float SpeedLimit = FMath::Min(SlideMaxSpeed, SlideEntrySpeed + SlideMaxSlopeGain);
	Speed = FMath::Clamp(Speed + (SlopeAcceleration - Deceleration) * DeltaTime, 0.0f, SpeedLimit);

	Velocity = Direction * Speed;
}

void UShooterCharacterMovementComponent::UpdateCharacterStateBeforeMovement(float DeltaSeconds)
{
	// the slide decides the crouch before the engine applies it in this update
	UpdateSlide(DeltaSeconds);

	Super::UpdateCharacterStateBeforeMovement(DeltaSeconds);

	// no sprint while sliding, nor crouched under a low ceiling after a slide
	bool bCanSprint = bWantsToSprint && IsSprintInputValid() && !bIsSliding && !IsCrouching();

	if (IsMovingOnGround())
	{
		// starts once moving, stops against an obstacle
		bCanSprint &= Velocity.Size2D() >= MinSprintSpeed;
	}
	else
	{
		// in the air the sprint is kept, not started: a jump keeps the momentum of the sprint
		bCanSprint &= bIsSprinting && IsFalling();
	}

	bIsSprinting = bCanSprint;

	// progressive speed change and pose blend
	const float BlendTime = bIsSprinting ? SprintBlendInTime : SprintBlendOutTime;
	SprintAlpha = FMath::FInterpConstantTo(SprintAlpha, bIsSprinting ? 1.0f : 0.0f, DeltaSeconds, 1.0f / FMath::Max(BlendTime, 0.01f));
}

float UShooterCharacterMovementComponent::GetMaxSpeed() const
{
	// the slide keeps its own speed: nothing else caps it
	if (bIsSliding)
	{
		return SlideMaxSpeed;
	}

	switch (MovementMode)
	{
	case MOVE_Walking:
	case MOVE_NavWalking:
	case MOVE_Falling:
	{
		// MaxWalkSpeed is also the speed limit in the air. Lot 24: a heavy weapon slows the walk and the sprint
		const float WalkSpeed = Super::GetMaxSpeed() * AimSpeedMultiplier * WeaponSpeedMultiplier;
		return FMath::Lerp(WalkSpeed, FMath::Max(SprintSpeed * WeaponSpeedMultiplier, WalkSpeed), ShooterMovementPrivate::SmoothBlend(SprintAlpha));
	}

	default:
		return Super::GetMaxSpeed();
	}
}
