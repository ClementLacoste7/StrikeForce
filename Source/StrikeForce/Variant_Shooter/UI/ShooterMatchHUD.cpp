// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterMatchHUD.h"
#include "ShooterGameState.h"
#include "ShooterFlag.h"
#include "ShooterPlayerController.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ProgressBar.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "TimerManager.h"

#define LOCTEXT_NAMESPACE "ShooterMatchHUD"

namespace ShooterMatchHUDLayout
{
	using namespace ShooterUIStyle;

	/** Height of the score bar */
	constexpr float BarHeight = 54.0f;

	/** Width of the progress bars toward the score limit */
	constexpr float ProgressWidth = 230.0f;

	/**
	 *  Lot 14: one side of the score bar (HUD reference): the score in a framed box, the name of the side and a thin bar that
	 *  fills toward the score limit. Mirrored on the right. Returns the score box, pulsed when the score changes
	 */
	UWidget* MakeTeamBlock(UWidgetTree* WidgetTree, UHorizontalBox* Bar, const FLinearColor& TeamColor, bool bLeft, TObjectPtr<UTextBlock>& OutScoreText,
		TObjectPtr<UProgressBar>& OutProgress, TObjectPtr<UTextBlock>& OutLabel)
	{
		// score box: dark, framed in the color of the side
		UBorder* Frame = MakePanel(WidgetTree, TeamColor.CopyWithNewOpacity(0.85f), FMargin(1.5f));
		UBorder* Box = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.82f), FMargin(10.0f, 0.0f));
		Box->SetHorizontalAlignment(HAlign_Center);
		Box->SetVerticalAlignment(VAlign_Center);
		Frame->SetContent(Box);

		OutScoreText = MakeLabel(WidgetTree, FText::AsNumber(0), EFont::Display, 30.0f, TeamColor, 0, ETextJustify::Center);
		Box->SetContent(OutScoreText);

		USizeBox* ScoreBox = WidgetTree->ConstructWidget<USizeBox>();
		ScoreBox->SetMinDesiredWidth(76.0f);
		ScoreBox->SetHeightOverride(BarHeight - 8.0f);
		ScoreBox->AddChild(Frame);
		ScoreBox->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));

		// name of the side over its progress bar
		UVerticalBox* Track = WidgetTree->ConstructWidget<UVerticalBox>();
		OutLabel = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 11.0f, Text.CopyWithNewOpacity(0.85f), 220, bLeft ? ETextJustify::Left : ETextJustify::Right);
		UVerticalBoxSlot* LabelSlot = Track->AddChildToVerticalBox(OutLabel);
		LabelSlot->SetHorizontalAlignment(bLeft ? HAlign_Left : HAlign_Right);
		LabelSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 5.0f));

		OutProgress = MakeProgressBar(WidgetTree, TeamColor, Background.CopyWithNewOpacity(0.7f));
		OutProgress->SetBarFillType(bLeft ? EProgressBarFillType::RightToLeft : EProgressBarFillType::LeftToRight);

		USizeBox* ProgressBox = WidgetTree->ConstructWidget<USizeBox>();
		ProgressBox->SetWidthOverride(ProgressWidth);
		ProgressBox->SetHeightOverride(7.0f);
		ProgressBox->AddChild(OutProgress);
		Track->AddChildToVerticalBox(ProgressBox);

		if (bLeft)
		{
			Bar->AddChildToHorizontalBox(ScoreBox)->SetVerticalAlignment(VAlign_Center);
			UHorizontalBoxSlot* TrackSlot = Bar->AddChildToHorizontalBox(Track);
			TrackSlot->SetVerticalAlignment(VAlign_Center);
			TrackSlot->SetPadding(FMargin(12.0f, 0.0f, 0.0f, 0.0f));
		}
		else
		{
			UHorizontalBoxSlot* TrackSlot = Bar->AddChildToHorizontalBox(Track);
			TrackSlot->SetVerticalAlignment(VAlign_Center);
			TrackSlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));
			Bar->AddChildToHorizontalBox(ScoreBox)->SetVerticalAlignment(VAlign_Center);
		}

		return ScoreBox;
	}

	/** Color of a team from the local player's point of view */
	FLinearColor TeamColor(int32 Team, uint8 AllyTeam)
	{
		return Team == AllyTeam ? Ally : Enemy;
	}
}

