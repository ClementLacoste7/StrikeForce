// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterMatchSetupUI.h"
#include "ShooterUIButton.h"
#include "StrikeForceGameInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/Slider.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"

#define LOCTEXT_NAMESPACE "ShooterMatchSetupUI"

namespace ShooterMatchSetupLayout
{
	using namespace ShooterUIStyle;

	/** Width of the right column (bots, difficulty, limits) */
	constexpr float RightColumnWidth = 640.0f;

	/** Size of the map cards */
	constexpr float MapCardWidth = 520.0f;
	constexpr float MapPreviewHeight = 292.0f;

	/** Adds a child to a vertical box, filling the width */
	UVerticalBoxSlot* AddRow(UVerticalBox* Box, UWidget* Child, const FMargin& Padding)
	{
		UVerticalBoxSlot* RowSlot = Box->AddChildToVerticalBox(Child);
		RowSlot->SetHorizontalAlignment(HAlign_Fill);
		RowSlot->SetPadding(Padding);
		return RowSlot;
	}

	/** Puts a widget in a box of a given size */
	USizeBox* Boxed(UWidgetTree* WidgetTree, UWidget* Child, float Width, float Height, EHorizontalAlignment HAlign = HAlign_Fill, EVerticalAlignment VAlign = VAlign_Center)
	{
		USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();

		if (Width > 0.0f)
		{
			Box->SetWidthOverride(Width);
		}

		if (Height > 0.0f)
		{
			Box->SetHeightOverride(Height);
		}

		if (USizeBoxSlot* BoxSlot = Cast<USizeBoxSlot>(Box->AddChild(Child)))
		{
			BoxSlot->SetHorizontalAlignment(HAlign);
			BoxSlot->SetVerticalAlignment(VAlign);
		}

		return Box;
	}

	/** Flat slider of the menus: thin bar, orange handle */
	USlider* MakeSlider(UWidgetTree* WidgetTree, FName Name)
	{
		USlider* Slider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), Name);
		Slider->SetSliderBarColor(SurfaceLight);
		Slider->SetSliderHandleColor(Accent);

		FSliderStyle Style = Slider->GetWidgetStyle();
		Style.SetNormalBarImage(FSlateColorBrush(FLinearColor::White));
		Style.SetHoveredBarImage(FSlateColorBrush(FLinearColor::White));
		Style.SetNormalThumbImage(FSlateRoundedBoxBrush(FLinearColor::White, 2.0f, FVector2f(14.0f, 24.0f)));
		Style.SetHoveredThumbImage(FSlateRoundedBoxBrush(FLinearColor::White, 2.0f, FVector2f(16.0f, 26.0f)));
		Style.BarThickness = 4.0f;
		Slider->SetWidgetStyle(Style);
		return Slider;
	}

	/** Panel behind a group of settings: dark, translucent, a thin frame */
	UBorder* MakeGroupPanel(UWidgetTree* WidgetTree, UWidget* Content)
	{
		UBorder* Frame = MakePanel(WidgetTree, Steel.CopyWithNewOpacity(0.14f), FMargin(1.0f));
		UBorder* Panel = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.78f), FMargin(22.0f, 16.0f, 22.0f, 18.0f));
		Panel->SetContent(Content);
		Frame->SetContent(Panel);
		return Frame;
	}
}

void UShooterSetupChoiceProxy::HandleClicked()
{
	UShooterMatchSetupUI* Setup = Owner.Get();

	if (!Setup)
	{
		return;
	}

	switch (Kind)
	{
	case 0: Setup->SelectMap(Index); break;
	case 1: Setup->SelectMode(static_cast<EShooterMatchMode>(Index)); break;
	default: Setup->SelectDifficulty(static_cast<EShooterBotDifficulty>(Index)); break;
	}
}

void UShooterMatchSetupUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	SetIsFocusable(true);

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	// the background of the main menu stays visible, dimmed: the settings read clearly over it
	UBorder* Dim = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.74f), FMargin(0.0f));
	UOverlaySlot* DimSlot = Root->AddChildToOverlay(Dim);
	DimSlot->SetHorizontalAlignment(HAlign_Fill);
	DimSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>();
	UOverlaySlot* PageSlot = Root->AddChildToOverlay(Page);
	PageSlot->SetHorizontalAlignment(HAlign_Fill);
	PageSlot->SetVerticalAlignment(VAlign_Fill);
	PageSlot->SetPadding(FMargin(96.0f, 64.0f, 96.0f, 48.0f));

	// title
	UHorizontalBox* TitleRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	UHorizontalBoxSlot* TitleBarSlot = TitleRow->AddChildToHorizontalBox(MakeBar(WidgetTree, Accent, 5.0f, 46.0f));
	TitleBarSlot->SetVerticalAlignment(VAlign_Center);
	TitleBarSlot->SetPadding(FMargin(0.0f, 0.0f, 18.0f, 0.0f));

	UVerticalBox* TitleColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	TitleColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Title", "CONFIGURATION DE PARTIE"), EFont::Display, 44.0f, Text, 60));
	TitleColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Subtitle", "PARTIE CONTRE DES BOTS  ·  CHOISISSEZ LA CARTE, LE MODE ET LES RÈGLES"), EFont::Heading, 13.0f, TextMuted, 200));
	TitleRow->AddChildToHorizontalBox(TitleColumn)->SetVerticalAlignment(VAlign_Center);

	AddRow(Page, TitleRow, FMargin(0.0f, 0.0f, 0.0f, 30.0f));
	Tweens.Add(MakeEnterTween(TitleRow, FVector2D(-24.0f, 0.0f), 0.24f));

	// body: map and mode on the left, bots and rules on the right
	UHorizontalBox* Body = WidgetTree->ConstructWidget<UHorizontalBox>();
	UVerticalBoxSlot* BodySlot = Page->AddChildToVerticalBox(Body);
	BodySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	UVerticalBox* Left = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* LeftSlot = Body->AddChildToHorizontalBox(Left);
	LeftSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	LeftSlot->SetPadding(FMargin(0.0f, 0.0f, 56.0f, 0.0f));

	AddRow(Left, BuildMapSection(), FMargin(0.0f, 0.0f, 0.0f, 26.0f));
	AddRow(Left, BuildModeSection(), FMargin(0.0f));

	UVerticalBox* Right = WidgetTree->ConstructWidget<UVerticalBox>();
	Body->AddChildToHorizontalBox(Boxed(WidgetTree, Right, RightColumnWidth, 0.0f, HAlign_Fill, VAlign_Top))->SetVerticalAlignment(VAlign_Fill);

	AddRow(Right, BuildBotSection(), FMargin(0.0f, 0.0f, 0.0f, 18.0f));
	AddRow(Right, BuildDifficultySection(), FMargin(0.0f, 0.0f, 0.0f, 18.0f));
	AddRow(Right, BuildLimitsSection(), FMargin(0.0f));

	Tweens.Add(MakeEnterTween(Left, FVector2D(-28.0f, 0.0f), 0.26f, 0.05f));
	Tweens.Add(MakeEnterTween(Right, FVector2D(28.0f, 0.0f), 0.26f, 0.08f));

	// bottom bar: back, summary, launch
	UHorizontalBox* Bottom = WidgetTree->ConstructWidget<UHorizontalBox>();

	BackButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("SetupBackButton"));
	BackButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Back", "RETOUR"), FText::GetEmpty(), nullptr, 240.0f, 58.0f);
	BackButton->SetPressSound(EStrikeForceUISound::Cancel);
	Bottom->AddChildToHorizontalBox(BackButton)->SetVerticalAlignment(VAlign_Center);

	UHorizontalBoxSlot* HintSlot = Bottom->AddChildToHorizontalBox(MakeKeyCap(WidgetTree, LOCTEXT("BackKey", "ÉCHAP / B"), 11.0f));
	HintSlot->SetVerticalAlignment(VAlign_Center);
	HintSlot->SetPadding(FMargin(16.0f, 0.0f, 0.0f, 0.0f));

	SummaryText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 13.0f, TextMuted, 120, ETextJustify::Right);
	UHorizontalBoxSlot* SummarySlot = Bottom->AddChildToHorizontalBox(SummaryText);
	SummarySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	SummarySlot->SetVerticalAlignment(VAlign_Center);
	SummarySlot->SetPadding(FMargin(24.0f, 0.0f, 28.0f, 0.0f));

	LaunchButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("LaunchButton"));
	LaunchButton->Setup(EShooterUIButtonStyle::HeroPrimary, LOCTEXT("Launch", "LANCER"), FText::GetEmpty(), GetIcon(TEXT("Target")), 380.0f, 76.0f);
	Bottom->AddChildToHorizontalBox(LaunchButton)->SetVerticalAlignment(VAlign_Center);

	UVerticalBoxSlot* BottomSlot = AddRow(Page, Bottom, FMargin(0.0f, 24.0f, 0.0f, 0.0f));
	BottomSlot->SetVerticalAlignment(VAlign_Bottom);
	Tweens.Add(MakeEnterTween(Bottom, FVector2D(0.0f, 20.0f), 0.26f, 0.12f));

	EnterTweenTemplates = Tweens;

	BackButton->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleBackClicked);
	LaunchButton->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleLaunchClicked);
}

