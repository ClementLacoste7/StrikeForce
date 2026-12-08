// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterTraversalComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"
#include "StrikeForce.h"

namespace ShooterTraversal
{
	float Smooth(float A)
	{
		A = FMath::Clamp(A, 0.0f, 1.0f);
		return A * A * (3.0f - 2.0f * A);
	}

	/** Point at a fraction of the length of a polyline */
	FVector AlongPath(const TArray<FVector>& Points, float Alpha)
	{
		float Total = 0.0f;
		for (int32 Index = 1; Index < Points.Num(); ++Index)
		{
			Total += FVector::Dist(Points[Index - 1], Points[Index]);
		}

		float Remaining = Alpha * Total;
		for (int32 Index = 1; Index < Points.Num(); ++Index)
		{
			const float Length = FVector::Dist(Points[Index - 1], Points[Index]);
			if (Remaining <= Length || Index == Points.Num() - 1)
			{
				return FMath::Lerp(Points[Index - 1], Points[Index], Length > 0.0f ? FMath::Clamp(Remaining / Length, 0.0f, 1.0f) : 1.0f);
			}
			Remaining -= Length;
		}

		return Points.Last();
	}
}

UShooterTraversalComponent::UShooterTraversalComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;

	MantleAnimation = TSoftObjectPtr<UAnimSequence>(FSoftObjectPath(TEXT("/Game/Characters/Traversal/A_SF_Mantle_1m_RH.A_SF_Mantle_1m_RH")));
	ClimbAnimation = TSoftObjectPtr<UAnimSequence>(FSoftObjectPath(TEXT("/Game/Characters/Traversal/A_SF_Mantle_2m.A_SF_Mantle_2m")));
}

bool UShooterTraversalComponent::CapsuleFits(const FVector& Center) const
{
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	const UCapsuleComponent* Capsule = Character ? Character->GetCapsuleComponent() : nullptr;

	if (!Capsule)
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterTraversalFit), false, Character);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), Capsule->GetScaledCapsuleHalfHeight());
	return !GetWorld()->OverlapBlockingTestByChannel(Center, FQuat::Identity, Capsule->GetCollisionObjectType(), Shape, Params, Capsule->GetCollisionResponseToChannels());
}

bool UShooterTraversalComponent::PathFree(const FVector& A, const FVector& B) const
{
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	const UCapsuleComponent* Capsule = Character ? Character->GetCapsuleComponent() : nullptr;

	if (!Capsule)
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterTraversalPath), false, Character);
	// a little thinner than the capsule: it slides along the edge it goes over
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius() - 2.0f, Capsule->GetScaledCapsuleHalfHeight() - 2.0f);
	FHitResult Hit;
	return !GetWorld()->SweepSingleByChannel(Hit, A, B, FQuat::Identity, Capsule->GetCollisionObjectType(), Shape, Params, Capsule->GetCollisionResponseToChannels());
}

