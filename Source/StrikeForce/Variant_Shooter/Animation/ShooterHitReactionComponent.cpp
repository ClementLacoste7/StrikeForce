// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterHitReactionComponent.h"
#include "ShooterBalanceData.h"
#include "Engine/DamageEvents.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"

UShooterHitReactionComponent::UShooterHitReactionComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UShooterHitReactionComponent::RegisterHit(float Damage, const FDamageEvent& DamageEvent, const AActor* DamageCauser)
{
	const UWorld* World = GetWorld();
	const AActor* Owner = GetOwner();

	if (!World || !Owner || Damage <= 0.0f)
	{
		return;
	}

	FShooterHitReaction Hit;
	Hit.Time = World->GetTimeSeconds();
	Hit.Strength = FMath::Clamp(Damage / FullStrengthDamage, 0.35f, 1.0f);

	if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& Point = static_cast<const FPointDamageEvent&>(DamageEvent);
		Hit.Bone = Point.HitInfo.BoneName;
		Hit.Zone = UShooterBalanceData::GetHitZone(Hit.Bone);
		Hit.Direction = Point.ShotDirection.GetSafeNormal(UE_SMALL_NUMBER, Owner->GetActorForwardVector());
	}
	else if (DamageCauser)
	{
		Hit.Direction = (Owner->GetActorLocation() - DamageCauser->GetActorLocation()).GetSafeNormal(UE_SMALL_NUMBER, Owner->GetActorForwardVector());
		Hit.bBlast = !DamageCauser->IsA<APawn>();
	}

	Hits[1] = Hits[0];
	Hits[0] = Hit;
	++HitCount;
}

float UShooterHitReactionComponent::GetEnvelope(double Age) const
{
	constexpr double Rise = 0.06;

	if (Age < 0.0 || Age > Duration)
	{
		return 0.0f;
	}

	if (Age < Rise)
	{
		// ease out to the peak: the impact is instant, not a slow lean
		const float T = static_cast<float>(Age / Rise);
		return 1.0f - FMath::Square(1.0f - T);
	}

	// back to the pose of the animation, smoothly
	const float T = static_cast<float>((Age - Rise) / (Duration - Rise));
	return FMath::Square(1.0f - T) * (1.0f + 2.0f * T);
}

float UShooterHitReactionComponent::GetCurrentWeight() const
{
	const UWorld* World = GetWorld();
	return World ? GetEnvelope(World->GetTimeSeconds() - Hits[0].Time) * Hits[0].Strength : 0.0f;
}