void UShooterMatchHUD::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	// keep the layout of a Blueprint subclass
	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	using namespace ShooterMatchHUDLayout;

	// the HUD never takes mouse input
	SetVisibility(ESlateVisibility::HitTestInvisible);

	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>();
	WidgetTree->RootWidget = Root;

	//~ Score bar, top center: ALPHA score | time and objective | score BRAVO

	UHorizontalBox* ScoreBar = WidgetTree->ConstructWidget<UHorizontalBox>();

	UCanvasPanelSlot* BarSlot = Root->AddChildToCanvas(ScoreBar);
	BarSlot->SetAnchors(FAnchors(0.5f, 0.0f));
	BarSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	BarSlot->SetPosition(FVector2D(0.0f, 32.0f));
	BarSlot->SetAutoSize(true);

	//~ Lot 20: compass strip, top center, over the score bar. The marks slide in UpdateCompass

	Compass = WidgetTree->ConstructWidget<UCanvasPanel>();
	Compass->SetClipping(EWidgetClipping::ClipToBounds);

	UCanvasPanelSlot* CompassSlot = Root->AddChildToCanvas(Compass);
	CompassSlot->SetAnchors(FAnchors(0.5f, 0.0f));
	CompassSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	CompassSlot->SetPosition(FVector2D(0.0f, 6.0f));
	CompassSlot->SetSize(FVector2D(CompassWidth, 24.0f));

	// a faint dark band behind the marks: they stay readable over a bright sky
	UBorder* CompassBand = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.3f), FMargin(0.0f));
	UCanvasPanelSlot* BandSlot = Compass->AddChildToCanvas(CompassBand);
	BandSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
	BandSlot->SetOffsets(FMargin(0.0f, 4.0f, 0.0f, 0.0f));

	// the eight directions (French: O for west), a tick every 15 degrees between them
	static const TCHAR* DirectionNames[8] = { TEXT("N"), TEXT("NE"), TEXT("E"), TEXT("SE"), TEXT("S"), TEXT("SO"), TEXT("O"), TEXT("NO") };

	for (int32 Step = 0; Step < 24; ++Step)
	{
		UWidget* Mark = nullptr;
		const bool bDirection = Step % 3 == 0;

		if (bDirection)
		{
			const bool bCardinal = Step % 6 == 0;
			Mark = MakeLabel(WidgetTree, FText::FromString(DirectionNames[Step / 3]), EFont::Heading, bCardinal ? 13.0f : 10.0f, bCardinal ? Text : Text.CopyWithNewOpacity(0.72f), 60,
				ETextJustify::Center);
		}
		else
		{
			Mark = MakePanel(WidgetTree, Text.CopyWithNewOpacity(0.5f), FMargin(0.0f));
		}

		UCanvasPanelSlot* MarkSlot = Compass->AddChildToCanvas(Mark);
		MarkSlot->SetAnchors(FAnchors(0.5f, 0.5f));
		MarkSlot->SetAlignment(FVector2D(0.5f, 0.5f));

		if (bDirection)
		{
			MarkSlot->SetAutoSize(true);
		}
		else
		{
			MarkSlot->SetSize(FVector2D(1.5f, 7.0f));
		}

		CompassMarks.Add(Mark);
		CompassAngles.Add(Step * 15.0f);
	}

	// fixed mark of the heading, at the top of the strip
	UBorder* Needle = MakePanel(WidgetTree, Accent, FMargin(0.0f));
	UCanvasPanelSlot* NeedleSlot = Compass->AddChildToCanvas(Needle);
	NeedleSlot->SetAnchors(FAnchors(0.5f, 0.0f));
	NeedleSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	NeedleSlot->SetPosition(FVector2D(0.0f, 0.0f));
	NeedleSlot->SetSize(FVector2D(2.0f, 4.0f));

	AllyBlock = MakeTeamBlock(WidgetTree, ScoreBar, Ally, true, AllyScoreText, AllyProgress, AllyLabelText);

	UBorder* TimerPanel = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.0f), FMargin(22.0f, 0.0f));
	TimerPanel->SetHorizontalAlignment(HAlign_Center);
	TimerPanel->SetVerticalAlignment(VAlign_Center);

	UVerticalBox* Center = WidgetTree->ConstructWidget<UVerticalBox>();
	TimerPanel->SetContent(Center);

	TimerText = MakeLabel(WidgetTree, FText::FromString(TEXT("--:--")), EFont::Heading, 32.0f, Text, 60, ETextJustify::Center);
	Center->AddChildToVerticalBox(TimerText)->SetHorizontalAlignment(HAlign_Center);

	TargetScoreText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 9.5f, TextMuted, 200, ETextJustify::Center);
	Center->AddChildToVerticalBox(TargetScoreText)->SetHorizontalAlignment(HAlign_Center);

	USizeBox* TimerBox = WidgetTree->ConstructWidget<USizeBox>();
	TimerBox->SetHeightOverride(BarHeight);
	TimerBox->SetMinDesiredWidth(150.0f);
	TimerBox->AddChild(TimerPanel);
	ScoreBar->AddChildToHorizontalBox(TimerBox);

	EnemyBlock = MakeTeamBlock(WidgetTree, ScoreBar, Enemy, false, EnemyScoreText, EnemyProgress, EnemyLabelText);

	//~ Lot 14: markers over the ally bots, under everything else

	MarkerCanvas = WidgetTree->ConstructWidget<UCanvasPanel>();
	UCanvasPanelSlot* MarkerSlot = Root->AddChildToCanvas(MarkerCanvas);
	MarkerSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
	MarkerSlot->SetOffsets(FMargin(0.0f));

	//~ Notifications, under the score bar

	Notifications = WidgetTree->ConstructWidget<UVerticalBox>();

	UCanvasPanelSlot* NotificationSlot = Root->AddChildToCanvas(Notifications);
	NotificationSlot->SetAnchors(FAnchors(0.5f, 0.0f));
	NotificationSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	NotificationSlot->SetPosition(FVector2D(0.0f, 106.0f));
	NotificationSlot->SetAutoSize(true);

	//~ Kill feed, top right

	KillFeed = WidgetTree->ConstructWidget<UVerticalBox>();

	UCanvasPanelSlot* FeedSlot = Root->AddChildToCanvas(KillFeed);
	FeedSlot->SetAnchors(FAnchors(1.0f, 0.0f));
	FeedSlot->SetAlignment(FVector2D(1.0f, 0.0f));
	FeedSlot->SetPosition(FVector2D(-40.0f, 28.0f));
	FeedSlot->SetAutoSize(true);

	//~ Lot 21: gains of experience, right of the crosshair and a little under it

	XPFeed = WidgetTree->ConstructWidget<UVerticalBox>();

	UCanvasPanelSlot* XPSlot = Root->AddChildToCanvas(XPFeed);
	XPSlot->SetAnchors(FAnchors(0.5f, 0.5f));
	XPSlot->SetAlignment(FVector2D(0.0f, 0.0f));
	XPSlot->SetPosition(FVector2D(70.0f, 46.0f));
	XPSlot->SetAutoSize(true);

	//~ Lot 21: streak and rewards, bottom center

	StreakText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, Accent, 160, ETextJustify::Center);

	UCanvasPanelSlot* StreakSlot = Root->AddChildToCanvas(StreakText);
	StreakSlot->SetAnchors(FAnchors(0.5f, 1.0f));
	StreakSlot->SetAlignment(FVector2D(0.5f, 1.0f));
	StreakSlot->SetPosition(FVector2D(0.0f, -58.0f));
	StreakSlot->SetAutoSize(true);
	StreakText->SetVisibility(ESlateVisibility::Collapsed);

	//~ Lot 21: banner of the killcam, lower third

	KillcamBanner = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.8f), FMargin(26.0f, 10.0f));
	UVerticalBox* KillcamColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	KillcamBanner->SetContent(KillcamColumn);
	KillcamColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Killcam", "KILLCAM"), EFont::Heading, 11.0f, Enemy, 500, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);
	KillcamText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 22.0f, Text, 80, ETextJustify::Center);
	KillcamColumn->AddChildToVerticalBox(KillcamText)->SetHorizontalAlignment(HAlign_Center);

	// Lot 22: the replay can be skipped to reach the class cards
	UVerticalBoxSlot* KillcamHintSlot = KillcamColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("KillcamSkip", "ESPACE  /  A   PASSER"), EFont::Heading, 10.0f, TextMuted, 260, ETextJustify::Center));
	KillcamHintSlot->SetHorizontalAlignment(HAlign_Center);
	KillcamHintSlot->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));

	UCanvasPanelSlot* KillcamSlot = Root->AddChildToCanvas(KillcamBanner);
	KillcamSlot->SetAnchors(FAnchors(0.5f, 1.0f));
	KillcamSlot->SetAlignment(FVector2D(0.5f, 1.0f));
	KillcamSlot->SetPosition(FVector2D(0.0f, -150.0f));
	KillcamSlot->SetAutoSize(true);
	KillcamBanner->SetVisibility(ESlateVisibility::Collapsed);

	//~ Lot 25: subtitle of the radio line, over the banner of the killcam

	RadioPanel = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.7f), FMargin(18.0f, 6.0f));
	UHorizontalBox* RadioRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	RadioPanel->SetContent(RadioRow);
	UHorizontalBoxSlot* RadioTagSlot = RadioRow->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("RadioTag", "RADIO"), EFont::Heading, 10.0f, Accent, 400));
	RadioTagSlot->SetVerticalAlignment(VAlign_Center);
	RadioTagSlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));
	RadioText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 14.0f, Text, 40);
	RadioRow->AddChildToHorizontalBox(RadioText)->SetVerticalAlignment(VAlign_Center);

	UCanvasPanelSlot* RadioSlot = Root->AddChildToCanvas(RadioPanel);
	RadioSlot->SetAnchors(FAnchors(0.5f, 1.0f));
	RadioSlot->SetAlignment(FVector2D(0.5f, 1.0f));
	RadioSlot->SetPosition(FVector2D(0.0f, -250.0f));
	RadioSlot->SetAutoSize(true);
	RadioPanel->SetVisibility(ESlateVisibility::Collapsed);

	//~ Lot 21, Domination: capture panel, under the crosshair

	CapturePanel = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.72f), FMargin(18.0f, 8.0f));
	UVerticalBox* CaptureColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	CapturePanel->SetContent(CaptureColumn);
	CaptureText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, Text, 160, ETextJustify::Center);
	CaptureColumn->AddChildToVerticalBox(CaptureText)->SetHorizontalAlignment(HAlign_Center);

	CaptureBar = MakeProgressBar(WidgetTree, Ally, Background.CopyWithNewOpacity(0.7f));
	USizeBox* CaptureBarBox = WidgetTree->ConstructWidget<USizeBox>();
	CaptureBarBox->SetWidthOverride(240.0f);
	CaptureBarBox->SetHeightOverride(6.0f);
	CaptureBarBox->AddChild(CaptureBar);
	UVerticalBoxSlot* CaptureBarSlot = CaptureColumn->AddChildToVerticalBox(CaptureBarBox);
	CaptureBarSlot->SetHorizontalAlignment(HAlign_Center);
	CaptureBarSlot->SetPadding(FMargin(0.0f, 7.0f, 0.0f, 0.0f));

	UCanvasPanelSlot* CaptureSlot = Root->AddChildToCanvas(CapturePanel);
	CaptureSlot->SetAnchors(FAnchors(0.5f, 0.5f));
	CaptureSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	CaptureSlot->SetPosition(FVector2D(0.0f, 128.0f));
	CaptureSlot->SetAutoSize(true);
	CapturePanel->SetVisibility(ESlateVisibility::Collapsed);
}

