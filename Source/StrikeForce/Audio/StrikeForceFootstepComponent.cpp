// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceFootstepComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Components/AudioComponent.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace StrikeForceFootsteps
{
	/** Depth of the ground trace below the bottom of the capsule */
	constexpr float TraceDepth = 60.0f;

	/** Rising speed that makes a fall a jump, cm/s */
	constexpr float JumpSpeed = 100.0f;

	const FName FootBones[] = { FName("foot_l"), FName("foot_r") };
}

UStrikeForceFootstepComponent::UStrikeForceFootstepComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	static ConstructorHelpers::FObjectFinder<USoundBase> ConcreteStep(TEXT("/Game/Audio/Footsteps/SCUE_Step_Concrete.SCUE_Step_Concrete"));
	static ConstructorHelpers::FObjectFinder<USoundBase> MetalStep(TEXT("/Game/Audio/Footsteps/SCUE_Step_Metal.SCUE_Step_Metal"));
	static ConstructorHelpers::FObjectFinder<USoundBase> WoodStep(TEXT("/Game/Audio/Footsteps/SCUE_Step_Wood.SCUE_Step_Wood"));
	static ConstructorHelpers::FObjectFinder<USoundBase> DirtStep(TEXT("/Game/Audio/Footsteps/SCUE_Step_Dirt.SCUE_Step_Dirt"));
	static ConstructorHelpers::FObjectFinder<USoundBase> Jump(TEXT("/Game/Audio/Footsteps/SCUE_Jump.SCUE_Jump"));
	static ConstructorHelpers::FObjectFinder<USoundBase> Land(TEXT("/Game/Audio/Footsteps/SCUE_Land.SCUE_Land"));

	// surface types of the physical materials of Strike Force (Tools/AssetSetup/setup_weapon_feel_assets.py)
	SurfaceSounds.Add(SurfaceType1, ConcreteStep.Object);
	SurfaceSounds.Add(SurfaceType2, MetalStep.Object);
	SurfaceSounds.Add(SurfaceType3, WoodStep.Object);

	// Lot 21: the dirt ground of the quarry (SurfaceType4): gravel under the boot (Tools/AssetSetup/setup_lot21_audio.py)
	SurfaceSounds.Add(SurfaceType4, DirtStep.Object);
	DefaultSound = ConcreteStep.Object;
	JumpSound = Jump.Object;
	LandSound = Land.Object;

	// slide sounds, Lot 10 (Tools/AssetSetup/setup_audio_sounds.py). Soft references: loaded when the game starts
	SlideSounds.Add(SurfaceType1, TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Footsteps/SCUE_Slide_Concrete.SCUE_Slide_Concrete"))));
	SlideSounds.Add(SurfaceType2, TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Footsteps/SCUE_Slide_Metal.SCUE_Slide_Metal"))));
	DefaultSlideSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Footsteps/SCUE_Slide_Concrete.SCUE_Slide_Concrete")));
}

float UStrikeForceFootstepComponent::GetStepInterval(float Speed) const
{
	if (Speed < MinStepSpeed)
	{
		return 0.0f;
	}

	if (Speed <= WalkSpeed)
	{
		return FMath::GetMappedRangeValueClamped(FVector2f(MinStepSpeed, WalkSpeed), FVector2f(SlowestStepInterval, WalkStepInterval), Speed);
	}

	if (Speed <= RunSpeed)
	{
		return FMath::GetMappedRangeValueClamped(FVector2f(WalkSpeed, RunSpeed), FVector2f(WalkStepInterval, RunStepInterval), Speed);
	}

	return FMath::GetMappedRangeValueClamped(FVector2f(RunSpeed, SprintSpeed), FVector2f(RunStepInterval, SprintStepInterval), Speed);
}

float UStrikeForceFootstepComponent::GetStepRate(float Speed) const
{
	const float Interval = GetStepInterval(Speed);
	return Interval > 0.0f ? 1.0f / Interval : 0.0f;
}

float UStrikeForceFootstepComponent::GetSoundStepRate(float Speed) const
{
	if (Speed < MinStepSpeed)
	{
		return 0.0f;
	}

	if (Speed <= WalkSpeed)
	{
		return FMath::GetMappedRangeValueClamped(FVector2f(MinStepSpeed, WalkSpeed), FVector2f(SlowestSoundStepRate, WalkSoundStepRate), Speed);
	}

	if (Speed <= RunSpeed)
	{
		return FMath::GetMappedRangeValueClamped(FVector2f(WalkSpeed, RunSpeed), FVector2f(WalkSoundStepRate, RunSoundStepRate), Speed);
	}

	return FMath::GetMappedRangeValueClamped(FVector2f(RunSpeed, SprintSpeed), FVector2f(RunSoundStepRate, SprintSoundStepRate), Speed);
}

void UStrikeForceFootstepComponent::BeginPlay()
{
	Super::BeginPlay();

	Character = Cast<ACharacter>(GetOwner());

	if (Character)
	{
		Character->LandedDelegate.AddDynamic(this, &UStrikeForceFootstepComponent::HandleLanded);
		Character->MovementModeChangedDelegate.AddDynamic(this, &UStrikeForceFootstepComponent::HandleMovementModeChanged);
	}

	// slide sounds of the characters that can slide (a crouch capable movement, the player's)
	const UCharacterMovementComponent* Movement = Character ? Character->GetCharacterMovement() : nullptr;

	if (Movement && Movement->CanEverCrouch())
	{
		for (const TPair<TEnumAsByte<EPhysicalSurface>, TSoftObjectPtr<USoundBase>>& Pair : SlideSounds)
		{
			if (USoundBase* Sound = Pair.Value.LoadSynchronous())
			{
				LoadedSlideSounds.AddUnique(Sound);
			}
		}

		if (USoundBase* Sound = DefaultSlideSound.LoadSynchronous())
		{
			LoadedSlideSounds.AddUnique(Sound);
		}
	}
}

void UStrikeForceFootstepComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (Character)
	{
		Character->LandedDelegate.RemoveDynamic(this, &UStrikeForceFootstepComponent::HandleLanded);
		Character->MovementModeChangedDelegate.RemoveDynamic(this, &UStrikeForceFootstepComponent::HandleMovementModeChanged);
	}

	Super::EndPlay(EndPlayReason);
}

