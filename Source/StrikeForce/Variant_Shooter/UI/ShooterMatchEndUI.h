// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterUIStyle.h"
#include "ShooterMatchEndUI.generated.h"

class UTextBlock;
class UBorder;
class USizeBox;
class UShooterUIButton;
class UShooterScoreboardUI;

/** Result of the match from the local player's point of view */
UENUM(BlueprintType)
enum class EShooterMatchOutcome : uint8
{
	Victory,
	Defeat,
	Draw
};

/**
 *  End of match screen: outcome, final score, match time, replay and menu buttons
 *  Lot 13: outcome banner in the team color, the final scoreboard of the match (real statistics), UShooterUIButton buttons
 *  Lot 22: the screen comes in two times. The title alone first, over the last instant of the match that the game mode
 *  plays slowed (FinaleSeconds); then the match stops and the board comes: scoreboard, what the player did (ratio,
 *  accuracy, best streak, farthest shot), best players, experience counted up to its total. Leaving goes through a black
 *  veil that names the map being loaded
 *  Builds its own layout in C++ when it has none, so it works without a Blueprint asset.
 *  A Blueprint subclass can provide its own layout and bind widgets with the same names
 *  Buttons forward the requests to the owning AShooterPlayerController
 */
UCLASS()
class STRIKEFORCE_API UShooterMatchEndUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** Lot 22: real seconds the title stays alone over the slowed end of the match, before the board */
	static constexpr float FinaleSeconds = 1.6f;