void UShooterMatchHUD::BuildFlagWidgets(const AShooterGameState* ShooterGameState)
{
	using namespace ShooterUIStyle;

	UCanvasPanel* Root = WidgetTree ? Cast<UCanvasPanel>(WidgetTree->RootWidget) : nullptr;

	if (!Root || !MarkerCanvas || !Compass || FlagRow)
	{
		return;
	}

	FlagRow = WidgetTree->ConstructWidget<UHorizontalBox>();

	UCanvasPanelSlot* RowSlot = Root->AddChildToCanvas(FlagRow);
	RowSlot->SetAnchors(FAnchors(0.5f, 0.0f));
	RowSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	RowSlot->SetPosition(FVector2D(0.0f, 107.0f));
	RowSlot->SetAutoSize(true);

	// the notifications make room for the flags
	if (UCanvasPanelSlot* NotificationSlot = Notifications ? Cast<UCanvasPanelSlot>(Notifications->Slot) : nullptr)
	{
		NotificationSlot->SetPosition(FVector2D(0.0f, 163.0f));
	}

	for (const AShooterFlag* Flag : ShooterGameState->GetFlags())
	{
		const FText Letter = Flag ? Flag->GetLetter() : FText::GetEmpty();

		// under the score bar: the letter in a box framed in the color of its team, the capture under it
		UBorder* Frame = MakePanel(WidgetTree, TextMuted, FMargin(2.0f));
		UBorder* Box = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.85f), FMargin(0.0f));
		Box->SetHorizontalAlignment(HAlign_Center);
		Box->SetVerticalAlignment(VAlign_Center);
		Frame->SetContent(Box);

		UTextBlock* LetterText = MakeLabel(WidgetTree, Letter, EFont::Display, 19.0f, Text, 0, ETextJustify::Center);
		Box->SetContent(LetterText);

		USizeBox* BoxSize = WidgetTree->ConstructWidget<USizeBox>();
		BoxSize->SetWidthOverride(38.0f);
		BoxSize->SetHeightOverride(38.0f);
		BoxSize->AddChild(Frame);

		UProgressBar* Bar = MakeProgressBar(WidgetTree, Accent, Background.CopyWithNewOpacity(0.7f));
		USizeBox* BarSize = WidgetTree->ConstructWidget<USizeBox>();
		BarSize->SetWidthOverride(38.0f);
		BarSize->SetHeightOverride(4.0f);
		BarSize->AddChild(Bar);

		UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
		Column->AddChildToVerticalBox(BoxSize);
		Column->AddChildToVerticalBox(BarSize)->SetPadding(FMargin(0.0f, 3.0f, 0.0f, 0.0f));
		FlagRow->AddChildToHorizontalBox(Column)->SetPadding(FMargin(7.0f, 0.0f));

		FlagFrames.Add(Frame);
		FlagLetters.Add(LetterText);
		FlagBars.Add(Bar);

		// over the flag in the world: its letter and how far it is
		UBorder* MarkerFrame = MakePanel(WidgetTree, TextMuted.CopyWithNewOpacity(0.9f), FMargin(8.0f, 1.0f));
		MarkerFrame->SetContent(MakeLabel(WidgetTree, Letter, EFont::Display, 15.0f, Background, 0, ETextJustify::Center, false));
		UTextBlock* DistanceText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 9.5f, Text.CopyWithNewOpacity(0.9f), 60, ETextJustify::Center);

		UVerticalBox* Marker = WidgetTree->ConstructWidget<UVerticalBox>();
		Marker->AddChildToVerticalBox(MarkerFrame)->SetHorizontalAlignment(HAlign_Center);
		Marker->AddChildToVerticalBox(DistanceText)->SetHorizontalAlignment(HAlign_Center);

		UCanvasPanelSlot* MarkerSlot = MarkerCanvas->AddChildToCanvas(Marker);
		MarkerSlot->SetAutoSize(true);
		MarkerSlot->SetAlignment(FVector2D(0.5f, 1.0f));
		Marker->SetVisibility(ESlateVisibility::Collapsed);

		FlagMarkers.Add(Marker);
		FlagMarkerFrames.Add(MarkerFrame);
		FlagMarkerDistances.Add(DistanceText);
		FlagMarkerMeters.Add(INDEX_NONE);

		// on the compass: its letter at its bearing
		UTextBlock* CompassLetter = MakeLabel(WidgetTree, Letter, EFont::Display, 13.0f, TextMuted, 0, ETextJustify::Center);
		UCanvasPanelSlot* CompassSlot = Compass->AddChildToCanvas(CompassLetter);
		CompassSlot->SetAnchors(FAnchors(0.5f, 0.5f));
		CompassSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		CompassSlot->SetAutoSize(true);
		CompassSlot->SetZOrder(6);
		FlagCompassMarks.Add(CompassLetter);
	}
}

