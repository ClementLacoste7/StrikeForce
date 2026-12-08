// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterMatchEndUI.h"
#include "ShooterUIStyle.h"
#include "ShooterPlayerController.h"
#include "ShooterUIButton.h"
#include "ShooterScoreboardUI.h"
#include "ShooterGameState.h"
#include "ShooterProgression.h"
#include "StrikeForceGameInstance.h"
#include "Engine/World.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateColorBrush.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Styling/SlateTypes.h"

#include "StrikeForceAudioSubsystem.h"

#define LOCTEXT_NAMESPACE "ShooterMatchEndUI"

namespace ShooterMatchEndPrivate
{
	/** Width of each of the three panels under the scoreboard, and of the level bar inside the last one */
	constexpr float PanelWidth = 400.0f;
	constexpr float BarWidth = PanelWidth - 44.0f;

	/** Veil over the match: light under the title alone, dense under the board */
	constexpr float FinaleVeil = 0.3f;
	constexpr float BoardVeil = 0.82f;
	constexpr float BoardFadeTime = 0.4f;

	/** The experience counts up to its total this long after the board came, in this time */
	constexpr float CountDelay = 0.5f;
	constexpr float CountTime = 1.2f;

	/** Exit: the black veil closes in this time, the level opens a little after (the veil is drawn first) */
	constexpr float LeaveFadeTime = 0.3f;
	constexpr float LeaveTime = 0.45f;
}

void UShooterMatchEndUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	SetIsFocusable(true);

	if (WidgetTree && !WidgetTree->RootWidget)
	{
		using namespace ShooterUIStyle;
		using namespace ShooterMatchEndPrivate;

		UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
		WidgetTree->RootWidget = Root;

		// the match behind, dimmed: lightly while it still moves under the title, more under the board
		Backdrop = MakePanel(WidgetTree, Background.CopyWithNewOpacity(FinaleVeil), FMargin(0.0f));
		UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
		BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
		BackdropSlot->SetVerticalAlignment(VAlign_Fill);

		UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
		UOverlaySlot* ColumnSlot = Root->AddChildToOverlay(Column);
		ColumnSlot->SetHorizontalAlignment(HAlign_Center);
		ColumnSlot->SetVerticalAlignment(VAlign_Center);

		// outcome banner: FIN DE MATCH, VICTOIRE / DÉFAITE / ÉGALITÉ, final score and time
		OutcomeBanner = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.9f), FMargin(36.0f, 8.0f));
		OutcomeBanner->SetHorizontalAlignment(HAlign_Center);

		UVerticalBox* BannerColumn = WidgetTree->ConstructWidget<UVerticalBox>();
		OutcomeBanner->SetContent(BannerColumn);

		BannerColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("MatchOver", "FIN DE MATCH"), EFont::Heading, 13.0f, TextMuted, 400, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);

		OutcomeText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 54.0f, Text, 160, ETextJustify::Center);
		BannerColumn->AddChildToVerticalBox(OutcomeText)->SetHorizontalAlignment(HAlign_Center);

		UHorizontalBox* ScoreRow = WidgetTree->ConstructWidget<UHorizontalBox>();
		AllyScoreText = MakeLabel(WidgetTree, FText::AsNumber(0), EFont::Display, 34.0f, Ally, 0);
		EnemyScoreText = MakeLabel(WidgetTree, FText::AsNumber(0), EFont::Display, 34.0f, Enemy, 0);
		ScoreRow->AddChildToHorizontalBox(AllyScoreText)->SetVerticalAlignment(VAlign_Center);
		UHorizontalBoxSlot* DashSlot = ScoreRow->AddChildToHorizontalBox(MakeLabel(WidgetTree, FText::FromString(TEXT("–")), EFont::Display, 28.0f, TextMuted, 0));
		DashSlot->SetVerticalAlignment(VAlign_Center);
		DashSlot->SetPadding(FMargin(18.0f, 0.0f));
		ScoreRow->AddChildToHorizontalBox(EnemyScoreText)->SetVerticalAlignment(VAlign_Center);
		BannerColumn->AddChildToVerticalBox(ScoreRow)->SetHorizontalAlignment(HAlign_Center);

		MatchTimeText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, TextMuted, 260, ETextJustify::Center);
		BannerColumn->AddChildToVerticalBox(MatchTimeText)->SetHorizontalAlignment(HAlign_Center);

		// colored line under the banner
		USizeBox* LineBox = MakeBar(WidgetTree, Text, 0.0f, 3.0f);
		OutcomeLine = Cast<UBorder>(LineBox->GetContent());

		UVerticalBox* BannerBox = WidgetTree->ConstructWidget<UVerticalBox>();
		BannerBox->AddChildToVerticalBox(OutcomeBanner)->SetHorizontalAlignment(HAlign_Fill);
		BannerBox->AddChildToVerticalBox(LineBox)->SetHorizontalAlignment(HAlign_Fill);
		BannerBox->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
		BannerStack = BannerBox;

		UVerticalBoxSlot* BannerSlot = Column->AddChildToVerticalBox(BannerBox);
		BannerSlot->SetHorizontalAlignment(HAlign_Center);
		BannerSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));

		// final scoreboard of the match
		Scoreboard = WidgetTree->ConstructWidget<UShooterScoreboardUI>(UShooterScoreboardUI::StaticClass(), FName("FinalScoreboard"));
		Scoreboard->SetEmbedded(true);
		UVerticalBoxSlot* ScoreboardSlot = Column->AddChildToVerticalBox(Scoreboard);
		ScoreboardSlot->SetHorizontalAlignment(HAlign_Center);

		// Lot 22: what the player did; Lot 21: best players of the match, and what the match brought to the player
		UHorizontalBox* Panels = WidgetTree->ConstructWidget<UHorizontalBox>();

		for (int32 PanelIndex = 0; PanelIndex < 3; ++PanelIndex)
		{
			UBorder* Panel = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.9f), FMargin(22.0f, 10.0f));
			USizeBox* PanelBox = WidgetTree->ConstructWidget<USizeBox>();
			PanelBox->SetWidthOverride(PanelWidth);
			PanelBox->SetContent(Panel);
			UVerticalBox* PanelColumn = WidgetTree->ConstructWidget<UVerticalBox>();
			Panel->SetContent(PanelColumn);
			(PanelIndex == 0 ? StatsColumn : (PanelIndex == 1 ? BestPlayersColumn : ProgressColumn)) = PanelColumn;
			Panels->AddChildToHorizontalBox(PanelBox)->SetPadding(FMargin(PanelIndex == 0 ? 0.0f : 12.0f, 0.0f, 0.0f, 0.0f));
		}

		UVerticalBoxSlot* PanelsSlot = Column->AddChildToVerticalBox(Panels);
		PanelsSlot->SetHorizontalAlignment(HAlign_Center);
		PanelsSlot->SetPadding(FMargin(0.0f, 10.0f, 0.0f, 0.0f));

		// buttons
		UHorizontalBox* Buttons = WidgetTree->ConstructWidget<UHorizontalBox>();
		ButtonsRow = Buttons;

		ReplayButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("ReplayButton"));
		ReplayButton->Setup(EShooterUIButtonStyle::Primary, LOCTEXT("Replay", "REJOUER"), FText::GetEmpty(), nullptr, 280.0f, 54.0f);
		UHorizontalBoxSlot* ReplaySlot = Buttons->AddChildToHorizontalBox(ReplayButton);
		ReplaySlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));

		MenuButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("MenuButton"));
		MenuButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("ReturnToMenu", "RETOUR AU MENU"), FText::GetEmpty(), nullptr, 280.0f, 54.0f);
		MenuButton->SetPressSound(EStrikeForceUISound::Confirm);
		Buttons->AddChildToHorizontalBox(MenuButton);

		UVerticalBoxSlot* ButtonsSlot = Column->AddChildToVerticalBox(Buttons);
		ButtonsSlot->SetHorizontalAlignment(HAlign_Center);
		ButtonsSlot->SetPadding(FMargin(0.0f, 14.0f, 0.0f, 0.0f));

		// Lot 22: the title first, alone; the board after the slowed end of the match
		// (the title is moved by NativeTick: in the middle of the screen while it is alone, up to its place with the board)
		BannerBox->SetRenderOpacity(0.0f);
		Tweens.Add(MakeEnterTween(Scoreboard, FVector2D(0.0f, 18.0f), 0.3f, FinaleSeconds));
		Tweens.Add(MakeEnterTween(Panels, FVector2D(0.0f, 18.0f), 0.3f, FinaleSeconds + 0.1f));
		Tweens.Add(MakeEnterTween(Buttons, FVector2D(0.0f, 18.0f), 0.3f, FinaleSeconds + 0.2f));

		// black veil of the exit, over everything, with what is loading
		LeaveVeil = MakePanel(WidgetTree, FLinearColor::Black, FMargin(0.0f));
		LeaveVeil->SetHorizontalAlignment(HAlign_Center);
		LeaveVeil->SetVerticalAlignment(VAlign_Center);
		LeaveText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 15.0f, TextMuted, 420, ETextJustify::Center);
		LeaveVeil->SetContent(LeaveText);
		LeaveVeil->SetRenderOpacity(0.0f);
		LeaveVeil->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* VeilSlot = Root->AddChildToOverlay(LeaveVeil);
		VeilSlot->SetHorizontalAlignment(HAlign_Fill);
		VeilSlot->SetVerticalAlignment(VAlign_Fill);
	}

	if (ReplayButton)
	{
		ReplayButton->OnClicked.AddDynamic(this, &UShooterMatchEndUI::HandleReplayClicked);
	}

	if (MenuButton)
	{
		MenuButton->OnClicked.AddDynamic(this, &UShooterMatchEndUI::HandleMenuClicked);
	}

	// no choice under the title alone: the buttons wake up with the board
	DisableButtons();
}

