// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterUIStyle.h"
#include "ShooterMatchHUD.generated.h"

class UTextBlock;
class UVerticalBox;
class UHorizontalBox;
class UBorder;
class AShooterFlag;
class UProgressBar;
class UCanvasPanel;
class AActor;
class UWidget;
class UTexture2D;
class AShooterGameState;
struct FShooterElimination;

/**
 *  Match HUD (Lot 13): score bar, kill feed and notifications
 *  - Score bar, top center: player team score (blue), remaining time, opposing team score (red), match objective
 *  - Kill feed, top right: the last eliminations, killer, weapon silhouette and victim, colored by team
 *  - Notifications, under the score bar: match start, eliminations of and by the player, last minute, last points
 *  Reads everything from AShooterGameState (scores, time, eliminations): no value is made up.
 *  Builds its own layout in C++ when it has none. A Blueprint subclass can provide its own layout and bind text blocks
 *  with the same names (AllyScoreText, EnemyScoreText, TimerText, TargetScoreText)
 */
UCLASS()
class STRIKEFORCE_API UShooterMatchHUD : public UUserWidget
{
	GENERATED_BODY()

protected:

	/** How often the HUD refreshes its values. Avoids work every frame */
	UPROPERTY(EditAnywhere, Category="Match HUD", meta = (ClampMin = 0.05, ClampMax = 1, Units = "s"))
	float RefreshInterval = 0.2f;

	/** Below this remaining time, the timer uses the warning color */
	UPROPERTY(EditAnywhere, Category="Match HUD", meta = (ClampMin = 0, Units = "s"))
	float WarningTime = 30.0f;

	/** How long an elimination stays in the kill feed */
	UPROPERTY(EditAnywhere, Category="Match HUD", meta = (ClampMin = 1, ClampMax = 20, Units = "s"))
	float KillFeedDuration = 6.0f;

	/** Entries of the kill feed at most */
	UPROPERTY(EditAnywhere, Category="Match HUD", meta = (ClampMin = 1, ClampMax = 10))
	int32 KillFeedMaxEntries = 5;

	/** How long a notification stays on screen */
	UPROPERTY(EditAnywhere, Category="Match HUD", meta = (ClampMin = 1, ClampMax = 10, Units = "s"))
	float NotificationDuration = 3.2f;

