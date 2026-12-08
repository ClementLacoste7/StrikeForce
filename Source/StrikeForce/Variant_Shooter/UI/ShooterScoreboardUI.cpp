// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterScoreboardUI.h"
#include "ShooterGameState.h"
#include "ShooterPlayerController.h"
#include "ShooterUIStyle.h"
#include "StrikeForceGameInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "TimerManager.h"

#define LOCTEXT_NAMESPACE "ShooterScoreboardUI"

namespace ShooterScoreboardLayout
{
	using namespace ShooterUIStyle;

	/** Column widths: rank, name (fills), eliminations, deaths, ratio, score */
	constexpr float RankWidth = 40.0f;
	constexpr float StatWidth = 64.0f;
	constexpr float ScoreWidth = 84.0f;
	constexpr float TeamPanelWidth = 580.0f;
	constexpr float RankingPanelWidth = 900.0f;
	constexpr float InfoPanelWidth = 360.0f;
	constexpr float RowHeight = 40.0f;

	/** Adds a cell of fixed width (0: fills) to a row */
	void AddCell(UWidgetTree* WidgetTree, UHorizontalBox* Row, UWidget* Content, float Width, EHorizontalAlignment Align)
	{
		USizeBox* Cell = WidgetTree->ConstructWidget<USizeBox>();

		if (Width > 0.0f)
		{
			Cell->SetWidthOverride(Width);
		}

		if (USizeBoxSlot* CellSlot = Cast<USizeBoxSlot>(Cell->AddChild(Content)))
		{
			CellSlot->SetHorizontalAlignment(Align);
			CellSlot->SetVerticalAlignment(VAlign_Center);
		}

		UHorizontalBoxSlot* RowSlot = Row->AddChildToHorizontalBox(Cell);
		RowSlot->SetVerticalAlignment(VAlign_Center);

		if (Width <= 0.0f)
		{
			RowSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}

	/** Panel of the scoreboard: translucent dark, tinted with a team color, thin frame */
	UBorder* MakeTintedPanel(UWidgetTree* WidgetTree, const FLinearColor& Tint, UWidget* Child, const FMargin& Padding)
	{
		UBorder* Frame = MakePanel(WidgetTree, Tint.CopyWithNewOpacity(0.45f), FMargin(1.0f));
		UBorder* Panel = MakePanel(WidgetTree, FMath::Lerp(Background, Tint, 0.18f).CopyWithNewOpacity(0.86f), Padding);
		Panel->SetContent(Child);
		Frame->SetContent(Panel);
		return Frame;
	}

	/** Small label over a value, centered (summary of a team, info panel) */
	UVerticalBox* MakeStat(UWidgetTree* WidgetTree, const FText& Label, const FText& Value, float ValueSize = 22.0f)
	{
		UVerticalBox* Stat = WidgetTree->ConstructWidget<UVerticalBox>();
		Stat->AddChildToVerticalBox(MakeLabel(WidgetTree, Label, EFont::Heading, 11.0f, TextMuted, 160, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);
		Stat->AddChildToVerticalBox(MakeLabel(WidgetTree, Value, EFont::Display, ValueSize, Text, 20, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);
		return Stat;
	}
}

FText UShooterScoreboardUI::FormatRatio(int32 Kills, int32 Deaths)
{
	if (Deaths <= 0 && Kills <= 0)
	{
		return FText::FromString(TEXT("—"));
	}

	FNumberFormattingOptions Options;
	Options.MinimumFractionalDigits = 2;
	Options.MaximumFractionalDigits = 2;

	// no death: the eliminations themselves, as most shooters show it (no division by zero)
	return FText::AsNumber(Deaths > 0 ? static_cast<float>(Kills) / Deaths : static_cast<float>(Kills), &Options);
}

void UShooterScoreboardUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	SetVisibility(ESlateVisibility::HitTestInvisible);

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	// dims the game behind, without hiding it
	UBorder* Backdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName("ScoreboardBackdrop"));
	Backdrop->SetBrushColor(Background.CopyWithNewOpacity(0.55f));
	UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
	BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
	BackdropSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	UOverlaySlot* ColumnSlot = Root->AddChildToOverlay(Column);
	ColumnSlot->SetHorizontalAlignment(HAlign_Center);
	ColumnSlot->SetVerticalAlignment(VAlign_Center);

	// title: the mode and the map
	UHorizontalBox* Title = WidgetTree->ConstructWidget<UHorizontalBox>();
	TitleRow = Title;
	UHorizontalBoxSlot* TitleBarSlot = Title->AddChildToHorizontalBox(MakeBar(WidgetTree, Accent, 4.0f, 26.0f));
	TitleBarSlot->SetVerticalAlignment(VAlign_Center);
	TitleBarSlot->SetPadding(FMargin(0.0f, 0.0f, 14.0f, 0.0f));
	TitleText = MakeLabel(WidgetTree, LOCTEXT("Title", "TABLEAU DES SCORES"), EFont::Display, 30.0f, Text, 80);
	Title->AddChildToHorizontalBox(TitleText)->SetVerticalAlignment(VAlign_Center);

	UVerticalBoxSlot* TitleSlot = Column->AddChildToVerticalBox(Title);
	TitleSlot->SetHorizontalAlignment(HAlign_Center);
	TitleSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 18.0f));

	Content = WidgetTree->ConstructWidget<UVerticalBox>();
	Column->AddChildToVerticalBox(Content)->SetHorizontalAlignment(HAlign_Center);
}