void UShooterMatchHUD::RefreshFlags(const AShooterGameState* ShooterGameState, uint8 AllyTeam)
{
	using namespace ShooterUIStyle;

	const TArray<TObjectPtr<AShooterFlag>>& Flags = ShooterGameState->GetFlags();

	if (!Flags.IsEmpty() && !FlagRow)
	{
		BuildFlagWidgets(ShooterGameState);
	}

	const APawn* PlayerPawn = GetOwningPlayerPawn();
	const bool bPlaying = ShooterGameState->IsMatchInProgress() && PlayerPawn && ShooterTeams::IsActorAlive(PlayerPawn);
	AShooterFlag* Mine = nullptr;

	auto TeamColorOf = [AllyTeam](int32 Team)
	{
		return Team == INDEX_NONE ? TextMuted : (Team == static_cast<int32>(AllyTeam) ? Ally : Enemy);
	};

	for (int32 Index = 0; Index < Flags.Num() && Index < FlagFrames.Num(); ++Index)
	{
		AShooterFlag* Flag = Flags[Index];

		if (!Flag)
		{
			continue;
		}

		const FLinearColor Color = TeamColorOf(Flag->GetOwnerTeam());
		FlagFrames[Index]->SetBrushColor(Color);
		FlagLetters[Index]->SetColorAndOpacity(FSlateColor(Flag->GetOwnerTeam() == INDEX_NONE ? Text : Color));
		FlagBars[Index]->SetPercent(Flag->GetProgress());
		FlagBars[Index]->SetFillColorAndOpacity(Flag->IsContested() ? Accent : TeamColorOf(Flag->GetCapturingTeam()));
		FlagMarkerFrames[Index]->SetBrushColor(Color.CopyWithNewOpacity(0.92f));
		FlagCompassMarks[Index]->SetColorAndOpacity(FSlateColor(Flag->GetOwnerTeam() == INDEX_NONE ? Text : Color));

		if (bPlaying && Flag->IsActorInZone(PlayerPawn))
		{
			Mine = Flag;
		}
	}

	// the flag the player stands on: what happens to it
	CaptureFlag = Mine;
	FString Line;

	if (Mine && CapturePanel)
	{
		const bool bOurs = Mine->GetOwnerTeam() == static_cast<int32>(AllyTeam);
		const int32 Foes = Mine->GetTeamCount(1 - static_cast<int32>(AllyTeam));
		FLinearColor Color = Ally;

		if (bOurs)
		{
			Line = FString::Printf(TEXT("%s %s"), Foes > 0 ? TEXT("DÉFENDEZ L'OBJECTIF") : TEXT("OBJECTIF TENU ·"), *Mine->GetLetter().ToString());
			Color = Foes > 0 ? Enemy : Ally;
		}
		else if (Foes > 0)
		{
			Line = FString::Printf(TEXT("OBJECTIF %s CONTESTÉ"), *Mine->GetLetter().ToString());
			Color = Accent;
		}
		else
		{
			Line = FString::Printf(TEXT("CAPTURE DE L'OBJECTIF %s"), *Mine->GetLetter().ToString());
		}

		CaptureBar->SetFillColorAndOpacity(Color);
		CaptureBar->SetPercent(bOurs ? 1.0f : Mine->GetProgress());
		CaptureText->SetColorAndOpacity(FSlateColor(Color));
	}

	if (Line != DisplayedCapture && CapturePanel)
	{
		DisplayedCapture = Line;
		CaptureText->SetText(FText::FromString(Line));
		CapturePanel->SetVisibility(Line.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
	}
}

void UShooterMatchHUD::UpdateFlagMarkers()
{
	ShownFlagMarkers = 0;

	APlayerController* PlayerController = GetOwningPlayer();
	const AShooterGameState* ShooterGameState = GetWorld() ? GetWorld()->GetGameState<AShooterGameState>() : nullptr;

	if (!PlayerController || !ShooterGameState || FlagMarkers.IsEmpty())
	{
		return;
	}

	// the capture of the flag under the player moves every frame, not five times a second
	if (const AShooterFlag* Under = CaptureFlag.Get(); Under && CaptureBar && Under->GetCapturingTeam() != INDEX_NONE)
	{
		CaptureBar->SetPercent(Under->GetProgress());
	}

	FVector ViewLocation;
	FRotator ViewRotation;
	PlayerController->GetPlayerViewPoint(ViewLocation, ViewRotation);

	const float Heading = GetCompassHeading();
	const float Limit = CompassWidth * 0.5f / CompassPixelsPerDegree - 3.0f;
	const bool bShow = ShooterGameState->IsMatchInProgress();

	for (int32 Index = 0; Index < FlagMarkers.Num(); ++Index)
	{
		const AShooterFlag* Flag = ShooterGameState->GetFlag(Index);
		UWidget* Marker = FlagMarkers[Index];
		UWidget* CompassMark = FlagCompassMarks[Index];

		if (!Flag || !bShow)
		{
			Marker->SetVisibility(ESlateVisibility::Collapsed);
			CompassMark->SetVisibility(ESlateVisibility::Collapsed);
			continue;
		}

		const FVector Top = Flag->GetActorLocation() + FVector(0.0f, 0.0f, 480.0f);
		const float Distance = static_cast<float>(FVector::Dist2D(ViewLocation, Flag->GetActorLocation()));
		FVector2D ScreenPosition;

		// over the pole; hidden once the player stands in the zone (the capture panel says the rest)
		if (Distance > Flag->GetZoneRadius() && UWidgetLayoutLibrary::ProjectWorldLocationToWidgetPosition(PlayerController, Top, ScreenPosition, false))
		{
			if (UCanvasPanelSlot* MarkerSlot = Cast<UCanvasPanelSlot>(Marker->Slot))
			{
				MarkerSlot->SetPosition(ScreenPosition);
			}

			const int32 Meters = FMath::RoundToInt(Distance / 100.0f);

			if (Meters != FlagMarkerMeters[Index])
			{
				FlagMarkerMeters[Index] = Meters;
				FlagMarkerDistances[Index]->SetText(FText::FromString(FString::Printf(TEXT("%d m"), Meters)));
			}

			Marker->SetRenderOpacity(FMath::GetMappedRangeValueClamped(FVector2D(800.0f, 2500.0f), FVector2D(0.6f, 1.0f), Distance));
			Marker->SetVisibility(ESlateVisibility::HitTestInvisible);
			++ShownFlagMarkers;
		}
		else
		{
			Marker->SetVisibility(ESlateVisibility::Collapsed);
		}

		// on the compass, kept at the end of the strip when the flag is behind
		const FVector To = Flag->GetActorLocation() - ViewLocation;
		const float Bearing = FRotator::ClampAxis(FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X)) + 90.0f);
		const float Delta = FMath::FindDeltaAngleDegrees(Heading, Bearing);

		if (UCanvasPanelSlot* CompassSlot = Cast<UCanvasPanelSlot>(CompassMark->Slot))
		{
			CompassSlot->SetPosition(FVector2D(FMath::Clamp(Delta, -Limit, Limit) * CompassPixelsPerDegree, 3.0f));
		}

		CompassMark->SetRenderOpacity(FMath::Abs(Delta) > Limit ? 0.5f : 1.0f);
		CompassMark->SetVisibility(ESlateVisibility::HitTestInvisible);
	}
}

void UShooterMatchHUD::ShowXP(const FText& Label, int32 Amount)
{
	if (!XPFeed)
	{
		return;
	}

	using namespace ShooterUIStyle;

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, FText::Format(LOCTEXT("XPAmount", "+{0}"), FText::AsNumber(Amount)), EFont::Display, 17.0f, Accent, 20))->SetVerticalAlignment(VAlign_Center);
	UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Label, EFont::Heading, 11.0f, Text.CopyWithNewOpacity(0.9f), 160));
	LabelSlot->SetVerticalAlignment(VAlign_Center);
	LabelSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));

	XPFeed->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 2.0f));

	FTimedEntry& Timed = XPEntries.AddDefaulted_GetRef();
	Timed.Widget = Row;
	Timed.TimeLeft = 2.4f;
	Timed.Duration = 2.4f;
	Tweens.Add(MakeEnterTween(Row, FVector2D(-10.0f, 0.0f), 0.15f));
	++XPLinesShown;

	// four lines at most: the new one pushes the oldest out
	while (XPEntries.Num() > 4)
	{
		if (UWidget* Oldest = XPEntries[0].Widget.Get())
		{
			Oldest->RemoveFromParent();
		}

		XPEntries.RemoveAt(0);
	}
}

void UShooterMatchHUD::Notify(const FText& Message, const FLinearColor& Color)
{
	ShowNotification(ShooterUIStyle::GetIcon(TEXT("Target")), Message, Color);
}

void UShooterMatchHUD::ShowKillcam(const FText& KillerName, const FText& WeaponName, int32 HealthLeft, float Seconds)
{
	if (!KillcamBanner || !KillcamText)
	{
		return;
	}

	FText Line = KillerName.IsEmpty() ? LOCTEXT("KillcamUnknown", "ÉLIMINÉ") : FText::Format(LOCTEXT("KillcamBy", "ÉLIMINÉ PAR {0}"), KillerName);

	if (!WeaponName.IsEmpty())
	{
		Line = FText::Format(LOCTEXT("KillcamWeapon", "{0}  ·  {1}  ·  {2} PV RESTANTS"), Line, WeaponName, FText::AsNumber(HealthLeft));
	}

	KillcamText->SetText(Line);
	KillcamBanner->SetVisibility(ESlateVisibility::HitTestInvisible);
	KillcamTimeLeft = Seconds;
}