void UShooterMatchEndUI::NativeConstruct()
{
	Super::NativeConstruct();

	SetFocus();
}

void UShooterMatchEndUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	using namespace ShooterMatchEndPrivate;

	ShooterUIStyle::TickTweens(Tweens, InDeltaTime);

	// real time: the screen lives through the slow motion and the pause. A hitch does not skip a step
	const float Step = FMath::Min(InDeltaTime, 0.1f);
	Age += Step;

	// the title lands in the middle of the screen, larger, and stays there while it is alone; it goes up to its place
	// over the board when the board comes
	if (BannerStack)
	{
		const float Land = 1.0f - FMath::Clamp(Age / 0.45f, 0.0f, 1.0f);
		const float Up = FMath::InterpEaseInOut(0.0f, 1.0f, FMath::Clamp((Age - FinaleSeconds + 0.1f) / 0.45f, 0.0f, 1.0f), 2.0f);
		const float Scale = FMath::Lerp(1.3f, 1.0f, Up) + 0.3f * Land * Land;

		// where the layout puts the title (render transforms left out), against a little above the middle of the screen
		const FGeometry& BannerGeometry = BannerStack->GetCachedGeometry();
		const float LayoutScale = FMath::Max(MyGeometry.GetAccumulatedLayoutTransform().GetScale(), 0.01f);
		const float Center = (BannerGeometry.GetAccumulatedLayoutTransform().GetTranslation().Y - MyGeometry.GetAccumulatedLayoutTransform().GetTranslation().Y) / LayoutScale
			+ BannerGeometry.GetLocalSize().Y * 0.5f;
		const float Down = BannerGeometry.GetLocalSize().Y > 1.0f ? FMath::Max(MyGeometry.GetLocalSize().Y * 0.4f - Center, 0.0f) : 0.0f;

		TitleOffset = Down * (1.0f - Up);
		BannerStack->SetRenderScale(FVector2D(Scale, Scale));
		BannerStack->SetRenderTranslation(FVector2D(0.0f, TitleOffset));
		BannerStack->SetRenderOpacity(FMath::Clamp(Age / 0.2f, 0.0f, 1.0f));
	}

	// the veil closes on the match when the board comes
	if (Backdrop)
	{
		const float Board = FMath::Clamp((Age - FinaleSeconds) / BoardFadeTime, 0.0f, 1.0f);
		Backdrop->SetBrushColor(ShooterUIStyle::Background.CopyWithNewOpacity(FMath::Lerp(FinaleVeil, BoardVeil, Board)));
	}

	if (!bBoardShown && Age >= FinaleSeconds)
	{
		bBoardShown = true;

		if (ReplayButton)
		{
			ReplayButton->SetIsEnabled(true);
			ReplayButton->FocusButton();
		}

		if (MenuButton)
		{
			MenuButton->SetIsEnabled(true);
		}
	}

	// the experience counts up to its total, the level bar follows
	if (ShownXP > 0 || XPBarTo > 0.0f)
	{
		const float Count = FMath::Clamp((Age - FinaleSeconds - CountDelay) / CountTime, 0.0f, 1.0f);
		const float Eased = 1.0f - FMath::Cube(1.0f - Count);
		const int32 Value = FMath::RoundToInt(ShownXP * Eased);

		if (XPValueText && Value != CountedXP)
		{
			XPValueText->SetText(FText::Format(LOCTEXT("XPTotal", "+{0} XP"), FText::AsNumber(Value)));
		}

		CountedXP = Value;

		if (XPBarFill)
		{
			XPBarFill->SetWidthOverride(FMath::Max(BarWidth * FMath::Lerp(XPBarFrom, XPBarTo, Eased), 2.0f));
		}
	}

	// exit: the veil closes, then the level opens
	if (LeaveAge >= 0.0f)
	{
		LeaveAge += Step;

		if (LeaveVeil)
		{
			LeaveVeil->SetRenderOpacity(FMath::Clamp(LeaveAge / LeaveFadeTime, 0.0f, 1.0f));
		}

		if (!bLeft && LeaveAge >= LeaveTime)
		{
			bLeft = true;

			if (AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer()))
			{
				if (bLeaveToMenu)
				{
					ShooterPC->RequestReturnToMainMenu();
				}
				else
				{
					ShooterPC->RequestRestartMatch();
				}
			}
		}
	}
}

