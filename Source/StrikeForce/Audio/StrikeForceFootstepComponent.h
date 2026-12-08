// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Chaos/ChaosEngineInterface.h"
#include "StrikeForceFootstepComponent.generated.h"

class USoundBase;
class UAudioComponent;
class ACharacter;
class USkeletalMeshComponent;

/** Foot that touches the ground */
UENUM(BlueprintType)
enum class EStrikeForceFoot : uint8
{
	Left,
	Right
};

/**
 *  Footsteps, jumps, landings and slides of a character, for the player and the bots.
 *  The steps come from the animations: Footstep notifies on the legs of the third person body (bots), or the step
 *  cycle of the first person arms (the local player, whose body is not seen). The surface comes from the physical
 *  material under the foot. Never plays in the air.
 *
 *  Cadence of the local player, two values by speed, both here:
 *  - the arms cycle (Lot 10, WalkStepInterval...): the pace the first person arms play their walk and run cycles at, what
 *    is seen. The camera motion follows it too;
 *  - the step sounds (Lot 10.1, WalkSoundStepRate...): a quicker pace, of a soldier's steps, kept apart so the sound can be
 *    tuned without speeding up the arms. The arms layer counts them on its own step clock, which only runs on the ground,
 *    moving and not sliding, like the arms cycle.
 *  The bots keep the pace of their third person animations, whose feet are seen: one step at each Footstep notify.
 */
