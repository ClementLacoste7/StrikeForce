// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "ShooterMatchTypes.h"
#include "StrikeForceGameInstance.generated.h"

/**
 *  Lot 14: game instance of Strike Force. Lives from the launch of the game to its end, across map loads, so it carries
 *  what the match setup screen chose to the match level, and back to the menu:
 *  - the catalog of playable maps;
 *  - the settings of the next match (map, mode, bots, difficulty, limits), kept for the replay and the next visit of the setup;
 *  - whether a match was asked for: a match level opened without it (Play in the editor on Industrial) sends the player to the
 *    main menu, so the game always starts on the menu.
 *  Set in Project Settings > Maps & Modes > Game Instance Class
 */
UCLASS()
class STRIKEFORCE_API UStrikeForceGameInstance : public UGameInstance
{
	GENERATED_BODY()

protected:

	/** Playable maps, in the order of the setup screen. A map is added here once its level is a real match level */
	UPROPERTY(EditAnywhere, Category="Match")
	TArray<FShooterMapInfo> Maps;

	/** Level of the main menu */
	UPROPERTY(EditAnywhere, Category="Match")
	TSoftObjectPtr<UWorld> MainMenuLevel;

	/** Settings of the next match */
	UPROPERTY(Transient)
	FShooterMatchSettings MatchSettings;

	/** True from the launch of a match to the return to the menu: the match level may start a match */
	bool bMatchRequested = false;

	/** Lot 16: class of the player for the next spawn (identifier of UShooterBalanceData::Classes) */
	UPROPERTY(Transient)
	FName SelectedClassId;

	/** Lot 17: primary weapon chosen in each class (profile) */
	UPROPERTY(Transient)
	TMap<FName, FSoftClassPath> SelectedPrimaryByClass;

	/** Lot 17: operator skin of the player (profile) */
	UPROPERTY(Transient)
	FName SelectedSkinId;

	/** Lot 17: writes the profile (skin, class, primary weapons) to its save slot */
	void SaveProfile() const;

	/** Lot 17: reads the profile at the launch of the game */
	void LoadProfile();

public:

	UStrikeForceGameInstance();

	/** Returns the game instance of the world of the given object, or nullptr if it isn't a Strike Force game instance */
	static UStrikeForceGameInstance* Get(const UObject* WorldContextObject);

	/** Playable maps */
	UFUNCTION(BlueprintPure, Category="Match")
	const TArray<FShooterMapInfo>& GetMaps() const { return Maps; }

	/** Map of the given identifier, nullptr if it isn't playable */
	const FShooterMapInfo* FindMap(FName MapId) const;

	/** Settings of the next match */
	UFUNCTION(BlueprintPure, Category="Match")
	const FShooterMatchSettings& GetMatchSettings() const { return MatchSettings; }

	/** Changes the settings of the next match. They are clamped to the limits of the setup screen and of the map */
	UFUNCTION(BlueprintCallable, Category="Match")
	void SetMatchSettings(const FShooterMatchSettings& InSettings);

	/** Returns the settings clamped to the limits of the setup screen and of their map */
	FShooterMatchSettings SanitizeSettings(const FShooterMatchSettings& InSettings) const;

	/** Most bots of a map */
	UFUNCTION(BlueprintPure, Category="Match")
	int32 GetMaxBots(FName MapId) const;

	/** True if a match was launched from the menu (or a replay): the match level may start it */
	UFUNCTION(BlueprintPure, Category="Match")
	bool IsMatchRequested() const { return bMatchRequested; }

	//~ Lot 22: automatic player (tests and endurance runs), set by the options of the URL of a match:
	//~ ?AutoPlay?AutoTag=name?AutoShots=2?AutoQuit?AutoSkill=0.5?AutoIdle?AutoLoop=30?AutoRotate
	//~ AutoLoop: minutes. Matches follow each other until this time is over (endurance), each with its own journal
	//~ (name, name_1, name_2...) and a line in Saved/AutoPlay/<name>_endurance.csv with the memory of the process
	//~ AutoRotate: the loop changes map at every match (Quarry Outpost R4, Dockside, Varnovo) and mode once the three
	//~ are played (team deathmatch, Domination), so the endurance run loads and unloads every map instead of one

	/** The player of the next matches is played by UShooterAutoPlayComponent */
	bool bAutoPlay = false;

	/** Name of the journal and of the folder of screenshots */
	FString AutoPlayTag;

	/** Seconds between two screenshots (0: none) */
	float AutoPlayShotInterval = 2.0f;

	/** The game closes a few seconds after the end of the match */
	bool bAutoPlayQuit = false;

	/** 0 to 1, 0.5 is a decent player */
	float AutoPlaySkill = 0.5f;

	/** Lot 23: named level of the automatic player (beginner, average, good), empty: the skill above */
	FString AutoPlayProfile;

	/** The automatic player stands still: the match as the bots play it alone */
	bool bAutoPlayIdle = false;

