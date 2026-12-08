// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterMatchIntroUI.h"
#include "ShooterUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

namespace ShooterMatchIntroLayout
{
	/** Height of the two bands, px at 1080p */
	constexpr float BandHeight = 104.0f;

	/** The picture comes out of black over this time */
	constexpr float VeilTime = 0.9f;

	/** The title: when it starts to show, how long it takes, when it leaves */
	constexpr float TitleStart = 0.35f;
	constexpr float TitleIn = 0.5f;
	constexpr float TitleEnd = 3.1f;
	constexpr float TitleOut = 0.6f;

	/** The bands slide away at the end */
	constexpr float BandsOutStart = 3.3f;
	constexpr float BandsOut = 0.7f;

	float Smooth(float X)
	{
		X = FMath::Clamp(X, 0.0f, 1.0f);
		return X * X * (3.0f - 2.0f * X);
	}
}

void UShooterMatchIntroUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	using namespace ShooterMatchIntroLayout;

	SetVisibility(ESlateVisibility::HitTestInvisible);

	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>();
	WidgetTree->RootWidget = Root;

	// the black the picture comes out of
	Veil = MakePanel(WidgetTree, FLinearColor::Black, FMargin(0.0f));
	UCanvasPanelSlot* VeilSlot = Root->AddChildToCanvas(Veil);
	VeilSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
	VeilSlot->SetOffsets(FMargin(0.0f));

	// the two bands of a film
	TopBand = MakePanel(WidgetTree, FLinearColor::Black, FMargin(0.0f));
	UCanvasPanelSlot* TopSlot = Root->AddChildToCanvas(TopBand);
	TopSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 0.0f));
	TopSlot->SetOffsets(FMargin(0.0f, 0.0f, 0.0f, BandHeight));

	BottomBand = MakePanel(WidgetTree, FLinearColor::Black, FMargin(0.0f));
	UCanvasPanelSlot* BottomSlot = Root->AddChildToCanvas(BottomBand);
	BottomSlot->SetAnchors(FAnchors(0.0f, 1.0f, 1.0f, 1.0f));
	BottomSlot->SetAlignment(FVector2D(0.0f, 1.0f));
	BottomSlot->SetOffsets(FMargin(0.0f, 0.0f, 0.0f, BandHeight));

	// the title, over the bottom band: an orange rule, the map, the rules, the teams
	Title = WidgetTree->ConstructWidget<UVerticalBox>();
	UCanvasPanelSlot* TitleSlot = Root->AddChildToCanvas(Title);
	TitleSlot->SetAnchors(FAnchors(0.0f, 1.0f));
	TitleSlot->SetAlignment(FVector2D(0.0f, 1.0f));
	TitleSlot->SetPosition(FVector2D(96.0f, -(BandHeight + 36.0f)));
	TitleSlot->SetAutoSize(true);

	UBorder* Rule = MakePanel(WidgetTree, Accent, FMargin(0.0f));
	Rule->SetPadding(FMargin(36.0f, 2.0f));
	UVerticalBoxSlot* RuleSlot = Title->AddChildToVerticalBox(Rule);
	RuleSlot->SetHorizontalAlignment(HAlign_Left);
	RuleSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 14.0f));

	MapText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 58.0f, Text, 60);
	Title->AddChildToVerticalBox(MapText);

	RulesText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 20.0f, Accent, 160);
	UVerticalBoxSlot* RulesSlot = Title->AddChildToVerticalBox(RulesText);
	RulesSlot->SetPadding(FMargin(2.0f, 6.0f, 0.0f, 0.0f));

	TeamsText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 15.0f, TextMuted, 160);
	UVerticalBoxSlot* TeamsSlot = Title->AddChildToVerticalBox(TeamsText);
	TeamsSlot->SetPadding(FMargin(2.0f, 6.0f, 0.0f, 0.0f));

	Title->SetRenderOpacity(0.0f);
}

void UShooterMatchIntroUI::Setup(const FText& MapName, const FText& RulesLine, const FText& TeamsLine)
{
	if (MapText)
	{
		MapText->SetText(MapName);
	}

	if (RulesText)
	{
		RulesText->SetText(RulesLine);
	}

	if (TeamsText)
	{
		TeamsText->SetText(TeamsLine);
	}

	Age = 0.0f;
}

float UShooterMatchIntroUI::GetTitleOpacity() const
{
	using namespace ShooterMatchIntroLayout;
	return Smooth((Age - TitleStart) / TitleIn) * (1.0f - Smooth((Age - TitleEnd) / TitleOut));
}

FText UShooterMatchIntroUI::GetMapText() const
{
	return MapText ? MapText->GetText() : FText::GetEmpty();
}

void UShooterMatchIntroUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	using namespace ShooterMatchIntroLayout;

	// real time, a long first frame (the level just loaded) counts for a tenth of a second at most
	Age += FMath::Min(InDeltaTime, 0.1f);

	if (Veil)
	{
		Veil->SetRenderOpacity(1.0f - Smooth(Age / VeilTime));
	}

	if (Title)
	{
		const float Shown = GetTitleOpacity();
		Title->SetRenderOpacity(Shown);

		// it settles from a little lower
		Title->SetRenderTranslation(FVector2D(0.0f, (1.0f - Smooth((Age - TitleStart) / TitleIn)) * 18.0f));
	}

	const float Away = Smooth((Age - BandsOutStart) / BandsOut) * (BandHeight + 4.0f);

	if (TopBand)
	{
		TopBand->SetRenderTranslation(FVector2D(0.0f, -Away));
	}

	if (BottomBand)
	{
		BottomBand->SetRenderTranslation(FVector2D(0.0f, Away));
	}

	if (Age >= Duration)
	{
		RemoveFromParent();
	}
}