void UShooterScoreboardUI::NativeConstruct()
{
	Super::NativeConstruct();

	if (UWidget* Backdrop = GetWidgetFromName(FName("ScoreboardBackdrop")))
	{
		Backdrop->SetVisibility(bEmbedded ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
	}

	if (TitleRow)
	{
		TitleRow->SetVisibility(bEmbedded ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
	}

	Refresh();

	if (!bEmbedded)
	{
		if (UWorld* World = GetWorld())
		{
			World->GetTimerManager().SetTimer(RefreshTimer, this, &UShooterScoreboardUI::Refresh, RefreshInterval, true);
		}
	}
}

void UShooterScoreboardUI::NativeDestruct()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(RefreshTimer);
	}

	Super::NativeDestruct();
}

void UShooterScoreboardUI::Refresh()
{
	using namespace ShooterUIStyle;

	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	if (!GameState || !Content)
	{
		return;
	}

	const AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer());
	const uint8 AllyTeam = ShooterPC ? ShooterPC->GetPlayerTeamByte() : 0;
	const uint8 EnemyTeam = ShooterTeams::GetOpposingTeam(AllyTeam);
	const bool bTeamMode = GameState->IsTeamMode();

	if (TitleText)
	{
		const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
		const FShooterMapInfo* Map = GameInstance ? GameInstance->FindMap(GameInstance->GetMatchSettings().MapId) : nullptr;
		TitleText->SetText(FText::Format(LOCTEXT("TitleFormat", "{0}  ·  {1}"), UStrikeForceGameInstance::GetModeName(GameState->GetMatchMode()),
			Map ? Map->DisplayName : LOCTEXT("UnknownMap", "CARTE")));
	}

	// best first: eliminations, then fewer deaths
	TArray<const FShooterParticipant*> Participants;

	for (const FShooterParticipant& Participant : GameState->GetParticipants())
	{
		Participants.Add(&Participant);
	}

	Participants.Sort([](const FShooterParticipant& A, const FShooterParticipant& B)
	{
		return A.Kills != B.Kills ? A.Kills > B.Kills : A.Deaths < B.Deaths;
	});

	Content->ClearChildren();
	NumRows = 0;

	UHorizontalBox* Panels = WidgetTree->ConstructWidget<UHorizontalBox>();
	Content->AddChildToVerticalBox(Panels)->SetHorizontalAlignment(HAlign_Center);

	auto AddPanel = [Panels](UWidget* Panel, float RightGap)
	{
		UHorizontalBoxSlot* PanelSlot = Panels->AddChildToHorizontalBox(Panel);
		PanelSlot->SetVerticalAlignment(VAlign_Fill);
		PanelSlot->SetPadding(FMargin(0.0f, 0.0f, RightGap, 0.0f));
	};

	if (bTeamMode)
	{
		TArray<const FShooterParticipant*> Allies;
		TArray<const FShooterParticipant*> Enemies;

		for (const FShooterParticipant* Participant : Participants)
		{
			(Participant->Team == AllyTeam ? Allies : Enemies).Add(Participant);
		}

		AddPanel(BuildTeamPanel(true, GameState->GetTeamScore(AllyTeam), GameState->GetTeamKills(AllyTeam), Allies), 14.0f);
		AddPanel(BuildInfoPanel(), 14.0f);
		AddPanel(BuildTeamPanel(false, GameState->GetTeamScore(EnemyTeam), GameState->GetTeamKills(EnemyTeam), Enemies), 0.0f);
	}
	else
	{
		AddPanel(BuildInfoPanel(), 14.0f);
		AddPanel(BuildRankingPanel(Participants, GameState->GetTopKills(false)), 0.0f);
	}

	// what is not shown, and why
	const AShooterGameState* NoteState = GetWorld() ? GetWorld()->GetGameState<AShooterGameState>() : nullptr;
	UTextBlock* Note = MakeLabel(WidgetTree, NoteState && NoteState->IsDomination()
		? LOCTEXT("NoteDomination", "SCORE : 100 POINTS PAR ÉLIMINATION, 150 PAR DRAPEAU PRIS  ·  PARTIE LOCALE CONTRE DES BOTS : PAS DE PING NI D'ASSISTANCES")
		: LOCTEXT("Note", "SCORE : 100 POINTS PAR ÉLIMINATION  ·  PARTIE LOCALE CONTRE DES BOTS : PAS DE PING NI D'ASSISTANCES"), EFont::Heading, 10.0f, TextMuted.CopyWithNewOpacity(0.8f), 140);
	UVerticalBoxSlot* NoteSlot = Content->AddChildToVerticalBox(Note);
	NoteSlot->SetHorizontalAlignment(HAlign_Center);
	NoteSlot->SetPadding(FMargin(0.0f, 12.0f, 0.0f, 0.0f));
}

