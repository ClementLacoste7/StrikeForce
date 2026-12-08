// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceGameInstance.h"
#include "ShooterProgression.h"
#include "ShooterBalanceData.h"
#include "ShooterOperatorData.h"
#include "ShooterProfileSave.h"
#include "ShooterWeapon.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "StrikeForceAudioTestLibrary.h"
#include "Misc/Parse.h"
#include "StrikeForce.h"

#define LOCTEXT_NAMESPACE "StrikeForceGameInstance"

UStrikeForceGameInstance::UStrikeForceGameInstance()
{
	MainMenuLevel = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/MainMenu.MainMenu")));

	// Quarry Outpost: the main map of Strike Force (Lot 18), first of the list and selected by default. An old quarry turned
	// into a logistics outpost, built from the Quarry and Warehouse packs. Lot 18 version R3
	// (Tools/MapBuilders/build_quarry_outpost_r3.py): three lanes, timber buildings with real floors, stairs, doors and
	// windows. The Lot 15 (L_QuarryOutpost) and Lot 16 (L_QuarryOutpost_R2) versions stay in the project as backups
	FShooterMapInfo& QuarryOutpost = Maps.AddDefaulted_GetRef();
	QuarryOutpost.Id = FName("QuarryOutpost");
	QuarryOutpost.DisplayName = LOCTEXT("QuarryOutpostName", "QUARRY OUTPOST");
	QuarryOutpost.Description = LOCTEXT("QuarryOutpostDescriptionR3Short", "Version R3 (Lot 18) : gradins, usine de traitement, cour logistique.");
	QuarryOutpost.Level = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/L_QuarryOutpost_R3.L_QuarryOutpost_R3")));
	QuarryOutpost.Preview = TSoftObjectPtr<UTexture2D>(FSoftObjectPath(TEXT("/Game/UI/Menu/T_UI_Map_QuarryOutpost.T_UI_Map_QuarryOutpost")));
	QuarryOutpost.MaxBots = 11;

	// Lot 19: Quarry Outpost R4, the complete rebuild (Tools/MapBuilders/build_quarry_outpost_r4.py): a military outpost in the
	// quarry, concrete buildings with floors, T-walls, containers, sandbags. R3 stays playable next to it
	FShooterMapInfo& QuarryOutpostR4 = Maps.AddDefaulted_GetRef();
	QuarryOutpostR4.Id = FName("QuarryOutpostR4");
	QuarryOutpostR4.DisplayName = LOCTEXT("QuarryOutpostR4Name", "QUARRY OUTPOST R4");
	QuarryOutpostR4.Description = LOCTEXT("QuarryOutpostR4Description", "Avant-poste militaire dans la carrière : tours, concasseur, casernes, garages.");
	QuarryOutpostR4.Level = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/L_QuarryOutpost_R4.L_QuarryOutpost_R4")));
	QuarryOutpostR4.Preview = TSoftObjectPtr<UTexture2D>(FSoftObjectPath(TEXT("/Game/UI/Menu/T_UI_Map_QuarryOutpostR4.T_UI_Map_QuarryOutpostR4")));
	QuarryOutpostR4.MaxBots = 11;

	// Lot 22: Dockside, the second map of the game (Tools/MapBuilders/build_dockside.py): a container terminal at night
	// under the rain, built with the kit and the building helpers of Quarry Outpost R4 on a flat quay
	FShooterMapInfo& Dockside = Maps.AddDefaulted_GetRef();
	Dockside.Id = FName("Dockside");
	Dockside.DisplayName = LOCTEXT("DocksideName", "DOCKSIDE");
	Dockside.Description = LOCTEXT("DocksideDescription", "Terminal à conteneurs, de nuit sous la pluie : quai, grues, parc, bâtiments.");
	Dockside.Level = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/L_Dockside.L_Dockside")));
	Dockside.Preview = TSoftObjectPtr<UTexture2D>(FSoftObjectPath(TEXT("/Game/UI/Menu/T_UI_Map_Dockside.T_UI_Map_Dockside")));
	Dockside.MaxBots = 11;

	// Lot 24: Varnovo, the third map (Tools/MapBuilders/build_varnovo.py): a small East European town on an overcast day at
	// the end of winter, garages, a street of shops and its square, panel blocks around a courtyard
	FShooterMapInfo& Varnovo = Maps.AddDefaulted_GetRef();
	Varnovo.Id = FName("Varnovo");
	Varnovo.DisplayName = LOCTEXT("VarnovoName", "VARNOVO");
	Varnovo.Description = LOCTEXT("VarnovoDescription", "Petite ville en fin d'hiver, jour couvert : garages, rue et place, immeubles et cour.");
	Varnovo.Level = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/L_Varnovo.L_Varnovo")));
	Varnovo.Preview = TSoftObjectPtr<UTexture2D>(FSoftObjectPath(TEXT("/Game/UI/Menu/T_UI_Map_Varnovo.T_UI_Map_Varnovo")));
	Varnovo.MaxBots = 11;

	// Industrial: the first match level, kept as is. Its preview is a capture of the map without any character (Tools/Tests/lot14_map_preview.py)
	FShooterMapInfo& Industrial = Maps.AddDefaulted_GetRef();
	Industrial.Id = FName("Industrial");
	Industrial.DisplayName = LOCTEXT("IndustrialName", "INDUSTRIAL");
	Industrial.Description = LOCTEXT("IndustrialDescriptionShort", "Entrepôt et cour de chargement : combats rapprochés, axe central, passerelles.");
	Industrial.Level = TSoftObjectPtr<UWorld>(FSoftObjectPath(TEXT("/Game/Maps/Industrial.Industrial")));
	Industrial.Preview = TSoftObjectPtr<UTexture2D>(FSoftObjectPath(TEXT("/Game/UI/Menu/T_UI_Map_Industrial.T_UI_Map_Industrial")));

	// 8 player starts per team, and a frame rate to keep: 6 against 6 at most
	Industrial.MaxBots = 11;
}

