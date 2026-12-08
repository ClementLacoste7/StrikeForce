// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "GameFramework/SaveGame.h"
#include "ShooterProgression.generated.h"

class AShooterWeapon;

/** Lot 21: what earns experience in a match */
UENUM(BlueprintType)
enum class EShooterXPReason : uint8
{
	Elimination,
	Headshot,
	Assist,
	Streak,
	Capture,
	Defense,
	Victory,
	MatchPlayed
};

/** Lot 21: something a level gives: a primary weapon of a class or an attachment for the primary weapons */
USTRUCT(BlueprintType)
struct FShooterUnlock
{
	GENERATED_BODY()

	/** Weapon key (AK47, AKS: the end of the class name of its Blueprint) or attachment (Grip, Suppressor, Sight) */
	UPROPERTY(BlueprintReadOnly, Category="Progression")
	FName Id;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	FText Name;

	/** Level that gives it */
	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 Level = 1;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	bool bWeapon = false;
};

/** Lot 21: one line of the experience earned in a match: what, how many times, how much */
USTRUCT(BlueprintType)
struct FShooterXPLine
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	EShooterXPReason Reason = EShooterXPReason::Elimination;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	FText Label;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 Count = 0;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 XP = 0;
};

/** Lot 21: what a match brought, shown by the end of match screen */
USTRUCT(BlueprintType)
struct FShooterMatchSummary
{
	GENERATED_BODY()

	/** False until a match has ended since the launch of the game */
	UPROPERTY(BlueprintReadOnly, Category="Progression")
	bool bValid = false;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	bool bWon = false;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 XPGained = 0;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 XPBefore = 0;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 LevelBefore = 1;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	int32 LevelAfter = 1;

	UPROPERTY(BlueprintReadOnly, Category="Progression")
	TArray<FShooterXPLine> Lines;

	/** What the levels reached in this match unlocked */
	UPROPERTY(BlueprintReadOnly, Category="Progression")
	TArray<FShooterUnlock> NewUnlocks;
};

/** Lot 21: progression of the player on disk (slot SF_Progress) */
UCLASS()
class STRIKEFORCE_API UShooterProgressSave : public USaveGame
{
	GENERATED_BODY()

public:

	UPROPERTY()
	int32 TotalXP = 0;

	UPROPERTY()
	int32 Matches = 0;

	UPROPERTY()
	int32 Wins = 0;

	UPROPERTY()
	int32 Eliminations = 0;

	/** Attachments the player took off, as "Weapon.Attachment": an unlocked attachment is mounted unless listed here */
	UPROPERTY()
	TArray<FName> RemovedAttachments;
};

DECLARE_MULTICAST_DELEGATE_TwoParams(FOnShooterXPAwarded, const FText& /*Label*/, int32 /*Amount*/);

/**
 *  Lot 21: progression of the player, kept from one match to the next and from one launch of the game to the next.
 *  Experience for what the player does in a match (eliminations, assists, streaks, objectives, victory), levels, and what the
 *  levels unlock: primary weapons of the classes and attachments with a real effect on the weapon.
 *  Lives with the game instance; the game mode opens and closes each match, the player controller reports the actions
 */
UCLASS()
class STRIKEFORCE_API UShooterProgression : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:

	static UShooterProgression* Get(const UObject* WorldContextObject);

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	//~ Levels

	static constexpr int32 MaxLevel = 30;

	/** Total experience needed to reach a level: 0 for level 1, then 500, 1500, 3000, 5000... */
	UFUNCTION(BlueprintPure, Category="Progression")
	static int32 GetXPForLevel(int32 Level);

	UFUNCTION(BlueprintPure, Category="Progression")
	static int32 GetLevelForXP(int32 XP);

	UFUNCTION(BlueprintPure, Category="Progression")
	int32 GetTotalXP() const { return TotalXP; }

	UFUNCTION(BlueprintPure, Category="Progression")
	int32 GetLevel() const { return GetLevelForXP(TotalXP); }

	/** Share of the current level already earned, 0 to 1 (1 at the last level) */
	UFUNCTION(BlueprintPure, Category="Progression")
	static float GetLevelProgress(int32 XP);

	//~ Unlocks

	/** Everything the levels unlock, by level */
	static const TArray<FShooterUnlock>& GetUnlocks();

	/** Level that unlocks a weapon key or an attachment, 1 when it is there from the start */
	UFUNCTION(BlueprintPure, Category="Progression")
	static int32 GetUnlockLevel(FName Id);

	UFUNCTION(BlueprintPure, Category="Progression")
	bool IsUnlocked(FName Id) const { return GetLevel() >= GetUnlockLevel(Id); }

	/** Weapon key of a weapon class: BP_ShooterWeapon_AK47_C gives AK47 */
	static FName GetWeaponKey(const UClass* WeaponClass);
	static FName GetWeaponKey(const TSoftClassPtr<AShooterWeapon>& WeaponClass);

	//~ Attachments (primary weapons): Grip, Suppressor, Sight

	static const FName Grip;
	static const FName Suppressor;
	static const FName Sight;

	/** True when the attachment is unlocked and the player has not taken it off this weapon */
	UFUNCTION(BlueprintPure, Category="Progression")
	bool IsAttachmentMounted(FName WeaponKey, FName Attachment) const;

	/** Mounts or takes off an unlocked attachment, and saves. False when it is still locked */
	UFUNCTION(BlueprintCallable, Category="Progression")
	bool SetAttachmentMounted(FName WeaponKey, FName Attachment, bool bMounted);

	//~ Match

	/** Called by the game mode when a match starts: nothing earned yet */
	void BeginMatch();

	/** Experience for an action of the player during the match. Shown by the HUD, kept for the end of match screen */
	UFUNCTION(BlueprintCallable, Category="Progression")
	void AwardXP(EShooterXPReason Reason, int32 Amount);

	/** Called by the game mode when the match ends: adds the result, saves, and returns what the match brought */
	const FShooterMatchSummary& EndMatch(bool bWon);

	/** What the last match brought */
	UFUNCTION(BlueprintPure, Category="Progression")
	const FShooterMatchSummary& GetLastMatchSummary() const { return LastSummary; }

	/** Experience earned so far in the match being played */
	UFUNCTION(BlueprintPure, Category="Progression")
	int32 GetMatchXP() const { return MatchXP; }

	/** Called for each experience gain of the match (HUD) */
	FOnShooterXPAwarded OnXPAwarded;

	/** Amount of experience of each action */
	static int32 GetXPValue(EShooterXPReason Reason);
	static FText GetReasonLabel(EShooterXPReason Reason);

	//~ Tests

	/** Sets the total experience (and saves): a known starting point for the tests */
	UFUNCTION(BlueprintCallable, Category="Progression|Test")
	void TestSetTotalXP(int32 XP);

	/** Reads the progression back from its save slot: what a new launch of the game would find */
	UFUNCTION(BlueprintCallable, Category="Progression|Test")
	int32 TestReloadFromDisk();

	UFUNCTION(BlueprintPure, Category="Progression|Test")
	static FString GetSaveSlotName();

protected:

	int32 TotalXP = 0;
	int32 Matches = 0;
	int32 Wins = 0;
	int32 Eliminations = 0;
	TArray<FName> RemovedAttachments;

	/** Match being played */
	bool bMatchOpen = false;
	int32 MatchXP = 0;
	TArray<FShooterXPLine> MatchLines;

	FShooterMatchSummary LastSummary;

	void Load();
	void Save() const;
};