UWidget* UShooterScoreboardUI::BuildColumnTitles(bool bRank)
{
	using namespace ShooterUIStyle;
	using namespace ShooterScoreboardLayout;

	UHorizontalBox* Titles = WidgetTree->ConstructWidget<UHorizontalBox>();

	auto Title = [this](const FText& InText, ETextJustify::Type Justify)
	{
		return MakeLabel(WidgetTree, InText, EFont::Heading, 11.0f, TextMuted, 140, Justify, false);
	};

	if (bRank)
	{
		AddCell(WidgetTree, Titles, Title(LOCTEXT("ColRank", "#"), ETextJustify::Center), RankWidth, HAlign_Center);
	}

	AddCell(WidgetTree, Titles, Title(LOCTEXT("ColName", "JOUEUR"), ETextJustify::Left), 0.0f, HAlign_Left);
	AddCell(WidgetTree, Titles, Title(LOCTEXT("ColKills", "ÉLIM."), ETextJustify::Right), StatWidth, HAlign_Right);
	AddCell(WidgetTree, Titles, Title(LOCTEXT("ColDeaths", "MORTS"), ETextJustify::Right), StatWidth, HAlign_Right);
	AddCell(WidgetTree, Titles, Title(LOCTEXT("ColRatio", "K/D"), ETextJustify::Right), StatWidth, HAlign_Right);
	AddCell(WidgetTree, Titles, Title(LOCTEXT("ColScore", "SCORE"), ETextJustify::Right), ScoreWidth, HAlign_Right);

	UBorder* Panel = MakePanel(WidgetTree, FLinearColor::Transparent, FMargin(14.0f, 6.0f, 14.0f, 6.0f));
	Panel->SetContent(Titles);
	return Panel;
}

