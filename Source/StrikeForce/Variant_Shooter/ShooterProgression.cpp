// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterProgression.h"
#include "ShooterWeapon.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "StrikeForce.h"

#define LOCTEXT_NAMESPACE "ShooterProgression"

const FName UShooterProgression::Grip(TEXT("Grip"));
const FName UShooterProgression::Suppressor(TEXT("Suppressor"));
const FName UShooterProgression::Sight(TEXT("Sight"));

UShooterProgression* UShooterProgression::Get(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;

	return GameInstance ? GameInstance->GetSubsystem<UShooterProgression>() : nullptr;
}

void UShooterProgression::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Load();
}

FString UShooterProgression::GetSaveSlotName()
{
	return TEXT("SF_Progress");
}

void UShooterProgression::Load()
{
	TotalXP = Matches = Wins = Eliminations = 0;
	RemovedAttachments.Reset();

	if (!UGameplayStatics::DoesSaveGameExist(GetSaveSlotName(), 0))
	{
		return;
	}

	if (const UShooterProgressSave* SaveGame = Cast<UShooterProgressSave>(UGameplayStatics::LoadGameFromSlot(GetSaveSlotName(), 0)))
	{
		TotalXP = FMath::Clamp(SaveGame->TotalXP, 0, GetXPForLevel(MaxLevel));
		Matches = FMath::Max(SaveGame->Matches, 0);
		Wins = FMath::Max(SaveGame->Wins, 0);
		Eliminations = FMath::Max(SaveGame->Eliminations, 0);
		RemovedAttachments = SaveGame->RemovedAttachments;
	}
}

void UShooterProgression::Save() const
{
	UShooterProgressSave* SaveGame = Cast<UShooterProgressSave>(UGameplayStatics::CreateSaveGameObject(UShooterProgressSave::StaticClass()));

	if (!SaveGame)
	{
		return;
	}

	SaveGame->TotalXP = TotalXP;
	SaveGame->Matches = Matches;
	SaveGame->Wins = Wins;
	SaveGame->Eliminations = Eliminations;
	SaveGame->RemovedAttachments = RemovedAttachments;

	if (!UGameplayStatics::SaveGameToSlot(SaveGame, GetSaveSlotName(), 0))
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("The progression could not be saved to the slot '%s'."), *GetSaveSlotName());
	}
}

int32 UShooterProgression::GetXPForLevel(int32 Level)
{
	const int32 Clamped = FMath::Clamp(Level, 1, MaxLevel);
	return 250 * (Clamped - 1) * Clamped;
}

int32 UShooterProgression::GetLevelForXP(int32 XP)
{
	int32 Level = 1;

	while (Level < MaxLevel && XP >= GetXPForLevel(Level + 1))
	{
		++Level;
	}

	return Level;
}

float UShooterProgression::GetLevelProgress(int32 XP)
{
	const int32 Level = GetLevelForXP(XP);

	if (Level >= MaxLevel)
	{
		return 1.0f;
	}

	const int32 From = GetXPForLevel(Level);
	const int32 To = GetXPForLevel(Level + 1);

	return FMath::Clamp(static_cast<float>(XP - From) / static_cast<float>(FMath::Max(To - From, 1)), 0.0f, 1.0f);
}

const TArray<FShooterUnlock>& UShooterProgression::GetUnlocks()
{
	static TArray<FShooterUnlock> Unlocks;

	if (Unlocks.IsEmpty())
	{
		auto Add = [](const TCHAR* Id, const FText& Name, int32 Level, bool bWeapon)
		{
			FShooterUnlock& Unlock = Unlocks.AddDefaulted_GetRef();
			Unlock.Id = FName(Id);
			Unlock.Name = Name;
			Unlock.Level = Level;
			Unlock.bWeapon = bWeapon;
		};

		// Lot 25: the pump shotgun (Scout) and the light machine gun (Assault) take the levels of the AK47 and the AKS,
		// out of the roster
		Add(TEXT("Grip"), LOCTEXT("UnlockGrip", "POIGNÉE"), 2, false);
		Add(TEXT("Shotgun"), LOCTEXT("UnlockShotgun", "PA-12"), 3, true);
		Add(TEXT("Suppressor"), LOCTEXT("UnlockSuppressor", "SILENCIEUX"), 4, false);
		Add(TEXT("LMG"), LOCTEXT("UnlockLMG", "MLR-46"), 5, true);
		Add(TEXT("Sight"), LOCTEXT("UnlockSight", "VISEUR REFLEX"), 6, false);
	}

	return Unlocks;
}

int32 UShooterProgression::GetUnlockLevel(FName Id)
{
	for (const FShooterUnlock& Unlock : GetUnlocks())
	{
		if (Unlock.Id == Id)
		{
			return Unlock.Level;
		}
	}

	return 1;
}

FName UShooterProgression::GetWeaponKey(const UClass* WeaponClass)
{
	if (!WeaponClass)
	{
		return NAME_None;
	}

	FString Name = WeaponClass->GetName();
	Name.RemoveFromStart(TEXT("BP_ShooterWeapon_"));
	Name.RemoveFromEnd(TEXT("_C"));

	return FName(*Name);
}

FName UShooterProgression::GetWeaponKey(const TSoftClassPtr<AShooterWeapon>& WeaponClass)
{
	FString Name = WeaponClass.GetAssetName();
	Name.RemoveFromStart(TEXT("BP_ShooterWeapon_"));
	Name.RemoveFromEnd(TEXT("_C"));

	return Name.IsEmpty() ? NAME_None : FName(*Name);
}