UWidget* UShooterMatchSetupUI::BuildMapSection()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UVerticalBox* Section = WidgetTree->ConstructWidget<UVerticalBox>();
	AddRow(Section, MakeSectionHeader(WidgetTree, LOCTEXT("MapSection", "CARTE")), FMargin(0.0f, 0.0f, 0.0f, 12.0f));

	UHorizontalBox* Cards = WidgetTree->ConstructWidget<UHorizontalBox>();
	AddRow(Section, Cards, FMargin(0.0f));

	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const TArray<FShooterMapInfo> Maps = GameInstance ? GameInstance->GetMaps() : TArray<FShooterMapInfo>();

	// Lot 19: three maps (Quarry R4, Quarry R3, Industrial) side by side in the left column (1032 px at 1080p):
	// narrower cards, the preview keeps its 16:9 ratio, a taller button for the description
	// Lot 22: four maps and more share the same 1032 px: the cards narrow with their number, the button grows for the
	// description that wraps on more lines
	const bool bThreeCards = Maps.Num() >= 3;
	const bool bManyCards = Maps.Num() >= 4;
	const float CardGap = bManyCards ? 10.0f : (bThreeCards ? 12.0f : 18.0f);
	const float CardWidth = bManyCards ? FMath::FloorToFloat((1032.0f - CardGap * (Maps.Num() - 1)) / Maps.Num()) : (bThreeCards ? 332.0f : MapCardWidth);
	const float PreviewHeight = CardWidth * MapPreviewHeight / MapCardWidth;
	const float ButtonHeight = bManyCards ? 132.0f : (bThreeCards ? 104.0f : 84.0f);

	for (int32 Index = 0; Index < Maps.Num(); ++Index)
	{
		const FShooterMapInfo& Map = Maps[Index];

		// frame: orange when the map is selected
		UBorder* Frame = MakePanel(WidgetTree, Steel.CopyWithNewOpacity(0.25f), FMargin(2.0f));
		UVerticalBox* Card = WidgetTree->ConstructWidget<UVerticalBox>();
		Frame->SetContent(Card);

		UTexture2D* Preview = Map.Preview.LoadSynchronous();

		if (Preview)
		{
			UImage* PreviewImage = MakeImage(WidgetTree, Preview, FVector2D(CardWidth - 4.0f, PreviewHeight), FLinearColor::White);
			Card->AddChildToVerticalBox(Boxed(WidgetTree, PreviewImage, CardWidth - 4.0f, PreviewHeight));
		}

		UShooterUIButton* Button = MakeChoice(Map.DisplayName, Map.Description, FName(*FString::Printf(TEXT("MapCard_%d"), Index)), CardWidth - 4.0f, ButtonHeight, 0, Index);
		Card->AddChildToVerticalBox(Button);

		// four cards and more: the longest name (QUARRY OUTPOST R4) ran to the edge of its card
		if (bManyCards)
		{
			Button->SetLabelFont(15.0f, 60);
		}

		UHorizontalBoxSlot* CardSlot = Cards->AddChildToHorizontalBox(Frame);
		CardSlot->SetPadding(FMargin(0.0f, 0.0f, Index + 1 < Maps.Num() ? CardGap : 0.0f, 0.0f));
		CardSlot->SetVerticalAlignment(VAlign_Top);

		MapButtons.Add(Button);
		MapFrames.Add(Frame);
	}

	// what comes next, said plainly: no fake map
	UTextBlock* More = MakeLabel(WidgetTree, LOCTEXT("MoreMaps", "D'AUTRES CARTES ARRIVERONT AVEC LES PROCHAINES MISES À JOUR"), EFont::Heading, 11.0f, TextMuted.CopyWithNewOpacity(0.7f), 140);
	AddRow(Section, More, FMargin(0.0f, 10.0f, 0.0f, 0.0f));

	return Section;
}