void UShooterMatchHUD::HideKillcam()
{
	KillcamTimeLeft = 0.0f;

	if (KillcamBanner)
	{
		KillcamBanner->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UShooterMatchHUD::NativeConstruct()
{
	Super::NativeConstruct();

	// show the current values right away, then refresh periodically
	RefreshHUD();

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(RefreshTimer, this, &UShooterMatchHUD::RefreshHUD, RefreshInterval, true);
	}
}

void UShooterMatchHUD::NativeDestruct()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(RefreshTimer);
	}

	if (AShooterGameState* GameState = ListenedGameState.Get())
	{
		GameState->OnElimination.Remove(EliminationHandle);
	}

	ListenedGameState.Reset();
	EliminationHandle.Reset();

	Super::NativeDestruct();
}

void UShooterMatchHUD::BindGameState()
{
	const UWorld* World = GetWorld();
	AShooterGameState* ShooterGameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	if (!ShooterGameState || ListenedGameState.Get() == ShooterGameState)
	{
		return;
	}

	ListenedGameState = ShooterGameState;
	EliminationHandle = ShooterGameState->OnElimination.AddUObject(this, &UShooterMatchHUD::HandleElimination);
}

void UShooterMatchHUD::RefreshHUD()
{
	const UWorld* World = GetWorld();
	const AShooterGameState* ShooterGameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	if (!ShooterGameState)
	{
		return;
	}

	BindGameState();

	// Lot 21: streak of the player and its rewards
	if (StreakText)
	{
		const AShooterPlayerController* StreakPC = Cast<AShooterPlayerController>(GetOwningPlayer());
		FString Line;

		if (StreakPC)
		{
			if (StreakPC->GetKillStreak() >= 2)
			{
				Line = FString::Printf(TEXT("SÉRIE %d"), StreakPC->GetKillStreak());
			}

			if (StreakPC->IsArmedDroneReady())
			{
				Line += (Line.IsEmpty() ? TEXT("") : TEXT("   ·   ")) + FString(TEXT("DRONE ARMÉ PRÊT  [G]"));
			}
			else if (StreakPC->IsAirstrikeReady())
			{
				Line += (Line.IsEmpty() ? TEXT("") : TEXT("   ·   ")) + FString(TEXT("FRAPPE AÉRIENNE PRÊTE  [G]"));
			}
			else if (StreakPC->IsUavReady())
			{
				Line += (Line.IsEmpty() ? TEXT("") : TEXT("   ·   ")) + FString(TEXT("DRONE PRÊT  [G]"));
			}

			if (StreakPC->IsUavActive())
			{
				Line += (Line.IsEmpty() ? TEXT("") : TEXT("   ·   ")) + FString::Printf(TEXT("DRONE EN LIGNE  %d s"), FMath::CeilToInt(StreakPC->GetUavTimeLeft()));
			}
		}

		if (Line != DisplayedStreak)
		{
			DisplayedStreak = Line;
			StreakText->SetText(FText::FromString(Line));
			StreakText->SetVisibility(Line.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		}
	}

	// scores from the local player's point of view. Lot 14: deathmatch shows the player's eliminations against the best of the
	// others, never a team score
	const AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer());
	const uint8 AllyTeam = ShooterPC ? ShooterPC->GetPlayerTeamByte() : 0;
	const bool bTeamMode = ShooterGameState->IsTeamMode();
	const int32 LocalIndex = ShooterGameState->GetLocalParticipantIndex();
	const int32 LocalKills = ShooterGameState->GetParticipants().IsValidIndex(LocalIndex) ? ShooterGameState->GetParticipants()[LocalIndex].Kills : 0;
	const int32 AllyScore = bTeamMode ? ShooterGameState->GetTeamScore(AllyTeam) : LocalKills;
	const int32 EnemyScore = bTeamMode ? ShooterGameState->GetTeamScore(ShooterTeams::GetOpposingTeam(AllyTeam)) : ShooterGameState->GetTopKills(true);
	const int32 TargetScore = ShooterGameState->GetTargetScore();

	if (DisplayedMode != static_cast<int32>(ShooterGameState->GetMatchMode()))
	{
		DisplayedMode = static_cast<int32>(ShooterGameState->GetMatchMode());
		DisplayedTargetScore = INDEX_NONE;

		if (AllyLabelText)
		{
			AllyLabelText->SetText(bTeamMode ? LOCTEXT("Allies", "ALLIÉS") : LOCTEXT("You", "VOUS"));
		}

		if (EnemyLabelText)
		{
			EnemyLabelText->SetText(bTeamMode ? LOCTEXT("Enemies", "ENNEMIS") : LOCTEXT("BestOpponent", "MEILLEUR ADVERSAIRE"));
		}
	}

	// progress toward the score limit. Without a limit, the bars compare the two sides
	const float ProgressScale = TargetScore > 0 ? static_cast<float>(TargetScore) : static_cast<float>(FMath::Max3(AllyScore, EnemyScore, 1));

	if (AllyProgress)
	{
		AllyProgress->SetPercent(FMath::Clamp(AllyScore / ProgressScale, 0.0f, 1.0f));
	}

	if (EnemyProgress)
	{
		EnemyProgress->SetPercent(FMath::Clamp(EnemyScore / ProgressScale, 0.0f, 1.0f));
	}

	UpdateAllyMarkerList(ShooterGameState, AllyTeam);
	RefreshFlags(ShooterGameState, AllyTeam);

	const bool bDomination = ShooterGameState->IsDomination();

	auto Pulse = [this](UWidget* Block)
	{
		if (Block)
		{
			Pulses.Emplace(Block, 0.35f);
		}
	};

	if (AllyScoreText && AllyScore != DisplayedAllyScore)
	{
		if (DisplayedAllyScore != INDEX_NONE)
		{
			Pulse(AllyBlock);
		}

		DisplayedAllyScore = AllyScore;
		AllyScoreText->SetText(FText::AsNumber(AllyScore));
	}

	if (EnemyScoreText && EnemyScore != DisplayedEnemyScore)
	{
		if (DisplayedEnemyScore != INDEX_NONE)
		{
			Pulse(EnemyBlock);
		}

		DisplayedEnemyScore = EnemyScore;
		EnemyScoreText->SetText(FText::AsNumber(EnemyScore));
	}

	if (TargetScoreText && TargetScore != DisplayedTargetScore)
	{
		DisplayedTargetScore = TargetScore;

		if (TargetScore > 0)
		{
			TargetScoreText->SetText(FText::Format(bDomination ? LOCTEXT("TargetPoints", "OBJECTIF {0} POINTS") : LOCTEXT("TargetScore", "OBJECTIF {0} ÉLIMINATIONS"),
				FText::AsNumber(TargetScore)));
		}
		else
		{
			TargetScoreText->SetText(ShooterGameState->HasTimeLimit() ? LOCTEXT("NoScoreLimit", "SANS LIMITE DE SCORE") : LOCTEXT("Elapsed", "TEMPS DE JEU"));
		}
	}

	// the countdown only exists once the match has started
	if (!ShooterGameState->IsMatchInProgress() && !ShooterGameState->HasMatchResult())
	{
		return;
	}

	// round up so the timer reads 00:00 exactly when the match runs out of time. Lot 14: without a time limit, the time played
	const bool bCountdown = ShooterGameState->HasTimeLimit();
	const int32 Seconds = bCountdown ? FMath::CeilToInt(ShooterGameState->GetRemainingMatchTime()) : FMath::FloorToInt(ShooterGameState->GetElapsedMatchTime());

	if (TimerText && Seconds != DisplayedSeconds)
	{
		DisplayedSeconds = Seconds;
		TimerText->SetText(ShooterUIStyle::FormatTime(Seconds));

		const bool bWarning = bCountdown && Seconds <= WarningTime;

		if (bWarning != bDisplayedWarning)
		{
			bDisplayedWarning = bWarning;
			TimerText->SetColorAndOpacity(FSlateColor(bWarning ? ShooterUIStyle::WarningColor : ShooterUIStyle::TextColor));
		}
	}

	if (!ShooterGameState->IsMatchInProgress())
	{
		return;
	}

	//~ Notifications of the match: start, last minute, last seconds, match points. Each once

	if (!bMatchStartNotified)
	{
		bMatchStartNotified = true;

		// only at the start: a HUD created later (respawn) says nothing
		if (ShooterGameState->GetElapsedMatchTime() < 5.0f)
		{
			FText Start;

			if (bDomination)
			{
				Start = LOCTEXT("MatchStartDomination", "DOMINATION · PRENEZ ET TENEZ LES DRAPEAUX");
			}
			else if (TargetScore <= 0)
			{
				Start = bTeamMode ? LOCTEXT("MatchStartTeamNoLimit", "MATCH À MORT PAR ÉQUIPE · LANCÉ") : LOCTEXT("MatchStartDMNoLimit", "MATCH À MORT · CHACUN POUR SOI");
			}
			else
			{
				Start = bTeamMode
					? FText::Format(LOCTEXT("MatchStart", "MATCH LANCÉ · PREMIÈRE ÉQUIPE À {0} ÉLIMINATIONS"), FText::AsNumber(TargetScore))
					: FText::Format(LOCTEXT("MatchStartDM", "CHACUN POUR SOI · PREMIER À {0} ÉLIMINATIONS"), FText::AsNumber(TargetScore));
			}

			ShowNotification(ShooterUIStyle::GetIcon(TEXT("Target")), Start, ShooterUIStyle::Ally);
		}
	}

	if (bCountdown && !bLastMinuteNotified && Seconds <= 60 && Seconds > 30)
	{
		bLastMinuteNotified = true;
		ShowNotification(ShooterUIStyle::GetIcon(TEXT("Clock")), LOCTEXT("LastMinute", "DERNIÈRE MINUTE"), ShooterUIStyle::Accent);
	}

	if (bCountdown && !bLastSecondsNotified && Seconds <= 30 && Seconds > 0)
	{
		bLastSecondsNotified = true;
		ShowNotification(ShooterUIStyle::GetIcon(TEXT("Clock")), LOCTEXT("LastSeconds", "30 SECONDES RESTANTES"), ShooterUIStyle::Accent);
	}

	// the points of the flags come several at a time: no last point to announce in Domination
	if (bDomination)
	{
		return;
	}

	if (!bAllyMatchPointNotified && TargetScore > 1 && AllyScore == TargetScore - 1)
	{
		bAllyMatchPointNotified = true;
		ShowNotification(ShooterUIStyle::GetIcon(TEXT("Trophy")), LOCTEXT("AllyMatchPoint", "PLUS QU'UNE ÉLIMINATION POUR LA VICTOIRE"), ShooterUIStyle::Ally);
	}

	if (!bEnemyMatchPointNotified && TargetScore > 1 && EnemyScore == TargetScore - 1)
	{
		bEnemyMatchPointNotified = true;
		ShowNotification(ShooterUIStyle::GetIcon(TEXT("Warning")), bTeamMode ? LOCTEXT("EnemyMatchPoint", "L'ENNEMI EST À UNE ÉLIMINATION DE LA VICTOIRE")
			: LOCTEXT("OpponentMatchPoint", "UN ADVERSAIRE EST À UNE ÉLIMINATION DE LA VICTOIRE"), ShooterUIStyle::Enemy);
	}
}