UStrikeForceGameInstance* UStrikeForceGameInstance::Get(const UObject* WorldContextObject)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	return World ? Cast<UStrikeForceGameInstance>(World->GetGameInstance()) : nullptr;
}

const FShooterMapInfo* UStrikeForceGameInstance::FindMap(FName MapId) const
{
	return Maps.FindByPredicate([MapId](const FShooterMapInfo& Map) { return Map.Id == MapId; });
}

int32 UStrikeForceGameInstance::GetMaxBots(FName MapId) const
{
	const FShooterMapInfo* Map = FindMap(MapId);
	return Map ? Map->MaxBots : FShooterMatchSettings::MinBots;
}

FShooterMatchSettings UStrikeForceGameInstance::SanitizeSettings(const FShooterMatchSettings& InSettings) const
{
	FShooterMatchSettings Settings = InSettings;

	if (!FindMap(Settings.MapId) && !Maps.IsEmpty())
	{
		Settings.MapId = Maps[0].Id;
	}

	Settings.BotCount = FMath::Clamp(Settings.BotCount, FShooterMatchSettings::MinBots, FMath::Max(GetMaxBots(Settings.MapId), FShooterMatchSettings::MinBots));
	Settings.ScoreLimit = FMath::Clamp(Settings.ScoreLimit, FShooterMatchSettings::MinScoreLimit, FShooterMatchSettings::MaxScoreLimit);
	Settings.TimeLimitMinutes = FMath::Clamp(Settings.TimeLimitMinutes, FShooterMatchSettings::MinTimeLimit, FShooterMatchSettings::MaxTimeLimit);
	return Settings;
}

void UStrikeForceGameInstance::SetMatchSettings(const FShooterMatchSettings& InSettings)
{
	MatchSettings = SanitizeSettings(InSettings);
}