UWidget* UShooterMatchSetupUI::BuildModeSection()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UVerticalBox* Section = WidgetTree->ConstructWidget<UVerticalBox>();
	AddRow(Section, MakeSectionHeader(WidgetTree, LOCTEXT("ModeSection", "MODE DE JEU")), FMargin(0.0f, 0.0f, 0.0f, 12.0f));

	UHorizontalBox* Cards = WidgetTree->ConstructWidget<UHorizontalBox>();
	AddRow(Section, Cards, FMargin(0.0f));

	const EShooterMatchMode Modes[] = { EShooterMatchMode::TeamDeathmatch, EShooterMatchMode::Domination, EShooterMatchMode::Deathmatch };
	const FName Names[] = { FName("Mode_TDM"), FName("Mode_DOM"), FName("Mode_DM") };

	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Modes); ++Index)
	{
		// Lot 21: three cards, each wide enough for the longest name (MATCH À MORT PAR ÉQUIPE)
		UShooterUIButton* Button = MakeChoice(UStrikeForceGameInstance::GetModeName(Modes[Index]), UStrikeForceGameInstance::GetModeDescription(Modes[Index]),
			Names[Index], 340.0f, 118.0f, 1, static_cast<int32>(Modes[Index]));

		UHorizontalBoxSlot* ButtonSlot = Cards->AddChildToHorizontalBox(Button);
		ButtonSlot->SetPadding(FMargin(0.0f, 0.0f, 10.0f, 0.0f));

		ModeButtons.Add(Button);
	}

	return Section;
}

UWidget* UShooterMatchSetupUI::BuildBotSection()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	AddRow(Column, MakeSectionHeader(WidgetTree, LOCTEXT("BotSection", "BOTS")), FMargin(0.0f, 0.0f, 0.0f, 10.0f));

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();

	UShooterUIButton* Minus = MakeStepper(FText::FromString(TEXT("–")), FName("BotsMinus"));
	Row->AddChildToHorizontalBox(Minus)->SetVerticalAlignment(VAlign_Center);

	BotCountText = MakeLabel(WidgetTree, FText::AsNumber(0), EFont::Display, 46.0f, Text, 0, ETextJustify::Center);
	Row->AddChildToHorizontalBox(Boxed(WidgetTree, BotCountText, 96.0f, 60.0f, HAlign_Center))->SetVerticalAlignment(VAlign_Center);

	UShooterUIButton* Plus = MakeStepper(FText::FromString(TEXT("+")), FName("BotsPlus"));
	Row->AddChildToHorizontalBox(Plus)->SetVerticalAlignment(VAlign_Center);

	BotSlider = MakeSlider(WidgetTree, FName("BotsSlider"));
	BotSlider->SetStepSize(1.0f);
	UHorizontalBoxSlot* SliderSlot = Row->AddChildToHorizontalBox(Boxed(WidgetTree, BotSlider, 0.0f, 40.0f));
	SliderSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	SliderSlot->SetVerticalAlignment(VAlign_Center);
	SliderSlot->SetPadding(FMargin(24.0f, 0.0f, 0.0f, 0.0f));

	AddRow(Column, Row, FMargin(0.0f, 0.0f, 0.0f, 8.0f));

	TeamSplitText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 14.0f, TextMuted, 120);
	AddRow(Column, TeamSplitText, FMargin(0.0f));

	Minus->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleBotsMinus);
	Plus->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleBotsPlus);
	BotSlider->OnValueChanged.AddDynamic(this, &UShooterMatchSetupUI::HandleBotSliderChanged);

	return MakeGroupPanel(WidgetTree, Column);
}