EShooterTraversal UShooterTraversalComponent::FindTraversal(FVector& OutLedge, FVector& OutEnd) const
{
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	const UCharacterMovementComponent* Movement = Character ? Character->GetCharacterMovement() : nullptr;
	const UCapsuleComponent* Capsule = Character ? Character->GetCapsuleComponent() : nullptr;

	if (!Character || !Movement || !Capsule || Movement->IsCrouching() || IsTraversing())
	{
		return EShooterTraversal::None;
	}

	UWorld* World = GetWorld();
	const float Radius = Capsule->GetScaledCapsuleRadius();
	const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	const FVector Location = Character->GetActorLocation();
	const float FeetZ = Location.Z - HalfHeight;
	const FVector Dir = FRotator(0.0f, Character->GetControlRotation().Yaw, 0.0f).Vector();

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterTraversal), false, Character);

	// 1. a wall in front, at knee height, facing the character
	FHitResult Wall;
	const FVector WallStart(Location.X, Location.Y, FeetZ + MinHeight + 5.0f);
	if (!World->LineTraceSingleByChannel(Wall, WallStart, WallStart + Dir * (Radius + ReachDistance), ECC_Visibility, Params)
		|| Wall.ImpactNormal.Z > 0.3f || FVector::DotProduct(Wall.ImpactNormal.GetSafeNormal2D(), -Dir) < 0.6f)
	{
		return EShooterTraversal::None;
	}

	const FVector Normal = Wall.ImpactNormal.GetSafeNormal2D();

	// 2. its top: from above, 15 cm into the obstacle. Starting inside geometry means taller than a climb
	FHitResult Top;
	const FVector Into = Wall.ImpactPoint - Normal * 15.0f;
	const FVector TopStart(Into.X, Into.Y, FeetZ + MaxClimbHeight + 25.0f);
	const FVector TopEnd(Into.X, Into.Y, FeetZ + MinHeight - 5.0f);
	if (!World->LineTraceSingleByChannel(Top, TopStart, TopEnd, ECC_Visibility, Params) || Top.bStartPenetrating
		|| Top.ImpactNormal.Z < Movement->GetWalkableFloorZ())
	{
		return EShooterTraversal::None;
	}

	const float TopZ = Top.ImpactPoint.Z;
	const float Height = TopZ - FeetZ;
	if (Height < MinHeight || Height > MaxClimbHeight)
	{
		return EShooterTraversal::None;
	}

	// 3. room to rise along the wall, standing
	const FVector Risen(Location.X, Location.Y, TopZ + HalfHeight + 3.0f);
	if (!PathFree(Location + FVector(0.0f, 0.0f, 2.0f), Risen) || !CapsuleFits(Risen))
	{
		return EShooterTraversal::None;
	}

	OutLedge = FVector(Wall.ImpactPoint.X, Wall.ImpactPoint.Y, TopZ);

	// 4. vault: a low obstacle whose far side is near, and a floor behind it with room for the capsule
	if (Height <= MaxVaultHeight)
	{
		for (float Depth = 20.0f; Depth <= MaxVaultDepth; Depth += 15.0f)
		{
			const FVector Probe = Wall.ImpactPoint - Normal * Depth;
			FHitResult Down;
			const bool bHit = World->LineTraceSingleByChannel(Down, FVector(Probe.X, Probe.Y, TopZ + 10.0f), FVector(Probe.X, Probe.Y, FeetZ - 150.0f), ECC_Visibility, Params);

			if (bHit && Down.ImpactPoint.Z > TopZ - 30.0f)
			{
				// still on top of the obstacle
				continue;
			}

			// the far side: the floor behind, at a reachable level
			const FVector LandingXY = Wall.ImpactPoint - Normal * (Depth + Radius + 25.0f);
			FHitResult Floor;
			if (!World->LineTraceSingleByChannel(Floor, FVector(LandingXY.X, LandingXY.Y, TopZ + 10.0f), FVector(LandingXY.X, LandingXY.Y, FeetZ - 150.0f), ECC_Visibility, Params)
				|| Floor.ImpactNormal.Z < Movement->GetWalkableFloorZ() || Floor.ImpactPoint.Z > FeetZ + 40.0f)
			{
				break;
			}

			const FVector Over = FVector(Probe.X, Probe.Y, TopZ + HalfHeight + 3.0f) - Normal * (Radius * 0.6f);
			const FVector Landing(LandingXY.X, LandingXY.Y, Floor.ImpactPoint.Z + HalfHeight + 3.0f);

			if (CapsuleFits(Landing) && PathFree(Risen, Over) && PathFree(Over, Landing))
			{
				OutEnd = Landing;
				FoundOver = Over;
				return EShooterTraversal::Vault;
			}

			break;
		}
	}

	if (Height > MaxClimbHeight)
	{
		return EShooterTraversal::None;
	}

	// 5. mantle or climb: standing on the top, past the edge
	const FVector OnTop = FVector(Wall.ImpactPoint.X, Wall.ImpactPoint.Y, TopZ + HalfHeight + 3.0f) - Normal * (Radius + 12.0f);
	if (!CapsuleFits(OnTop) || !PathFree(Risen, OnTop))
	{
		return EShooterTraversal::None;
	}

	OutEnd = OnTop;
	return Height <= MaxMantleHeight ? EShooterTraversal::Mantle : EShooterTraversal::Climb;
}

