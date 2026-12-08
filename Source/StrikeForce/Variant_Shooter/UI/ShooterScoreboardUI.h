// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterScoreboardUI.generated.h"

class UBorder;
class UTextBlock;
class UVerticalBox;
class UWidget;
struct FShooterParticipant;

/**
 *  Scoreboard (Lot 14, after the scoreboard reference): every participant of the match (the player and the bots) with the
 *  statistics really recorded by AShooterGameState: eliminations, deaths, K/D ratio and score (100 points per elimination,
 *  the only scoring action of these modes).
 *  - Team deathmatch: the allies on the left, the enemies on the right, each with its big score and its total eliminations;
 *    in the middle, the map and the rules of the match.
 *  - Deathmatch: one ranking of every participant, with the same middle panel.
 *  Assists are not tracked; ping has no meaning in a local match against bots: neither is shown.
 *  Shown while the scoreboard key is held (AShooterPlayerController) and in the end of match screen. Never takes the input
 */
UCLASS()
class STRIKEFORCE_API UShooterScoreboardUI : public UUserWidget
{
	GENERATED_BODY()

public:

	/** Reads the match data again and rebuilds the rows */
	UFUNCTION(BlueprintCallable, Category="Scoreboard")
	void Refresh();

	/** Number of rows shown, both teams (for the tests) */
	UFUNCTION(BlueprintPure, Category="Scoreboard")
	int32 GetNumRows() const { return NumRows; }

	/** End of match: no title, no backdrop of its own, no periodic refresh */
	void SetEmbedded(bool bInEmbedded) { bEmbedded = bInEmbedded; }

	/** K/D ratio as shown: eliminations / deaths, the eliminations without any death, a dash without either */
	static FText FormatRatio(int32 Kills, int32 Deaths);

protected:

	/** Refresh rate while on screen */
	UPROPERTY(EditAnywhere, Category="Scoreboard", meta = (ClampMin = 0.1, ClampMax = 2, Units = "s"))
	float RefreshInterval = 0.5f;

	/** Layout rebuilt when the mode changes: team panels or one ranking */
	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> Content;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> TitleRow;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> TitleText;

	FTimerHandle RefreshTimer;

	int32 NumRows = 0;

	bool bEmbedded = false;

	virtual void NativeOnInitialized() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	/** Panel of a team: name, big score, total eliminations, rows of its members */
	UWidget* BuildTeamPanel(bool bAllies, int32 Score, int32 TeamKills, const TArray<const FShooterParticipant*>& Members);

	/** Ranking of every participant (deathmatch) */
	UWidget* BuildRankingPanel(const TArray<const FShooterParticipant*>& Ranking, int32 WinnerKills);

	/** Middle panel: map, mode, time, limits */
	UWidget* BuildInfoPanel();

	/** Titles of the columns */
	UWidget* BuildColumnTitles(bool bRank);

	/** Row of a participant */
	UWidget* BuildRow(const FShooterParticipant& Participant, int32 Rank, const FLinearColor& TeamColor, bool bRank, bool bLeader);
};