bool UStrikeForceGameInstance::LaunchMatch()
{
	MatchSettings = SanitizeSettings(MatchSettings);

	const FShooterMapInfo* Map = FindMap(MatchSettings.MapId);

	if (!Map || Map->Level.IsNull())
	{
		UE_LOG(LogStrikeForce, Error, TEXT("Can't launch a match: map '%s' is not playable."), *MatchSettings.MapId.ToString());
		return false;
	}

	bMatchRequested = true;

	UE_LOG(LogStrikeForce, Log, TEXT("Launching a match: map %s, mode %d, %d bots, difficulty %d, score limit %s %d, time limit %s %d min."),
		*MatchSettings.MapId.ToString(), static_cast<int32>(MatchSettings.Mode), MatchSettings.BotCount, static_cast<int32>(MatchSettings.Difficulty),
		MatchSettings.bUseScoreLimit ? TEXT("on") : TEXT("off"), MatchSettings.ScoreLimit, MatchSettings.bUseTimeLimit ? TEXT("on") : TEXT("off"), MatchSettings.TimeLimitMinutes);

	UGameplayStatics::OpenLevelBySoftObjectPtr(this, Map->Level);
	return true;
}

void UStrikeForceGameInstance::ReturnToMainMenu()
{
	bMatchRequested = false;
	UGameplayStatics::OpenLevelBySoftObjectPtr(this, MainMenuLevel);
}

FText UStrikeForceGameInstance::GetModeName(EShooterMatchMode Mode)
{
	switch (Mode)
	{
	case EShooterMatchMode::Deathmatch: return LOCTEXT("ModeDM", "MATCH À MORT");
	case EShooterMatchMode::Domination: return LOCTEXT("ModeDOM", "DOMINATION");
	default: return LOCTEXT("ModeTDM", "MATCH À MORT PAR ÉQUIPE");
	}
}

FText UStrikeForceGameInstance::GetModeDescription(EShooterMatchMode Mode)
{
	switch (Mode)
	{
	case EShooterMatchMode::Deathmatch:
		return LOCTEXT("ModeDMDescription", "Chacun pour soi. Tous les bots sont des adversaires ; le classement est individuel, aux éliminations.");
	case EShooterMatchMode::Domination:
		return LOCTEXT("ModeDOMDescription", "Deux équipes, trois drapeaux. Chaque drapeau tenu rapporte un point toutes les cinq secondes.");
	default:
		return LOCTEXT("ModeTDMDescription", "Deux équipes. Vos alliés bots combattent à vos côtés ; chaque élimination rapporte un point à l'équipe.");
	}
}

FText UStrikeForceGameInstance::GetDifficultyName(EShooterBotDifficulty Difficulty)
{
	switch (Difficulty)
	{
	case EShooterBotDifficulty::Easy: return LOCTEXT("Easy", "FACILE");
	case EShooterBotDifficulty::Hard: return LOCTEXT("Hard", "DIFFICILE");
	case EShooterBotDifficulty::Elite: return LOCTEXT("Elite", "ÉLITE");
	default: return LOCTEXT("Normal", "NORMAL");
	}
}

FText UStrikeForceGameInstance::GetDifficultyDescription(EShooterBotDifficulty Difficulty)
{
	switch (Difficulty)
	{
	case EShooterBotDifficulty::Easy: return LOCTEXT("EasyDescription", "Réactions lentes, tirs dispersés, peine à suivre une cible en mouvement.");
	case EShooterBotDifficulty::Hard: return LOCTEXT("HardDescription", "Repérage rapide, couvertures et contournements, tirs groupés vers le buste.");
	case EShooterBotDifficulty::Elite: return LOCTEXT("EliteDescription", "Le niveau maximal : réflexes vifs mais humains, flancs, pression coordonnée, changements de position constants.");
	default: return LOCTEXT("NormalDescription", "Le comportement de référence des bots.");
	}
}

TArray<FShooterClassInfo> UStrikeForceGameInstance::GetClasses() const
{
	return UShooterBalanceData::Get()->Classes;
}

FName UStrikeForceGameInstance::GetSelectedClassId() const
{
	const UShooterBalanceData* Balance = UShooterBalanceData::Get();

	if (Balance->FindClass(SelectedClassId))
	{
		return SelectedClassId;
	}

	return Balance->Classes.IsEmpty() ? NAME_None : Balance->Classes[0].Id;
}

