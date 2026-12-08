// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ShooterTraversalComponent.generated.h"

class ACharacter;
class UAnimSequence;

/** Lot 17: a move over an obstacle */
UENUM(BlueprintType)
enum class EShooterTraversal : uint8
{
	None,
	/** Over a low and thin obstacle (crate, low wall): up, over, down on the other side */
	Vault,
	/** Onto a ledge up to about 1.4 m (platform, wall top): both hands on the edge, up, standing on it */
	Mantle,
	/** Onto a higher ledge, up to about 2.3 m: pulled up with the arms (ALS 2 m mantle) */
	Climb
};

/**
 *  Lot 17: vault, mantle and climb of Strike Force, taken from Advanced Locomotion System V4 (its mantle logic and its
 *  1 m and 2 m mantle animations, retargeted to the UE5 mannequin), rewritten in C++ for the character of Strike Force:
 *  the character, its movement component, its camera and its weapons are unchanged.
 *
 *  Detection, from the jump control (on the ground or in the air): a wall in front, its top within reach, a walkable top,
 *  room for the standing capsule where the move ends (and over the obstacle for a vault). Nothing goes through a wall:
 *  the capsule only follows a path that was checked free.
 *  During the move: the movement is taken over (flying, no input), the weapon is lowered (no shot, no aim, no reload, no
 *  sprint, no slide), the third person body plays the ALS animation. At the end everything is given back.
 */
UCLASS(ClassGroup=(StrikeForce), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UShooterTraversalComponent : public UActorComponent
{
	GENERATED_BODY()

public:

	UShooterTraversalComponent();

	/** Looks for an obstacle to go over in front of the character and starts the move. Returns true if a move started */
	UFUNCTION(BlueprintCallable, Category="Traversal")
	bool TryTraverse();

	/** Finds the move possible right now, without starting it (tests, HUD) */
	UFUNCTION(BlueprintCallable, Category="Traversal")
	EShooterTraversal FindTraversal(FVector& OutLedge, FVector& OutEnd) const;

	/** Ends a move at once, at its end point (death, menu) */
	void CancelTraversal();

	UFUNCTION(BlueprintPure, Category="Traversal")
	bool IsTraversing() const { return Current != EShooterTraversal::None; }

	UFUNCTION(BlueprintPure, Category="Traversal")
	EShooterTraversal GetCurrentTraversal() const { return Current; }

	/** 0 to 1 over the move */
	UFUNCTION(BlueprintPure, Category="Traversal")
	float GetProgress() const { return Duration > 0.0f ? FMath::Clamp(Elapsed / Duration, 0.0f, 1.0f) : 0.0f; }

	/** How much the weapon is lowered (0 to 1): up at the start, back at the end */
	UFUNCTION(BlueprintPure, Category="Traversal")
	float GetWeaponLowerAlpha() const;

	/** Third person animation of the move and its time, and its weight (blend in and out) */
	UAnimSequence* GetAnimation() const { return Animation; }
	float GetAnimationTime() const;
	float GetAnimationWeight() const;

	/** Statistics (tests) */
	UFUNCTION(BlueprintPure, Category="Traversal")
	int32 GetTraversalCount(EShooterTraversal Type) const;

	/** Height of the last obstacle, from the feet (tests) */
	UFUNCTION(BlueprintPure, Category="Traversal")
	float GetLastObstacleHeight() const { return LastHeight; }

protected:

	/** Lowest obstacle worth a move: below, the step up of the movement or a jump does it */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm"))
	float MinHeight = 45.0f;

	/** Highest obstacle vaulted over */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm"))
	float MaxVaultHeight = 125.0f;

	/** Thickest obstacle vaulted over (deeper: mantle onto it) */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm"))
	float MaxVaultDepth = 110.0f;

	/** Highest ledge of a mantle (ALS 1 m animation) */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm"))
	float MaxMantleHeight = 145.0f;

	/** Highest ledge of a climb (ALS 2 m animation) */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm"))
	float MaxClimbHeight = 235.0f;

	/** How far in front of the capsule a wall is looked for */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm"))
	float ReachDistance = 75.0f;

	/** Durations of the moves */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "s"))
	float VaultDuration = 0.7f;

	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "s"))
	float MantleDuration = 0.85f;

	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "s"))
	float ClimbDuration = 1.35f;

	/** Speed kept at the end of a vault, forward */
	UPROPERTY(EditAnywhere, Category="Traversal", meta = (Units = "cm/s"))
	float VaultExitSpeed = 320.0f;

	/** Third person animations (ALS V4, retargeted) */
	UPROPERTY(EditAnywhere, Category="Traversal")
	TSoftObjectPtr<UAnimSequence> MantleAnimation;

	UPROPERTY(EditAnywhere, Category="Traversal")
	TSoftObjectPtr<UAnimSequence> ClimbAnimation;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Standing capsule fits at this location (center of the capsule) */
	bool CapsuleFits(const FVector& Center) const;

	/** The standing capsule can sweep from A to B (centers) without touching anything */
	bool PathFree(const FVector& A, const FVector& B) const;

	void Finish();

	EShooterTraversal Current = EShooterTraversal::None;
	float Elapsed = 0.0f;
	float Duration = 0.0f;
	FVector StartLocation = FVector::ZeroVector;
	FVector TopLocation = FVector::ZeroVector;
	FVector EndLocation = FVector::ZeroVector;

	/** Vault: the point above the far side of the obstacle, on the checked path */
	FVector OverLocation = FVector::ZeroVector;
	mutable FVector FoundOver = FVector::ZeroVector;
	FVector Forward = FVector::ForwardVector;
	float LastHeight = 0.0f;
	float AnimationStart = 0.0f;
	float AnimationPlayRate = 1.0f;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Animation;

	TMap<EShooterTraversal, int32> Counts;
	uint8 SavedMovementMode = 1;
};