bool UShooterProgression::IsAttachmentMounted(FName WeaponKey, FName Attachment) const
{
	if (WeaponKey.IsNone() || !IsUnlocked(Attachment))
	{
		return false;
	}

	return !RemovedAttachments.Contains(FName(*FString::Printf(TEXT("%s.%s"), *WeaponKey.ToString(), *Attachment.ToString())));
}

bool UShooterProgression::SetAttachmentMounted(FName WeaponKey, FName Attachment, bool bMounted)
{
	if (WeaponKey.IsNone() || !IsUnlocked(Attachment))
	{
		return false;
	}

	const FName Key(*FString::Printf(TEXT("%s.%s"), *WeaponKey.ToString(), *Attachment.ToString()));

	if (bMounted)
	{
		RemovedAttachments.Remove(Key);
	}
	else
	{
		RemovedAttachments.AddUnique(Key);
	}

	Save();
	return true;
}

int32 UShooterProgression::GetXPValue(EShooterXPReason Reason)
{
	switch (Reason)
	{
	case EShooterXPReason::Elimination: return 100;
	case EShooterXPReason::Headshot: return 25;
	case EShooterXPReason::Assist: return 40;
	case EShooterXPReason::Streak: return 50;
	case EShooterXPReason::Capture: return 150;
	case EShooterXPReason::Defense: return 50;
	case EShooterXPReason::Victory: return 300;
	case EShooterXPReason::MatchPlayed: return 100;
	default: return 0;
	}
}

FText UShooterProgression::GetReasonLabel(EShooterXPReason Reason)
{
	switch (Reason)
	{
	case EShooterXPReason::Elimination: return LOCTEXT("XPElimination", "ÉLIMINATION");
	case EShooterXPReason::Headshot: return LOCTEXT("XPHeadshot", "TIR À LA TÊTE");
	case EShooterXPReason::Assist: return LOCTEXT("XPAssist", "ASSISTANCE");
	case EShooterXPReason::Streak: return LOCTEXT("XPStreak", "SÉRIE");
	case EShooterXPReason::Capture: return LOCTEXT("XPCapture", "DRAPEAU CAPTURÉ");
	case EShooterXPReason::Defense: return LOCTEXT("XPDefense", "DÉFENSE");
	case EShooterXPReason::Victory: return LOCTEXT("XPVictory", "VICTOIRE");
	case EShooterXPReason::MatchPlayed: return LOCTEXT("XPMatch", "MATCH TERMINÉ");
	default: return FText::GetEmpty();
	}
}

void UShooterProgression::BeginMatch()
{
	bMatchOpen = true;
	MatchXP = 0;
	MatchLines.Reset();
}

void UShooterProgression::AwardXP(EShooterXPReason Reason, int32 Amount)
{
	if (!bMatchOpen || Amount <= 0)
	{
		return;
	}

	MatchXP += Amount;

	FShooterXPLine* Line = MatchLines.FindByPredicate([Reason](const FShooterXPLine& Existing) { return Existing.Reason == Reason; });

	if (!Line)
	{
		Line = &MatchLines.AddDefaulted_GetRef();
		Line->Reason = Reason;
		Line->Label = GetReasonLabel(Reason);
	}

	++Line->Count;
	Line->XP += Amount;

	if (Reason == EShooterXPReason::Elimination)
	{
		++Eliminations;
	}

	OnXPAwarded.Broadcast(GetReasonLabel(Reason), Amount);
}

const FShooterMatchSummary& UShooterProgression::EndMatch(bool bWon)
{
	if (!bMatchOpen)
	{
		return LastSummary;
	}

	AwardXP(bWon ? EShooterXPReason::Victory : EShooterXPReason::MatchPlayed, GetXPValue(bWon ? EShooterXPReason::Victory : EShooterXPReason::MatchPlayed));
	bMatchOpen = false;

	LastSummary = FShooterMatchSummary();
	LastSummary.bValid = true;
	LastSummary.bWon = bWon;
	LastSummary.XPGained = MatchXP;
	LastSummary.XPBefore = TotalXP;
	LastSummary.LevelBefore = GetLevelForXP(TotalXP);
	LastSummary.Lines = MatchLines;

	TotalXP = FMath::Min(TotalXP + MatchXP, GetXPForLevel(MaxLevel));
	++Matches;
	Wins += bWon ? 1 : 0;

	LastSummary.LevelAfter = GetLevelForXP(TotalXP);

	for (const FShooterUnlock& Unlock : GetUnlocks())
	{
		if (Unlock.Level > LastSummary.LevelBefore && Unlock.Level <= LastSummary.LevelAfter)
		{
			LastSummary.NewUnlocks.Add(Unlock);
		}
	}

	Save();

	UE_LOG(LogStrikeForce, Log, TEXT("Progression: %d XP earned (%s), total %d, level %d -> %d, %d unlock(s)."), LastSummary.XPGained, bWon ? TEXT("victory") : TEXT("no victory"),
		TotalXP, LastSummary.LevelBefore, LastSummary.LevelAfter, LastSummary.NewUnlocks.Num());

	return LastSummary;
}

void UShooterProgression::TestSetTotalXP(int32 XP)
{
	TotalXP = FMath::Clamp(XP, 0, GetXPForLevel(MaxLevel));
	Save();
}

int32 UShooterProgression::TestReloadFromDisk()
{
	Load();
	return TotalXP;
}

#undef LOCTEXT_NAMESPACE
