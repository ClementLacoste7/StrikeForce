// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "ShooterPlayerController.generated.h"

class UInputAction;
class UInputMappingContext;
class AShooterCharacter;
class UShooterPauseMenuUI;
class UShooterBulletCounterUI;
class UShooterMatchHUD;
class UShooterMatchEndUI;
class UShooterWeaponHUD;
class UShooterScoreboardUI;
class USoundBase;
class UWorld;
class ACameraActor;
class AShooterAirstrike;
class AShooterDrone;
class AShooterFlag;
class UShooterAutoPlayComponent;
enum class EStrikeForceAnnouncerLine : uint8;

/** Lot 22: what the player did in the match, shown by the result screen */
USTRUCT(BlueprintType)
struct FShooterPlayerMatchStats
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 ShotsFired = 0;

	/** Shots that hurt an enemy */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 ShotsHit = 0;

	/** Eliminations by a shot to the head */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 HeadshotEliminations = 0;

	/** Longest run of eliminations in one life */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	int32 BestStreak = 0;

	/** Farthest elimination by a shot, in meters */
	UPROPERTY(BlueprintReadOnly, Category="Match")
	float LongestElimination = 0.0f;
};

/**
 *  Simple PlayerController for a first person shooter game
 *  Manages input mappings. The mapping context assets only bring the mouse and gamepad controls: their keyboard keys are
 *  left out at runtime, the character maps the keyboard keys of the player settings instead (AZERTY / QWERTY, rebinding)
 *  Respawns the player pawn when it's destroyed
 *  Owns the local match UI: match HUD, pause menu and end of match screen
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterPlayerController : public APlayerController
{
	GENERATED_BODY()
	
protected:

	/** Input mapping contexts for this player */
	UPROPERTY(EditAnywhere, Category="Input|Input Mappings")
	TArray<UInputMappingContext*> DefaultMappingContexts;

	/** Input Mapping Contexts */
	UPROPERTY(EditAnywhere, Category="Input|Input Mappings")
	TArray<UInputMappingContext*> MobileExcludedMappingContexts;

	/** Mobile controls widget to spawn */
	UPROPERTY(EditAnywhere, Category="Input|Touch Controls")
	TSubclassOf<UUserWidget> MobileControlsWidgetClass;

	/** Pointer to the mobile controls widget */
	UPROPERTY(Transient)
	TObjectPtr<UUserWidget> MobileControlsWidget;

	/** Character class to respawn when the possessed pawn is destroyed */
	UPROPERTY(EditAnywhere, Category="Shooter|Respawn")
	TSubclassOf<AShooterCharacter> CharacterClass;

	/** Type of bullet counter UI widget to spawn */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSubclassOf<UShooterBulletCounterUI> BulletCounterUIClass;

	/** Tag to grant the possessed pawn to flag it as the player */
	UPROPERTY(EditAnywhere, Category="Shooter|Player")
	FName PlayerPawnTag = FName("Player");

	/** Pointer to the bullet counter UI widget */
	UPROPERTY(Transient)
	TObjectPtr<UShooterBulletCounterUI> BulletCounterUI;

	/**
	 *  Lot 13: the C++ weapon HUD shows the health and the ammo. The bullet counter widget of the template (life bar and bullet
	 *  bar) would show them twice: it is only created when this is checked
	 */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	bool bShowTemplateBulletCounter = false;

	/** Lot 13: type of scoreboard widget, shown while the scoreboard key is held */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSubclassOf<UShooterScoreboardUI> ScoreboardUIClass;

	/** Scoreboard widget, while shown */
	UPROPERTY(Transient)
	TObjectPtr<UShooterScoreboardUI> ScoreboardUI;

	/** Scoreboard action and its mapping context, built at runtime: Tab, gamepad View (back) button. Held to show */
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> ScoreboardAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> ScoreboardMappingContext;

	/** Type of match HUD widget to spawn: scores and remaining time */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSubclassOf<UShooterMatchHUD> MatchHUDClass;

	/** Type of end of match widget to spawn */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSubclassOf<UShooterMatchEndUI> MatchEndUIClass;

	/** Level opened by the end of match and pause menu buttons. While unset, the buttons quit the game */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSoftObjectPtr<UWorld> MainMenuLevel;

	/** Type of pause menu widget to spawn */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSubclassOf<UShooterPauseMenuUI> PauseMenuUIClass;

	/** Pointer to the pause menu widget, while open */
	UPROPERTY(Transient)
	TObjectPtr<UShooterPauseMenuUI> PauseMenuUI;

	/** Pause action and its mapping context, built at runtime: Escape, P (also in the editor, where Escape stops the game), gamepad Start */
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> PauseAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> PauseMappingContext;

	/** Runtime copies of the mapping context assets, without their keyboard keys */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInputMappingContext>> RuntimeMappingContexts;

	/** Pointer to the match HUD widget */
	UPROPERTY(Transient)
	TObjectPtr<UShooterMatchHUD> MatchHUD;

	/** Pointer to the end of match widget */
	UPROPERTY(Transient)
	TObjectPtr<UShooterMatchEndUI> MatchEndUI;

	/** Type of weapon HUD widget to spawn: ammo, reload, crosshair and hit marker */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSubclassOf<UShooterWeaponHUD> WeaponHUDClass;

	/** Optional sound played when a shot hits an enemy. None is provided by the current assets */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TObjectPtr<USoundBase> HitConfirmSound;

	/** Lot 16: played instead of the hit sound for a headshot (a short metal ping, Sonniss, UI class) */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSoftObjectPtr<USoundBase> HeadshotSound;

	/** Lot 20: dry tick of a shot that hits an enemy, used when Hit Confirm Sound is empty (UI class) */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSoftObjectPtr<USoundBase> HitSound;

	/** Lot 20: lower, fuller sound of the shot that eliminates an enemy, on top of the hit or headshot sound (UI class) */
	UPROPERTY(EditAnywhere, Category="Shooter|UI")
	TSoftObjectPtr<USoundBase> KillSound;

	/**
	 *  Lot 20: the hit sounds and the materials of the impacts, loaded when the controller begins play and kept during the
	 *  match: the first hit and the first impact never wait for the disk
	 */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> LoadedFeedbackAssets;

	/** Lot 16: number of headshots confirmed to this player (tests, statistics) */
	int32 HeadshotCount = 0;

	/** Lot 16: death screen with the class cards, while the player waits for the respawn */
	UPROPERTY(Transient)
	TObjectPtr<class UShooterDeathScreenUI> DeathScreen;

	/** Lot 16: shows the death screen (death of the possessed character) */
	void ShowDeathScreen();

	/** Lot 16: removes the death screen (respawn, end of the match) */
	void HideDeathScreen();

	/** Lot 16: CONFIRMER of the death screen: back to the game view until the respawn */
	void HandleDeathScreenConfirm();

