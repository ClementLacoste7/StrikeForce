// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "ShooterTPTraversalAnimInstance.generated.h"

class UAnimSequence;
struct FAnimNode_LinkedInputPose;

/** Inputs of the third person traversal layer, copied on the game thread */
USTRUCT()
struct FShooterTPTraversalInputs
{
	GENERATED_BODY()

	/** Crouched (player crouch, bot behind a low cover, slide) */
	bool bCrouched = false;

	/** Speed along the facing (forward) and across it (right), cm/s */
	float ForwardSpeed = 0.0f;
	float RightSpeed = 0.0f;

	/** Vault, mantle or climb animation, its time and weight */
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> TraversalAnimation;
	float TraversalTime = 0.0f;
	float TraversalWeight = 0.0f;

	/** Lot 18: the two last hits: zone (0 body, 1 head, 2 limb), side of a limb (-1 left, 1 right), leg or arm,
	 *  direction of the shot in the space of the mesh component, weight now (envelope x strength) */
	uint8 HitZone[2] = { 0, 0 };
	float HitSide[2] = { 0.0f, 0.0f };
	bool bHitLeg[2] = { false, false };
	FVector HitDirection[2] = { FVector::ForwardVector, FVector::ForwardVector };
	float HitWeight[2] = { 0.0f, 0.0f };

	/** Lot 22: on the ground (the armed strafe is for the feet on the ground only) */
	bool bOnGround = true;

	/** Lot 22: pitch of the aim, degrees (up is positive): put back on the spine of the armed strafe */
	float AimPitch = 0.0f;

	/** Lot 22: the armed strafe is drawn (sf.Bots.ArmedStrafe) */
	bool bStrafeAllowed = true;

	/** Lot 22: the weapon in hand: share of its reload done (negative: no reload), seconds since its last shot */
	float ReloadProgress = -1.0f;
	float SinceShot = 100.0f;

	/** Lot 22: the fall of a combatant that was just eliminated: its animation and the seconds since the death (negative: alive) */
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> DeathAnimation;
	float DeathTime = -1.0f;
};

/** Animation thread side: blends the crouch and traversal animations over the pose of the third person Anim Blueprint */
struct FShooterTPTraversalProxy : public FAnimInstanceProxy
{
	FShooterTPTraversalProxy() = default;
	explicit FShooterTPTraversalProxy(UAnimInstance* InAnimInstance) : FAnimInstanceProxy(InAnimInstance) {}

	FAnimNode_LinkedInputPose* InputPose = nullptr;
	FShooterTPTraversalInputs Inputs;

	UAnimSequence* CrouchPose = nullptr;
	UAnimSequence* CrouchWalk[4] = { nullptr, nullptr, nullptr, nullptr };

	/** Lot 22: armed walk and jog in eight directions (forward, forward right, right, ... clockwise seen from above) */
	UAnimSequence* Walk[8] = { nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr };
	UAnimSequence* Jog[8] = { nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr };
	UAnimSequence* Reload = nullptr;

	float CrouchAlpha = 0.0f;
	float WalkPhase = 0.0f;

	/** Lot 22: time in the armed walk and in the armed jog, weight of the strafe, smoothed */
	float WalkTime = 0.0f;
	float JogTime = 0.0f;
	float StrafeAlpha = 0.0f;

	/** Lot 22: direction of the movement (degrees, clockwise from the facing) and its speed, kept while the strafe fades */
	float StrafeAngle = 0.0f;
	float StrafeSpeed = 0.0f;

	/** Lot 22: the rifle held at the shoulder, standing still: the arms of the armed strafe and the line its weapon keeps */
	UAnimSequence* IdleAim = nullptr;

	/** Lower body bones by compact pose index, for the bone container of MaskSerial */
	TArray<bool> LowerBodyMask;

	/** Lot 22: the arms (clavicles and what hangs from them) */
	TArray<bool> ArmMask;
	uint16 MaskSerial = 0;

