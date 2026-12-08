// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterOperatorData.h"
#include "Materials/MaterialInterface.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimInstance.h"

#define LOCTEXT_NAMESPACE "ShooterOperatorData"

const TCHAR* UShooterOperatorData::AssetPath = TEXT("/Game/Variant_Shooter/Data/DA_SF_Operators.DA_SF_Operators");

namespace ShooterOperatorDefaults
{
	const TCHAR* Ops = TEXT("/Game/Characters/Operators");

	FString Obj(const FString& Path)
	{
		FString Name;
		Path.Split(TEXT("/"), nullptr, &Name, ESearchCase::IgnoreCase, ESearchDir::FromEnd);
		return Path + TEXT(".") + Name;
	}

	TSoftClassPtr<UAnimInstance> AnimClass(const FString& Path)
	{
		FString Name;
		Path.Split(TEXT("/"), nullptr, &Name, ESearchCase::IgnoreCase, ESearchDir::FromEnd);
		return TSoftClassPtr<UAnimInstance>(FSoftObjectPath(Path + TEXT(".") + Name + TEXT("_C")));
	}

	FShooterOperatorMaterial Slot(const TCHAR* SlotName, const FString& Material)
	{
		FShooterOperatorMaterial M;
		M.Slot = FName(SlotName);
		if (!Material.IsEmpty())
		{
			M.Material = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Obj(Material)));
		}
		return M;
	}

	FShooterOperatorSkin Make(const TCHAR* Id, const FText& Name, const FText& Faction, const FText& Description, const FString& Body,
		const FString& RetargetAnim, const TCHAR* ArmsSuffix, float ArmbandScale, int32 Team, float BotWeight)
	{
		FShooterOperatorSkin Skin;
		Skin.Id = FName(Id);
		Skin.DisplayName = Name;
		Skin.Faction = Faction;
		Skin.Description = Description;
		Skin.Body = TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(Obj(Body)));
		Skin.RetargetAnimClass = AnimClass(RetargetAnim);
		Skin.FirstPersonArms.Add(TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Obj(FString::Printf(TEXT("%s/Shared/MI_SF_FPArms_%s_Body"), Ops, ArmsSuffix)))));
		Skin.FirstPersonArms.Add(TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Obj(FString::Printf(TEXT("%s/Shared/MI_SF_FPArms_%s_Torso"), Ops, ArmsSuffix)))));
		Skin.ArmbandScale = ArmbandScale;
		Skin.TeamAffinity = Team;
		Skin.BotWeight = BotWeight;
		return Skin;
	}
}