public:

	/** Lot 16: the death screen, while the player is dead */
	UFUNCTION(BlueprintPure, Category="Shooter|Match")
	class UShooterDeathScreenUI* GetDeathScreen() const { return DeathScreen; }

	/** Lot 16: headshots confirmed to this player since the start of the level */
	UFUNCTION(BlueprintPure, Category="Shooter|Match")
	int32 GetHeadshotCount() const { return HeadshotCount; }

	/** Lot 22: shots, hits, best streak and farthest elimination of the player in this match */
	UFUNCTION(BlueprintPure, Category="Shooter|Match")
	const FShooterPlayerMatchStats& GetMatchStats() const { return MatchStats; }

	/** Lot 22: a shot of the player left the weapon (counted for the accuracy of the match) */
	void NotifyShotFired() { ++MatchStats.ShotsFired; }

protected:

	/** Pointer to the weapon HUD widget */
	UPROPERTY(Transient)
	TObjectPtr<UShooterWeaponHUD> WeaponHUD;

	/** Team of the possessed character, used to show the scores and the result from the player's point of view */
	uint8 PlayerTeamByte = 0;

public:

	/** Constructor */
	AShooterPlayerController();

	/** Returns the team of the player */
	UFUNCTION(BlueprintPure, Category="Shooter|Team")
	uint8 GetPlayerTeamByte() const { return PlayerTeamByte; }

	/** Called by the game mode when the match ends: hides the HUD and shows the result screen. Will become a client RPC in multiplayer */
	void OnMatchEnded();

	/** Asks the game mode for a new match. Will become a server RPC in multiplayer */
	UFUNCTION(BlueprintCallable, Category="Shooter|Match")
	void RequestRestartMatch();

	/** Leaves the match for the main menu, or quits the game while there is no main menu */
	UFUNCTION(BlueprintCallable, Category="Shooter|Match")
	void RequestReturnToMainMenu();

	/** Pauses the match and shows the pause menu. Only while the match is in progress */
	UFUNCTION(BlueprintCallable, Category="Shooter|Match")
	void OpenPauseMenu();

	/** Closes the pause menu and resumes the match where it was */
	UFUNCTION(BlueprintCallable, Category="Shooter|Match")
	void ClosePauseMenu();

	/** Returns true while the pause menu is open */
	UFUNCTION(BlueprintPure, Category="Shooter|Match")
	bool IsPauseMenuOpen() const { return PauseMenuUI != nullptr; }

	/** Lot 14: the end of match screen, once the match has ended */
	UFUNCTION(BlueprintPure, Category="Match")
	UShooterMatchEndUI* GetMatchEndUI() const { return MatchEndUI; }

	/** Returns the pause menu widget while it is open */
	UFUNCTION(BlueprintPure, Category="Shooter|Match")
	UShooterPauseMenuUI* GetPauseMenuUI() const { return PauseMenuUI; }

	/** Called when a shot of this player damaged an enemy: shows the hit marker. Will become a client RPC in multiplayer */
	void NotifyHitConfirmed(bool bKilled, bool bHeadshot = false);

	/** Lot 20: the match HUD of this player (score bar, compass, kill feed), for the tests */
	UFUNCTION(BlueprintPure, Category="Shooter|UI")
	UShooterMatchHUD* GetMatchHUD() const { return MatchHUD; }

	/** Lot 22: the opening title of a match launched from the menu (null for a quick match, and once it is over) */
	UFUNCTION(BlueprintPure, Category="Shooter|UI")
	class UShooterMatchIntroUI* GetMatchIntro() const { return MatchIntro.Get(); }

	/** Lot 22: shows the opening title of the match now (called at the start of a match launched from the menu; tests) */
	UFUNCTION(BlueprintCallable, Category="Shooter|UI")
	void ShowMatchIntro();

	//~ Lot 21: experience, kill streaks and killcam of the player

	/** Called by the game mode for every elimination of the match: experience, streak, assist */
	void HandleMatchElimination(APawn* Victim, AController* KillerController, bool bHeadshot);

	/** Uses the best reward of the streak: the air strike where the player aims, else the drone. False without any */
	UFUNCTION(BlueprintCallable, Category="Shooter|Streaks")
	bool UseStreak();

	/** Lot 21, Domination: a flag changed hands: message, sound, voice, and the experience of the player if he took it */
	void HandleFlagCaptured(AShooterFlag* Flag, int32 PreviousOwner, bool bPlayerCaptured);

	/**
	 *  Lot 22: hands the player to the automatic player for this match (tests, endurance runs). Tag: name of its journal
	 *  in Saved/AutoPlay. ShotInterval: seconds between two screenshots, 0 for none
	 */
	UFUNCTION(BlueprintCallable, Category="Shooter|AutoPlay")
	UShooterAutoPlayComponent* StartAutoPlay(const FString& Tag, float ShotInterval = 2.0f, bool bQuitAtEnd = false, float Skill = 0.5f, bool bIdle = false);

	UFUNCTION(BlueprintPure, Category="Shooter|AutoPlay")
	UShooterAutoPlayComponent* GetAutoPlay() const { return AutoPlay; }

	/** Eliminations since the last death */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	int32 GetKillStreak() const { return KillStreak; }

	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	bool IsUavReady() const { return bUavReady; }

	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	bool IsAirstrikeReady() const { return bAirstrikeReady; }

	/** True while the drone shows the enemies on the compass */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	bool IsUavActive() const;

	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	float GetUavTimeLeft() const;

	/** True while the view follows who eliminated the player */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	bool IsKillcamActive() const { return KillcamCamera != nullptr; }

	/** Lot 22: true while the killcam shows the elimination again (false: live view, or no killcam) */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	bool IsKillcamReplay() const { return KillcamCamera != nullptr && bKillcamReplay; }

	/** Lot 22: the drone in the sky while the streak lasts (tests), null when none */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	AShooterDrone* GetLastDrone() const;

	/** Lot 22: ends the killcam at once, as the skip key does */
	UFUNCTION(BlueprintCallable, Category="Shooter|Streaks")
	void SkipKillcam();

	/** The last air strike called (tests) */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	AShooterAirstrike* GetLastAirstrike() const { return LastAirstrike.Get(); }

	/** Lot 22: the armed drone of the third streak is earned and not used yet */
	UFUNCTION(BlueprintPure, Category="Shooter|Streaks")
	bool IsArmedDroneReady() const { return bArmedDroneReady; }

	/** Lot 13: shows or hides the scoreboard (held key). Only during the match. Never takes the input */
	UFUNCTION(BlueprintCallable, Category="Shooter|Match")
	void SetScoreboardVisible(bool bVisible);

	/** Returns true while the scoreboard is shown */
	UFUNCTION(BlueprintPure, Category="Shooter|Match")
	bool IsScoreboardVisible() const;