bool UStrikeForceFootstepComponent::IsLocalFirstPerson() const
{
	return Character && Character->IsLocallyControlled() && Character->IsPlayerControlled();
}

void UStrikeForceFootstepComponent::HandleFootstepNotify(EStrikeForceFoot Foot, const USkeletalMeshComponent* MeshComponent)
{
	// the local player's body isn't seen: its steps follow the first person arms. Two sources would double each step
	if (IsLocalFirstPerson())
	{
		return;
	}

	++RequestedStepCount;
	PlayStep(Foot);
}

void UStrikeForceFootstepComponent::HandleFirstPersonStep(EStrikeForceFoot Foot)
{
	if (IsLocalFirstPerson())
	{
		++RequestedStepCount;
		PlayStep(Foot);
	}
}

bool UStrikeForceFootstepComponent::TraceGround(const FVector& From, FHitResult& OutHit) const
{
	const float HalfHeight = Character->GetCapsuleComponent() ? Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.0f;
	const FVector Start(From.X, From.Y, Character->GetActorLocation().Z);
	const FVector End = Start - FVector(0.0f, 0.0f, HalfHeight + StrikeForceFootsteps::TraceDepth);

	FCollisionQueryParams Params(SCENE_QUERY_STAT(StrikeForceFootstep), false, Character);
	Params.bReturnPhysicalMaterial = true;

	// by object type: some floors of the map don't block the visibility channel
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);

	return GetWorld()->LineTraceSingleByObjectType(OutHit, Start, End, Objects, Params);
}

void UStrikeForceFootstepComponent::PlayStep(EStrikeForceFoot Foot, float VolumeScale, bool bForce)
{
	const UCharacterMovementComponent* Movement = Character ? Character->GetCharacterMovement() : nullptr;

	if (!Movement)
	{
		return;
	}

	const float Speed = static_cast<float>(Character->GetVelocity().Size2D());

	// in the air or standing: no step
	if (!bForce && (!Movement->IsMovingOnGround() || Speed < MinStepSpeed))
	{
		return;
	}

	const int32 FootIndex = static_cast<int32>(Foot);
	const double Now = GetWorld()->GetTimeSeconds();

	if (!bForce && (Now - LastStepTime[FootIndex] < MinStepGap * 2.0 || Now - FMath::Max(LastStepTime[0], LastStepTime[1]) < MinStepGap))
	{
		return;
	}

	LastStepTime[FootIndex] = Now;

	// the foot of the body when there is one, else under the character
	FVector FootLocation = Character->GetActorLocation();

	if (const USkeletalMeshComponent* Body = Character->GetMesh(); Body && Body->DoesSocketExist(StrikeForceFootsteps::FootBones[FootIndex]))
	{
		FootLocation = Body->GetSocketLocation(StrikeForceFootsteps::FootBones[FootIndex]);
	}

	FHitResult Hit;

	if (!TraceGround(FootLocation, Hit))
	{
		return;
	}

	const EPhysicalSurface Surface = UPhysicalMaterial::DetermineSurfaceType(Hit.PhysMaterial.Get());
	const TObjectPtr<USoundBase>* Found = SurfaceSounds.Find(Surface);
	USoundBase* Sound = (Found && *Found) ? Found->Get() : DefaultSound.Get();

	// heavier as the speed grows: walk, run, sprint
	float Volume = (Speed <= RunSpeed)
		? FMath::GetMappedRangeValueClamped(FVector2f(WalkSpeed, RunSpeed), FVector2f(WalkVolume, RunVolume), Speed)
		: FMath::GetMappedRangeValueClamped(FVector2f(RunSpeed, SprintSpeed), FVector2f(RunVolume, SprintVolume), Speed);

	Volume *= VolumeScale * (IsLocalFirstPerson() ? OwnStepsVolume : ListenerVolume);
	LastStepVolume = Volume;

	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Hit.ImpactPoint, Volume);
	}

	++StepCount;
	LastSurface = Surface;
}