	/** Minutes the automatic player keeps launching matches for (0: one match), the real time of the first one, and how
	 *  many matches were launched after it */
	float AutoPlayLoopMinutes = 0.0f;
	double AutoPlayLoopStart = 0.0;
	int32 AutoPlayMatchIndex = 0;

	/** The loop alternates the two recent maps and the two team modes */
	bool bAutoPlayRotate = false;

	/** Lot 24: ?AutoAudio, the sound of each match recorded to <tag>_audio.wav beside its journal, the wall clock of its
	 *  start written in the journal (to lay it under a video filmed outside the game) */
	bool bAutoPlayAudio = false;

	/** Lot 24: ?AutoNoHUD, the widgets of the interface are kept hidden during the matches (stills of the demo) */
	bool bAutoPlayNoHUD = false;

	/** Lot 24: ?AutoJpg, the screenshots of the automatic player as JPEG, numbered on five digits */
	bool bAutoPlayJpeg = false;

	/** Lot 24: ?AutoTour=<seconds>, the view goes through the review cameras of the level, that long on each (0: no tour) */
	float AutoPlayTourHold = 0.0f;

	/** Lot 24: ?AutoMemReport=<n>, a full memreport 20 s into every n-th match of an endurance (0: none). The memory of the
	 *  process grew by about 50 MB a match over the rotation of three maps: two reports of the same map compared */
	int32 AutoPlayMemReportEvery = 0;

	/** Loads the map of the match settings to play the match. Returns false if the map isn't playable */
	UFUNCTION(BlueprintCallable, Category="Match")
	bool LaunchMatch();

	/** Leaves the match: the match level won't start another one, and the main menu is loaded */
	UFUNCTION(BlueprintCallable, Category="Match")
	void ReturnToMainMenu();

	/** Level of the main menu */
	const TSoftObjectPtr<UWorld>& GetMainMenuLevel() const { return MainMenuLevel; }

	//~ Lot 16: classes (primary weapon + sidearm). The list lives in the balance data asset (DA_SF_Balance)

	/** Classes the player can choose, in the order of the class screen */
	UFUNCTION(BlueprintPure, Category="Classes")
	TArray<FShooterClassInfo> GetClasses() const;

	/** Class of the player for the next spawn (the first class until one is chosen) */
	UFUNCTION(BlueprintPure, Category="Classes")
	FName GetSelectedClassId() const;

	/** Chooses the class of the next spawn. Returns false for an unknown class */
	UFUNCTION(BlueprintCallable, Category="Classes")
	bool SetSelectedClass(FName ClassId);

	/** The chosen class, nullptr without any class */
	const FShooterClassInfo* GetSelectedClassInfo() const;

	/** A class for a bot, at random by the bot weights of the classes. False without any class for bots.
	 *  Lot 17: its PrimaryWeapon is one of the weapons the class allows, at random */
	bool PickBotClass(FShooterClassInfo& OutClass) const;

	/** Lot 17: reads the profile */
	virtual void Init() override;

	/** Lot 22: -SFAutoMatch="/Game/Maps/<level>?QuickMatch?...?AutoPlay?AutoQuit" on the command line opens that address
	 *  once the game has started. A Shipping build ignores a map given as its first argument, this is how the automatic
	 *  player plays a match in it (Tools/Automation/run_package.ps1 -Shipping) */
	virtual void OnStart() override;

	/** Lot 17: primary weapons a class allows, in the order of the class screen */
	TArray<TSoftClassPtr<class AShooterWeapon>> GetPrimaryOptions(FName ClassId) const;

	/** Lot 17: primary weapon chosen in a class (the default of the class if none or no longer allowed) */
	TSoftClassPtr<class AShooterWeapon> GetSelectedPrimary(FName ClassId) const;

	/** Lot 17: index of the chosen primary weapon in GetPrimaryOptions */
	UFUNCTION(BlueprintPure, Category="Classes")
	int32 GetSelectedPrimaryIndex(FName ClassId) const;

	/** Lot 17: chooses a primary weapon of a class by its index in GetPrimaryOptions, and saves the profile */
	UFUNCTION(BlueprintCallable, Category="Classes")
	bool SetSelectedPrimaryIndex(FName ClassId, int32 OptionIndex);

	/** Lot 17: operator skin of the player (the default of the operators asset if none or unknown) */
	UFUNCTION(BlueprintPure, Category="Operator")
	FName GetSelectedSkinId() const;

	/** Lot 17: chooses the operator skin and saves the profile. False if the skin is unknown or not selectable */
	UFUNCTION(BlueprintCallable, Category="Operator")
	bool SetSelectedSkin(FName SkinId);

	/** Lot 17, tests: name of the save slot of the profile */
	UFUNCTION(BlueprintPure, Category="Operator")
	static FString GetProfileSlotName();

	/** Display names of the rules, for the menus and the HUD */
	static FText GetModeName(EShooterMatchMode Mode);
	static FText GetModeDescription(EShooterMatchMode Mode);
	static FText GetDifficultyName(EShooterBotDifficulty Difficulty);
	static FText GetDifficultyDescription(EShooterBotDifficulty Difficulty);
};