protected:

	/** Gameplay Initialization */
	virtual void BeginPlay() override;

	/** Lot 25: a radio line of the announcer starts, its words go on the HUD */
	void HandleRadioLine(EStrikeForceAnnouncerLine Line);

	/** Initialize input bindings */
	virtual void SetupInputComponent() override;

	/** Pawn initialization */
	virtual void OnPossess(APawn* InPawn) override;

	/** Called if the possessed pawn is destroyed */
	UFUNCTION()
	void OnPawnDestroyed(AActor* DestroyedActor);

	/** Called when the bullet count on the possessed pawn is updated */
	UFUNCTION()
	void OnBulletCountUpdated(int32 MagazineSize, int32 Bullets);

	/** Called when the possessed pawn is damaged */
	UFUNCTION()
	void OnPawnDamaged(float LifePercent);

	/** Gives the mouse and keyboard back to the game before leaving the match UI */
	void RestoreGameInput();

	/** Returns a runtime copy of a mapping context without its keyboard keys, which come from the player settings */
	UInputMappingContext* MakeMouseAndGamepadContext(UInputMappingContext* Context);

	/** Pause input handler */
	void OnPauseInput();

	/** Scoreboard key pressed and released */
	void OnScoreboardPressed();
	void OnScoreboardReleased();

	//~ Lot 21: kill streaks and killcam

	/** Eliminations in a row that give the drone, and the air strike */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 1))
	int32 UavStreak = 3;

	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 1))
	int32 AirstrikeStreak = 5;

	/** Lot 22: eliminations in a row that give the armed drone, and the time it stays over the map */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 1))
	int32 ArmedDroneStreak = 7;

	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 1, Units = "s"))
	float ArmedDroneDuration = 22.0f;

	/** Time the drone shows the enemies on the compass */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 1, Units = "s"))
	float UavDuration = 25.0f;

	/** Time the view follows who eliminated the player, before the death screen */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 0, ClampMax = 6, Units = "s"))
	float KillcamDuration = 2.8f;

	/**
	 *  Lot 22: the killcam shows the elimination again (UShooterReplaySubsystem): seconds of the match before it, and after
	 *  it. The space bar or the bottom button of the gamepad skip it. When nothing was recorded, the live view of Lot 21 is
	 *  used for KillcamDuration
	 */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 0, ClampMax = 6, Units = "s"))
	float KillcamReplayBefore = 3.4f;

	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 0, ClampMax = 2, Units = "s"))
	float KillcamReplayAfter = 0.7f;

	/** Lot 22: true while the killcam shows the elimination again */
	bool bKillcamReplay = false;

	/** Lot 22: seconds spent without a character while the match runs */
	float NoPawnTime = 0.0f;

	/** A team mate who eliminates an enemy the player hurt less than this long ago gives him an assist */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks", meta = (ClampMin = 0, Units = "s"))
	float AssistWindow = 6.0f;

	/** Sound of a reward earned and of the drone coming on line (UI class) */
	UPROPERTY(EditAnywhere, Category="Shooter|Streaks")
	TSoftObjectPtr<USoundBase> StreakSound;

	/** Lot 21, Domination: a flag taken by the team of the player, and by the other team */
	UPROPERTY(EditAnywhere, Category="Domination")
	TSoftObjectPtr<USoundBase> FlagCapturedSound;

	UPROPERTY(EditAnywhere, Category="Domination")
	TSoftObjectPtr<USoundBase> FlagLostSound;

	/** Lot 21: sounds of the streaks and of the objectives, loaded when the player enters the match and kept: none is read
	 *  from the disk in the middle of a fight */
	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundBase>> PreloadedSounds;

	/** Lot 22: the automatic player, when it plays this match */
	UPROPERTY(Transient)
	TObjectPtr<UShooterAutoPlayComponent> AutoPlay;

	int32 KillStreak = 0;

	/** Lot 22: statistics of the match, and the place of the enemy the player eliminated in this frame (the shot that
	 *  did it is confirmed right after: its distance is the one of the elimination) */
	FShooterPlayerMatchStats MatchStats;
	FVector LastVictimLocation = FVector::ZeroVector;
	uint64 LastVictimFrame = 0;

	bool bUavReady = false;
	bool bAirstrikeReady = false;
	bool bArmedDroneReady = false;
	double UavEndTime = 0.0;

	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> KillcamCamera;

	TWeakObjectPtr<APawn> KillcamKiller;
	FVector KillcamVictimLocation = FVector::ZeroVector;
	double KillcamEndTime = 0.0;

	/** Lot 24: the shoulder of who eliminated the player the live killcam is over (1 right, -1 left) */
	float KillcamSide = 1.0f;
	TWeakObjectPtr<AShooterAirstrike> LastAirstrike;

	/** Lot 22: the drone of the streak in use, seen in the sky */
	TWeakObjectPtr<class AShooterDrone> LastDrone;

	/** Lot 22: the opening title of the match, while it is shown */
	TWeakObjectPtr<class UShooterMatchIntroUI> MatchIntro;

	/** Streak key (G, gamepad right shoulder + left shoulder is left free): built at runtime like the scoreboard key */
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> StreakAction;

	void OnStreakInput();

	/** Follows who eliminated the player. False when it is unknown or gone: the death screen comes at once */
	bool StartKillcam();

	/** Back to the view of the player; then the death screen, unless he is already back in the game */
	void EndKillcam(bool bThenDeathScreen);

	/** Moves the killcam */
	virtual void PlayerTick(float DeltaTime) override;

	/** Experience of the match, shown by the HUD */
	void HandleXPAwarded(const FText& Label, int32 Amount);
};
