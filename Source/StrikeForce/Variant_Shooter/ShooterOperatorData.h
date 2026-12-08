// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ShooterOperatorData.generated.h"

class USkeletalMesh;
class UMaterialInterface;
class UAnimInstance;

/** Lot 17: a material of a slot of an operator mesh. An empty material hides the slot (a module the variant doesn't wear) */
USTRUCT(BlueprintType)
struct FShooterOperatorMaterial
{
	GENERATED_BODY()

	/** Material slot name of the mesh (start of the name is enough) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	FName Slot;

	/** Material of the slot. None: the slot is hidden (invisible material) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	TSoftObjectPtr<UMaterialInterface> Material;
};

/**
 *  Lot 17: an operator skin. Every combatant (player and bots) keeps the UE5 mannequin as its animated body: its Anim
 *  Blueprints, its physics asset (the hit zones of the shots: head, body, limbs) and its capsule are unchanged. The mannequin is
 *  hidden and the skin mesh, attached to it, copies its pose every frame through an IK Retargeter (the Anim Blueprint
 *  RetargetAnimClass: one RetargetPoseFromMesh node). The look never changes the gameplay
 */
USTRUCT(BlueprintType)
struct FShooterOperatorSkin
{
	GENERATED_BODY()

	/** Identifier kept in the profile save */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	FName Id;

	/** Name on the operator screen */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	FText DisplayName;

	/** Unit or origin in one line (SWAT, FSB, PMC...) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	FText Faction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	FText Description;

	/** Skin mesh, on its own skeleton */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	TSoftObjectPtr<USkeletalMesh> Body;

	/** Anim Blueprint of the skin skeleton that retargets the pose of the mannequin (its attach parent) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	TSoftClassPtr<UAnimInstance> RetargetAnimClass;

	/** Materials of slots of the body (colors of a variant, modules hidden) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	TArray<FShooterOperatorMaterial> Materials;

	/** Place of the skin on the mannequin mesh component (same place as the mannequin by default) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	FTransform BodyOffset;

	/** Materials of the first person arms (slots of the mannequin: 0 legs and arms, 1 torso): sleeves and gloves of the outfit */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	TArray<TSoftObjectPtr<UMaterialInterface>> FirstPersonArms;

	/** Thickness of the team armbands, to fit the sleeves of this outfit (1: the mannequin's arm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator", meta = (ClampMin = 0.5, ClampMax = 3))
	float ArmbandScale = 1.0f;

	/** The player can choose it in the main menu */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator")
	bool bPlayerSelectable = true;

	/** Team whose bots wear it most (-1: both). Deathmatch: every skin for everyone */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator", meta = (ClampMin = -1, ClampMax = 1))
	int32 TeamAffinity = -1;

	/** Share of the bots wearing it (0: never a bot) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operator", meta = (ClampMin = 0))
	float BotWeight = 1.0f;
};

/**
 *  Lot 17: the operator skins of Strike Force (asset /Game/Variant_Shooter/Data/DA_SF_Operators): SWAT and FSB (their own
 *  Mixamo skeletons, retargeted), Quantum variants (UE5 skeleton with correctives, retargeted the same way, outfits made of
 *  the modules of the pack). Defaults below; without the asset the game uses them
 */
UCLASS(BlueprintType)
class STRIKEFORCE_API UShooterOperatorData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:

	UShooterOperatorData();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operators")
	TArray<FShooterOperatorSkin> Skins;

	/** Skin of the player before any choice */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operators")
	FName DefaultSkin = FName("Recon");

	/** Material of the team armbands (BaseColor and Emissive from the vector parameter Color) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operators")
	TSoftObjectPtr<UMaterialInterface> TeamMarkerMaterial;

	/** Material of the hidden module slots */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Operators")
	TSoftObjectPtr<UMaterialInterface> HiddenSlotMaterial;

	/** The operators in use: the asset, or the defaults of this class without it */
	static const UShooterOperatorData* Get();

	/** Skin of an identifier, nullptr if unknown */
	const FShooterOperatorSkin* FindSkin(FName SkinId) const;

	/** Skins the player can choose, in order */
	TArray<FName> GetSelectableSkins() const;

	/** A skin for a bot of this team (-1: deathmatch), by weight, preferring the team's skins and the least worn ones */
	FName PickBotSkin(int32 Team, const TMap<FName, int32>& InUse) const;

	static const TCHAR* AssetPath;
};