void UShooterMatchHUD::HandleElimination(const FShooterElimination& Elimination)
{
	using namespace ShooterUIStyle;

	if (!KillFeed)
	{
		return;
	}

	const AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer());
	const uint8 AllyTeam = ShooterPC ? ShooterPC->GetPlayerTeamByte() : 0;
	const bool bLocalInvolved = Elimination.bKillerIsLocalPlayer || Elimination.bVictimIsLocalPlayer;
	const AShooterGameState* FeedGameState = ListenedGameState.Get();
	const bool bFeedTeamMode = !FeedGameState || FeedGameState->IsTeamMode();

	// deathmatch: everyone but the player is an opponent
	auto NameColor = [bFeedTeamMode, AllyTeam](int32 Team, bool bLocal)
	{
		return bFeedTeamMode ? ShooterMatchHUDLayout::TeamColor(Team, AllyTeam) : (bLocal ? ShooterUIStyle::Ally : ShooterUIStyle::Enemy);
	};

	//~ Kill feed entry: killer, weapon silhouette, victim. The player's own lines stand out

	UBorder* Entry = MakePanel(WidgetTree, Background.CopyWithNewOpacity(bLocalInvolved ? 0.86f : 0.6f), FMargin(0.0f));

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	Entry->SetContent(Row);

	UHorizontalBoxSlot* EdgeSlot = Row->AddChildToHorizontalBox(MakeBar(WidgetTree, bLocalInvolved ? Accent : FLinearColor::Transparent, 3.0f, 0.0f));
	EdgeSlot->SetVerticalAlignment(VAlign_Fill);

	auto AddName = [this, Row](const FText& Name, const FLinearColor& Color, bool bLocal)
	{
		UHorizontalBoxSlot* NameSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Name, bLocal ? EFont::Display : EFont::Heading, 14.0f, Color, 60));
		NameSlot->SetVerticalAlignment(VAlign_Center);
		NameSlot->SetPadding(FMargin(10.0f, 6.0f, 0.0f, 6.0f));
	};

	if (!Elimination.KillerName.IsEmpty())
	{
		AddName(Elimination.KillerName, NameColor(Elimination.KillerTeam, Elimination.bKillerIsLocalPlayer), Elimination.bKillerIsLocalPlayer);
	}

	// weapon silhouette, or a skull without a known weapon
	UTexture2D* WeaponTexture = Elimination.WeaponKey.IsNone() ? nullptr : GetTexture(TEXT("Weapons"), *FString::Printf(TEXT("T_UI_Weapon_%s"), *Elimination.WeaponKey.ToString()));
	UImage* WeaponImage = WeaponTexture
		? MakeImage(WidgetTree, WeaponTexture, FVector2D(54.0f, 20.0f), Text.CopyWithNewOpacity(0.9f))
		: MakeImage(WidgetTree, GetIcon(TEXT("Skull")), FVector2D(16.0f, 16.0f), Steel);

	UHorizontalBoxSlot* WeaponSlot = Row->AddChildToHorizontalBox(WeaponImage);
	WeaponSlot->SetVerticalAlignment(VAlign_Center);
	WeaponSlot->SetPadding(FMargin(10.0f, 0.0f, 0.0f, 0.0f));

	// Lot 16: a headshot, whoever made it (player or bot)
	if (Elimination.bHeadshot)
	{
		UHorizontalBoxSlot* HeadSlot = Row->AddChildToHorizontalBox(MakeImage(WidgetTree, GetIcon(TEXT("Crosshair")), FVector2D(16.0f, 16.0f), Accent));
		HeadSlot->SetVerticalAlignment(VAlign_Center);
		HeadSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
	}

	AddName(Elimination.VictimName, NameColor(Elimination.VictimTeam, Elimination.bVictimIsLocalPlayer), Elimination.bVictimIsLocalPlayer);

	UHorizontalBoxSlot* EndSlot = Row->AddChildToHorizontalBox(MakeBar(WidgetTree, FLinearColor::Transparent, 10.0f, 1.0f));
	EndSlot->SetVerticalAlignment(VAlign_Center);

	UVerticalBoxSlot* EntrySlot = KillFeed->AddChildToVerticalBox(Entry);
	EntrySlot->SetHorizontalAlignment(HAlign_Right);
	EntrySlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 4.0f));

	FTimedEntry& Timed = FeedEntries.AddDefaulted_GetRef();
	Timed.Widget = Entry;
	Timed.TimeLeft = KillFeedDuration;
	Timed.Duration = KillFeedDuration;
	Tweens.Add(MakeEnterTween(Entry, FVector2D(40.0f, 0.0f), 0.18f));

	// the oldest entries leave first
	while (FeedEntries.Num() > KillFeedMaxEntries)
	{
		if (UWidget* Oldest = FeedEntries[0].Widget.Get())
		{
			Oldest->RemoveFromParent();
		}

		FeedEntries.RemoveAt(0);
	}

	//~ Notifications when the player is involved

	if (Elimination.bKillerIsLocalPlayer && !Elimination.bVictimIsLocalPlayer)
	{
		ShowNotification(GetIcon(TEXT("Skull")), Elimination.bHeadshot
			? FText::Format(LOCTEXT("EnemyDownHeadshot", "ENNEMI ÉLIMINÉ · {0} · HEADSHOT"), Elimination.VictimName)
			: FText::Format(LOCTEXT("EnemyDown", "ENNEMI ÉLIMINÉ · {0}"), Elimination.VictimName), Accent);
	}
	else if (Elimination.bVictimIsLocalPlayer)
	{
		ShowNotification(GetIcon(TEXT("Skull")), Elimination.KillerName.IsEmpty()
			? LOCTEXT("PlayerDown", "VOUS AVEZ ÉTÉ ÉLIMINÉ")
			: FText::Format(LOCTEXT("PlayerDownBy", "ÉLIMINÉ PAR {0}"), Elimination.KillerName), Enemy);
	}
}