	virtual void Initialize(UAnimInstance* InAnimInstance) override;
	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual void Update(float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	/** Pose of a sequence at a time, on the bones of the output */
	void Sample(const UAnimSequence* Sequence, float Time, bool bLooping, FPoseContext& Output, FCompactPose& OutPose) const;

	/** Masks of the bone container of the output (it changes with the LOD) */
	void UpdateMasks(FPoseContext& Output);

	/** Lot 22: yaw and elevation of the line from the right hand to the left one of a pose, degrees, in the space of the
	 *  component. False without the two hands */
	bool WeaponLine(const FCompactPose& Pose, float& OutYaw, float& OutElevation) const;

	/** Lot 22: the body of an armed combatant that moves another way than it faces (strafe, backpedal) */
	void ApplyStrafe(FPoseContext& Output);

	/** Lot 22: the arms during a reload, the kick of a shot */
	void ApplyWeaponHandling(FPoseContext& Output) const;

	/** Lot 18: bends the bones of a hit away from the shot (procedural, additive on the final pose) */
	void ApplyHitReactions(FPoseContext& Output) const;
};

/**
 *  Lot 17: third person layer of the traversal and the crouch, from the animations of Advanced Locomotion System V4
 *  (retargeted to the UE5 mannequin): crouched pose and crouched walk in four directions on the lower body, mantle 1 m / 2 m
 *  on the whole body during a vault, a mantle or a climb. Set as the post process instance of the mannequin mesh of every
 *  combatant (the Anim Blueprints of the weapons, ABP_TP_Rifle / ABP_TP_Pistol, have no slot for montages): the layer goes
 *  after them and changes nothing when there is nothing to show. The skin of the combatant follows this pose.
 *  The Anim Blueprint ABP_SF_TP_Traversal is made from this class (Input Pose -> Output Pose)
 *  Lot 18: also draws the hit reactions (UShooterHitReactionComponent) on top of everything, for 0.3 s after a hit.
 *  Lot 22: what the Anim Blueprint of the weapon does not show. Who moves sideways or backward while facing its target
 *  takes the armed walk and jog in eight directions on the whole body (weapon at the shoulder, aimed where the body
 *  faces), the pitch of its aim put back on the spine; the arms during a reload (the magazine change is seen), the kick
 *  of each shot, and the first third of a second of the fall of a combatant that was eliminated, before the physics
 *  take the body over. sf.Bots.ArmedStrafe 0 switches the strafe off (comparison captures).
 */
UCLASS(transient, Blueprintable)
class STRIKEFORCE_API UShooterTPTraversalAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

	friend struct FShooterTPTraversalProxy;

public:

	/** Lot 22, tests: weight of the armed strafe asked for now (0 when the combatant moves the way it faces) */
	UFUNCTION(BlueprintPure, Category="Animation|Test")
	float GetStrafeWeight() const;

	/** Lot 22, tests: weight of the reload on the arms now */
	UFUNCTION(BlueprintPure, Category="Animation|Test")
	float GetReloadWeight() const;

	/** Lot 22, tests: kick of the last shot now, 0 to 1 */
	UFUNCTION(BlueprintPure, Category="Animation|Test")
	float GetShotKick() const;

	/** Lot 22, tests: true while the fall of an eliminated combatant is drawn */
	UFUNCTION(BlueprintPure, Category="Animation|Test")
	bool IsPlayingDeath() const { return Inputs.DeathTime >= 0.0f && Inputs.DeathAnimation != nullptr; }

	/** Lot 22, tests: number of the animations of the layer that were found (crouch 5, walk 8, jog 8, reload 1, aim 1, falls 6) */
	UFUNCTION(BlueprintPure, Category="Animation|Test")
	int32 GetLoadedAnimationCount() const;

protected:

	UPROPERTY(Transient)
	FShooterTPTraversalInputs Inputs;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> CrouchPose;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> CrouchWalk;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> Walk;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> Jog;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Reload;

	/** Lot 22: the rifle held at the shoulder, standing still */
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> IdleAim;

	/** Falls: three from the front, one from behind, from the left, from the right */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> Deaths;

	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
};