void UShooterMatchEndUI::ShowResult(EShooterMatchOutcome Outcome, int32 AllyScore, int32 EnemyScore, float MatchTime, bool bCanReturnToMenu)
{
	FText Title;
	FLinearColor Color = ShooterUIStyle::TextColor;

	switch (Outcome)
	{
	case EShooterMatchOutcome::Victory:
		Title = LOCTEXT("Victory", "VICTOIRE");
		Color = ShooterUIStyle::AllyColor;
		break;

	case EShooterMatchOutcome::Defeat:
		Title = LOCTEXT("Defeat", "DÉFAITE");
		Color = ShooterUIStyle::EnemyColor;
		break;

	default:
		Title = LOCTEXT("Draw", "ÉGALITÉ");
		break;
	}

	if (OutcomeText)
	{
		OutcomeText->SetText(Title);
		OutcomeText->SetColorAndOpacity(FSlateColor(Color));
	}

	if (OutcomeLine)
	{
		OutcomeLine->SetBrushColor(Color.CopyWithNewOpacity(0.9f));
	}

	if (OutcomeBanner)
	{
		OutcomeBanner->SetBrushColor((Color * FLinearColor(0.22f, 0.22f, 0.22f, 1.0f)).CopyWithNewOpacity(0.92f));
	}

	if (Scoreboard)
	{
		Scoreboard->Refresh();
	}

	FillPlayerStats();
	FillProgression();

	if (AllyScoreText)
	{
		AllyScoreText->SetText(FText::AsNumber(AllyScore));
	}

	if (EnemyScoreText)
	{
		EnemyScoreText->SetText(FText::AsNumber(EnemyScore));
	}

	if (MatchTimeText)
	{
		// Lot 14: what the two numbers are, by mode
		const UWorld* World = GetWorld();
		const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;
		const bool bTeamMode = !GameState || GameState->IsTeamMode();

		MatchTimeText->SetText(FText::Format(LOCTEXT("MatchTime", "{0}  ·  TEMPS DE JEU  {1}"),
			bTeamMode ? LOCTEXT("TeamScores", "ALLIÉS – ENNEMIS") : LOCTEXT("DMScores", "VOS ÉLIMINATIONS – MEILLEUR ADVERSAIRE"),
			ShooterUIStyle::FormatTime(FMath::RoundToInt(MatchTime))));
	}

	// until the main menu exists, the menu button leaves the game
	if (MenuButton)
	{
		MenuButton->SetLabel(bCanReturnToMenu ? LOCTEXT("ReturnToMenu", "RETOUR AU MENU") : LOCTEXT("Quit", "QUITTER"));
	}

	// result sting, once, as the screen appears
	const EStrikeForceUISound Sting = (Outcome == EShooterMatchOutcome::Victory) ? EStrikeForceUISound::Victory
		: (Outcome == EShooterMatchOutcome::Defeat) ? EStrikeForceUISound::Defeat : EStrikeForceUISound::Draw;
	UStrikeForceAudioSubsystem::PlayInterfaceSound(this, Sting);

	BP_OnShowResult(Outcome, AllyScore, EnemyScore, MatchTime);
}