UWidget* UShooterScoreboardUI::BuildRow(const FShooterParticipant& Participant, int32 Rank, const FLinearColor& TeamColor, bool bRank, bool bLeader)
{
	using namespace ShooterUIStyle;
	using namespace ShooterScoreboardLayout;

	// rows tinted with the team color, the player's row in orange, the others alternate
	const FLinearColor RowColor = Participant.bIsLocalPlayer ? FMath::Lerp(Surface, Accent, 0.22f).CopyWithNewOpacity(0.95f)
		: FMath::Lerp(Surface, TeamColor, Rank % 2 ? 0.30f : 0.22f).CopyWithNewOpacity(0.82f);

	UBorder* RowPanel = MakePanel(WidgetTree, RowColor, FMargin(0.0f));
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	RowPanel->SetContent(Row);

	UHorizontalBoxSlot* EdgeSlot = Row->AddChildToHorizontalBox(MakeBar(WidgetTree, Participant.bIsLocalPlayer ? Accent : TeamColor.CopyWithNewOpacity(0.6f), 3.0f, 0.0f));
	EdgeSlot->SetVerticalAlignment(VAlign_Fill);

	UHorizontalBox* Cells = WidgetTree->ConstructWidget<UHorizontalBox>();
	UHorizontalBoxSlot* CellsSlot = Row->AddChildToHorizontalBox(Cells);
	CellsSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	CellsSlot->SetPadding(FMargin(11.0f, 0.0f, 14.0f, 0.0f));

	const FLinearColor NameColor = Participant.bIsLocalPlayer ? Accent : (Participant.bAlive ? Text : Text * FLinearColor(0.6f, 0.6f, 0.6f, 1.0f));

	if (bRank)
	{
		AddCell(WidgetTree, Cells, MakeLabel(WidgetTree, FText::AsNumber(Rank), EFont::Heading, 15.0f, TextMuted, 0, ETextJustify::Center, false), RankWidth, HAlign_Center);
	}

	// name, a bot tag for the bots, a trophy for the leader of a deathmatch
	UHorizontalBox* NameBox = WidgetTree->ConstructWidget<UHorizontalBox>();
	NameBox->AddChildToHorizontalBox(MakeLabel(WidgetTree, Participant.DisplayName, Participant.bIsLocalPlayer ? EFont::Display : EFont::Bold, 15.0f, NameColor, 40, ETextJustify::Left, false))->SetVerticalAlignment(VAlign_Center);

	if (!Participant.bIsLocalPlayer)
	{
		UHorizontalBoxSlot* TagSlot = NameBox->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("BotTag", "BOT"), EFont::Heading, 9.0f, TextMuted.CopyWithNewOpacity(0.75f), 120, ETextJustify::Left, false));
		TagSlot->SetVerticalAlignment(VAlign_Center);
		TagSlot->SetPadding(FMargin(8.0f, 2.0f, 0.0f, 0.0f));
	}

	if (bLeader)
	{
		UHorizontalBoxSlot* TrophySlot = NameBox->AddChildToHorizontalBox(MakeImage(WidgetTree, GetIcon(TEXT("Trophy")), FVector2D(14.0f, 14.0f), Accent));
		TrophySlot->SetVerticalAlignment(VAlign_Center);
		TrophySlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
	}

	AddCell(WidgetTree, Cells, NameBox, 0.0f, HAlign_Left);

	auto Number = [this](const FText& Value, const FLinearColor& Color)
	{
		return MakeLabel(WidgetTree, Value, EFont::Heading, 17.0f, Color, 0, ETextJustify::Right, false);
	};

	AddCell(WidgetTree, Cells, Number(FText::AsNumber(Participant.Kills), Text), StatWidth, HAlign_Right);
	AddCell(WidgetTree, Cells, Number(FText::AsNumber(Participant.Deaths), Text), StatWidth, HAlign_Right);
	AddCell(WidgetTree, Cells, Number(FormatRatio(Participant.Kills, Participant.Deaths), TextMuted), StatWidth, HAlign_Right);
	AddCell(WidgetTree, Cells, Number(FText::AsNumber(AShooterGameState::GetParticipantScore(Participant)), Text), ScoreWidth, HAlign_Right);

	USizeBox* RowBox = WidgetTree->ConstructWidget<USizeBox>();
	RowBox->SetHeightOverride(RowHeight);
	RowBox->AddChild(RowPanel);

	++NumRows;
	return RowBox;
}

