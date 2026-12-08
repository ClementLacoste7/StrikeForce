// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ShooterOperatorComponent.generated.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;

/**
 *  Lot 17: dresses a combatant (player or bot) in an operator skin of UShooterOperatorData.
 *  The mannequin mesh of the character (its "Mesh" component) keeps everything it does: Anim Blueprints, physics asset for
 *  the hit zones, attach sockets of the weapons. It is hidden (its pose is still computed every frame) and the skin mesh,
 *  attached to it, follows its pose through an IK Retargeter. Two team armbands on the upper arms keep allies and enemies
 *  easy to tell apart (team deathmatch: blue / red like the HUD, deathmatch: red, everyone is an enemy).
 *  Applied again at each spawn; the skin of the player comes from his profile, so a respawn, a class change or a replay
 *  keeps it
 */
UCLASS(ClassGroup=(StrikeForce), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UShooterOperatorComponent : public UActorComponent
{
	GENERATED_BODY()

public:

	UShooterOperatorComponent();

	/**
	 *  Puts on the skin of this identifier. Team: the marker color (INDEX_NONE: deathmatch). bLocalView: the character is
	 *  the local player's own body: the skin is only seen by the others (and in its shadow), and the first person arms
	 *  take the colors of the outfit. Returns false if the skin or its assets are missing (the mannequin stays visible)
	 */
	bool ApplySkin(FName SkinId, int32 Team, bool bLocalView);

	/** Back to the visible mannequin */
	void ClearSkin();

	UFUNCTION(BlueprintPure, Category="Operator")
	FName GetSkinId() const { return SkinId; }

	UFUNCTION(BlueprintPure, Category="Operator")
	USkeletalMeshComponent* GetSkinMesh() const { return SkinMesh; }

	/** Color of the team markers */
	static FLinearColor GetTeamColor(int32 Team);

	/** Lot 17, tests: the skin mesh is set, animated and the mannequin hidden */
	UFUNCTION(BlueprintPure, Category="Operator")
	bool IsSkinActive() const;

	/** Lot 17, tests: marker color applied */
	UFUNCTION(BlueprintPure, Category="Operator")
	FLinearColor GetMarkerColor() const { return MarkerColor; }

	/** Lot 17, menu preview: dresses a mannequin mesh that is not a character (operator screen) */
	bool ApplySkinTo(USkeletalMeshComponent* Base, FName InSkinId, int32 Team);

protected:

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> SkinMesh;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Armbands;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> MarkerMaterial;

	FName SkinId;
	FLinearColor MarkerColor = FLinearColor::White;

	/** Mannequin mesh dressed by this component and how it was set before */
	TWeakObjectPtr<USkeletalMeshComponent> DressedBase;
	bool bBaseCastShadow = true;

	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Team armbands on the mannequin's upper arms */
	void AddArmbands(USkeletalMeshComponent* Base, float Scale, int32 Team, bool bLocalView);
};