protected:

	/** VICTOIRE / DÉFAITE / ÉGALITÉ */
	UPROPERTY(BlueprintReadOnly, Category="Match End", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> OutcomeText;

	/** Line under the outcome, tinted with the outcome color */
	UPROPERTY(BlueprintReadOnly, Category="Match End", meta = (BindWidgetOptional))
	TObjectPtr<UBorder> OutcomeLine;

	/** Player team final score */
	UPROPERTY(BlueprintReadOnly, Category="Match End", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> AllyScoreText;

	/** Opposing team final score */
	UPROPERTY(BlueprintReadOnly, Category="Match End", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> EnemyScoreText;

	/** Match time */
	UPROPERTY(BlueprintReadOnly, Category="Match End", meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> MatchTimeText;

	/** Starts a new match */
	UPROPERTY(BlueprintReadOnly, Category="Match End")
	TObjectPtr<UShooterUIButton> ReplayButton;

	/** Leaves the match (its label depends on whether a main menu exists) */
	UPROPERTY(BlueprintReadOnly, Category="Match End")
	TObjectPtr<UShooterUIButton> MenuButton;

	/** Lot 13: final scoreboard */
	UPROPERTY(Transient)
	TObjectPtr<UShooterScoreboardUI> Scoreboard;

	/** Lot 21: best players of the match and what the match brought to the player, under the scoreboard */
	UPROPERTY(Transient)
	TObjectPtr<class UVerticalBox> BestPlayersColumn;

	UPROPERTY(Transient)
	TObjectPtr<class UVerticalBox> ProgressColumn;

	/** Lot 22: what the player did in the match, first of the three panels */
	UPROPERTY(Transient)
	TObjectPtr<class UVerticalBox> StatsColumn;

	/** Lot 21: fills the panels from the game state and the progression of the player */
	void FillProgression();

	/** Lot 22: fills the panel of the player from the statistics of its controller */
	void FillPlayerStats();

public:

	/** Lot 21, tests: experience shown on the screen, level shown, number of best players listed */
	UFUNCTION(BlueprintPure, Category="Match End")
	int32 GetShownXP() const { return ShownXP; }

	UFUNCTION(BlueprintPure, Category="Match End")
	int32 GetShownLevel() const { return ShownLevel; }

	UFUNCTION(BlueprintPure, Category="Match End")
	int32 GetShownBestPlayers() const { return ShownBestPlayers; }

	/** Lot 22, tests: lines of the panel of the player, accuracy it shows in percent (-1 without a shot) */
	UFUNCTION(BlueprintPure, Category="Match End")
	int32 GetShownStatLines() const { return ShownStatLines; }

	UFUNCTION(BlueprintPure, Category="Match End")
	int32 GetShownAccuracy() const { return ShownAccuracy; }

	/** Lot 22, tests: real seconds since the screen came, whether the board is there (after the title alone), the
	 *  experience the counter shows right now, opacity of the veil on the board, of the black veil of the exit */
	UFUNCTION(BlueprintPure, Category="Match End")
	float GetAge() const { return Age; }

	UFUNCTION(BlueprintPure, Category="Match End")
	bool IsBoardShown() const { return bBoardShown; }

	UFUNCTION(BlueprintPure, Category="Match End")
	int32 GetCountedXP() const { return CountedXP; }

	UFUNCTION(BlueprintPure, Category="Match End")
	float GetBackdropOpacity() const;

	/** Lot 22, tests: how far under its place the title is drawn (in the middle of the screen while it is alone, 0 after) */
	UFUNCTION(BlueprintPure, Category="Match End")
	float GetTitleOffset() const { return TitleOffset; }

	UFUNCTION(BlueprintPure, Category="Match End")
	float GetLeaveOpacity() const;

protected:

	int32 ShownXP = 0;
	int32 ShownLevel = 0;
	int32 ShownBestPlayers = 0;
	int32 ShownStatLines = 0;
	int32 ShownAccuracy = -1;
	int32 CountedXP = 0;

	/** Lot 13: banner behind the outcome, in its color */
	UPROPERTY(Transient)
	TObjectPtr<UBorder> OutcomeBanner;

	/** Lot 22: the veil over the match, the banner with its line, the row of buttons */
	UPROPERTY(Transient)
	TObjectPtr<UBorder> Backdrop;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> BannerStack;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> ButtonsRow;

	/** Lot 22: the experience counter and the filled part of the level bar */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> XPValueText;

	UPROPERTY(Transient)
	TObjectPtr<USizeBox> XPBarFill;

	/** Lot 22: black veil of the exit, with the name of what is loading */
	UPROPERTY(Transient)
	TObjectPtr<UBorder> LeaveVeil;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> LeaveText;

	/** Entry transitions */
	TArray<ShooterUIStyle::FTween> Tweens;

	/** Real seconds since the screen came */
	float Age = 0.0f;

	bool bBoardShown = false;
	float TitleOffset = 0.0f;

	/** Share of the level bar before and after the match */
	float XPBarFrom = 0.0f;
	float XPBarTo = 0.0f;

	/** Exit: seconds since a button was pressed (negative before), where it goes, done */
	float LeaveAge = -1.0f;
	bool bLeaveToMenu = false;
	bool bLeft = false;

	/** Starts the exit under the black veil */
	void StartLeaving(bool bToMenu);

public:

	/** Fills the screen with the match result */
	UFUNCTION(BlueprintCallable, Category="Match End")
	void ShowResult(EShooterMatchOutcome Outcome, int32 AllyScore, int32 EnemyScore, float MatchTime, bool bCanReturnToMenu);

	/** Returns a widget by name: ReplayButton, MenuButton. For Blueprints and the automated tests */
	UFUNCTION(BlueprintPure, Category="Match End")
	UWidget* FindNamedWidget(FName WidgetName) const { return GetWidgetFromName(WidgetName); }

	/** Title shown: VICTOIRE, DÉFAITE or ÉGALITÉ. For the automated tests */
	UFUNCTION(BlueprintPure, Category="Match End")
	FText GetOutcomeTitle() const;

protected:

	/** Builds the default layout if there is none and binds the buttons */
	virtual void NativeOnInitialized() override;

	/** Gives the focus to the screen (the buttons take it when the board comes) */
	virtual void NativeConstruct() override;

	/** Runs the transitions, the counter and the exit */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/** Lets Blueprint add effects when the result is shown */
	UFUNCTION(BlueprintImplementableEvent, Category="Match End", meta = (DisplayName = "On Show Result"))
	void BP_OnShowResult(EShooterMatchOutcome Outcome, int32 AllyScore, int32 EnemyScore, float MatchTime);

	/** Replay button handler */
	UFUNCTION()
	void HandleReplayClicked();

	/** Menu button handler */
	UFUNCTION()
	void HandleMenuClicked();

	/** Disables the buttons once a choice has been made */
	void DisableButtons();
};