UWidget* UShooterMatchSetupUI::BuildDifficultySection()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	AddRow(Column, MakeSectionHeader(WidgetTree, LOCTEXT("DifficultySection", "DIFFICULTÉ DES BOTS")), FMargin(0.0f, 0.0f, 0.0f, 12.0f));

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();

	// Lot 17: four levels (Elite)
	constexpr int32 NumDifficulties = 4;
	for (int32 Index = 0; Index < NumDifficulties; ++Index)
	{
		const EShooterBotDifficulty Difficulty = static_cast<EShooterBotDifficulty>(Index);
		UShooterUIButton* Button = MakeChoice(UStrikeForceGameInstance::GetDifficultyName(Difficulty), FText::GetEmpty(),
			FName(*FString::Printf(TEXT("Difficulty_%d"), Index)), 139.0f, 54.0f, 2, Index);

		UHorizontalBoxSlot* ButtonSlot = Row->AddChildToHorizontalBox(Button);
		ButtonSlot->SetPadding(FMargin(0.0f, 0.0f, Index < NumDifficulties - 1 ? 12.0f : 0.0f, 0.0f));

		DifficultyButtons.Add(Button);
	}

	AddRow(Column, Row, FMargin(0.0f, 0.0f, 0.0f, 10.0f));

	DifficultyText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Regular, 13.0f, TextMuted, 0);
	DifficultyText->SetAutoWrapText(true);
	AddRow(Column, DifficultyText, FMargin(0.0f));

	return MakeGroupPanel(WidgetTree, Column);
}

UWidget* UShooterMatchSetupUI::BuildLimitsSection()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	AddRow(Column, MakeSectionHeader(WidgetTree, LOCTEXT("LimitsSection", "FIN DE PARTIE")), FMargin(0.0f, 0.0f, 0.0f, 12.0f));

	AddRow(Column, BuildLimitRow(LOCTEXT("ScoreLimit", "LIMITE DE SCORE"), FName("Score"), ScoreToggle, ScoreValueText, ScoreSteppers), FMargin(0.0f, 0.0f, 0.0f, 8.0f));
	AddRow(Column, BuildLimitRow(LOCTEXT("TimeLimit", "LIMITE DE TEMPS"), FName("Time"), TimeToggle, TimeValueText, TimeSteppers), FMargin(0.0f, 0.0f, 0.0f, 10.0f));

	UTextBlock* Note = MakeLabel(WidgetTree, LOCTEXT("LimitsNote", "La partie s'arrête à la première limite atteinte. Sans aucune limite, elle continue jusqu'à ce que vous la quittiez depuis la pause."), EFont::Regular, 12.0f, TextMuted, 0);
	Note->SetAutoWrapText(true);
	AddRow(Column, Note, FMargin(0.0f));

	ScoreToggle->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleScoreToggle);
	ScoreSteppers[0]->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleScoreMinus);
	ScoreSteppers[1]->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleScorePlus);
	TimeToggle->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleTimeToggle);
	TimeSteppers[0]->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleTimeMinus);
	TimeSteppers[1]->OnClicked.AddDynamic(this, &UShooterMatchSetupUI::HandleTimePlus);

	return MakeGroupPanel(WidgetTree, Column);
}

UWidget* UShooterMatchSetupUI::BuildLimitRow(const FText& Label, FName Prefix, TObjectPtr<UShooterUIButton>& OutToggle, TObjectPtr<UTextBlock>& OutValue, TArray<TObjectPtr<UShooterUIButton>>& OutSteppers)
{
	using namespace ShooterUIStyle;
	using namespace ShooterMatchSetupLayout;

	UBorder* RowPanel = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.6f), FMargin(16.0f, 6.0f, 8.0f, 6.0f));
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	RowPanel->SetContent(Row);

	UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Label, EFont::Heading, 15.0f, Text, 100));
	LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	LabelSlot->SetVerticalAlignment(VAlign_Center);

	OutToggle = MakeChoice(FText::GetEmpty(), FText::GetEmpty(), FName(*(Prefix.ToString() + TEXT("Toggle"))), 150.0f, 44.0f, -1, 0);
	UHorizontalBoxSlot* ToggleSlot = Row->AddChildToHorizontalBox(OutToggle);
	ToggleSlot->SetVerticalAlignment(VAlign_Center);
	ToggleSlot->SetPadding(FMargin(0.0f, 0.0f, 14.0f, 0.0f));

	UShooterUIButton* Minus = MakeStepper(FText::FromString(TEXT("–")), FName(*(Prefix.ToString() + TEXT("Minus"))));
	Row->AddChildToHorizontalBox(Minus)->SetVerticalAlignment(VAlign_Center);

	OutValue = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 24.0f, Text, 0, ETextJustify::Center);
	Row->AddChildToHorizontalBox(Boxed(WidgetTree, OutValue, 110.0f, 44.0f, HAlign_Center))->SetVerticalAlignment(VAlign_Center);

	UShooterUIButton* Plus = MakeStepper(FText::FromString(TEXT("+")), FName(*(Prefix.ToString() + TEXT("Plus"))));
	Row->AddChildToHorizontalBox(Plus)->SetVerticalAlignment(VAlign_Center);

	OutSteppers = { Minus, Plus };
	return RowPanel;
}