bool UStrikeForceGameInstance::SetSelectedClass(FName ClassId)
{
	if (!UShooterBalanceData::Get()->FindClass(ClassId))
	{
		return false;
	}

	SelectedClassId = ClassId;
	UE_LOG(LogStrikeForce, Log, TEXT("Player class for the next spawn: %s."), *ClassId.ToString());
	SaveProfile();
	return true;
}

const FShooterClassInfo* UStrikeForceGameInstance::GetSelectedClassInfo() const
{
	return UShooterBalanceData::Get()->FindClass(GetSelectedClassId());
}

bool UStrikeForceGameInstance::PickBotClass(FShooterClassInfo& OutClass) const
{
	const TArray<FShooterClassInfo>& Classes = UShooterBalanceData::Get()->Classes;
	float Total = 0.0f;

	for (const FShooterClassInfo& Info : Classes)
	{
		Total += FMath::Max(Info.BotWeight, 0.0f);
	}

	if (Total <= 0.0f)
	{
		return false;
	}

	float Pick = FMath::FRand() * Total;

	for (const FShooterClassInfo& Info : Classes)
	{
		Pick -= FMath::Max(Info.BotWeight, 0.0f);

		if (Pick <= 0.0f && Info.BotWeight > 0.0f)
		{
			OutClass = Info;
			break;
		}
	}

	if (OutClass.Id.IsNone())
	{
		OutClass = Classes.Last();
	}

	// Lot 17: the bots use every weapon of their class
	const TArray<TSoftClassPtr<AShooterWeapon>> Options = UShooterBalanceData::GetPrimaryOptions(OutClass);
	if (!Options.IsEmpty())
	{
		OutClass.PrimaryWeapon = Options[FMath::RandRange(0, Options.Num() - 1)];
	}

	return true;
}

void UStrikeForceGameInstance::Init()
{
	Super::Init();
	LoadProfile();

	// Lot 24: the demo films (-DeterministicAudio): their sound follows the game time of the frames
	UStrikeForceAudioTestLibrary::InstallDeterministicAudio();
}

void UStrikeForceGameInstance::OnStart()
{
	Super::OnStart();

	FString Address;

	if (FParse::Value(FCommandLine::Get(), TEXT("SFAutoMatch="), Address) && !Address.IsEmpty())
	{
		FString Level, Options;

		if (!Address.Split(TEXT("?"), &Level, &Options))
		{
			Level = Address;
		}

		UE_LOG(LogStrikeForce, Log, TEXT("Match asked on the command line: %s"), *Address);
		UGameplayStatics::OpenLevel(this, FName(*Level), true, Options);
	}
}

FString UStrikeForceGameInstance::GetProfileSlotName()
{
	return UShooterProfileSave::SlotName;
}

void UStrikeForceGameInstance::LoadProfile()
{
	const UShooterProfileSave* Profile = UGameplayStatics::DoesSaveGameExist(UShooterProfileSave::SlotName, 0)
		? Cast<UShooterProfileSave>(UGameplayStatics::LoadGameFromSlot(UShooterProfileSave::SlotName, 0)) : nullptr;

	if (!Profile)
	{
		UE_LOG(LogStrikeForce, Log, TEXT("Profile: no save yet, defaults."));
		return;
	}

	SelectedSkinId = Profile->SkinId;
	SelectedPrimaryByClass = Profile->PrimaryByClass;

	if (UShooterBalanceData::Get()->FindClass(Profile->ClassId))
	{
		SelectedClassId = Profile->ClassId;
	}

	UE_LOG(LogStrikeForce, Log, TEXT("Profile loaded: skin %s, class %s, %d primary choices."), *SelectedSkinId.ToString(), *SelectedClassId.ToString(), SelectedPrimaryByClass.Num());
}

void UStrikeForceGameInstance::SaveProfile() const
{
	UShooterProfileSave* Profile = Cast<UShooterProfileSave>(UGameplayStatics::CreateSaveGameObject(UShooterProfileSave::StaticClass()));

	if (!Profile)
	{
		return;
	}

	// choices of the player only: never a score, a position or any state of a match
	Profile->SkinId = GetSelectedSkinId();
	Profile->ClassId = GetSelectedClassId();
	Profile->PrimaryByClass = SelectedPrimaryByClass;

	if (!UGameplayStatics::SaveGameToSlot(Profile, UShooterProfileSave::SlotName, 0))
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("Profile: could not write the save slot %s."), UShooterProfileSave::SlotName);
	}
}