void UShooterMatchHUD::ShowRadioLine(const FText& Words)
{
	if (!RadioPanel || !RadioText || Words.IsEmpty())
	{
		return;
	}

	RadioText->SetText(Words);
	RadioPanel->SetVisibility(ESlateVisibility::HitTestInvisible);
	RadioTimeLeft = RadioDuration;
	Tweens.Add(ShooterUIStyle::MakeEnterTween(RadioPanel, FVector2D(0.0f, 10.0f), 0.18f));
}

FString UShooterMatchHUD::GetRadioLineText() const
{
	return RadioPanel && RadioText && RadioTimeLeft > 0.0f ? RadioText->GetText().ToString() : FString();
}

void UShooterMatchHUD::ShowNotification(UTexture2D* Icon, const FText& Message, const FLinearColor& Color)
{
	if (!Notifications)
	{
		return;
	}

	UBorder* Badge = ShooterUIStyle::MakeBadge(WidgetTree, Icon, Message, Color);

	UVerticalBoxSlot* BadgeSlot = Notifications->AddChildToVerticalBox(Badge);
	BadgeSlot->SetHorizontalAlignment(HAlign_Center);
	BadgeSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));

	FTimedEntry& Timed = NotificationEntries.AddDefaulted_GetRef();
	Timed.Widget = Badge;
	Timed.TimeLeft = NotificationDuration;
	Timed.Duration = NotificationDuration;
	Tweens.Add(ShooterUIStyle::MakeEnterTween(Badge, FVector2D(0.0f, -14.0f), 0.2f));

	// two at most on screen: the new one pushes the oldest out
	while (NotificationEntries.Num() > 2)
	{
		if (UWidget* Oldest = NotificationEntries[0].Widget.Get())
		{
			Oldest->RemoveFromParent();
		}

		NotificationEntries.RemoveAt(0);
	}
}

void UShooterMatchHUD::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	ShooterUIStyle::TickTweens(Tweens, InDeltaTime);
	TickEntries(FeedEntries, InDeltaTime);
	TickEntries(NotificationEntries, InDeltaTime);
	TickEntries(XPEntries, InDeltaTime);

	if (KillcamTimeLeft > 0.0f)
	{
		KillcamTimeLeft -= InDeltaTime;

		if (KillcamTimeLeft <= 0.0f)
		{
			HideKillcam();
		}
	}

	if (RadioTimeLeft > 0.0f)
	{
		RadioTimeLeft -= InDeltaTime;

		if (RadioTimeLeft <= 0.0f && RadioPanel)
		{
			RadioPanel->SetVisibility(ESlateVisibility::Collapsed);
		}
	}
	UpdateAllyMarkerPositions();
	UpdateCompass();
	UpdateFlagMarkers();

	// score pulses: the block grows a little and settles back
	for (int32 Index = Pulses.Num() - 1; Index >= 0; --Index)
	{
		TPair<TWeakObjectPtr<UWidget>, float>& Pulse = Pulses[Index];
		Pulse.Value -= FMath::Min(InDeltaTime, 1.0f / 30.0f);

		if (UWidget* Block = Pulse.Key.Get())
		{
			const float Alpha = FMath::Clamp(Pulse.Value / 0.35f, 0.0f, 1.0f);
			const float Scale = 1.0f + 0.12f * FMath::Sin(Alpha * PI);
			Block->SetRenderScale(FVector2D(Scale, Scale));
		}

		if (Pulse.Value <= 0.0f)
		{
			if (UWidget* Block = Pulse.Key.Get())
			{
				Block->SetRenderScale(FVector2D(1.0f, 1.0f));
			}

			Pulses.RemoveAtSwap(Index);
		}
	}
}

float UShooterMatchHUD::GetCompassHeading() const
{
	const APlayerController* PC = GetOwningPlayer();

	// looking along -Y is north, +X east: the heading grows as the view turns right
	return PC ? FRotator::ClampAxis(PC->GetControlRotation().Yaw + 90.0f) : 0.0f;
}