UShooterUIButton* UShooterMatchSetupUI::MakeChoice(const FText& Label, const FText& Caption, FName Name, float Width, float Height, int32 Kind, int32 Index)
{
	UShooterUIButton* Button = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), Name);
	Button->Setup(EShooterUIButtonStyle::Card, Label, Caption, nullptr, Width, Height);

	// map, mode, difficulty: the button stands for a value
	if (Kind >= 0)
	{
		UShooterSetupChoiceProxy* Proxy = NewObject<UShooterSetupChoiceProxy>(this);
		Proxy->Owner = this;
		Proxy->Kind = Kind;
		Proxy->Index = Index;
		Button->OnClicked.AddDynamic(Proxy, &UShooterSetupChoiceProxy::HandleClicked);
		ChoiceProxies.Add(Proxy);
	}

	return Button;
}

UShooterUIButton* UShooterMatchSetupUI::MakeStepper(const FText& Label, FName Name)
{
	UShooterUIButton* Button = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), Name);
	Button->Setup(EShooterUIButtonStyle::Secondary, Label, FText::GetEmpty(), nullptr, 48.0f, 44.0f);
	return Button;
}

void UShooterMatchSetupUI::NativeConstruct()
{
	Super::NativeConstruct();
	Refresh();
}

void UShooterMatchSetupUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	ShooterUIStyle::TickTweens(Tweens, InDeltaTime);
}

FReply UShooterMatchSetupUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (!InKeyEvent.IsRepeat() && (InKeyEvent.GetKey() == EKeys::Escape || InKeyEvent.GetKey() == EKeys::Gamepad_FaceButton_Right))
	{
		HandleBackClicked();
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterMatchSetupUI::Refresh()
{
	if (const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		Draft = GameInstance->GetMatchSettings();
	}

	SetLaunching(false);
	UpdateView();

	// slide in again each time the screen is shown
	Tweens = EnterTweenTemplates;

	for (ShooterUIStyle::FTween& Tween : Tweens)
	{
		Tween.ApplyStart();
	}
}

void UShooterMatchSetupUI::FocusDefault()
{
	if (LaunchButton)
	{
		LaunchButton->FocusButton();
	}
}

void UShooterMatchSetupUI::SetLaunching(bool bInLaunching)
{
	bLaunching = bInLaunching;

	if (LaunchButton)
	{
		LaunchButton->SetIsEnabled(!bLaunching);
	}

	if (BackButton)
	{
		BackButton->SetIsEnabled(!bLaunching);
	}
}

void UShooterMatchSetupUI::Commit()
{
	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		GameInstance->SetMatchSettings(Draft);
		Draft = GameInstance->GetMatchSettings();
	}

	UpdateView();
}