void UStrikeForceFootstepComponent::PlaySlideStart()
{
	if (!Character)
	{
		return;
	}

	StopSlideSound();

	FHitResult Ground;

	if (!TraceGround(Character->GetActorLocation(), Ground))
	{
		return;
	}

	const EPhysicalSurface Surface = UPhysicalMaterial::DetermineSurfaceType(Ground.PhysMaterial.Get());
	const TSoftObjectPtr<USoundBase>* Found = SlideSounds.Find(Surface);
	const TSoftObjectPtr<USoundBase>& SoftSound = (Found && !Found->IsNull()) ? *Found : DefaultSlideSound;

	// loaded at the start of the game (BeginPlay)
	if (USoundBase* Sound = SoftSound.Get())
	{
		const float Own = IsLocalFirstPerson() ? OwnStepsVolume : 1.0f;

		// follows the character, so it can be faded out if the slide ends before the sound
		SlideAudio = UGameplayStatics::SpawnSoundAttached(Sound, Character->GetRootComponent(), NAME_None, FVector(0.0f, 0.0f, -40.0f),
			EAttachLocation::KeepRelativeOffset, true, SlideVolume * Own);
	}

	LastSurface = Surface;
}

void UStrikeForceFootstepComponent::StopSlideSound()
{
	if (IsValid(SlideAudio) && SlideAudio->IsPlaying())
	{
		SlideAudio->FadeOut(SlideStopFadeTime, 0.0f);
	}

	SlideAudio = nullptr;
}

void UStrikeForceFootstepComponent::HandleMovementModeChanged(ACharacter* InCharacter, EMovementMode PrevMovementMode, uint8 PreviousCustomMode)
{
	const UCharacterMovementComponent* Movement = Character ? Character->GetCharacterMovement() : nullptr;

	if (!Movement)
	{
		return;
	}

	// leaving the ground upward: a jump. Walking off a ledge makes no sound
	if (PrevMovementMode == MOVE_Walking && Movement->IsFalling() && Character->GetVelocity().Z > StrikeForceFootsteps::JumpSpeed)
	{
		if (JumpSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, JumpSound, Character->GetActorLocation(), IsLocalFirstPerson() ? OwnStepsVolume : 1.0f);
		}

		// the push off foot, unless a step just played: that step was the push off. Two steps a few hundredths of a
		// second apart would sound like a stumble (Lot 10.1: more likely with the quicker step sounds)
		if (GetWorld()->GetTimeSeconds() - FMath::Max(LastStepTime[0], LastStepTime[1]) >= MinStepGap)
		{
			PlayStep(EStrikeForceFoot::Left, 0.8f, true);
		}
	}
}

void UStrikeForceFootstepComponent::HandleLanded(const FHitResult& Hit)
{
	if (!Character)
	{
		return;
	}

	// the velocity is still the falling one when the character lands
	const float Speed = static_cast<float>(-Character->GetVelocity().Z);
	const float Volume = FMath::GetMappedRangeValueClamped(FVector2f(LightLandingSpeed, HardLandingSpeed), FVector2f(LightLandingVolume, HardLandingVolume), Speed);
	const float Own = IsLocalFirstPerson() ? OwnStepsVolume : 1.0f;

	// the movement sweep doesn't return physical materials: look at the ground again
	FHitResult Ground;

	if (!TraceGround(Character->GetActorLocation(), Ground))
	{
		Ground = Hit;
	}

	if (LandSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, LandSound, Ground.ImpactPoint, Volume * Own);
	}

	// both feet on the surface
	const EPhysicalSurface Surface = UPhysicalMaterial::DetermineSurfaceType(Ground.PhysMaterial.Get());
	const TObjectPtr<USoundBase>* Found = SurfaceSounds.Find(Surface);

	if (USoundBase* Sound = (Found && *Found) ? Found->Get() : DefaultSound.Get())
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Ground.ImpactPoint, Volume * Own);
	}

	LastStepTime[0] = LastStepTime[1] = GetWorld()->GetTimeSeconds();
	LastSurface = Surface;
}