void UShooterMatchEndUI::FillPlayerStats()
{
	using namespace ShooterUIStyle;

	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;
	const AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer());

	if (!StatsColumn || !GameState || !ShooterPC)
	{
		return;
	}

	const TArray<FShooterParticipant>& Participants = GameState->GetParticipants();
	const int32 LocalIndex = GameState->GetLocalParticipantIndex();
	const FShooterParticipant Me = Participants.IsValidIndex(LocalIndex) ? Participants[LocalIndex] : FShooterParticipant();
	const FShooterPlayerMatchStats& Stats = ShooterPC->GetMatchStats();

	StatsColumn->ClearChildren();
	StatsColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("YourMatch", "VOTRE MATCH"), EFont::Heading, 11.0f, TextMuted, 300))->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));

	ShownStatLines = 0;

	auto AddLine = [this](const FText& Label, const FText& Value, bool bStrong)
	{
		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
		UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Label, EFont::Heading, 10.5f, Text.CopyWithNewOpacity(0.88f), 120));
		LabelSlot->SetVerticalAlignment(VAlign_Center);
		LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Value, EFont::Display, bStrong ? 20.0f : 15.0f, bStrong ? Accent : Text, 20))->SetVerticalAlignment(VAlign_Center);
		StatsColumn->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.0f, 1.0f));
		++ShownStatLines;
	};

	const FText None = FText::FromString(TEXT("–"));

	FNumberFormattingOptions TwoDigits;
	TwoDigits.SetMinimumFractionalDigits(2);
	TwoDigits.SetMaximumFractionalDigits(2);

	// eliminations for one death (the eliminations themselves when the player never died)
	AddLine(LOCTEXT("StatRatio", "RATIO ÉLIMINATIONS / MORTS"), FText::AsNumber(static_cast<float>(Me.Kills) / FMath::Max(Me.Deaths, 1), &TwoDigits), true);

	// shots that hurt an enemy out of the shots fired
	ShownAccuracy = Stats.ShotsFired > 0 ? FMath::Clamp(FMath::RoundToInt(100.0f * Stats.ShotsHit / Stats.ShotsFired), 0, 100) : -1;
	AddLine(LOCTEXT("StatAccuracy", "PRÉCISION"), ShownAccuracy >= 0 ? FText::Format(LOCTEXT("StatPercent", "{0} %"), FText::AsNumber(ShownAccuracy)) : None, false);

	AddLine(LOCTEXT("StatHeadshots", "ÉLIMINATIONS À LA TÊTE"), FText::AsNumber(Stats.HeadshotEliminations), false);
	AddLine(LOCTEXT("StatStreak", "MEILLEURE SÉRIE"), FText::AsNumber(Stats.BestStreak), false);
	AddLine(LOCTEXT("StatLongest", "TIR LE PLUS LOINTAIN"), Stats.LongestElimination > 0.0f
		? FText::Format(LOCTEXT("StatMeters", "{0} m"), FText::AsNumber(FMath::RoundToInt(Stats.LongestElimination))) : None, false);

	if (GameState->IsDomination())
	{
		AddLine(LOCTEXT("StatFlags", "DRAPEAUX PRIS"), FText::AsNumber(Me.Captures), false);
	}
}