bool UShooterTraversalComponent::TryTraverse()
{
	ACharacter* Character = Cast<ACharacter>(GetOwner());
	UCharacterMovementComponent* Movement = Character ? Character->GetCharacterMovement() : nullptr;

	FVector Ledge, End;
	const EShooterTraversal Type = FindTraversal(Ledge, End);

	if (Type == EShooterTraversal::None || !Movement)
	{
		return false;
	}

	Current = Type;
	Elapsed = 0.0f;
	StartLocation = Character->GetActorLocation();
	EndLocation = End;
	TopLocation = FVector(StartLocation.X, StartLocation.Y, Ledge.Z + Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 3.0f);
	Forward = (End - StartLocation).GetSafeNormal2D();
	OverLocation = FoundOver;
	LastHeight = Ledge.Z - (StartLocation.Z - Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	Counts.FindOrAdd(Type)++;

	// ALS: the higher the ledge, the earlier the animation starts (1 m: 50 to 100 cm, 2 m: 125 to 200 cm)
	if (Type == EShooterTraversal::Climb)
	{
		Duration = ClimbDuration;
		Animation = ClimbAnimation.LoadSynchronous();
		AnimationStart = FMath::GetMappedRangeValueClamped(FVector2D(125.0f, 200.0f), FVector2D(0.6f, 0.0f), LastHeight);
	}
	else
	{
		Duration = Type == EShooterTraversal::Vault ? VaultDuration : MantleDuration;
		Animation = MantleAnimation.LoadSynchronous();
		AnimationStart = FMath::GetMappedRangeValueClamped(FVector2D(50.0f, 100.0f), FVector2D(0.5f, 0.0f), LastHeight);
	}

	AnimationPlayRate = Animation ? FMath::Max(0.1f, (Animation->GetPlayLength() - AnimationStart) / Duration) : 1.0f;

	SavedMovementMode = static_cast<uint8>(Movement->MovementMode.GetValue());
	Movement->StopMovementImmediately();
	Movement->DisableMovement();
	SetComponentTickEnabled(true);

	UE_LOG(LogStrikeForce, Log, TEXT("'%s' traversal %d over %.0f cm."), *GetNameSafe(Character), static_cast<int32>(Type), LastHeight);
	return true;
}

void UShooterTraversalComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	ACharacter* Character = Cast<ACharacter>(GetOwner());

	if (!IsTraversing() || !Character)
	{
		SetComponentTickEnabled(false);
		return;
	}

	Elapsed += DeltaTime;
	const float Alpha = ShooterTraversal::Smooth(Elapsed / Duration);

	// the capsule follows the checked path: up along the wall, then over (vault: and down behind it)
	TArray<FVector> Path = { StartLocation, TopLocation };

	if (Current == EShooterTraversal::Vault)
	{
		Path.Add(OverLocation);
	}

	Path.Add(EndLocation);
	Character->SetActorLocation(ShooterTraversal::AlongPath(Path, Alpha), false, nullptr, ETeleportType::None);

	if (Elapsed >= Duration)
	{
		Finish();
	}
}

void UShooterTraversalComponent::Finish()
{
	ACharacter* Character = Cast<ACharacter>(GetOwner());
	const EShooterTraversal Done = Current;
	Current = EShooterTraversal::None;
	SetComponentTickEnabled(false);

	if (!Character)
	{
		return;
	}

	Character->SetActorLocation(EndLocation, false);

	if (UCharacterMovementComponent* Movement = Character->GetCharacterMovement())
	{
		Movement->SetMovementMode(MOVE_Walking);

		// a vault keeps some speed: the player runs on
		if (Done == EShooterTraversal::Vault)
		{
			Movement->Velocity = Forward * VaultExitSpeed;
		}
	}
}

void UShooterTraversalComponent::CancelTraversal()
{
	if (IsTraversing())
	{
		Finish();
	}
}

float UShooterTraversalComponent::GetWeaponLowerAlpha() const
{
	if (!IsTraversing())
	{
		return 0.0f;
	}

	const float In = ShooterTraversal::Smooth(Elapsed / 0.15f);
	const float Out = ShooterTraversal::Smooth((Duration - Elapsed) / 0.22f);
	return FMath::Min(In, Out);
}

float UShooterTraversalComponent::GetAnimationTime() const
{
	return AnimationStart + Elapsed * AnimationPlayRate;
}

float UShooterTraversalComponent::GetAnimationWeight() const
{
	if (!IsTraversing() || !Animation)
	{
		return 0.0f;
	}

	return FMath::Min(ShooterTraversal::Smooth(Elapsed / 0.1f), ShooterTraversal::Smooth((Duration - Elapsed) / 0.15f));
}

int32 UShooterTraversalComponent::GetTraversalCount(EShooterTraversal Type) const
{
	const int32* Count = Counts.Find(Type);
	return Count ? *Count : 0;
}
