// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterAimComponent.h"
#include "ShooterCharacterMovementComponent.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "Engine/World.h"

namespace ShooterAimComponentPrivate
{
	/** Removes from the recoverable recoil the part the player compensated by moving the other way */
	float ApplyCompensation(float Recoverable, float PlayerDelta)
	{
		if (Recoverable > 0.0f && PlayerDelta < 0.0f)
		{
			return FMath::Max(0.0f, Recoverable + PlayerDelta);
		}

		if (Recoverable < 0.0f && PlayerDelta > 0.0f)
		{
			return FMath::Min(0.0f, Recoverable + PlayerDelta);
		}

		return Recoverable;
	}

	/** Longest time step of the aim transition, so a long frame doesn't skip it */
	constexpr float MaxTransitionStep = 1.0f / 30.0f;

	/** Smooth start and end for the aim transition */
	float SmoothBlend(float Alpha)
	{
		return Alpha * Alpha * (3.0f - 2.0f * Alpha);
	}
}

UShooterAimComponent::UShooterAimComponent()
{
	// only ticks while a kick, a recovery or an aim transition is in progress
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
}

void UShooterAimComponent::BeginPlay()
{
	Super::BeginPlay();

	if (AActor* Owner = GetOwner())
	{
		Camera = Owner->FindComponentByClass<UCameraComponent>();

		if (Camera)
		{
			DefaultFieldOfView = Camera->FieldOfView;
		}
	}

	if (const ACharacter* CharacterOwner = Cast<ACharacter>(GetOwner()))
	{
		Movement = CharacterOwner->GetCharacterMovement();

		if (Movement)
		{
			DefaultMaxWalkSpeed = Movement->MaxWalkSpeed;
		}
	}
}

AController* UShooterAimComponent::GetOwnerController() const
{
	const APawn* PawnOwner = Cast<APawn>(GetOwner());
	return PawnOwner ? PawnOwner->GetController() : nullptr;
}

void UShooterAimComponent::AddRecoil(float PitchDegrees, float YawDegrees)
{
	AController* Controller = GetOwnerController();

	if (!Controller)
	{
		return;
	}

	// start tracking the player's mouse movement from the current aim
	if (!IsComponentTickEnabled())
	{
		LastControlRotation = Controller->GetControlRotation();
		bHasLastControlRotation = true;
		SetComponentTickEnabled(true);
	}

	PendingKick += FRotator(PitchDegrees, YawDegrees, 0.0f);
	LastKickTime = GetWorld()->GetTimeSeconds();
}

void UShooterAimComponent::SetAiming(bool bNewAiming)
{
	bWantsToAim = bNewAiming;

	if (NeedsUpdate())
	{
		SetComponentTickEnabled(true);
	}
}

float UShooterAimComponent::GetLookSensitivityMultiplier() const
{
	float AimMultiplier = AimLookSensitivityMultiplier;

	// a scope zooms in more than the usual aim: the sensitivity goes down with the angle on screen
	const float FieldOfView = GetCurrentAimFieldOfView();

	if (bScaleSensitivityWithZoom && FieldOfView < AimFieldOfView && FieldOfView > 1.0f)
	{
		AimMultiplier *= FMath::Tan(FMath::DegreesToRadians(FieldOfView * 0.5f)) / FMath::Tan(FMath::DegreesToRadians(AimFieldOfView * 0.5f));
	}

	return FMath::Lerp(1.0f, AimMultiplier, AimAlpha);
}

float UShooterAimComponent::GetCurrentAimFieldOfView() const
{
	if (ZoomFieldOfView > 0.0f)
	{
		return ZoomFieldOfView;
	}

	return (WeaponAimFieldOfView > 0.0f) ? WeaponAimFieldOfView : AimFieldOfView;
}

void UShooterAimComponent::ResetAim()
{
	bWantsToAim = false;
	AimAlpha = 0.0f;
	ApplyAimAlpha();

	PendingKick = FRotator::ZeroRotator;
	RecoverableRecoil = FRotator::ZeroRotator;
	bHasLastControlRotation = false;

	SetComponentTickEnabled(false);
}

bool UShooterAimComponent::NeedsUpdate() const
{
	const float TargetAlpha = bWantsToAim ? 1.0f : 0.0f;

	const float TargetZoom = (WeaponAimFieldOfView > 0.0f) ? WeaponAimFieldOfView : AimFieldOfView;

	return !PendingKick.IsNearlyZero(0.001f)
		|| !RecoverableRecoil.IsNearlyZero(0.001f)
		|| !FMath::IsNearlyEqual(AimAlpha, TargetAlpha)
		|| (ZoomFieldOfView > 0.0f && !FMath::IsNearlyEqual(ZoomFieldOfView, TargetZoom, 0.01f));
}

void UShooterAimComponent::SetBaseFieldOfView(float InFieldOfView)
{
	DefaultFieldOfView = FMath::Clamp(InFieldOfView, 10.0f, 170.0f);

	// apply now, whatever the aim state: the blend uses the new base value
	ApplyAimAlpha();
}

void UShooterAimComponent::SetWeaponAimFieldOfView(float InFieldOfView, bool bSmooth)
{
	WeaponAimFieldOfView = InFieldOfView;

	const float TargetZoom = (WeaponAimFieldOfView > 0.0f) ? WeaponAimFieldOfView : AimFieldOfView;

	// a new zoom level glides; a new weapon zooms at once
	if (!bSmooth || ZoomFieldOfView <= 0.0f)
	{
		ZoomFieldOfView = TargetZoom;
	}
	else if (NeedsUpdate())
	{
		SetComponentTickEnabled(true);
	}

	// switching weapons while aiming: apply the new zoom right away
	if (AimAlpha > 0.0f)
	{
		ApplyAimAlpha();
	}
}