void UShooterMatchEndUI::FillProgression()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchEndPrivate;

	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	if (BestPlayersColumn && GameState)
	{
		BestPlayersColumn->ClearChildren();
		BestPlayersColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("BestPlayers", "MEILLEURS JOUEURS"), EFont::Heading, 11.0f, TextMuted, 300))->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));

		// the three best scores of the match, both teams together; equal scores: fewer deaths first
		TArray<FShooterParticipant> Ranked = GameState->GetParticipants();
		Ranked.Sort([](const FShooterParticipant& A, const FShooterParticipant& B) { return A.Kills != B.Kills ? A.Kills > B.Kills : A.Deaths < B.Deaths; });
		ShownBestPlayers = FMath::Min(Ranked.Num(), 3);

		for (int32 Rank = 0; Rank < ShownBestPlayers; ++Rank)
		{
			const FShooterParticipant& Player = Ranked[Rank];
			const FLinearColor Color = Player.bIsLocalPlayer ? Accent : (Player.Team == 0 || !GameState->IsTeamMode() ? Ally : Enemy);

			UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
			Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, FText::AsNumber(Rank + 1), EFont::Display, 24.0f, Rank == 0 ? Accent : TextMuted, 0))->SetVerticalAlignment(VAlign_Center);
			UHorizontalBoxSlot* NameSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Player.DisplayName, EFont::Display, 18.0f, Color, 60));
			NameSlot->SetVerticalAlignment(VAlign_Center);
			NameSlot->SetPadding(FMargin(14.0f, 0.0f, 0.0f, 0.0f));
			NameSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, FText::Format(LOCTEXT("BestLine", "{0} ÉLIM.  ·  {1} MORTS"), FText::AsNumber(Player.Kills), FText::AsNumber(Player.Deaths)),
				EFont::Heading, 11.0f, Text.CopyWithNewOpacity(0.85f), 120))->SetVerticalAlignment(VAlign_Center);
			BestPlayersColumn->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.0f, 2.0f));
		}
	}

	const UShooterProgression* Progression = UShooterProgression::Get(this);

	if (!ProgressColumn || !Progression || !Progression->GetLastMatchSummary().bValid)
	{
		return;
	}

	const FShooterMatchSummary& Summary = Progression->GetLastMatchSummary();
	ShownXP = Summary.XPGained;
	ShownLevel = Summary.LevelAfter;

	ProgressColumn->ClearChildren();

	// Lot 22: the total counts up from zero once the board is there
	UHorizontalBox* Head = WidgetTree->ConstructWidget<UHorizontalBox>();
	UHorizontalBoxSlot* HeadLabel = Head->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("XPEarned", "EXPÉRIENCE GAGNÉE"), EFont::Heading, 11.0f, TextMuted, 300));
	HeadLabel->SetVerticalAlignment(VAlign_Center);
	HeadLabel->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	XPValueText = MakeLabel(WidgetTree, FText::Format(LOCTEXT("XPTotal", "+{0} XP"), FText::AsNumber(0)), EFont::Display, 24.0f, Accent, 20);
	Head->AddChildToHorizontalBox(XPValueText)->SetVerticalAlignment(VAlign_Center);
	ProgressColumn->AddChildToVerticalBox(Head)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));
	CountedXP = 0;

	for (const FShooterXPLine& Line : Summary.Lines)
	{
		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
		UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree,
			Line.Count > 1 ? FText::Format(LOCTEXT("XPLineCount", "{0}  x{1}"), Line.Label, FText::AsNumber(Line.Count)) : Line.Label, EFont::Heading, 10.5f, Text.CopyWithNewOpacity(0.88f), 120));
		LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, FText::Format(LOCTEXT("XPLineValue", "+{0}"), FText::AsNumber(Line.XP)), EFont::Heading, 10.5f, Text.CopyWithNewOpacity(0.88f), 40));
		ProgressColumn->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.0f, 1.0f));
	}

	// level: where the player stands in it after the match
	const int32 TotalAfter = Summary.XPBefore + Summary.XPGained;
	const bool bLevelUp = Summary.LevelAfter > Summary.LevelBefore;

	ProgressColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, bLevelUp
		? FText::Format(LOCTEXT("LevelUp", "NIVEAU {0}  ·  NIVEAU SUPÉRIEUR"), FText::AsNumber(Summary.LevelAfter))
		: FText::Format(LOCTEXT("LevelNow", "NIVEAU {0}"), FText::AsNumber(Summary.LevelAfter)), EFont::Display, 16.0f, bLevelUp ? Success : Text, 80))->SetPadding(FMargin(0.0f, 10.0f, 0.0f, 4.0f));

	// Lot 22: the bar fills from where the player stood in the level before the match (from its start after a new level)
	XPBarTo = UShooterProgression::GetLevelProgress(TotalAfter);
	XPBarFrom = bLevelUp ? 0.0f : FMath::Min(UShooterProgression::GetLevelProgress(Summary.XPBefore), XPBarTo);

	UOverlay* Bar = WidgetTree->ConstructWidget<UOverlay>();
	Bar->AddChildToOverlay(MakeBar(WidgetTree, SurfaceLight, BarWidth, 6.0f))->SetHorizontalAlignment(HAlign_Left);
	XPBarFill = MakeBar(WidgetTree, Accent, FMath::Max(BarWidth * XPBarFrom, 2.0f), 6.0f);
	Bar->AddChildToOverlay(XPBarFill)->SetHorizontalAlignment(HAlign_Left);
	ProgressColumn->AddChildToVerticalBox(Bar);

	if (Summary.LevelAfter < UShooterProgression::MaxLevel)
	{
		ProgressColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, FText::Format(LOCTEXT("NextLevel", "{0} / {1} XP POUR LE NIVEAU {2}"), FText::AsNumber(TotalAfter),
			FText::AsNumber(UShooterProgression::GetXPForLevel(Summary.LevelAfter + 1)), FText::AsNumber(Summary.LevelAfter + 1)), EFont::Heading, 9.5f, TextMuted, 120))->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));
	}

	for (const FShooterUnlock& Unlock : Summary.NewUnlocks)
	{
		ProgressColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, FText::Format(Unlock.bWeapon ? LOCTEXT("UnlockedWeapon", "ARME DÉBLOQUÉE  ·  {0}") : LOCTEXT("UnlockedAttachment", "ACCESSOIRE DÉBLOQUÉ  ·  {0}"),
			Unlock.Name), EFont::Heading, 11.0f, Success, 160))->SetPadding(FMargin(0.0f, 6.0f, 0.0f, 0.0f));
	}
}