UWidget* UShooterScoreboardUI::BuildTeamPanel(bool bAllies, int32 Score, int32 TeamKills, const TArray<const FShooterParticipant*>& Members)
{
	using namespace ShooterUIStyle;
	using namespace ShooterScoreboardLayout;

	const FLinearColor TeamColor = bAllies ? Ally : Enemy;
	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();

	// header: name, big score
	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, bAllies ? LOCTEXT("YourTeam", "ALLIÉS") : LOCTEXT("EnemyTeam", "ENNEMIS"), EFont::Display, 28.0f, Text, 120, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);

	UBorder* ScoreBand = MakePanel(WidgetTree, TeamColor.CopyWithNewOpacity(0.32f), FMargin(0.0f, 0.0f));
	ScoreBand->SetHorizontalAlignment(HAlign_Center);
	ScoreBand->SetContent(MakeLabel(WidgetTree, FText::AsNumber(Score), EFont::Display, 84.0f, Text, 0, ETextJustify::Center));
	UVerticalBoxSlot* BandSlot = Column->AddChildToVerticalBox(ScoreBand);
	BandSlot->SetHorizontalAlignment(HAlign_Fill);
	BandSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 10.0f));

	// summary of the team
	UHorizontalBox* Summary = WidgetTree->ConstructWidget<UHorizontalBox>();
	UHorizontalBoxSlot* KillsSlot = Summary->AddChildToHorizontalBox(MakeStat(WidgetTree, LOCTEXT("TeamKills", "ÉLIMINATIONS"), FText::AsNumber(TeamKills)));
	KillsSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	Summary->AddChildToHorizontalBox(MakeSeparator(WidgetTree, true, 40.0f))->SetVerticalAlignment(VAlign_Center);
	UHorizontalBoxSlot* GoalSlot = Summary->AddChildToHorizontalBox(MakeStat(WidgetTree, LOCTEXT("TeamGoal", "OBJECTIF"),
		GameState && GameState->HasScoreLimit() ? FText::AsNumber(GameState->GetTargetScore()) : FText::FromString(TEXT("—"))));
	GoalSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	Column->AddChildToVerticalBox(Summary)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 10.0f));

	Column->AddChildToVerticalBox(BuildColumnTitles(false));

	int32 Rank = 0;

	for (const FShooterParticipant* Member : Members)
	{
		Column->AddChildToVerticalBox(BuildRow(*Member, ++Rank, TeamColor, false, false))->SetPadding(FMargin(0.0f, 3.0f, 0.0f, 0.0f));
	}

	if (Members.IsEmpty())
	{
		UBorder* Empty = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.6f), FMargin(16.0f, 12.0f));
		Empty->SetContent(MakeLabel(WidgetTree, LOCTEXT("NoParticipant", "AUCUN PARTICIPANT"), EFont::Heading, 13.0f, TextMuted, 160));
		Column->AddChildToVerticalBox(Empty)->SetPadding(FMargin(0.0f, 3.0f, 0.0f, 0.0f));
	}

	USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
	Box->SetWidthOverride(TeamPanelWidth);
	Box->AddChild(MakeTintedPanel(WidgetTree, TeamColor, Column, FMargin(14.0f, 14.0f, 14.0f, 16.0f)));
	return Box;
}

UWidget* UShooterScoreboardUI::BuildRankingPanel(const TArray<const FShooterParticipant*>& Ranking, int32 WinnerKills)
{
	using namespace ShooterUIStyle;
	using namespace ShooterScoreboardLayout;

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Ranking", "CLASSEMENT"), EFont::Display, 28.0f, Text, 120, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);
	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("RankingCaption", "CHACUN POUR SOI"), EFont::Heading, 12.0f, TextMuted, 200, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);
	Column->AddChildToVerticalBox(BuildColumnTitles(true))->SetPadding(FMargin(0.0f, 12.0f, 0.0f, 0.0f));

	int32 Rank = 0;

	for (const FShooterParticipant* Participant : Ranking)
	{
		const bool bLeader = WinnerKills > 0 && Participant->Kills == WinnerKills;
		Column->AddChildToVerticalBox(BuildRow(*Participant, ++Rank, Participant->bIsLocalPlayer ? Ally : Enemy, true, bLeader))->SetPadding(FMargin(0.0f, 3.0f, 0.0f, 0.0f));
	}

	USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
	Box->SetWidthOverride(RankingPanelWidth);
	Box->AddChild(MakeTintedPanel(WidgetTree, Steel, Column, FMargin(14.0f, 14.0f, 14.0f, 16.0f)));
	return Box;
}