void UShooterAimComponent::ApplyAimAlpha()
{
	const float Blend = ShooterAimComponentPrivate::SmoothBlend(AimAlpha);

	if (Camera)
	{
		// the zoom never widens the view, even with a small base field of view
		const float TargetFieldOfView = FMath::Min(GetCurrentAimFieldOfView(), DefaultFieldOfView);
		Camera->SetFieldOfView(FMath::Lerp(DefaultFieldOfView, TargetFieldOfView, Blend));
	}

	// the player's movement combines the aim and sprint speeds itself
	if (UShooterCharacterMovementComponent* ShooterMovement = Cast<UShooterCharacterMovementComponent>(Movement))
	{
		ShooterMovement->SetAimSpeedMultiplier(FMath::Lerp(1.0f, AimWalkSpeedMultiplier, Blend));
	}
	else if (Movement)
	{
		Movement->MaxWalkSpeed = FMath::Lerp(DefaultMaxWalkSpeed, DefaultMaxWalkSpeed * AimWalkSpeedMultiplier, Blend);
	}
}

void UShooterAimComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	// aim down sights transition
	const float TargetAlpha = bWantsToAim ? 1.0f : 0.0f;

	if (!FMath::IsNearlyEqual(AimAlpha, TargetAlpha))
	{
		const float TransitionTime = (WeaponAimTransitionTime > 0.0f) ? WeaponAimTransitionTime : AimTransitionTime;

		// a long frame (the first aim of each weapon takes about 0.3 s, likely shaders being prepared) must not complete the
		// transition at once: the weapon would jump to the eye in a single frame
		const float TransitionStep = FMath::Min(DeltaTime, ShooterAimComponentPrivate::MaxTransitionStep);
		AimAlpha = FMath::FInterpConstantTo(AimAlpha, TargetAlpha, TransitionStep, 1.0f / TransitionTime);
		ApplyAimAlpha();
	}

	// zoom level of a scope: glides to the new field of view
	const float TargetZoom = (WeaponAimFieldOfView > 0.0f) ? WeaponAimFieldOfView : AimFieldOfView;

	if (ZoomFieldOfView > 0.0f && !FMath::IsNearlyEqual(ZoomFieldOfView, TargetZoom, 0.01f))
	{
		ZoomFieldOfView = FMath::FInterpTo(ZoomFieldOfView, TargetZoom, FMath::Min(DeltaTime, ShooterAimComponentPrivate::MaxTransitionStep), ZoomChangeSpeed);

		if (FMath::IsNearlyEqual(ZoomFieldOfView, TargetZoom, 0.05f))
		{
			ZoomFieldOfView = TargetZoom;
		}

		ApplyAimAlpha();
	}

	// recoil
	AController* Controller = GetOwnerController();

	if (Controller)
	{
		FRotator ControlRotation = Controller->GetControlRotation();

		// the player's own mouse movement since the last update. Moving against the recoil compensates it
		if (bHasLastControlRotation)
		{
			const FRotator PlayerDelta = (ControlRotation - LastControlRotation).GetNormalized();

			RecoverableRecoil.Pitch = ShooterAimComponentPrivate::ApplyCompensation(RecoverableRecoil.Pitch, PlayerDelta.Pitch);
			RecoverableRecoil.Yaw = ShooterAimComponentPrivate::ApplyCompensation(RecoverableRecoil.Yaw, PlayerDelta.Yaw);
		}

		FRotator ViewChange = FRotator::ZeroRotator;

		// apply the pending kick over the kick duration
		if (!PendingKick.IsNearlyZero(0.001f))
		{
			const float KickAlpha = FMath::Min(1.0f, DeltaTime / RecoilKickDuration);
			const FRotator Kick = PendingKick * KickAlpha;

			PendingKick -= Kick;
			ViewChange += Kick;

			// only part of the kick is recovered automatically
			RecoverableRecoil += Kick * RecoilRecoveryRatio;
		}

		// once the shooting stops, return towards the initial aim
		const bool bRecovering = (GetWorld()->GetTimeSeconds() - LastKickTime) > RecoilRecoveryDelay;

		if (bRecovering && !RecoverableRecoil.IsNearlyZero(0.001f))
		{
			const float RecoilAmount = FMath::Sqrt(FMath::Square(RecoverableRecoil.Pitch) + FMath::Square(RecoverableRecoil.Yaw));
			const float RecoveryStep = RecoilRecoverySpeed * DeltaTime;
			const float RecoveryAlpha = (RecoilAmount > RecoveryStep) ? RecoveryStep / RecoilAmount : 1.0f;

			const FRotator Recovery = RecoverableRecoil * RecoveryAlpha;

			RecoverableRecoil -= Recovery;
			ViewChange -= Recovery;
		}

		if (!ViewChange.IsNearlyZero(0.0001f))
		{
			ControlRotation += ViewChange;
			Controller->SetControlRotation(ControlRotation);
		}

		LastControlRotation = ControlRotation;
		bHasLastControlRotation = true;
	}

	// nothing left to do: stop ticking
	if (!NeedsUpdate())
	{
		bHasLastControlRotation = false;
		SetComponentTickEnabled(false);
	}
}