void UShooterMatchEndUI::StartLeaving(bool bToMenu)
{
	// one exit only, and none under the title alone
	if (LeaveAge >= 0.0f || !bBoardShown)
	{
		return;
	}

	DisableButtons();
	bLeaveToMenu = bToMenu;
	LeaveAge = 0.0f;

	// what is loading, on the black: the map of the next match, nothing on the way to the menu
	if (LeaveText)
	{
		FText Loading;

		if (!bToMenu)
		{
			const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
			const FShooterMapInfo* Map = GameInstance ? GameInstance->FindMap(GameInstance->GetMatchSettings().MapId) : nullptr;
			Loading = Map ? FText::Format(LOCTEXT("LoadingMap", "{0}  ·  CHARGEMENT"), Map->DisplayName) : LOCTEXT("Loading", "CHARGEMENT");
		}

		LeaveText->SetText(Loading);
	}

	if (LeaveVeil)
	{
		LeaveVeil->SetVisibility(ESlateVisibility::HitTestInvisible);
	}
}

void UShooterMatchEndUI::HandleReplayClicked()
{
	StartLeaving(false);
}

void UShooterMatchEndUI::HandleMenuClicked()
{
	StartLeaving(true);
}

FText UShooterMatchEndUI::GetOutcomeTitle() const
{
	return OutcomeText ? OutcomeText->GetText() : FText::GetEmpty();
}

float UShooterMatchEndUI::GetBackdropOpacity() const
{
	return Backdrop ? Backdrop->GetBrushColor().A : 0.0f;
}

float UShooterMatchEndUI::GetLeaveOpacity() const
{
	return (LeaveVeil && LeaveAge >= 0.0f) ? LeaveVeil->GetRenderOpacity() : 0.0f;
}

void UShooterMatchEndUI::DisableButtons()
{
	// avoid triggering a second travel with a double click
	if (ReplayButton)
	{
		ReplayButton->SetIsEnabled(false);
	}

	if (MenuButton)
	{
		MenuButton->SetIsEnabled(false);
	}
}

#undef LOCTEXT_NAMESPACE