void UShooterMatchHUD::UpdateCompass()
{
	if (!Compass)
	{
		return;
	}

	const float Heading = GetCompassHeading();
	const float HalfSpan = CompassWidth * 0.5f / CompassPixelsPerDegree;

	for (int32 Index = 0; Index < CompassMarks.Num(); ++Index)
	{
		UWidget* Mark = CompassMarks[Index];
		const float Delta = FMath::FindDeltaAngleDegrees(Heading, CompassAngles[Index]);

		if (FMath::Abs(Delta) > HalfSpan)
		{
			Mark->SetVisibility(ESlateVisibility::Collapsed);
			continue;
		}

		Mark->SetVisibility(ESlateVisibility::HitTestInvisible);

		if (UCanvasPanelSlot* MarkSlot = Cast<UCanvasPanelSlot>(Mark->Slot))
		{
			MarkSlot->SetPosition(FVector2D(Delta * CompassPixelsPerDegree, 3.0f));
		}

		// the marks fade toward both ends of the strip
		Mark->SetRenderOpacity(FMath::Clamp((HalfSpan - FMath::Abs(Delta)) / 14.0f, 0.0f, 1.0f));
	}

	// Lot 21: while the drone of the player is on line, each enemy is a red mark at its bearing; the ones outside the
	// strip wait at its ends, dimmer
	const AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer());
	const APawn* PlayerPawn = ShooterPC ? ShooterPC->GetPawn() : nullptr;
	int32 Used = 0;

	if (ShooterPC && PlayerPawn && ShooterPC->IsUavActive())
	{
		if (const AShooterGameState* ShooterGameState = GetWorld()->GetGameState<AShooterGameState>())
		{
			for (const FShooterParticipant& Participant : ShooterGameState->GetParticipants())
			{
				const APawn* EnemyPawn = Participant.Pawn.Get();

				if (!EnemyPawn || !ShooterTeams::AreEnemies(PlayerPawn, EnemyPawn))
				{
					continue;
				}

				if (!UavMarks.IsValidIndex(Used))
				{
					UBorder* Mark = ShooterUIStyle::MakePanel(WidgetTree, ShooterUIStyle::Enemy, FMargin(0.0f));
					UCanvasPanelSlot* MarkSlot = Compass->AddChildToCanvas(Mark);
					MarkSlot->SetAnchors(FAnchors(0.5f, 0.5f));
					MarkSlot->SetAlignment(FVector2D(0.5f, 0.5f));
					MarkSlot->SetSize(FVector2D(5.0f, 12.0f));
					MarkSlot->SetZOrder(5);
					UavMarks.Add(Mark);
				}

				const FVector To = EnemyPawn->GetActorLocation() - PlayerPawn->GetActorLocation();
				const float Bearing = FRotator::ClampAxis(FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X)) + 90.0f);
				const float Delta = FMath::FindDeltaAngleDegrees(Heading, Bearing);
				const float Limit = HalfSpan - 2.0f;
				UWidget* Mark = UavMarks[Used];

				if (UCanvasPanelSlot* MarkSlot = Cast<UCanvasPanelSlot>(Mark->Slot))
				{
					MarkSlot->SetPosition(FVector2D(FMath::Clamp(Delta, -Limit, Limit) * CompassPixelsPerDegree, 4.0f));
				}

				Mark->SetRenderOpacity(FMath::Abs(Delta) > Limit ? 0.45f : 1.0f);
				Mark->SetVisibility(ESlateVisibility::HitTestInvisible);
				++Used;
			}
		}
	}

	for (int32 Index = Used; Index < UavMarks.Num(); ++Index)
	{
		UavMarks[Index]->SetVisibility(ESlateVisibility::Collapsed);
	}

	ShownUavMarks = Used;
}

void UShooterMatchHUD::TickEntries(TArray<FTimedEntry>& Entries, float DeltaTime)
{
	const float Step = FMath::Min(DeltaTime, 1.0f / 30.0f);
	constexpr float FadeTime = 0.5f;

	for (int32 Index = Entries.Num() - 1; Index >= 0; --Index)
	{
		FTimedEntry& Entry = Entries[Index];
		Entry.TimeLeft -= Step;

		UWidget* Widget = Entry.Widget.Get();

		if (!Widget || Entry.TimeLeft <= 0.0f)
		{
			if (Widget)
			{
				Widget->RemoveFromParent();
			}

			Entries.RemoveAt(Index);
			continue;
		}

		// fade out at the end
		if (Entry.TimeLeft < FadeTime)
		{
			Widget->SetRenderOpacity(Entry.TimeLeft / FadeTime);
		}
	}
}

#undef LOCTEXT_NAMESPACE

void UShooterMatchHUD::UpdateAllyMarkerList(const AShooterGameState* ShooterGameState, uint8 AllyTeam)
{
	using namespace ShooterUIStyle;

	if (!MarkerCanvas)
	{
		return;
	}

	// the living ally bots of a team match
	TArray<TWeakObjectPtr<AActor>> Wanted;
	TArray<FText> Names;

	if (ShooterGameState->IsTeamMode() && ShooterGameState->IsMatchInProgress())
	{
		for (const FShooterParticipant& Participant : ShooterGameState->GetParticipants())
		{
			if (!Participant.bIsLocalPlayer && Participant.bAlive && Participant.Team == AllyTeam && Participant.Pawn.IsValid())
			{
				Wanted.Add(Participant.Pawn.Get());
				Names.Add(Participant.DisplayName);
			}
		}
	}

	// markers of bots no longer wanted go away
	for (int32 Index = AllyMarkerPawns.Num() - 1; Index >= 0; --Index)
	{
		if (!Wanted.Contains(AllyMarkerPawns[Index]))
		{
			if (AllyMarkers[Index])
			{
				AllyMarkers[Index]->RemoveFromParent();
			}

			AllyMarkers.RemoveAt(Index);
			AllyMarkerPawns.RemoveAt(Index);
		}
	}

	// new ally bots get a marker: a blue chevron and their call sign
	for (int32 Index = 0; Index < Wanted.Num(); ++Index)
	{
		if (AllyMarkerPawns.Contains(Wanted[Index]))
		{
			continue;
		}

		UVerticalBox* Marker = WidgetTree->ConstructWidget<UVerticalBox>();
		Marker->AddChildToVerticalBox(MakeLabel(WidgetTree, Names[Index], EFont::Heading, 11.0f, Ally, 80, ETextJustify::Center))->SetHorizontalAlignment(HAlign_Center);

		UImage* Chevron = MakeImage(WidgetTree, GetIcon(TEXT("Chevron")), FVector2D(14.0f, 14.0f), Ally);
		Chevron->SetRenderTransformAngle(90.0f);
		Marker->AddChildToVerticalBox(Chevron)->SetHorizontalAlignment(HAlign_Center);

		UCanvasPanelSlot* MarkerSlot = MarkerCanvas->AddChildToCanvas(Marker);
		MarkerSlot->SetAutoSize(true);
		MarkerSlot->SetAlignment(FVector2D(0.5f, 1.0f));
		Marker->SetVisibility(ESlateVisibility::Collapsed);

		AllyMarkers.Add(Marker);
		AllyMarkerPawns.Add(Wanted[Index]);
	}
}

void UShooterMatchHUD::UpdateAllyMarkerPositions()
{
	APlayerController* PlayerController = GetOwningPlayer();

	if (!PlayerController || AllyMarkers.IsEmpty())
	{
		return;
	}

	const APawn* View = PlayerController->GetPawn();

	for (int32 Index = 0; Index < AllyMarkers.Num(); ++Index)
	{
		UWidget* Marker = AllyMarkers[Index];
		const AActor* Bot = AllyMarkerPawns[Index].Get();

		if (!Marker || !Bot)
		{
			continue;
		}

		// over the head, in the viewport space of the widgets (DPI included)
		FVector2D ScreenPosition;
		const FVector HeadLocation = Bot->GetActorLocation() + FVector(0.0f, 0.0f, 115.0f);
		const bool bOnScreen = UWidgetLayoutLibrary::ProjectWorldLocationToWidgetPosition(PlayerController, HeadLocation, ScreenPosition, false);

		if (!bOnScreen)
		{
			Marker->SetVisibility(ESlateVisibility::Collapsed);
			continue;
		}

		// faded with the distance, so a far ally doesn't clutter the view
		const float Distance = View ? FVector::Dist(View->GetActorLocation(), Bot->GetActorLocation()) : 0.0f;
		Marker->SetRenderOpacity(FMath::GetMappedRangeValueClamped(FVector2D(1500.0f, 6000.0f), FVector2D(1.0f, 0.45f), Distance));
		Marker->SetVisibility(ESlateVisibility::HitTestInvisible);

		if (UCanvasPanelSlot* MarkerSlot = Cast<UCanvasPanelSlot>(Marker->Slot))
		{
			MarkerSlot->SetPosition(ScreenPosition);
		}
	}
}