void UShooterMatchSetupUI::UpdateView()
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const TArray<FShooterMapInfo> Maps = GameInstance ? GameInstance->GetMaps() : TArray<FShooterMapInfo>();
	const int32 MaxBots = GameInstance ? GameInstance->GetMaxBots(Draft.MapId) : 11;

	// map
	for (int32 Index = 0; Index < MapButtons.Num(); ++Index)
	{
		const bool bSelected = Maps.IsValidIndex(Index) && Maps[Index].Id == Draft.MapId;
		MapButtons[Index]->SetSelected(bSelected);
		MapFrames[Index]->SetBrushColor(bSelected ? ShooterUIStyle::Accent : ShooterUIStyle::Steel.CopyWithNewOpacity(0.25f));
	}

	// mode
	for (UShooterUIButton* Button : ModeButtons)
	{
		const FName ButtonName = Button->GetFName();
		const EShooterMatchMode ButtonMode = ButtonName == FName("Mode_DM") ? EShooterMatchMode::Deathmatch
			: (ButtonName == FName("Mode_DOM") ? EShooterMatchMode::Domination : EShooterMatchMode::TeamDeathmatch);
		Button->SetSelected(ButtonMode == Draft.Mode);
	}

	// bots
	bRefreshing = true;
	BotSlider->SetMinValue(static_cast<float>(FShooterMatchSettings::MinBots));
	BotSlider->SetMaxValue(static_cast<float>(MaxBots));
	BotSlider->SetValue(static_cast<float>(Draft.BotCount));
	bRefreshing = false;

	BotCountText->SetText(FText::AsNumber(Draft.BotCount));

	int32 Allies = 0;
	int32 Enemies = 0;
	Draft.GetTeamSizes(Allies, Enemies);

	if (Draft.Mode != EShooterMatchMode::Deathmatch)
	{
		TeamSplitText->SetText(FText::Format(LOCTEXT("TeamSplit", "{0} ALLIÉ(S)  ·  {1} ENNEMI(S)   —   {2} CONTRE {3}"),
			FText::AsNumber(Allies), FText::AsNumber(Enemies), FText::AsNumber(Allies + 1), FText::AsNumber(Enemies)));
	}
	else
	{
		TeamSplitText->SetText(FText::Format(LOCTEXT("DMSplit", "{0} ADVERSAIRE(S)   —   CHACUN POUR SOI"), FText::AsNumber(Enemies)));
	}

	// difficulty
	for (int32 Index = 0; Index < DifficultyButtons.Num(); ++Index)
	{
		DifficultyButtons[Index]->SetSelected(Index == static_cast<int32>(Draft.Difficulty));
	}

	DifficultyText->SetText(UStrikeForceGameInstance::GetDifficultyDescription(Draft.Difficulty));

	// limits
	ScoreToggle->SetLabel(Draft.bUseScoreLimit ? LOCTEXT("On", "ACTIVÉE") : LOCTEXT("Off", "DÉSACTIVÉE"));
	ScoreToggle->SetSelected(Draft.bUseScoreLimit);
	ScoreValueText->SetText(FText::AsNumber(Draft.ScoreLimit));
	ScoreValueText->SetColorAndOpacity(FSlateColor(Draft.bUseScoreLimit ? ShooterUIStyle::Text : ShooterUIStyle::TextMuted.CopyWithNewOpacity(0.45f)));

	for (UShooterUIButton* Stepper : ScoreSteppers)
	{
		Stepper->SetIsEnabled(Draft.bUseScoreLimit);
	}

	TimeToggle->SetLabel(Draft.bUseTimeLimit ? LOCTEXT("On", "ACTIVÉE") : LOCTEXT("Off", "DÉSACTIVÉE"));
	TimeToggle->SetSelected(Draft.bUseTimeLimit);
	TimeValueText->SetText(FText::Format(LOCTEXT("Minutes", "{0} MIN"), FText::AsNumber(Draft.TimeLimitMinutes)));
	TimeValueText->SetColorAndOpacity(FSlateColor(Draft.bUseTimeLimit ? ShooterUIStyle::Text : ShooterUIStyle::TextMuted.CopyWithNewOpacity(0.45f)));

	for (UShooterUIButton* Stepper : TimeSteppers)
	{
		Stepper->SetIsEnabled(Draft.bUseTimeLimit);
	}

	// summary next to LANCER
	const FShooterMapInfo* Map = GameInstance ? GameInstance->FindMap(Draft.MapId) : nullptr;
	FText Limits;

	if (Draft.bUseScoreLimit && Draft.bUseTimeLimit)
	{
		Limits = FText::Format(Draft.Mode == EShooterMatchMode::Domination ? LOCTEXT("BothLimitsPoints", "{0} POINTS OU {1} MIN") : LOCTEXT("BothLimits", "{0} ÉLIM. OU {1} MIN"),
			FText::AsNumber(Draft.ScoreLimit), FText::AsNumber(Draft.TimeLimitMinutes));
	}
	else if (Draft.bUseScoreLimit)
	{
		Limits = FText::Format(Draft.Mode == EShooterMatchMode::Domination ? LOCTEXT("ScoreOnlyPoints", "{0} POINTS") : LOCTEXT("ScoreOnly", "{0} ÉLIMINATIONS"),
			FText::AsNumber(Draft.ScoreLimit));
	}
	else if (Draft.bUseTimeLimit)
	{
		Limits = FText::Format(LOCTEXT("TimeOnly", "{0} MINUTES"), FText::AsNumber(Draft.TimeLimitMinutes));
	}
	else
	{
		Limits = LOCTEXT("NoLimit", "SANS LIMITE");
	}

	SummaryText->SetText(FText::Format(LOCTEXT("Summary", "{0}  ·  {1}  ·  {2} BOTS {3}  ·  {4}"),
		Map ? Map->DisplayName : FText::FromName(Draft.MapId), UStrikeForceGameInstance::GetModeName(Draft.Mode),
		FText::AsNumber(Draft.BotCount), UStrikeForceGameInstance::GetDifficultyName(Draft.Difficulty), Limits));
}