UWidget* UShooterScoreboardUI::BuildInfoPanel()
{
	using namespace ShooterUIStyle;
	using namespace ShooterScoreboardLayout;

	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const FShooterMatchSettings Settings = GameInstance ? GameInstance->GetMatchSettings() : FShooterMatchSettings();
	const FShooterMapInfo* Map = GameInstance ? GameInstance->FindMap(Settings.MapId) : nullptr;
	const float PreviewWidth = InfoPanelWidth - 30.0f;

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();

	// picture of the map
	if (UTexture2D* Preview = Map ? Map->Preview.LoadSynchronous() : nullptr)
	{
		USizeBox* PreviewBox = WidgetTree->ConstructWidget<USizeBox>();
		PreviewBox->SetWidthOverride(PreviewWidth);
		PreviewBox->SetHeightOverride(PreviewWidth * 9.0f / 16.0f);
		PreviewBox->AddChild(MakeImage(WidgetTree, Preview, FVector2D(PreviewWidth, PreviewWidth * 9.0f / 16.0f), FLinearColor(0.85f, 0.85f, 0.85f, 1.0f)));
		Column->AddChildToVerticalBox(PreviewBox)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));
	}

	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, Map ? Map->DisplayName : FText::FromName(Settings.MapId), EFont::Display, 26.0f, Text, 60));
	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, GameState ? UStrikeForceGameInstance::GetModeName(GameState->GetMatchMode()) : FText::GetEmpty(), EFont::Heading, 13.0f, Accent, 160))
		->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 16.0f));

	// time: what is left, or what was played without a time limit
	if (GameState)
	{
		const bool bCountdown = GameState->HasTimeLimit();
		const int32 Seconds = bCountdown ? FMath::CeilToInt(GameState->GetRemainingMatchTime()) : FMath::FloorToInt(GameState->GetElapsedMatchTime());

		UHorizontalBox* Times = WidgetTree->ConstructWidget<UHorizontalBox>();
		UHorizontalBoxSlot* TimeSlot = Times->AddChildToHorizontalBox(MakeStat(WidgetTree, bCountdown ? LOCTEXT("TimeLeft", "TEMPS RESTANT") : LOCTEXT("TimePlayed", "TEMPS DE JEU"), FormatTime(Seconds), 30.0f));
		TimeSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		UHorizontalBoxSlot* LimitSlot = Times->AddChildToHorizontalBox(MakeStat(WidgetTree, LOCTEXT("ScoreLimit", "LIMITE DE SCORE"),
			GameState->HasScoreLimit() ? FText::AsNumber(GameState->GetTargetScore()) : FText::FromString(TEXT("—")), 30.0f));
		LimitSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		Column->AddChildToVerticalBox(Times)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 16.0f));
	}

	Column->AddChildToVerticalBox(MakeSeparator(WidgetTree, false, 0.0f))->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));

	auto AddLine = [this, Column](const FText& Label, const FText& Value)
	{
		UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
		UHorizontalBoxSlot* LabelSlot = Line->AddChildToHorizontalBox(MakeLabel(WidgetTree, Label, EFont::Heading, 12.0f, TextMuted, 140));
		LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		Line->AddChildToHorizontalBox(MakeLabel(WidgetTree, Value, EFont::Heading, 13.0f, Text, 80, ETextJustify::Right));
		Column->AddChildToVerticalBox(Line)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));
	};

	AddLine(LOCTEXT("InfoBots", "BOTS"), FText::AsNumber(Settings.BotCount));
	AddLine(LOCTEXT("InfoDifficulty", "DIFFICULTÉ"), UStrikeForceGameInstance::GetDifficultyName(Settings.Difficulty));

	if (GameState && !GameState->IsTeamMode())
	{
		const int32 LocalIndex = GameState->GetLocalParticipantIndex();
		const int32 LocalKills = GameState->GetParticipants().IsValidIndex(LocalIndex) ? GameState->GetParticipants()[LocalIndex].Kills : 0;
		AddLine(LOCTEXT("InfoLeader", "MEILLEUR SCORE"), FText::AsNumber(GameState->GetTopKills(false)));
		AddLine(LOCTEXT("InfoYou", "VOS ÉLIMINATIONS"), FText::AsNumber(LocalKills));
	}

	USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
	Box->SetWidthOverride(InfoPanelWidth);
	Box->AddChild(MakeTintedPanel(WidgetTree, Steel, Column, FMargin(14.0f, 14.0f, 14.0f, 14.0f)));
	return Box;
}

#undef LOCTEXT_NAMESPACE
