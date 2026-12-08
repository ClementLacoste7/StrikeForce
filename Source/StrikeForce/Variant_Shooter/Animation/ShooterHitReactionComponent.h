// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ShooterMatchTypes.h"
#include "ShooterHitReactionComponent.generated.h"

struct FDamageEvent;

/** One hit, as the third person animation layer reads it */
USTRUCT(BlueprintType)
struct FShooterHitReaction
{
	GENERATED_BODY()

	/** Zone of the hit (body, head, limb) */
	UPROPERTY(BlueprintReadOnly, Category="Hit Reaction")
	EShooterHitZone Zone = EShooterHitZone::Body;

	/** Bone of the physics asset that was hit (side of a limb) */
	UPROPERTY(BlueprintReadOnly, Category="Hit Reaction")
	FName Bone;

	/** Direction of the shot, world space */
	UPROPERTY(BlueprintReadOnly, Category="Hit Reaction")
	FVector Direction = FVector::ForwardVector;

	/** 0..1, from the damage of the shot */
	UPROPERTY(BlueprintReadOnly, Category="Hit Reaction")
	float Strength = 0.0f;

	/** World time of the hit */
	UPROPERTY(BlueprintReadOnly, Category="Hit Reaction")
	double Time = -100.0;

	/** Lot 22: the hit of a blast (no bullet, and what hurt is not a combatant): it throws the whole body */
	UPROPERTY(BlueprintReadOnly, Category="Hit Reaction")
	bool bBlast = false;
};

/**
 *  Lot 18: remembers the last hits a combatant took, for a short body reaction drawn by the third person layer
 *  (UShooterTPTraversalAnimInstance): the torso bends away from the shot, the head snaps for a headshot, the hit arm or leg
 *  is pushed. Purely visual: it never slows the movement nor the aim. Two hits can overlap (a burst).
 */
UCLASS(ClassGroup=(Shooter), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UShooterHitReactionComponent : public UActorComponent
{
	GENERATED_BODY()

public:

	UShooterHitReactionComponent();

	/** Duration of a reaction, s */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Hit Reaction", meta = (ClampMin = 0.05, ClampMax = 1, Units = "s"))
	float Duration = 0.32f;

	/** Damage of a full strength reaction */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Hit Reaction", meta = (ClampMin = 1))
	float FullStrengthDamage = 45.0f;

	/** Records a hit (point damage: zone, bone and direction of the bullet; other damage: toward the causer) */
	void RegisterHit(float Damage, const FDamageEvent& DamageEvent, const AActor* DamageCauser);

	/** The two last hits, newest first */
	const FShooterHitReaction& GetHit(int32 Index) const { return Hits[Index & 1]; }

	/** Envelope of a reaction at an age (s): 0..1, fast rise, short decay */
	float GetEnvelope(double Age) const;

	/** Number of hits recorded (tests) */
	UFUNCTION(BlueprintPure, Category="Hit Reaction")
	int32 GetHitCount() const { return HitCount; }

	/** Weight of the newest reaction now (tests, captures) */
	UFUNCTION(BlueprintPure, Category="Hit Reaction")
	float GetCurrentWeight() const;

private:

	FShooterHitReaction Hits[2];
	int32 HitCount = 0;
};