void UShooterMatchSetupUI::SelectMap(int32 MapIndex)
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);

	if (GameInstance && GameInstance->GetMaps().IsValidIndex(MapIndex))
	{
		Draft.MapId = GameInstance->GetMaps()[MapIndex].Id;
		Commit();
	}
}

void UShooterMatchSetupUI::SelectMode(EShooterMatchMode Mode)
{
	// Lot 21: the score of a Domination match counts the points of the flags, not the eliminations: each mode starts with
	// its own limit when the player goes from one kind to the other
	const bool bWasDomination = Draft.Mode == EShooterMatchMode::Domination;
	const bool bIsDomination = Mode == EShooterMatchMode::Domination;

	if (bIsDomination != bWasDomination)
	{
		Draft.ScoreLimit = bIsDomination ? FShooterMatchSettings::DominationScoreLimit : FShooterMatchSettings().ScoreLimit;
	}

	Draft.Mode = Mode;
	Commit();
}

void UShooterMatchSetupUI::SetBotCount(int32 Count)
{
	Draft.BotCount = Count;
	Commit();
}

void UShooterMatchSetupUI::SelectDifficulty(EShooterBotDifficulty Difficulty)
{
	Draft.Difficulty = Difficulty;
	Commit();
}

void UShooterMatchSetupUI::SetScoreLimit(bool bEnabled, int32 Score)
{
	Draft.bUseScoreLimit = bEnabled;
	Draft.ScoreLimit = Score;
	Commit();
}

void UShooterMatchSetupUI::SetTimeLimit(bool bEnabled, int32 Minutes)
{
	Draft.bUseTimeLimit = bEnabled;
	Draft.TimeLimitMinutes = Minutes;
	Commit();
}

void UShooterMatchSetupUI::HandleBotsMinus()
{
	SetBotCount(Draft.BotCount - 1);
}

void UShooterMatchSetupUI::HandleBotsPlus()
{
	SetBotCount(Draft.BotCount + 1);
}

void UShooterMatchSetupUI::HandleBotSliderChanged(float Value)
{
	if (!bRefreshing && FMath::RoundToInt(Value) != Draft.BotCount)
	{
		SetBotCount(FMath::RoundToInt(Value));
	}
}

void UShooterMatchSetupUI::HandleScoreToggle()
{
	SetScoreLimit(!Draft.bUseScoreLimit, Draft.ScoreLimit);
}

void UShooterMatchSetupUI::HandleScoreMinus()
{
	SetScoreLimit(Draft.bUseScoreLimit, Draft.ScoreLimit - FShooterMatchSettings::ScoreLimitStep);
}

void UShooterMatchSetupUI::HandleScorePlus()
{
	SetScoreLimit(Draft.bUseScoreLimit, Draft.ScoreLimit + FShooterMatchSettings::ScoreLimitStep);
}

void UShooterMatchSetupUI::HandleTimeToggle()
{
	SetTimeLimit(!Draft.bUseTimeLimit, Draft.TimeLimitMinutes);
}

void UShooterMatchSetupUI::HandleTimeMinus()
{
	SetTimeLimit(Draft.bUseTimeLimit, Draft.TimeLimitMinutes - 1);
}

void UShooterMatchSetupUI::HandleTimePlus()
{
	SetTimeLimit(Draft.bUseTimeLimit, Draft.TimeLimitMinutes + 1);
}

void UShooterMatchSetupUI::HandleLaunchClicked()
{
	// one launch only: the buttons stay disabled until the level changes
	if (bLaunching)
	{
		return;
	}

	Commit();
	SetLaunching(true);
	OnLaunchRequested.Broadcast();
}

void UShooterMatchSetupUI::HandleBackClicked()
{
	if (!bLaunching)
	{
		OnBackRequested.Broadcast();
	}
}

#undef LOCTEXT_NAMESPACE