	/** Player team score text */
	UPROPERTY(BlueprintReadOnly, Category="Match HUD", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> AllyScoreText;

	/** Opposing team score text */
	UPROPERTY(BlueprintReadOnly, Category="Match HUD", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> EnemyScoreText;

	/** Remaining time text */
	UPROPERTY(BlueprintReadOnly, Category="Match HUD", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> TimerText;

	/** Target score text */
	UPROPERTY(BlueprintReadOnly, Category="Match HUD", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> TargetScoreText;

	/** Lot 14: progress of each side toward the score limit */
	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> AllyProgress;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> EnemyProgress;

	/** Lot 14: names of the sides: ALLIÉS / ENNEMIS, or VOUS / MEILLEUR ADVERSAIRE in deathmatch */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> AllyLabelText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> EnemyLabelText;

	/** Lot 14: canvas of the markers over the ally bots (team deathmatch) */
	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> MarkerCanvas;

	/** Lot 14: one marker per ally bot, and the bot it follows */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UWidget>> AllyMarkers;

	TArray<TWeakObjectPtr<AActor>> AllyMarkerPawns;

	/** Lot 14: rules shown, to rebuild the labels when they change */
	int32 DisplayedMode = INDEX_NONE;

	/** Team blocks, pulsed when their score changes */
	UPROPERTY(Transient)
	TObjectPtr<UWidget> AllyBlock;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> EnemyBlock;

	/** Kill feed column, top right */
	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> KillFeed;

	/** Notifications column, under the score bar */
	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> Notifications;

	/** Refresh timer */
	FTimerHandle RefreshTimer;

	/** Last displayed values, to only touch the texts when they change */
	int32 DisplayedAllyScore = INDEX_NONE;
	int32 DisplayedEnemyScore = INDEX_NONE;
	int32 DisplayedSeconds = INDEX_NONE;
	int32 DisplayedTargetScore = INDEX_NONE;
	bool bDisplayedWarning = false;

	/** Notifications already given in this match */
	bool bMatchStartNotified = false;
	bool bLastMinuteNotified = false;
	bool bLastSecondsNotified = false;
	bool bAllyMatchPointNotified = false;
	bool bEnemyMatchPointNotified = false;

	/** Game state whose eliminations are listened to */
	TWeakObjectPtr<AShooterGameState> ListenedGameState;
	FDelegateHandle EliminationHandle;

	/** Timed entries of the kill feed and of the notifications: widget, time left */
	struct FTimedEntry
	{
		TWeakObjectPtr<UWidget> Widget;
		float TimeLeft = 0.0f;
		float Duration = 0.0f;
	};
	TArray<FTimedEntry> FeedEntries;
	TArray<FTimedEntry> NotificationEntries;

	/** Transitions: entries sliding in, score pulses */
	TArray<ShooterUIStyle::FTween> Tweens;

	/** Score pulses: widget, time left */
	TArray<TPair<TWeakObjectPtr<UWidget>, float>> Pulses;

protected:

	/** Builds the default layout if there is none */
	virtual void NativeOnInitialized() override;

	/** Starts refreshing */
	virtual void NativeConstruct() override;

	/** Stops refreshing */
	virtual void NativeDestruct() override;

	/** Fades the kill feed and the notifications */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/** Reads the match data and updates the texts that changed */
	void RefreshHUD();

	/** Listens to the eliminations of the match */
	void BindGameState();

	/** One elimination: kill feed entry and, when the player is involved, a notification */
	void HandleElimination(const FShooterElimination& Elimination);

	/** Shows a notification: icon, text, color of its edge */
	void ShowNotification(UTexture2D* Icon, const FText& Message, const FLinearColor& Color);

	/** Ticks the timed entries of a column, removes the expired ones */
	void TickEntries(TArray<FTimedEntry>& Entries, float DeltaTime);

	/** Lot 14: creates or removes the markers of the ally bots (every refresh) */
	void UpdateAllyMarkerList(const AShooterGameState* ShooterGameState, uint8 AllyTeam);

	/** Lot 14: moves the markers over their bots (every frame, a few markers at most) */
	void UpdateAllyMarkerPositions();

	/** Lot 20: slides the marks of the compass to the heading of the view */
	void UpdateCompass();

public:

	//~ Lot 21: experience, streaks, killcam

	/** One gain of experience: "+100 ÉLIMINATION" under the crosshair, for a moment */
	void ShowXP(const FText& Label, int32 Amount);

	/** A message of the match in the notifications (streak earned, drone on line, strike called, objectives) */
	void Notify(const FText& Message, const FLinearColor& Color);

	/** Banner of the killcam: who eliminated the player, with what, the health it has left */
	void ShowKillcam(const FText& KillerName, const FText& WeaponName, int32 HealthLeft, float Seconds);
	void HideKillcam();

	/** Lot 25: the words of the radio line that plays, in the lower third, for a moment */
	UFUNCTION(BlueprintCallable, Category="HUD")
	void ShowRadioLine(const FText& Words);

	/** Words of the radio line on screen, empty when none is shown (tests) */
	UFUNCTION(BlueprintPure, Category="HUD|Test")
	FString GetRadioLineText() const;

	/** Number of enemies marked on the compass by the drone right now (tests) */
	UFUNCTION(BlueprintPure, Category="Compass")
	int32 GetUavMarkCount() const { return ShownUavMarks; }

	/** Experience lines shown since the HUD exists (tests) */
	UFUNCTION(BlueprintPure, Category="Match HUD")
	int32 GetXPLineCount() const { return XPLinesShown; }

	/**
	 *  Lot 20: heading shown by the compass, in degrees, 0 at north and growing as the view turns right.
	 *  East is +X and west -X, as in the documents of the maps; north is therefore -Y (the game turns the other way round
	 *  from a plan drawn with Y up, where the map scripts name their north and south sides)
	 */
	UFUNCTION(BlueprintPure, Category="Compass")
	float GetCompassHeading() const;

protected:

	/** Lot 20: compass strip over the score bar: the eight directions and a tick every 15 degrees slide with the view */
	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> Compass;

	/** Marks of the compass and the direction of each one, in degrees */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UWidget>> CompassMarks;

	TArray<float> CompassAngles;

	/** Width of the compass strip and size of a degree on it */
	UPROPERTY(EditAnywhere, Category="Compass", meta = (ClampMin = 100, ClampMax = 1200))
	float CompassWidth = 420.0f;

	UPROPERTY(EditAnywhere, Category="Compass", meta = (ClampMin = 1, ClampMax = 12))
	float CompassPixelsPerDegree = 3.4f;

	//~ Lot 21

	/** Red marks of the enemies on the compass while the drone of the player is on line */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UWidget>> UavMarks;

	int32 ShownUavMarks = 0;

	/** Gains of experience, under the crosshair */
	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> XPFeed;

	TArray<FTimedEntry> XPEntries;
	int32 XPLinesShown = 0;

	/** Streak of the player and its rewards, bottom center */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> StreakText;

	FString DisplayedStreak;

	//~ Lot 21: Domination

	/** The flags under the score bar: letter, color of the team that holds it, progress of the capture under it */
	UPROPERTY(Transient)
	TObjectPtr<UHorizontalBox> FlagRow;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> FlagFrames;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> FlagLetters;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProgressBar>> FlagBars;

	/** Marker over each flag in the world: letter and distance */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UWidget>> FlagMarkers;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> FlagMarkerFrames;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> FlagMarkerDistances;

	TArray<int32> FlagMarkerMeters;

	/** Letter of each flag on the compass, at its bearing */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> FlagCompassMarks;

	/** Panel under the crosshair while the player stands in the zone of a flag */
	UPROPERTY(Transient)
	TObjectPtr<UBorder> CapturePanel;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> CaptureText;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> CaptureBar;

	/** Flag whose zone the player stands in */
	TWeakObjectPtr<AShooterFlag> CaptureFlag;

	int32 ShownFlagMarkers = 0;
	FString DisplayedCapture;

	/** Creates the widgets of the flags of the match */
	void BuildFlagWidgets(const AShooterGameState* ShooterGameState);

	/** Colors and progress of the flags, capture panel of the player (every refresh) */
	void RefreshFlags(const AShooterGameState* ShooterGameState, uint8 AllyTeam);

	/** Moves the markers over the flags and their letters on the compass (every frame) */
	void UpdateFlagMarkers();

public:

	/** Flags shown under the score bar (tests) */
	UFUNCTION(BlueprintPure, Category="Match HUD")
	int32 GetFlagBoxCount() const { return FlagFrames.Num(); }

	/** Markers of flags on screen right now (tests) */
	UFUNCTION(BlueprintPure, Category="Match HUD")
	int32 GetShownFlagMarkers() const { return ShownFlagMarkers; }

	/** Text of the capture panel, empty when it is hidden (tests) */
	UFUNCTION(BlueprintPure, Category="Match HUD")
	FString GetCapturePanelText() const { return DisplayedCapture; }

protected:

	/** Banner of the killcam */
	UPROPERTY(Transient)
	TObjectPtr<UBorder> KillcamBanner;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> KillcamText;

	float KillcamTimeLeft = 0.0f;

	/** Lot 25: subtitle of the radio line */
	UPROPERTY(Transient)
	TObjectPtr<UBorder> RadioPanel;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> RadioText;

	float RadioTimeLeft = 0.0f;

	/** Seconds a radio line stays on screen */
	float RadioDuration = 3.0f;
};