UCLASS(ClassGroup=(Audio), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UStrikeForceFootstepComponent : public UActorComponent
{
	GENERATED_BODY()

public:

	UStrikeForceFootstepComponent();

	/** Step sound per surface type of the physical materials (Concrete = SurfaceType1, Metal = 2, Wood = 3) */
	UPROPERTY(EditAnywhere, Category="Footsteps")
	TMap<TEnumAsByte<EPhysicalSurface>, TObjectPtr<USoundBase>> SurfaceSounds;

	/** Step sound of a surface without a known type */
	UPROPERTY(EditAnywhere, Category="Footsteps")
	TObjectPtr<USoundBase> DefaultSound;

	/** Push off of a jump (cloth and equipment) */
	UPROPERTY(EditAnywhere, Category="Footsteps")
	TObjectPtr<USoundBase> JumpSound;

	/** Body and equipment of a landing, on top of the surface step */
	UPROPERTY(EditAnywhere, Category="Footsteps")
	TObjectPtr<USoundBase> LandSound;

	/** Volume of a step at walking, running and sprinting speed */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float WalkVolume = 0.45f;

	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float RunVolume = 0.75f;

	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float SprintVolume = 1.0f;

	/** Ground speeds of the walk, the run and the sprint, cm/s: the volume is blended between them */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, Units="cm/s"))
	float WalkSpeed = 300.0f;

	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, Units="cm/s"))
	float RunSpeed = 600.0f;

	/** The sprint speed of the player's movement (UShooterCharacterMovementComponent::SprintSpeed): change both together */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, Units="cm/s"))
	float SprintSpeed = 875.0f;

	/** Below this ground speed, no step: idle shuffles */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, Units="cm/s"))
	float MinStepSpeed = 60.0f;

	//~ Cadence of the local player's first person arms cycle, Lot 10 (what is seen). Between the speeds, the interval is blended

	/** Time between two foot plants of the arms cycle at WalkSpeed (a slow walk). 0.77 s: 1.3 a second */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.2, ClampMax=2, Units="s"))
	float WalkStepInterval = 0.77f;

	/** Time between two foot plants of the arms cycle at RunSpeed (the normal run). 0.606 s: 1.65 a second */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.2, ClampMax=2, Units="s"))
	float RunStepInterval = 0.606f;

	/** Time between two foot plants of the arms cycle at SprintSpeed. 0.54 s: 1.85 a second */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.2, ClampMax=2, Units="s"))
	float SprintStepInterval = 0.54f;

	/** Time between two foot plants of the arms cycle at MinStepSpeed: below the walk, they get further apart */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.2, ClampMax=3, Units="s"))
	float SlowestStepInterval = 1.0f;

	//~ Cadence of the local player's step sounds, Lot 10.1, in steps a second. Between the speeds, the rate is blended

	/** Step sounds a second at WalkSpeed */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.5, ClampMax=6))
	float WalkSoundStepRate = 1.9f;

	/** Step sounds a second at RunSpeed */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.5, ClampMax=6))
	float RunSoundStepRate = 2.7f;

	/** Step sounds a second at SprintSpeed. Keep 1 / rate above MinStepGap, or steps get dropped */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.5, ClampMax=6))
	float SprintSoundStepRate = 3.8f;

	/** Step sounds a second at MinStepSpeed: below the walk, the steps get further apart */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0.5, ClampMax=6))
	float SlowestSoundStepRate = 1.3f;

	/**
	 *  Shortest time between two step sounds, whatever sends them (twice that for the same foot): a guard against a step
	 *  sent twice, and a step right after a landing. Shorter than the step intervals, so it never removes a real step
	 */
	UPROPERTY(EditAnywhere, Category="Footsteps|Cadence", meta=(ClampMin=0, ClampMax=1, Units="s"))
	float MinStepGap = 0.2f;

	//~ Slide

	/** Sound of a slide, once at its start, per surface type (it fades out with the slide). Missing: the default one */
	UPROPERTY(EditAnywhere, Category="Footsteps|Slide")
	TMap<TEnumAsByte<EPhysicalSurface>, TSoftObjectPtr<USoundBase>> SlideSounds;

	/** Slide sound of a surface without its own */
	UPROPERTY(EditAnywhere, Category="Footsteps|Slide")
	TSoftObjectPtr<USoundBase> DefaultSlideSound;

	/** Volume of the slide sound */
	UPROPERTY(EditAnywhere, Category="Footsteps|Slide", meta=(ClampMin=0, ClampMax=2))
	float SlideVolume = 0.9f;

	/** Fade out of the slide sound when the slide ends before the sound does (jump, wall) */
	UPROPERTY(EditAnywhere, Category="Footsteps|Slide", meta=(ClampMin=0, ClampMax=1, Units="s"))
	float SlideStopFadeTime = 0.15f;

	/** Volume multiplier of the local player's own steps, heard from the head */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float OwnStepsVolume = 0.8f;

	/**
	 *  Lot 21: volume multiplier of the steps of this character for the local player, set by its owner from the side it is
	 *  on: the steps of an enemy are louder than those of an ally (a step heard is an enemy coming). 1: neither
	 */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float ListenerVolume = 1.0f;

	/** Volume of the last step played, all multipliers together (tests) */
	float LastStepVolume = 0.0f;

	/** Volume of a landing from a small drop and from a high fall (by the falling speed, below and above the range) */
	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float LightLandingVolume = 0.5f;

	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, ClampMax=2))
	float HardLandingVolume = 1.2f;

	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, Units="cm/s"))
	float LightLandingSpeed = 300.0f;

	UPROPERTY(EditAnywhere, Category="Footsteps", meta=(ClampMin=0, Units="cm/s"))
	float HardLandingSpeed = 1000.0f;

	/** A step from an animation notify. Ignored for the local first person player, whose steps come from the arms */
	void HandleFootstepNotify(EStrikeForceFoot Foot, const USkeletalMeshComponent* MeshComponent);

	/** A step of the local player, from the step sound clock of the first person arms */
	void HandleFirstPersonStep(EStrikeForceFoot Foot);

	/** Time between two foot plants of the local player's arms cycle at this ground speed, 0 below MinStepSpeed */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	float GetStepInterval(float Speed) const;

	/** Foot plants per second of the local player's arms cycle at this ground speed, 0 below MinStepSpeed */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	float GetStepRate(float Speed) const;

	/** Step sounds per second of the local player at this ground speed, 0 below MinStepSpeed */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	float GetSoundStepRate(float Speed) const;

	/** Plays the slide sound of the surface under the character, once */
	void PlaySlideStart();

	/** The slide ended: its sound fades out if it is still playing */
	void StopSlideSound();

	/** Number of steps the animations asked for since the start (played or not: in the air, too slow...), for tests */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	int32 GetRequestedStepCount() const { return RequestedStepCount; }

	/** Number of steps played since the start, for tests */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	int32 GetStepCount() const { return StepCount; }

	/** Lot 21: how loud the local player hears the steps of this character (enemy, ally) */
	UFUNCTION(BlueprintCallable, Category="Footsteps")
	void SetListenerVolume(float InVolume) { ListenerVolume = FMath::Clamp(InVolume, 0.0f, 2.0f); }

	UFUNCTION(BlueprintPure, Category="Footsteps")
	float GetListenerVolume() const { return ListenerVolume; }

	/** Volume of the last step played, all multipliers together (tests) */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	float GetLastStepVolume() const { return LastStepVolume; }

	/** Surface of the last step, for tests */
	UFUNCTION(BlueprintPure, Category="Footsteps")
	TEnumAsByte<EPhysicalSurface> GetLastSurface() const { return LastSurface; }

protected:

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Plays a step of a foot: surface under it, volume from the speed */
	void PlayStep(EStrikeForceFoot Foot, float VolumeScale = 1.0f, bool bForce = false);

	/** Finds the surface under a point. Returns false if there is no ground */
	bool TraceGround(const FVector& From, FHitResult& OutHit) const;

	/** True for the player playing this character in first person on this machine */
	bool IsLocalFirstPerson() const;

	UFUNCTION()
	void HandleLanded(const FHitResult& Hit);

	UFUNCTION()
	void HandleMovementModeChanged(ACharacter* InCharacter, EMovementMode PrevMovementMode, uint8 PreviousCustomMode);

	UPROPERTY(Transient)
	TObjectPtr<ACharacter> Character;

	/** Game time of the last step of each foot: blended animations can send the same step twice */
	double LastStepTime[2] = { -10.0, -10.0 };

	/** Falling speed just before the landing, cm/s */
	float FallSpeed = 0.0f;

	/** Slide sound playing, to fade it out when the slide ends early */
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> SlideAudio;

	/** Slide sounds, loaded at the start of the game: no loading in the middle of a fight */
	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundBase>> LoadedSlideSounds;

	int32 StepCount = 0;
	int32 RequestedStepCount = 0;
	TEnumAsByte<EPhysicalSurface> LastSurface = SurfaceType_Default;
};