UShooterOperatorData::UShooterOperatorData()
{
	using namespace ShooterOperatorDefaults;

	const FString Rigs = FString(Ops) + TEXT("/Rigs/");
	const FString Quantum = TEXT("/Game/QuantumCharacter/Mesh/SKM_QuantumCharacter");
	const FString QMat = FString(Ops) + TEXT("/Quantum/Materials/");

	// Lot 25: the SWAT operator of Lot 11 is out, its model is of unknown origin (Docs/LICENSES_AUDIT.md, category 4)

	Skins.Add(Make(TEXT("FSB"), LOCTEXT("FSB", "OPÉRATEUR FSB"), LOCTEXT("FSBFaction", "FORCES SPÉCIALES"),
		LOCTEXT("FSBDesc", "Camouflage, gilet porte-plaques, cagoule, casque et vision nocturne."),
		FString(Ops) + TEXT("/FSB/SKM_SF_FSB"), Rigs + TEXT("ABP_SF_Retarget_FSB"), TEXT("FSB"), 1.25f, 1, 1.0f));

	// Quantum: the complete outfit of the pack, each variant with its colors and its modules (a hidden slot is a module
	// the variant doesn't wear)
	FShooterOperatorSkin Contractor = Make(TEXT("Contractor"), LOCTEXT("Contractor", "CONTRACTUEL"), LOCTEXT("ContractorFaction", "SÉCURITÉ PRIVÉE"),
		LOCTEXT("ContractorDesc", "Gilet sable, chemise roulée, casquette et holster de cuisse."),
		Quantum, Rigs + TEXT("ABP_SF_Retarget_Quantum"), TEXT("Contractor"), 1.1f, -1, 0.8f);

	// Lot 22: the patch of the back of the vest carries the name of the asset pack in large letters, read in every
	// killcam: no variant wears it
	Contractor.Materials = { Slot(TEXT("M_Patches"), FString()) };
	Skins.Add(Contractor);

	FShooterOperatorSkin Recon = Make(TEXT("Recon"), LOCTEXT("Recon", "ÉCLAIREUR OLIVE"), LOCTEXT("ReconFaction", "RECONNAISSANCE"),
		LOCTEXT("ReconDesc", "Gilet et casquette olive, chemise sombre, pantalon kaki."),
		Quantum, Rigs + TEXT("ABP_SF_Retarget_Quantum"), TEXT("Recon"), 1.1f, 0, 0.8f);
	Recon.Materials = { Slot(TEXT("M_Bulletproof"), QMat + TEXT("MI_SF_Q_Vest_Olive")), Slot(TEXT("M_Cap"), QMat + TEXT("MI_SF_Q_Cap_Olive")),
		Slot(TEXT("M_Shirt"), QMat + TEXT("MI_SF_Q_Shirt_Dark")), Slot(TEXT("M_Jeans"), QMat + TEXT("MI_SF_Q_Pants_Khaki")),
		Slot(TEXT("M_Drops"), QMat + TEXT("MI_SF_Q_Drops_Olive")), Slot(TEXT("M_Holster"), QMat + TEXT("MI_SF_Q_Holster_Olive")),
		Slot(TEXT("M_Patches"), FString()) };
	Skins.Add(Recon);

	FShooterOperatorSkin Urban = Make(TEXT("Urban"), LOCTEXT("Urban", "URBAIN"), LOCTEXT("UrbanFaction", "MILICE URBAINE"),
		LOCTEXT("UrbanDesc", "Gilet gris anthracite, chemise noire, tête nue."),
		Quantum, Rigs + TEXT("ABP_SF_Retarget_Quantum"), TEXT("Urban"), 1.1f, 1, 0.8f);
	Urban.Materials = { Slot(TEXT("M_Bulletproof"), QMat + TEXT("MI_SF_Q_Vest_Grey")), Slot(TEXT("M_Cap"), FString()),
		Slot(TEXT("M_Shirt"), QMat + TEXT("MI_SF_Q_Shirt_Black")), Slot(TEXT("M_Jeans"), QMat + TEXT("MI_SF_Q_Pants_Dark")),
		Slot(TEXT("M_Drops"), QMat + TEXT("MI_SF_Q_Drops_Grey")), Slot(TEXT("M_Holster"), QMat + TEXT("MI_SF_Q_Holster_Grey")),
		Slot(TEXT("M_Patches"), FString()) };
	Skins.Add(Urban);

	FShooterOperatorSkin Light = Make(TEXT("Light"), LOCTEXT("Light", "TENUE LÉGÈRE"), LOCTEXT("LightFaction", "APPUI MOBILE"),
		LOCTEXT("LightDesc", "Sans gilet ni poches : chemise sable, casquette, holster de cuisse."),
		Quantum, Rigs + TEXT("ABP_SF_Retarget_Quantum"), TEXT("Light"), 1.0f, -1, 0.5f);
	Light.Materials = { Slot(TEXT("M_Bulletproof"), FString()), Slot(TEXT("M_Drops"), FString()), Slot(TEXT("M_Patches"), FString()),
		Slot(TEXT("M_Shirt"), QMat + TEXT("MI_SF_Q_Shirt_Sand")) };
	Skins.Add(Light);

	TeamMarkerMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Obj(FString(Ops) + TEXT("/Shared/M_SF_TeamMarker"))));
	HiddenSlotMaterial = TSoftObjectPtr<UMaterialInterface>(FSoftObjectPath(Obj(FString(Ops) + TEXT("/Shared/M_SF_HiddenSlot"))));
}

const UShooterOperatorData* UShooterOperatorData::Get()
{
	static TWeakObjectPtr<const UShooterOperatorData> Cached;

	if (const UShooterOperatorData* Asset = Cached.Get())
	{
		return Asset;
	}

	if (const UShooterOperatorData* Asset = LoadObject<UShooterOperatorData>(nullptr, AssetPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Cached = Asset;
		return Asset;
	}

	return GetDefault<UShooterOperatorData>();
}

const FShooterOperatorSkin* UShooterOperatorData::FindSkin(FName SkinId) const
{
	return Skins.FindByPredicate([SkinId](const FShooterOperatorSkin& Skin) { return Skin.Id == SkinId; });
}

TArray<FName> UShooterOperatorData::GetSelectableSkins() const
{
	TArray<FName> Out;

	for (const FShooterOperatorSkin& Skin : Skins)
	{
		if (Skin.bPlayerSelectable)
		{
			Out.Add(Skin.Id);
		}
	}

	return Out;
}

FName UShooterOperatorData::PickBotSkin(int32 Team, const TMap<FName, int32>& InUse) const
{
	// weight of a skin: its bot weight, doubled for the team it belongs to, divided by how many bots already wear it:
	// a squad shows different outfits, each team keeps a dominant look
	float Total = 0.0f;
	TArray<float> Weights;

	for (const FShooterOperatorSkin& Skin : Skins)
	{
		float Weight = FMath::Max(Skin.BotWeight, 0.0f);

		if (Team != INDEX_NONE && Skin.TeamAffinity != INDEX_NONE)
		{
			Weight *= (Skin.TeamAffinity == Team) ? 2.0f : 0.25f;
		}

		const int32* Count = InUse.Find(Skin.Id);
		Weight /= 1.0f + (Count ? *Count : 0) * 1.5f;

		Weights.Add(Weight);
		Total += Weight;
	}

	if (Total <= 0.0f)
	{
		return NAME_None;
	}

	float Pick = FMath::FRand() * Total;

	for (int32 Index = 0; Index < Skins.Num(); ++Index)
	{
		Pick -= Weights[Index];

		if (Pick <= 0.0f && Weights[Index] > 0.0f)
		{
			return Skins[Index].Id;
		}
	}

	return Skins.Last().Id;
}

#undef LOCTEXT_NAMESPACE