TArray<TSoftClassPtr<AShooterWeapon>> UStrikeForceGameInstance::GetPrimaryOptions(FName ClassId) const
{
	const FShooterClassInfo* Info = UShooterBalanceData::Get()->FindClass(ClassId);
	return Info ? UShooterBalanceData::GetPrimaryOptions(*Info) : TArray<TSoftClassPtr<AShooterWeapon>>();
}

int32 UStrikeForceGameInstance::GetSelectedPrimaryIndex(FName ClassId) const
{
	const TArray<TSoftClassPtr<AShooterWeapon>> Options = GetPrimaryOptions(ClassId);

	if (const FSoftClassPath* Chosen = SelectedPrimaryByClass.Find(ClassId))
	{
		for (int32 Index = 0; Index < Options.Num(); ++Index)
		{
			if (Options[Index].ToSoftObjectPath() == *Chosen)
			{
				// Lot 21: a weapon chosen before its level was lost (reset progression) falls back to the first one
				const UShooterProgression* Progression = GetSubsystem<UShooterProgression>();
				return (Progression && !Progression->IsUnlocked(UShooterProgression::GetWeaponKey(Options[Index]))) ? 0 : Index;
			}
		}
	}

	return 0;
}

TSoftClassPtr<AShooterWeapon> UStrikeForceGameInstance::GetSelectedPrimary(FName ClassId) const
{
	const TArray<TSoftClassPtr<AShooterWeapon>> Options = GetPrimaryOptions(ClassId);

	if (Options.IsEmpty())
	{
		const FShooterClassInfo* Info = UShooterBalanceData::Get()->FindClass(ClassId);
		return Info ? Info->PrimaryWeapon : TSoftClassPtr<AShooterWeapon>();
	}

	return Options[FMath::Clamp(GetSelectedPrimaryIndex(ClassId), 0, Options.Num() - 1)];
}

bool UStrikeForceGameInstance::SetSelectedPrimaryIndex(FName ClassId, int32 OptionIndex)
{
	const TArray<TSoftClassPtr<AShooterWeapon>> Options = GetPrimaryOptions(ClassId);

	if (!Options.IsValidIndex(OptionIndex))
	{
		return false;
	}

	// Lot 21: the levels of the player unlock some of the weapons
	if (const UShooterProgression* Progression = GetSubsystem<UShooterProgression>())
	{
		if (!Progression->IsUnlocked(UShooterProgression::GetWeaponKey(Options[OptionIndex])))
		{
			return false;
		}
	}

	SelectedPrimaryByClass.Add(ClassId, FSoftClassPath(Options[OptionIndex].ToSoftObjectPath().ToString()));
	UE_LOG(LogStrikeForce, Log, TEXT("Primary weapon of %s: %s."), *ClassId.ToString(), *Options[OptionIndex].ToString());
	SaveProfile();
	return true;
}

FName UStrikeForceGameInstance::GetSelectedSkinId() const
{
	const UShooterOperatorData* Operators = UShooterOperatorData::Get();
	const FShooterOperatorSkin* Skin = Operators->FindSkin(SelectedSkinId);
	return (Skin && Skin->bPlayerSelectable) ? SelectedSkinId : Operators->DefaultSkin;
}

bool UStrikeForceGameInstance::SetSelectedSkin(FName SkinId)
{
	const FShooterOperatorSkin* Skin = UShooterOperatorData::Get()->FindSkin(SkinId);

	if (!Skin || !Skin->bPlayerSelectable)
	{
		return false;
	}

	SelectedSkinId = SkinId;
	UE_LOG(LogStrikeForce, Log, TEXT("Operator skin: %s."), *SkinId.ToString());
	SaveProfile();
	return true;
}

#undef LOCTEXT_NAMESPACE
