// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceContentCheck.h"
#include "StrikeForce.h"
#include "Misc/PackageName.h"

namespace StrikeForceContentCheck
{
	struct FPack
	{
		/** Name shown in the log, as in the list of packs of README.md */
		const TCHAR* Name;

		/** Folder of the project the pack is expected in */
		const TCHAR* Folder;

		/** One package of the pack the game uses */
		const TCHAR* Sample;
	};

	static const FPack Packs[] =
	{
		{ TEXT("Epic First Person template (characters, input, shooter Blueprints)"), TEXT("/Game/Characters/Mannequins, /Game/Input, /Game/Variant_Shooter"), TEXT("/Game/Variant_Shooter/Blueprints/BP_ShooterCharacter") },
		{ TEXT("Quixel Megascans, Warehouse collection and surfaces"), TEXT("/Game/Environment/Warehouse, /Game/Environment/MegaScan"), TEXT("/Game/Environment/Warehouse/Materials/M_WH_Surface") },
		{ TEXT("Quarry Environment (FreshCan, Fab)"), TEXT("/Game/Environment/Quarry"), TEXT("/Game/Environment/Quarry/Meshes/SM_Base_Quarry") },
		{ TEXT("Animated German SMG FPS Gun Pack (Ironbelly Studios, Fab)"), TEXT("/Game/Weapons/SMG"), TEXT("/Game/Weapons/SMG/Pack/FirstPersonArms/zShared/SkeletalMeshes/SK_Arms") },
		{ TEXT("SR-S96 sniper rifle (StormBringer, Fab)"), TEXT("/Game/Weapons/SR96"), TEXT("/Game/Weapons/SR96/Pack/Props/FPS_Hands/SK_FPS_Hands") },
		{ TEXT("Quantum Modular Character Free Sample (Quantum Assets, Fab)"), TEXT("/Game/QuantumCharacter"), TEXT("/Game/QuantumCharacter/Mesh/Modules/SKM_Arms") },
		{ TEXT("FSB Operator (Fab)"), TEXT("/Game/Characters/Operators/FSB"), TEXT("/Game/Characters/Operators/FSB/SKM_SF_FSB") },
		{ TEXT("Advanced Locomotion System V4 animations (Caleb Longmire, Fab)"), TEXT("/Game/AdvancedLocomotionV4, /Game/Characters/Traversal"), TEXT("/Game/Characters/Traversal/A_SF_Crouch_Pose") },
		{ TEXT("GDC Game Audio Bundle (Sonniss)"), TEXT("/Game/Audio/*/Waves/SW_SON_*"), TEXT("/Game/Audio/Ambience/Waves/SW_SON_Amb_DieselIdle") },
	};
}

void UStrikeForceContentCheck::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	const TArray<FString> Missing = GetMissingPacks();

	if (Missing.Num() == 0)
	{
		UE_LOG(LogStrikeForce, Log, TEXT("Content check: the %d third-party packs are in the project."), GetPackCount());
		return;
	}

	// one warning, readable on its own: what is missing, what it does to the game, where to get it
	FString Lines;

	for (const FString& Pack : Missing)
	{
		Lines += TEXT("\n    - ") + Pack;
	}

	UE_LOG(LogStrikeForce, Warning, TEXT("Content check: %d of the %d third-party packs are not in this project (the public repository does not carry them):%s\n")
		TEXT("  The project opens and runs without them: the engine draws its default material in place of a missing one, a missing mesh is not drawn, a missing sound is silent.\n")
		TEXT("  The main menu, its music and the credits only use content of the repository. To get the full game, add the packs listed in README.md, section \"Build it yourself\"."),
		Missing.Num(), GetPackCount(), *Lines);
}

TArray<FString> UStrikeForceContentCheck::GetMissingPacks()
{
	TArray<FString> Missing;

	for (const StrikeForceContentCheck::FPack& Pack : StrikeForceContentCheck::Packs)
	{
		if (!FPackageName::DoesPackageExist(Pack.Sample))
		{
			Missing.Add(FString::Printf(TEXT("%s, expected in %s"), Pack.Name, Pack.Folder));
		}
	}

	return Missing;
}

int32 UStrikeForceContentCheck::GetPackCount()
{
	return UE_ARRAY_COUNT(StrikeForceContentCheck::Packs);
}
