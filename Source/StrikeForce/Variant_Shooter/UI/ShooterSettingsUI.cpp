// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterSettingsUI.h"
#include "ShooterUIButton.h"
#include "Components/Image.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "ShooterUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CheckBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/Slider.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/WidgetSwitcher.h"
#include "Framework/Application/SlateApplication.h"
#include "InputCoreTypes.h"

#define LOCTEXT_NAMESPACE "ShooterSettingsUI"

namespace ShooterSettingsLayout
{
	// Lot 13: categories on the left, page on the right
	constexpr float PanelWidth = 1720.0f;
	constexpr float PanelHeight = 940.0f;

	/** Lot 14: width of the information panel on the right */
	constexpr float InfoPanelWidth = 380.0f;
	constexpr float RowHeight = 40.0f;
	constexpr float TabColumnWidth = 260.0f;

	constexpr int32 NumActions = static_cast<int32>(EStrikeForceKeyAction::Count);

	/** PARAMÈTRES APPLIQUÉS */
	const FLinearColor SuccessColor(0.45f, 0.80f, 0.48f);

	/** Main button of the screen: APPLIQUER LES CHANGEMENTS, APPLIQUER ET QUITTER */
	const FLinearColor PrimaryButtonColor(0.26f, 0.18f, 0.06f, 1.0f);
	const FLinearColor PrimaryButtonHoverColor(0.42f, 0.30f, 0.11f, 1.0f);

	/** Letter spacing of the footer buttons: tighter than the menus, so the long labels keep a margin */
	constexpr int32 FooterLetterSpacing = 120;

	/** Changes the letter spacing of a button label */
	void SetLetterSpacing(UTextBlock* Label, int32 LetterSpacing)
	{
		if (Label)
		{
			FSlateFontInfo Font = Label->GetFont();
			Font.LetterSpacing = LetterSpacing;
			Label->SetFont(Font);
		}
	}

	/** Label of a disabled button */
	const FLinearColor DisabledTextColor(0.30f, 0.32f, 0.34f);

	/** Gives a button made by ShooterUIStyle::MakeButton the look of the main button (orange) */
	void MakePrimary(UButton* Button)
	{
		ShooterUIStyle::MakePrimaryButton(Button);
	}

	/** Enables or disables a button, and dims its label when disabled */
	void SetButtonEnabled(UButton* Button, UTextBlock* Label, bool bEnabled)
	{
		if (Button)
		{
			Button->SetIsEnabled(bEnabled);
		}

		if (Label)
		{
			Label->SetColorAndOpacity(FSlateColor(bEnabled ? ShooterUIStyle::TextColor : DisabledTextColor));
		}
	}

	/** Left aligned text */
	UTextBlock* MakeLeftText(UWidgetTree* WidgetTree, const FText& Text, float Size, const FLinearColor& Color, bool bBold = false, int32 LetterSpacing = 0)
	{
		UTextBlock* TextBlock = ShooterUIStyle::MakeText(WidgetTree, Text, Size, Color, bBold, LetterSpacing);
		TextBlock->SetJustification(ETextJustify::Left);
		return TextBlock;
	}

	/** Section title: orange accent bar, title, line under it (shared header of the UI) */
	UVerticalBox* MakeSectionTitle(UWidgetTree* WidgetTree, const FText& Title)
	{
		return ShooterUIStyle::MakeSectionHeader(WidgetTree, Title);
	}

	/** Adds a child to a vertical box, filling the width */
	UVerticalBoxSlot* AddRow(UVerticalBox* Box, UWidget* Child, const FMargin& Padding = FMargin(0.0f, 0.0f, 0.0f, 6.0f))
	{
		UVerticalBoxSlot* RowSlot = Box->AddChildToVerticalBox(Child);
		RowSlot->SetHorizontalAlignment(HAlign_Fill);
		RowSlot->SetPadding(Padding);
		return RowSlot;
	}

	/** Label on the left, filling, and a widget on the right, on a row panel */
	UWidget* MakeLabeledRow(UWidgetTree* WidgetTree, const FText& Label, UWidget* Right)
	{
		UBorder* RowPanel = ShooterUIStyle::MakePanel(WidgetTree, ShooterUIStyle::Surface.CopyWithNewOpacity(0.55f), FMargin(14.0f, 3.0f, 6.0f, 3.0f));

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
		RowPanel->SetContent(Row);

		UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(MakeLeftText(WidgetTree, Label, 13.0f, ShooterUIStyle::TextColor, true, 120));
		LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		LabelSlot->SetVerticalAlignment(VAlign_Center);

		UHorizontalBoxSlot* RightSlot = Row->AddChildToHorizontalBox(Right);
		RightSlot->SetVerticalAlignment(VAlign_Center);

		return RowPanel;
	}

	/** Key caps of a control: KEY  /  KEY */
	UHorizontalBox* MakeKeyCaps(UWidgetTree* WidgetTree, const TArray<FText>& Keys)
	{
		UHorizontalBox* Caps = WidgetTree->ConstructWidget<UHorizontalBox>();

		for (int32 Index = 0; Index < Keys.Num(); ++Index)
		{
			UHorizontalBoxSlot* CapSlot = Caps->AddChildToHorizontalBox(ShooterUIStyle::MakeKeyCap(WidgetTree, Keys[Index], 11.0f));
			CapSlot->SetVerticalAlignment(VAlign_Center);
			CapSlot->SetPadding(FMargin(Index > 0 ? 6.0f : 0.0f, 0.0f, 0.0f, 0.0f));
		}

		return Caps;
	}

	/** Explanation under a setting */
	UTextBlock* MakeNote(UWidgetTree* WidgetTree, const FText& Text)
	{
		UTextBlock* Note = MakeLeftText(WidgetTree, Text, 11.0f, ShooterUIStyle::MutedTextColor);
		Note->SetAutoWrapText(true);
		return Note;
	}

	/** Puts a widget in a box of the given size, aligned in it. 0 leaves a size free */
	USizeBox* WrapInBox(UWidgetTree* WidgetTree, UWidget* Child, float Width, float Height, EHorizontalAlignment HAlign, EVerticalAlignment VAlign)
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

	/** Thin flat slider tinted with the menu colors */
	USlider* MakeSlider(UWidgetTree* WidgetTree, float MinValue, float MaxValue, float StepSize, FName WidgetName)
	{
		USlider* Slider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), WidgetName);
		Slider->SetMinValue(MinValue);
		Slider->SetMaxValue(MaxValue);
		Slider->SetStepSize(StepSize);
		Slider->SetSliderBarColor(ShooterUIStyle::SurfaceLight);
		Slider->SetSliderHandleColor(ShooterUIStyle::AccentColor);

		// Lot 13: flat bar, square orange handle
		FSliderStyle Style = Slider->GetWidgetStyle();
		Style.SetNormalBarImage(FSlateColorBrush(FLinearColor::White));
		Style.SetHoveredBarImage(FSlateColorBrush(FLinearColor::White));
		Style.SetNormalThumbImage(FSlateRoundedBoxBrush(FLinearColor::White, 2.0f, FVector2f(12.0f, 20.0f)));
		Style.SetHoveredThumbImage(FSlateRoundedBoxBrush(FLinearColor::White, 2.0f, FVector2f(14.0f, 22.0f)));
		Style.BarThickness = 4.0f;
		Slider->SetWidgetStyle(Style);
		return Slider;
	}

	/** Check box: dark box, orange when checked */
	void StyleCheckBox(UCheckBox* CheckBox)
	{
		FCheckBoxStyle Style = CheckBox->GetWidgetStyle();
		const FVector2f Size(24.0f, 24.0f);
		Style.SetUncheckedImage(FSlateRoundedBoxBrush(ShooterUIStyle::SurfaceLight, 3.0f, ShooterUIStyle::Steel.CopyWithNewOpacity(0.5f), 1.0f, Size));
		Style.SetUncheckedHoveredImage(FSlateRoundedBoxBrush(ShooterUIStyle::SurfaceLight, 3.0f, ShooterUIStyle::Accent, 1.0f, Size));
		Style.SetUncheckedPressedImage(FSlateRoundedBoxBrush(ShooterUIStyle::Surface, 3.0f, ShooterUIStyle::Accent, 1.0f, Size));
		Style.SetCheckedImage(FSlateRoundedBoxBrush(ShooterUIStyle::Accent, 3.0f, ShooterUIStyle::Accent, 1.0f, Size));
		Style.SetCheckedHoveredImage(FSlateRoundedBoxBrush(ShooterUIStyle::Accent, 3.0f, ShooterUIStyle::Text, 1.0f, Size));
		Style.SetCheckedPressedImage(FSlateRoundedBoxBrush(ShooterUIStyle::Accent * 0.8f, 3.0f, ShooterUIStyle::Accent, 1.0f, Size));
		CheckBox->SetWidgetStyle(Style);
	}
}

void UShooterGraphicsOptionProxy::HandleClicked()
{
	if (UShooterSettingsUI* Settings = Owner.Get())
	{
		Settings->StepGraphicsOption(Option, Delta);
	}
}

void UShooterRebindButtonProxy::HandleClicked()
{
	if (UShooterSettingsUI* Settings = Owner.Get())
	{
		Settings->StartRebind(Action);
	}
}

void UShooterSettingsUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	// keyboard focus, for Escape and the key capture
	SetIsFocusable(true);

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterSettingsLayout;

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	// dark backdrop over the game or the main menu
	UBorder* Backdrop = WidgetTree->ConstructWidget<UBorder>();
	Backdrop->SetBrushColor(ShooterUIStyle::Background.CopyWithNewOpacity(0.92f));

	UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
	BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
	BackdropSlot->SetVerticalAlignment(VAlign_Fill);

	// centered panel
	USizeBox* PanelBox = WidgetTree->ConstructWidget<USizeBox>();
	PanelBox->SetWidthOverride(PanelWidth);
	PanelBox->SetHeightOverride(PanelHeight);

	UOverlaySlot* PanelSlot = Root->AddChildToOverlay(PanelBox);
	PanelSlot->SetHorizontalAlignment(HAlign_Center);
	PanelSlot->SetVerticalAlignment(VAlign_Center);

	// Lot 14: no boxed window any more, the screen itself is the settings page (settings reference)
	UBorder* Panel = WidgetTree->ConstructWidget<UBorder>();
	Panel->SetBrushColor(FLinearColor::Transparent);
	Panel->SetPadding(FMargin(0.0f));
	PanelBox->AddChild(Panel);
	Tweens.Add(ShooterUIStyle::MakeEnterTween(PanelBox, FVector2D(0.0f, 16.0f), 0.2f));

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	Panel->SetContent(Column);
	PanelContent = Column;

	// Lot 14 header: PARAMÈTRES over the big name of the category, the apply rule on the right
	UHorizontalBox* Header = WidgetTree->ConstructWidget<UHorizontalBox>();

	USizeBox* HeaderIndent = WidgetTree->ConstructWidget<USizeBox>();
	HeaderIndent->SetWidthOverride(TabColumnWidth + 36.0f);
	Header->AddChildToHorizontalBox(HeaderIndent);

	UVerticalBox* TitleColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	TitleColumn->AddChildToVerticalBox(ShooterUIStyle::MakeLabel(WidgetTree, LOCTEXT("Title", "PARAMÈTRES"), ShooterUIStyle::EFont::Heading, 14.0f, ShooterUIStyle::Accent, 300));
	PageTitleText = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Display, 50.0f, ShooterUIStyle::Text, 60);
	TitleColumn->AddChildToVerticalBox(PageTitleText);

	UHorizontalBoxSlot* TitleSlot = Header->AddChildToHorizontalBox(TitleColumn);
	TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	TitleSlot->SetVerticalAlignment(VAlign_Bottom);

	UHorizontalBoxSlot* CaptionSlot = Header->AddChildToHorizontalBox(ShooterUIStyle::MakeLabel(WidgetTree, LOCTEXT("Caption", "LES CHANGEMENTS S'APPLIQUENT AVEC « APPLIQUER »"), ShooterUIStyle::EFont::Heading, 12.0f, ShooterUIStyle::TextMuted, 200));
	CaptionSlot->SetVerticalAlignment(VAlign_Bottom);
	CaptionSlot->SetPadding(FMargin(26.0f, 0.0f, 0.0f, 10.0f));

	AddRow(Column, Header, FMargin(0.0f, 0.0f, 0.0f, 18.0f));

	// body: categories on the left, page and footer on the right
	UHorizontalBox* Body = WidgetTree->ConstructWidget<UHorizontalBox>();
	UVerticalBoxSlot* BodySlot = Column->AddChildToVerticalBox(Body);
	BodySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	UBorder* TabPanel = ShooterUIStyle::MakePanel(WidgetTree, FLinearColor::Transparent, FMargin(0.0f, 4.0f, 0.0f, 18.0f));
	UVerticalBox* TabColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	TabPanel->SetContent(TabColumn);

	USizeBox* TabBox = WidgetTree->ConstructWidget<USizeBox>();
	TabBox->SetWidthOverride(TabColumnWidth);
	TabBox->AddChild(TabPanel);
	Body->AddChildToHorizontalBox(TabBox)->SetVerticalAlignment(VAlign_Fill);

	const FText TabNames[] = { LOCTEXT("TabControls", "COMMANDES"), LOCTEXT("TabGameplay", "GAMEPLAY"), LOCTEXT("TabGraphics", "GRAPHISMES"), LOCTEXT("TabAudio", "AUDIO") };
	const TCHAR* TabIcons[] = { TEXT("Keyboard"), TEXT("Sliders"), TEXT("Monitor"), TEXT("Headset") };

	for (int32 TabIndex = 0; TabIndex < UE_ARRAY_COUNT(TabNames); ++TabIndex)
	{
		UShooterUIButton* TabButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName(*FString::Printf(TEXT("TabButton_%d"), TabIndex)));
		TabButton->Setup(EShooterUIButtonStyle::Tab, TabNames[TabIndex], FText::GetEmpty(), ShooterUIStyle::GetIcon(TabIcons[TabIndex]), TabColumnWidth, 52.0f);

		UVerticalBoxSlot* TabSlot = TabColumn->AddChildToVerticalBox(TabButton);
		TabSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));

		TabButtons.Add(TabButton);
	}

	TabButtons[0]->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleControlsTabClicked);
	TabButtons[1]->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleMouseTabClicked);
	TabButtons[2]->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleDisplayTabClicked);
	TabButtons[3]->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleAudioTabClicked);

	UVerticalBox* Right = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* RightSlot = Body->AddChildToHorizontalBox(Right);
	RightSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	RightSlot->SetPadding(FMargin(36.0f, 0.0f, 36.0f, 0.0f));

	// pages
	// Lot 13: each page scrolls when it is taller than the panel (small resolutions, long lists), instead of
	// running under the footer. Keyboard and gamepad focus scroll the page to the focused row
	auto MakeScrollingPage = [this](UWidget* Page)
	{
		UScrollBox* Scroll = WidgetTree->ConstructWidget<UScrollBox>();
		Scroll->SetScrollbarThickness(FVector2D(4.0f, 4.0f));
		Scroll->SetScrollbarPadding(FMargin(10.0f, 0.0f, 0.0f, 0.0f));
		Scroll->SetScrollWhenFocusChanges(EScrollWhenFocusChanges::AnimatedScroll);

		// discreet steel thumb on a dark track, orange when used
		FScrollBarStyle BarStyle = Scroll->GetWidgetBarStyle();
		BarStyle.SetVerticalBackgroundImage(FSlateRoundedBoxBrush(ShooterUIStyle::SurfaceLight, 2.0f));
		BarStyle.SetNormalThumbImage(FSlateRoundedBoxBrush(ShooterUIStyle::Steel.CopyWithNewOpacity(0.7f), 2.0f));
		BarStyle.SetHoveredThumbImage(FSlateRoundedBoxBrush(ShooterUIStyle::Accent, 2.0f));
		BarStyle.SetDraggedThumbImage(FSlateRoundedBoxBrush(ShooterUIStyle::Accent, 2.0f));
		Scroll->SetWidgetBarStyle(BarStyle);
		Scroll->AddChild(Page);
		return Scroll;
	};

	PageSwitcher = WidgetTree->ConstructWidget<UWidgetSwitcher>();
	PageSwitcher->AddChild(MakeScrollingPage(BuildControlsPage()));
	PageSwitcher->AddChild(MakeScrollingPage(BuildMousePage()));
	PageSwitcher->AddChild(MakeScrollingPage(BuildGraphicsPage()));
	PageSwitcher->AddChild(MakeScrollingPage(BuildAudioPage()));

	UVerticalBoxSlot* PageSlot = Right->AddChildToVerticalBox(PageSwitcher);
	PageSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	PageSlot->SetHorizontalAlignment(HAlign_Fill);

	AddRow(Right, BuildFooter(), FMargin(0.0f));

	//~ Lot 14: information panel on the right, about the current category (settings reference)

	UVerticalBox* Info = WidgetTree->ConstructWidget<UVerticalBox>();
	InfoTitleText = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Display, 22.0f, ShooterUIStyle::Text, 80);
	Info->AddChildToVerticalBox(InfoTitleText);
	UVerticalBoxSlot* InfoBarSlot = Info->AddChildToVerticalBox(ShooterUIStyle::MakeBar(WidgetTree, ShooterUIStyle::Accent, 40.0f, 3.0f));
	InfoBarSlot->SetHorizontalAlignment(HAlign_Left);
	InfoBarSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 16.0f));

	InfoBodyText = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Regular, 14.0f, ShooterUIStyle::Text.CopyWithNewOpacity(0.86f), 0);
	InfoBodyText->SetAutoWrapText(true);
	Info->AddChildToVerticalBox(InfoBodyText);

	UVerticalBoxSlot* InfoSpacerSlot = Info->AddChildToVerticalBox(WidgetTree->ConstructWidget<USpacer>());
	InfoSpacerSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	UVerticalBoxSlot* InfoLineSlot = Info->AddChildToVerticalBox(ShooterUIStyle::MakeSeparator(WidgetTree, false, 0.0f));
	InfoLineSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 14.0f));

	UHorizontalBox* BackHint = WidgetTree->ConstructWidget<UHorizontalBox>();
	BackHint->AddChildToHorizontalBox(ShooterUIStyle::MakeKeyCap(WidgetTree, LOCTEXT("BackKey", "ÉCHAP  /  B"), 11.0f))->SetVerticalAlignment(VAlign_Center);
	UHorizontalBoxSlot* BackHintSlot = BackHint->AddChildToHorizontalBox(ShooterUIStyle::MakeLabel(WidgetTree, LOCTEXT("BackHint", "RETOUR"), ShooterUIStyle::EFont::Heading, 13.0f, ShooterUIStyle::Text, 160));
	BackHintSlot->SetVerticalAlignment(VAlign_Center);
	BackHintSlot->SetPadding(FMargin(10.0f, 0.0f, 0.0f, 0.0f));
	Info->AddChildToVerticalBox(BackHint);

	UBorder* InfoFrame = ShooterUIStyle::MakePanel(WidgetTree, ShooterUIStyle::Steel.CopyWithNewOpacity(0.22f), FMargin(1.0f));
	UBorder* InfoPanel = ShooterUIStyle::MakePanel(WidgetTree, ShooterUIStyle::Background.CopyWithNewOpacity(0.7f), FMargin(24.0f, 22.0f, 24.0f, 22.0f));
	InfoPanel->SetContent(Info);
	InfoFrame->SetContent(InfoPanel);

	USizeBox* InfoBox = WidgetTree->ConstructWidget<USizeBox>();
	InfoBox->SetWidthOverride(InfoPanelWidth);
	InfoBox->AddChild(InfoFrame);
	Body->AddChildToHorizontalBox(InfoBox)->SetVerticalAlignment(VAlign_Fill);

	// leave confirmation, over everything, hidden until needed
	UOverlaySlot* ConfirmationSlot = Root->AddChildToOverlay(BuildConfirmation());
	ConfirmationSlot->SetHorizontalAlignment(HAlign_Fill);
	ConfirmationSlot->SetVerticalAlignment(VAlign_Fill);

	// Lot 13: the focused button looks hovered (keyboard and gamepad navigation)
	WidgetTree->ForEachWidget([this](UWidget* Widget)
	{
		if (UButton* Button = Cast<UButton>(Widget))
		{
			FocusHighlighter.Add(Button);
		}
	});
}

UWidget* UShooterSettingsUI::BuildFooter()
{
	using namespace ShooterSettingsLayout;

	UVerticalBox* Footer = WidgetTree->ConstructWidget<UVerticalBox>();

	// status line on the left (key conflicts, waiting for a key, help), pending state on the right, above APPLIQUER
	UHorizontalBox* StatusRow = WidgetTree->ConstructWidget<UHorizontalBox>();

	StatusText = MakeLeftText(WidgetTree, FText::GetEmpty(), 12.0f, ShooterUIStyle::MutedTextColor, true, 80);
	StatusText->SetAutoWrapText(true);

	UHorizontalBoxSlot* StatusSlot = StatusRow->AddChildToHorizontalBox(StatusText);
	StatusSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	StatusSlot->SetVerticalAlignment(VAlign_Bottom);
	StatusSlot->SetPadding(FMargin(0.0f, 0.0f, 24.0f, 0.0f));

	PendingText = ShooterUIStyle::MakeText(WidgetTree, FText::GetEmpty(), 13.0f, ShooterUIStyle::MutedTextColor, true, 150);
	PendingText->SetJustification(ETextJustify::Right);

	UHorizontalBoxSlot* PendingSlot = StatusRow->AddChildToHorizontalBox(PendingText);
	PendingSlot->SetVerticalAlignment(VAlign_Bottom);

	AddRow(Footer, StatusRow, FMargin(0.0f, 10.0f, 0.0f, 12.0f));

	// buttons: reset and revert on the left, apply and back on the right
	UHorizontalBox* Buttons = WidgetTree->ConstructWidget<UHorizontalBox>();

	UButton* ResetButtonWidget = nullptr;
	UTextBlock* ResetLabelWidget = nullptr;
	UHorizontalBoxSlot* ResetSlot = Buttons->AddChildToHorizontalBox(ShooterUIStyle::MakeButton(WidgetTree, LOCTEXT("Reset", "RÉINITIALISER"), ShooterUIStyle::ButtonHoverColor, ResetButtonWidget, &ResetLabelWidget, 170.0f, 48.0f, 12.0f, FName("ResetButton")));
	ResetSlot->SetPadding(FMargin(0.0f, 0.0f, 8.0f, 0.0f));
	ResetButton = ResetButtonWidget;
	SetLetterSpacing(ResetLabelWidget, FooterLetterSpacing);

	UButton* RevertButtonWidget = nullptr;
	UTextBlock* RevertLabelWidget = nullptr;
	Buttons->AddChildToHorizontalBox(ShooterUIStyle::MakeButton(WidgetTree, LOCTEXT("Revert", "ANNULER LES MODIFICATIONS"), ShooterUIStyle::ButtonHoverColor, RevertButtonWidget, &RevertLabelWidget, 300.0f, 48.0f, 12.0f, FName("RevertButton")));
	RevertButton = RevertButtonWidget;
	RevertLabel = RevertLabelWidget;
	SetLetterSpacing(RevertLabel, FooterLetterSpacing);

	// gap between the buttons that undo and the buttons that confirm
	UHorizontalBoxSlot* SpacerSlot = Buttons->AddChildToHorizontalBox(WidgetTree->ConstructWidget<USpacer>());
	SpacerSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	UButton* ApplyButtonWidget = nullptr;
	UTextBlock* ApplyLabelWidget = nullptr;
	UHorizontalBoxSlot* ApplySlot = Buttons->AddChildToHorizontalBox(ShooterUIStyle::MakeButton(WidgetTree, LOCTEXT("Apply", "APPLIQUER LES CHANGEMENTS"), PrimaryButtonHoverColor, ApplyButtonWidget, &ApplyLabelWidget, 300.0f, 48.0f, 12.0f, FName("ApplyButton")));
	ApplySlot->SetPadding(FMargin(0.0f, 0.0f, 8.0f, 0.0f));
	ApplyButton = ApplyButtonWidget;
	ApplyLabel = ApplyLabelWidget;
	SetLetterSpacing(ApplyLabel, FooterLetterSpacing);
	MakePrimary(ApplyButton);

	UButton* BackButtonWidget = nullptr;
	UTextBlock* BackLabelWidget = nullptr;
	Buttons->AddChildToHorizontalBox(ShooterUIStyle::MakeButton(WidgetTree, LOCTEXT("Back", "RETOUR"), (ShooterUIStyle::AllyColor * 0.55f).CopyWithNewOpacity(1.0f), BackButtonWidget, &BackLabelWidget, 150.0f, 48.0f, 12.0f, FName("BackButton")));
	BackButton = BackButtonWidget;
	SetLetterSpacing(BackLabelWidget, FooterLetterSpacing);

	AddRow(Footer, Buttons, FMargin(0.0f));

	// buttons with their own meaning: one sound each, instead of the generic one
	ShooterUIStyle::SetButtonSounds(RevertButton, EStrikeForceUISound::Cancel);
	ShooterUIStyle::SetButtonSounds(ApplyButton, EStrikeForceUISound::Apply);
	ShooterUIStyle::SetButtonSounds(BackButton, EStrikeForceUISound::Cancel);

	ResetButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleResetClicked);
	RevertButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleRevertClicked);
	ApplyButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleApplyClicked);
	BackButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleBackClicked);

	return Footer;
}

UWidget* UShooterSettingsUI::BuildConfirmation()
{
	using namespace ShooterSettingsLayout;

	// dark layer over the whole screen: blocks the clicks on the settings behind
	UBorder* Layer = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName("ConfirmationLayer"));
	Layer->SetBrushColor(FLinearColor(0.0f, 0.0f, 0.0f, 0.6f));
	Layer->SetHorizontalAlignment(HAlign_Center);
	Layer->SetVerticalAlignment(VAlign_Center);
	Layer->SetVisibility(ESlateVisibility::Collapsed);
	ConfirmationLayer = Layer;

	USizeBox* DialogBox = WidgetTree->ConstructWidget<USizeBox>();
	DialogBox->SetWidthOverride(560.0f);
	Layer->SetContent(DialogBox);

	UBorder* Dialog = WidgetTree->ConstructWidget<UBorder>();
	Dialog->SetBrushColor(ShooterUIStyle::Surface);
	Dialog->SetPadding(FMargin(36.0f, 28.0f, 36.0f, 30.0f));
	DialogBox->AddChild(Dialog);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	Dialog->SetContent(Column);

	AddRow(Column, MakeLeftText(WidgetTree, LOCTEXT("ConfirmTitle", "MODIFICATIONS NON APPLIQUÉES"), 18.0f, ShooterUIStyle::TextColor, true, 200), FMargin(0.0f));

	UBorder* AccentLine = WidgetTree->ConstructWidget<UBorder>();
	AccentLine->SetBrushColor(ShooterUIStyle::AccentColor);

	USizeBox* AccentBox = WidgetTree->ConstructWidget<USizeBox>();
	AccentBox->SetWidthOverride(48.0f);
	AccentBox->SetHeightOverride(3.0f);
	AccentBox->AddChild(AccentLine);

	UVerticalBoxSlot* AccentSlot = Column->AddChildToVerticalBox(AccentBox);
	AccentSlot->SetHorizontalAlignment(HAlign_Left);
	AccentSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 16.0f));

	UTextBlock* Message = MakeLeftText(WidgetTree, LOCTEXT("ConfirmMessage", "Certains réglages ont été modifiés mais pas encore enregistrés. Que voulez-vous en faire ?"), 12.0f, ShooterUIStyle::MutedTextColor);
	Message->SetAutoWrapText(true);
	AddRow(Column, Message, FMargin(0.0f, 0.0f, 0.0f, 22.0f));

	auto AddDialogButton = [this, Column](const FText& Label, const FLinearColor& HoverColor, FName Name)
	{
		UButton* Button = nullptr;
		AddRow(Column, ShooterUIStyle::MakeButton(WidgetTree, Label, HoverColor, Button, nullptr, 0.0f, 46.0f, 12.0f, Name), FMargin(0.0f, 0.0f, 0.0f, 8.0f));
		return Button;
	};

	ConfirmApplyButton = AddDialogButton(LOCTEXT("ConfirmApply", "APPLIQUER ET QUITTER"), PrimaryButtonHoverColor, FName("ConfirmApplyButton"));
	MakePrimary(ConfirmApplyButton);

	ConfirmDiscardButton = AddDialogButton(LOCTEXT("ConfirmDiscard", "ABANDONNER LES MODIFICATIONS"), (ShooterUIStyle::EnemyColor * 0.5f).CopyWithNewOpacity(1.0f), FName("ConfirmDiscardButton"));
	ConfirmContinueButton = AddDialogButton(LOCTEXT("ConfirmContinue", "CONTINUER LES PARAMÈTRES"), ShooterUIStyle::ButtonHoverColor, FName("ConfirmContinueButton"));

	ShooterUIStyle::SetButtonSounds(ConfirmApplyButton, EStrikeForceUISound::Apply);
	ShooterUIStyle::SetButtonSounds(ConfirmDiscardButton, EStrikeForceUISound::Cancel);

	ConfirmApplyButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleConfirmApplyClicked);
	ConfirmDiscardButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleConfirmDiscardClicked);
	ConfirmContinueButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleConfirmContinueClicked);

	return Layer;
}

UWidget* UShooterSettingsUI::BuildControlsPage()
{
	using namespace ShooterSettingsLayout;

	UHorizontalBox* Page = WidgetTree->ConstructWidget<UHorizontalBox>();

	//~ Left column: layout presets and rebindable keys

	UVerticalBox* Left = WidgetTree->ConstructWidget<UVerticalBox>();

	UHorizontalBoxSlot* LeftSlot = Page->AddChildToHorizontalBox(Left);
	LeftSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	LeftSlot->SetPadding(FMargin(0.0f, 0.0f, 30.0f, 0.0f));

	AddRow(Left, MakeSectionTitle(WidgetTree, LOCTEXT("LayoutSection", "DISPOSITION DU CLAVIER")), FMargin(0.0f));

	UHorizontalBox* LayoutRow = WidgetTree->ConstructWidget<UHorizontalBox>();

	UButton* AzertyButtonWidget = nullptr;
	UHorizontalBoxSlot* AzertySlot = LayoutRow->AddChildToHorizontalBox(ShooterUIStyle::MakeButton(WidgetTree, LOCTEXT("Azerty", "ZQSD · AZERTY"), ShooterUIStyle::ButtonHoverColor, AzertyButtonWidget, nullptr, 170.0f, 36.0f, 12.0f, FName("AzertyButton")));
	AzertySlot->SetPadding(FMargin(0.0f, 0.0f, 6.0f, 0.0f));
	AzertyButton = AzertyButtonWidget;

	UButton* QwertyButtonWidget = nullptr;
	LayoutRow->AddChildToHorizontalBox(ShooterUIStyle::MakeButton(WidgetTree, LOCTEXT("Qwerty", "WASD · QWERTY"), ShooterUIStyle::ButtonHoverColor, QwertyButtonWidget, nullptr, 170.0f, 36.0f, 12.0f, FName("QwertyButton")));
	QwertyButton = QwertyButtonWidget;

	AddRow(Left, LayoutRow, FMargin(0.0f));

	LayoutText = MakeLeftText(WidgetTree, FText::GetEmpty(), 11.0f, ShooterUIStyle::MutedTextColor, true, 80);
	AddRow(Left, LayoutText, FMargin(0.0f, 8.0f, 0.0f, 18.0f));

	AzertyButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleAzertyClicked);
	QwertyButton->OnClicked.AddDynamic(this, &UShooterSettingsUI::HandleQwertyClicked);

	AddRow(Left, MakeSectionTitle(WidgetTree, LOCTEXT("KeysSection", "TOUCHES MODIFIABLES")), FMargin(0.0f));

	KeyButtons.SetNum(NumActions);
	KeyLabels.SetNum(NumActions);
	RebindProxies.SetNum(NumActions);

	for (int32 Index = 0; Index < NumActions; ++Index)
	{
		const EStrikeForceKeyAction Action = static_cast<EStrikeForceKeyAction>(Index);

		UButton* KeyButton = nullptr;
		UTextBlock* KeyLabel = nullptr;
		USizeBox* KeyBox = ShooterUIStyle::MakeButton(WidgetTree, FText::GetEmpty(), ShooterUIStyle::ButtonHoverColor, KeyButton, &KeyLabel, 230.0f, 34.0f, 12.0f, FName(*FString::Printf(TEXT("KeyButton_%d"), Index)));

		UShooterRebindButtonProxy* Proxy = NewObject<UShooterRebindButtonProxy>(this);
		Proxy->Action = Action;
		Proxy->Owner = this;
		KeyButton->OnClicked.AddDynamic(Proxy, &UShooterRebindButtonProxy::HandleClicked);

		KeyButtons[Index] = KeyButton;
		KeyLabels[Index] = KeyLabel;
		RebindProxies[Index] = Proxy;

		AddRow(Left, MakeLabeledRow(WidgetTree, UStrikeForceUserSettings::GetActionDisplayName(Action), KeyBox));
	}


	//~ Right column: fixed controls

	UVerticalBox* Right = WidgetTree->ConstructWidget<UVerticalBox>();

	UHorizontalBoxSlot* RightSlot = Page->AddChildToHorizontalBox(Right);
	RightSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	AddRow(Right, MakeSectionTitle(WidgetTree, LOCTEXT("FixedSection", "TOUCHES FIXES")), FMargin(0.0f));

	for (const FStrikeForceFixedControl& Fixed : UStrikeForceUserSettings::GetFixedControls())
	{
		// arrow keys and console are listed in a single note below
		if (Fixed.bIsSecondaryKeyOfAction || Fixed.Keys.Contains(EKeys::Tilde))
		{
			continue;
		}

		TArray<FText> KeyNames;

		// both directions of the wheel: a single word
		if (Fixed.Keys.Contains(EKeys::MouseScrollUp))
		{
			KeyNames.Add(LOCTEXT("MouseWheel", "MOLETTE"));
		}
		else
		{
			for (const FKey& Key : Fixed.Keys)
			{
				KeyNames.Add(UStrikeForceUserSettings::GetKeyDisplayName(Key));
			}
		}

		AddRow(Right, MakeLabeledRow(WidgetTree, Fixed.Label, WrapInBox(WidgetTree, MakeKeyCaps(WidgetTree, KeyNames), 170.0f, 30.0f, HAlign_Left, VAlign_Center)), FMargin(0.0f, 0.0f, 0.0f, 3.0f));
	}

	AddRow(Right, MakeNote(WidgetTree, LOCTEXT("ArrowsNote", "Les flèches du clavier déplacent aussi le personnage. P ouvre aussi le menu pause.")), FMargin(0.0f, 6.0f, 0.0f, 16.0f));

	// gamepad: fixed buttons of the mapping contexts (and of the menus)
	AddRow(Right, MakeSectionTitle(WidgetTree, LOCTEXT("GamepadSection", "MANETTE")), FMargin(0.0f));

	const TPair<FText, FText> GamepadControls[] = {
		{ LOCTEXT("PadMove", "SE DÉPLACER  ·  SPRINT"), LOCTEXT("PadMoveKey", "STICK GAUCHE  ·  CLIC") },
		{ LOCTEXT("PadAimFire", "VISER  ·  TIRER"), LOCTEXT("PadAimFireKey", "GÂCHETTE G.  ·  GÂCHETTE D.") },
		{ LOCTEXT("PadJumpSlide", "SAUTER  ·  GLISSADE"), LOCTEXT("PadJumpSlideKey", "A  ·  B") },
		{ LOCTEXT("PadReloadSwitch", "RECHARGER  ·  CHANGER D'ARME"), LOCTEXT("PadReloadSwitchKey", "X  ·  Y") },
		{ LOCTEXT("PadZoom", "ZOOM LUNETTE (EN VISÉE)"), LOCTEXT("PadZoomKey", "CROIX HAUT / BAS") },
		{ LOCTEXT("PadPauseScores", "PAUSE  ·  TABLEAU DES SCORES"), LOCTEXT("PadPauseScoresKey", "START  ·  VIEW") },
	};

	for (const TPair<FText, FText>& Control : GamepadControls)
	{
		AddRow(Right, MakeLabeledRow(WidgetTree, Control.Key, WrapInBox(WidgetTree, MakeKeyCaps(WidgetTree, { Control.Value }), 196.0f, 24.0f, HAlign_Left, VAlign_Center)), FMargin(0.0f, 0.0f, 0.0f, 2.0f));
	}

	return Page;
}

UWidget* UShooterSettingsUI::MakeSliderRow(const FText& Label, float MinValue, float MaxValue, float StepSize, FName SliderName, TObjectPtr<USlider>& OutSlider, TObjectPtr<UTextBlock>& OutValueText)
{
	using namespace ShooterSettingsLayout;

	UHorizontalBox* Controls = WidgetTree->ConstructWidget<UHorizontalBox>();

	OutSlider = MakeSlider(WidgetTree, MinValue, MaxValue, StepSize, SliderName);

	USizeBox* SliderBox = WidgetTree->ConstructWidget<USizeBox>();
	SliderBox->SetWidthOverride(380.0f);
	SliderBox->SetHeightOverride(RowHeight);
	SliderBox->AddChild(OutSlider);

	UHorizontalBoxSlot* SliderSlot = Controls->AddChildToHorizontalBox(SliderBox);
	SliderSlot->SetVerticalAlignment(VAlign_Center);

	// numeric value, always visible
	OutValueText = ShooterUIStyle::MakeText(WidgetTree, FText::GetEmpty(), 15.0f, ShooterUIStyle::TextColor, true, 50);
	OutValueText->SetJustification(ETextJustify::Right);

	USizeBox* ValueBox = WrapInBox(WidgetTree, OutValueText, 80.0f, 0.0f, HAlign_Fill, VAlign_Center);

	UHorizontalBoxSlot* ValueSlot = Controls->AddChildToHorizontalBox(ValueBox);
	ValueSlot->SetVerticalAlignment(VAlign_Center);
	ValueSlot->SetPadding(FMargin(16.0f, 0.0f, 0.0f, 0.0f));

	return MakeLabeledRow(WidgetTree, Label, Controls);
}

UWidget* UShooterSettingsUI::BuildMousePage()
{
	using namespace ShooterSettingsLayout;

	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>();

	AddRow(Page, MakeSectionTitle(WidgetTree, LOCTEXT("MouseSection", "SOURIS")), FMargin(0.0f));

	AddRow(Page, MakeSliderRow(LOCTEXT("SensitivityX", "SENSIBILITÉ HORIZONTALE"), UStrikeForceUserSettings::MinMouseSensitivity, UStrikeForceUserSettings::MaxMouseSensitivity, 0.01f, FName("SensitivityXSlider"), SensitivityXSlider, SensitivityXText));
	AddRow(Page, MakeSliderRow(LOCTEXT("SensitivityY", "SENSIBILITÉ VERTICALE"), UStrikeForceUserSettings::MinMouseSensitivity, UStrikeForceUserSettings::MaxMouseSensitivity, 0.01f, FName("SensitivityYSlider"), SensitivityYSlider, SensitivityYText));

	InvertYCheckBox = WidgetTree->ConstructWidget<UCheckBox>(UCheckBox::StaticClass(), FName("InvertYCheckBox"));
	StyleCheckBox(InvertYCheckBox);

	USizeBox* CheckBoxBox = WrapInBox(WidgetTree, InvertYCheckBox, 476.0f, RowHeight, HAlign_Left, VAlign_Center);

	AddRow(Page, MakeLabeledRow(WidgetTree, LOCTEXT("InvertY", "INVERSER L'AXE VERTICAL"), CheckBoxBox));
	AddRow(Page, MakeNote(WidgetTree, LOCTEXT("MouseNote", "1,00 correspond à la sensibilité d'origine du jeu. La sensibilité de la manette n'est pas modifiée.")), FMargin(0.0f, 2.0f, 0.0f, 26.0f));

	AddRow(Page, MakeSectionTitle(WidgetTree, LOCTEXT("AimSection", "VISÉE")), FMargin(0.0f));
	AddRow(Page, MakeSliderRow(LOCTEXT("AimSensitivity", "SENSIBILITÉ EN VISÉE (ADS)"), UStrikeForceUserSettings::MinAimSensitivity, UStrikeForceUserSettings::MaxAimSensitivity, 0.01f, FName("AimSensitivitySlider"), AimSensitivitySlider, AimSensitivityText));
	AddRow(Page, MakeNote(WidgetTree, LOCTEXT("AimNote", "Multiplie la sensibilité pendant la visée, à la souris comme à la manette. 0,70 : la visée tourne à 70 % de la vitesse normale.")), FMargin(0.0f, 2.0f, 0.0f, 0.0f));

	SensitivityXSlider->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleSensitivityXChanged);
	SensitivityYSlider->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleSensitivityYChanged);
	AimSensitivitySlider->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleAimSensitivityChanged);
	InvertYCheckBox->OnCheckStateChanged.AddDynamic(this, &UShooterSettingsUI::HandleInvertYChanged);

	return Page;
}

UWidget* UShooterSettingsUI::BuildDisplayPage()
{
	return BuildGraphicsPage();
}

UWidget* UShooterSettingsUI::MakeGraphicsRow(EStrikeForceGraphicsOption Option)
{
	using namespace ShooterSettingsLayout;

	const int32 Index = static_cast<int32>(Option);

	UHorizontalBox* Selector = WidgetTree->ConstructWidget<UHorizontalBox>();

	auto MakeArrow = [this, Option, Index](int32 Delta) -> USizeBox*
	{
		UButton* Arrow = nullptr;
		USizeBox* ArrowBox = ShooterUIStyle::MakeButton(WidgetTree, Delta < 0 ? FText::FromString(TEXT("<")) : FText::FromString(TEXT(">")), ShooterUIStyle::ButtonHoverColor, Arrow, nullptr, 34.0f, 30.0f, 13.0f,
			FName(*FString::Printf(TEXT("Graphics%s_%d"), Delta < 0 ? TEXT("Prev") : TEXT("Next"), Index)));

		UShooterGraphicsOptionProxy* Proxy = NewObject<UShooterGraphicsOptionProxy>(this);
		Proxy->Option = Option;
		Proxy->Delta = Delta;
		Proxy->Owner = this;
		Arrow->OnClicked.AddDynamic(Proxy, &UShooterGraphicsOptionProxy::HandleClicked);
		GraphicsProxies.Add(Proxy);

		(Delta < 0 ? GraphicsPrevButtons : GraphicsNextButtons)[Index] = Arrow;
		return ArrowBox;
	};

	Selector->AddChildToHorizontalBox(MakeArrow(-1))->SetVerticalAlignment(VAlign_Center);

	UTextBlock* Value = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Heading, 14.0f, ShooterUIStyle::Text, 80, ETextJustify::Center, false);
	GraphicsValueTexts[Index] = Value;

	UHorizontalBoxSlot* ValueSlot = Selector->AddChildToHorizontalBox(WrapInBox(WidgetTree, Value, 210.0f, 30.0f, HAlign_Center, VAlign_Center));
	ValueSlot->SetVerticalAlignment(VAlign_Center);

	Selector->AddChildToHorizontalBox(MakeArrow(1))->SetVerticalAlignment(VAlign_Center);

	return MakeLabeledRow(WidgetTree, UStrikeForceUserSettings::GetGraphicsOptionDisplayName(Option), Selector);
}

UWidget* UShooterSettingsUI::BuildGraphicsPage()
{
	using namespace ShooterSettingsLayout;

	const int32 NumOptions = static_cast<int32>(EStrikeForceGraphicsOption::Count);
	GraphicsValueTexts.SetNum(NumOptions);
	GraphicsPrevButtons.SetNum(NumOptions);
	GraphicsNextButtons.SetNum(NumOptions);

	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>();

	// field of view, full width
	AddRow(Page, MakeSectionTitle(WidgetTree, LOCTEXT("ViewSection", "CHAMP DE VISION")), FMargin(0.0f));
	AddRow(Page, MakeSliderRow(LOCTEXT("FieldOfView", "CHAMP DE VISION (FOV)"), UStrikeForceUserSettings::MinFieldOfView, UStrikeForceUserSettings::MaxFieldOfView, 1.0f, FName("FieldOfViewSlider"), FieldOfViewSlider, FieldOfViewText));
	AddRow(Page, MakeNote(WidgetTree, LOCTEXT("FieldOfViewNote", "Angle horizontal, en degrés. 90° par défaut. Le sprint l'élargit temporairement de quelques degrés, la visée le resserre selon l'arme : ces effets s'ajoutent à cette valeur sans la modifier.")), FMargin(0.0f, 2.0f, 0.0f, 16.0f));

	FieldOfViewSlider->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleFieldOfViewChanged);

	// display on the left, quality on the right
	UHorizontalBox* Columns = WidgetTree->ConstructWidget<UHorizontalBox>();

	UVerticalBox* Left = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* LeftSlot = Columns->AddChildToHorizontalBox(Left);
	LeftSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	LeftSlot->SetPadding(FMargin(0.0f, 0.0f, 24.0f, 0.0f));

	AddRow(Left, MakeSectionTitle(WidgetTree, LOCTEXT("DisplaySection", "AFFICHAGE")), FMargin(0.0f));

	for (EStrikeForceGraphicsOption Option : { EStrikeForceGraphicsOption::Resolution, EStrikeForceGraphicsOption::WindowMode, EStrikeForceGraphicsOption::VSync, EStrikeForceGraphicsOption::FrameRateLimit,
		EStrikeForceGraphicsOption::AntiAliasing, EStrikeForceGraphicsOption::AntiAliasingQuality, EStrikeForceGraphicsOption::ShowFPS })
	{
		AddRow(Left, MakeGraphicsRow(Option), FMargin(0.0f, 0.0f, 0.0f, 4.0f));
	}

	UVerticalBox* RightColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* RightSlot = Columns->AddChildToHorizontalBox(RightColumn);
	RightSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	AddRow(RightColumn, MakeSectionTitle(WidgetTree, LOCTEXT("QualitySection", "QUALITÉ")), FMargin(0.0f));

	for (EStrikeForceGraphicsOption Option : { EStrikeForceGraphicsOption::OverallQuality, EStrikeForceGraphicsOption::TextureQuality, EStrikeForceGraphicsOption::ShadowQuality,
		EStrikeForceGraphicsOption::EffectsQuality, EStrikeForceGraphicsOption::PostProcessQuality, EStrikeForceGraphicsOption::ViewDistance,
		EStrikeForceGraphicsOption::GlobalIllumination, EStrikeForceGraphicsOption::Reflections })
	{
		AddRow(RightColumn, MakeGraphicsRow(Option), FMargin(0.0f, 0.0f, 0.0f, 4.0f));
	}

	AddRow(Page, Columns, FMargin(0.0f));

	return Page;
}

UWidget* UShooterSettingsUI::BuildAudioPage()
{
	using namespace ShooterSettingsLayout;

	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>();

	AddRow(Page, MakeSectionTitle(WidgetTree, LOCTEXT("VolumeSection", "VOLUMES")), FMargin(0.0f));

	static const TCHAR* SliderNames[] = { TEXT("MasterVolumeSlider"), TEXT("EffectsVolumeSlider"), TEXT("AmbienceVolumeSlider"), TEXT("MusicVolumeSlider") };

	for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceVolume::Count); ++Index)
	{
		AddRow(Page, MakeSliderRow(UStrikeForceUserSettings::GetVolumeDisplayName(static_cast<EStrikeForceVolume>(Index)), UStrikeForceUserSettings::MinVolume,
			UStrikeForceUserSettings::MaxVolume, 1.0f, FName(SliderNames[Index]), VolumeSliders[Index], VolumeTexts[Index]));
	}

	AddRow(Page, MakeNote(WidgetTree, LOCTEXT("VolumeNote", "Le volume général s'applique à tout le jeu. Effets : armes, impacts, pas et interface. Ambiance : fond sonore de la carte. Musique : la musique des menus, jamais jouée pendant une partie.")), FMargin(0.0f, 2.0f, 0.0f, 0.0f));

	VolumeSliders[static_cast<int32>(EStrikeForceVolume::Master)]->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleMasterVolumeChanged);
	VolumeSliders[static_cast<int32>(EStrikeForceVolume::Effects)]->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleEffectsVolumeChanged);
	VolumeSliders[static_cast<int32>(EStrikeForceVolume::Ambience)]->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleAmbienceVolumeChanged);
	VolumeSliders[static_cast<int32>(EStrikeForceVolume::Music)]->OnValueChanged.AddDynamic(this, &UShooterSettingsUI::HandleMusicVolumeChanged);

	return Page;
}

void UShooterSettingsUI::NativeConstruct()
{
	Super::NativeConstruct();

	bClosed = false;
	bWaitingForKey = false;
	AppliedMessageEndTime = 0.0;

	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		Settings->OnSettingsChanged.Remove(SettingsChangedHandle);
		SettingsChangedHandle = Settings->OnSettingsChanged.AddUObject(this, &UShooterSettingsUI::HandleSettingsChanged);

		// the engine may have changed the video settings since the load (command line, window mode)
		Settings->SyncGraphicsFromEngine();
	}

	SetConfirmationOpen(false);
	ShowTab(CurrentTab);
	RefreshAll();

	SetKeyboardFocus();
}

void UShooterSettingsUI::NativeDestruct()
{
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		Settings->OnSettingsChanged.Remove(SettingsChangedHandle);
	}

	SettingsChangedHandle.Reset();

	Super::NativeDestruct();
}

void UShooterSettingsUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (AppliedMessageEndTime > 0.0 && FPlatformTime::Seconds() >= AppliedMessageEndTime)
	{
		AppliedMessageEndTime = 0.0;
		RefreshPendingState();
	}

	// Lot 13: focus of the keyboard and the gamepad, entry transition
	FocusHighlighter.Update();
	ShooterUIStyle::TickTweens(Tweens, InDeltaTime);
}

void UShooterSettingsUI::HandleSettingsChanged()
{
	RefreshAll();
}

void UShooterSettingsUI::ShowTab(int32 TabIndex)
{
	CancelRebind();

	CurrentTab = FMath::Clamp(TabIndex, 0, TabButtons.Num() - 1);

	if (PageSwitcher)
	{
		PageSwitcher->SetActiveWidgetIndex(CurrentTab);
	}

	ClearStatus();
	RefreshTabs();

	// Lot 14: the big title and the information panel follow the category
	const FText Titles[] = { LOCTEXT("PageControls", "COMMANDES"), LOCTEXT("PageGameplay", "GAMEPLAY"), LOCTEXT("PageGraphics", "GRAPHISMES"), LOCTEXT("PageAudio", "AUDIO") };
	const FText Infos[] = {
		LOCTEXT("InfoControls", "Disposition du clavier, touches modifiables et touches fixes.\n\nCliquez sur une action puis appuyez sur la nouvelle touche ; Échap annule. Une touche déjà utilisée par une autre action est échangée avec elle ; les touches fixes sont protégées.\n\nLa manette utilise une disposition fixe, listée en bas de la page."),
		LOCTEXT("InfoGameplay", "Sensibilité de la souris, sensibilité en visée et inversion de l'axe vertical.\n\nLes valeurs se prévisualisent tout de suite et ne sont enregistrées qu'avec « Appliquer »."),
		LOCTEXT("InfoGraphics", "Champ de vision, affichage et qualité de l'image.\n\nLa résolution, le mode d'affichage et la qualité changent avec « Appliquer ». « Qualité globale » règle toutes les catégories à la fois.\n\nRéférence du projet : 1920 × 1080 à 60 images par seconde."),
		LOCTEXT("InfoAudio", "Volume général, effets (armes, impacts, pas, interface), ambiance de la carte et musique des menus.\n\nLe volume général s'applique à tous les autres. Les changements s'entendent tout de suite et sont enregistrés avec « Appliquer »."),
	};

	if (Titles[0].IsEmpty() || !TabButtons.IsValidIndex(CurrentTab) || CurrentTab >= UE_ARRAY_COUNT(Titles))
	{
		return;
	}

	if (PageTitleText)
	{
		PageTitleText->SetText(Titles[CurrentTab]);
	}

	if (InfoTitleText)
	{
		InfoTitleText->SetText(Titles[CurrentTab]);
	}

	if (InfoBodyText)
	{
		InfoBodyText->SetText(Infos[CurrentTab]);
	}
}

void UShooterSettingsUI::RefreshTabs()
{
	for (int32 TabIndex = 0; TabIndex < TabButtons.Num(); ++TabIndex)
	{
		if (TabButtons[TabIndex])
		{
			TabButtons[TabIndex]->SetSelected(TabIndex == CurrentTab);
		}
	}
}

void UShooterSettingsUI::RefreshAll()
{
	RefreshKeys();
	RefreshSliders();
	RefreshGraphics();
	RefreshPendingState();
}

void UShooterSettingsUI::StepGraphicsOption(EStrikeForceGraphicsOption Option, int32 Delta)
{
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		CancelRebind();
		Settings->StepGraphicsOption(Option, Delta);
	}
}

void UShooterSettingsUI::RefreshGraphics()
{
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!Settings)
	{
		return;
	}

	for (int32 Index = 0; Index < GraphicsValueTexts.Num(); ++Index)
	{
		const EStrikeForceGraphicsOption Option = static_cast<EStrikeForceGraphicsOption>(Index);

		if (GraphicsValueTexts[Index])
		{
			GraphicsValueTexts[Index]->SetText(Settings->GetGraphicsOptionText(Option));
		}

		// the arrows stop at the ends of the list
		const int32 Current = Settings->GetGraphicsOptionIndex(Option);
		const int32 Count = Settings->GetGraphicsOptionCount(Option);

		if (GraphicsPrevButtons.IsValidIndex(Index) && GraphicsPrevButtons[Index])
		{
			GraphicsPrevButtons[Index]->SetIsEnabled(Current == INDEX_NONE || Current > 0);
		}

		if (GraphicsNextButtons.IsValidIndex(Index) && GraphicsNextButtons[Index])
		{
			GraphicsNextButtons[Index]->SetIsEnabled(Current == INDEX_NONE || Current < Count - 1);
		}
	}
}

bool UShooterSettingsUI::HasPendingChanges() const
{
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();
	return Settings && Settings->HasUnappliedPlayerSettings();
}

void UShooterSettingsUI::RefreshPendingState()
{
	using namespace ShooterSettingsLayout;

	const bool bPending = HasPendingChanges();

	// a new change replaces the PARAMÈTRES APPLIQUÉS message
	if (bPending)
	{
		AppliedMessageEndTime = 0.0;
	}

	SetButtonEnabled(ApplyButton, ApplyLabel, bPending);
	SetButtonEnabled(RevertButton, RevertLabel, bPending);

	if (!PendingText)
	{
		return;
	}

	if (bPending)
	{
		PendingText->SetText(LOCTEXT("Pending", "MODIFICATIONS NON APPLIQUÉES"));
		PendingText->SetColorAndOpacity(FSlateColor(ShooterUIStyle::WarningColor));
	}
	else if (AppliedMessageEndTime > 0.0)
	{
		PendingText->SetText(LOCTEXT("Applied", "PARAMÈTRES APPLIQUÉS"));
		PendingText->SetColorAndOpacity(FSlateColor(SuccessColor));
	}
	else
	{
		PendingText->SetText(LOCTEXT("NothingPending", "AUCUNE MODIFICATION EN ATTENTE"));
		PendingText->SetColorAndOpacity(FSlateColor(DisabledTextColor));
	}
}

void UShooterSettingsUI::RefreshKeys()
{
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	for (int32 Index = 0; Index < KeyLabels.Num(); ++Index)
	{
		if (!KeyLabels[Index])
		{
			continue;
		}

		const EStrikeForceKeyAction Action = static_cast<EStrikeForceKeyAction>(Index);
		const bool bWaiting = bWaitingForKey && PendingAction == Action;

		const FKey Key = Settings ? Settings->GetKey(Action) : UStrikeForceUserSettings::GetDefaultKey(Action, EStrikeForceKeyboardLayout::Azerty);

		KeyLabels[Index]->SetText(bWaiting ? LOCTEXT("PressKey", "APPUYEZ SUR UNE TOUCHE…") : UStrikeForceUserSettings::GetKeyDisplayName(Key));
		KeyLabels[Index]->SetColorAndOpacity(FSlateColor(bWaiting ? ShooterUIStyle::AccentColor : ShooterUIStyle::TextColor));
	}

	if (LayoutText)
	{
		EStrikeForceKeyboardLayout Layout;
		FText LayoutName = LOCTEXT("LayoutCustom", "PERSONNALISÉE");

		if (Settings && Settings->GetCurrentKeyboardLayout(Layout))
		{
			LayoutName = (Layout == EStrikeForceKeyboardLayout::Azerty) ? LOCTEXT("LayoutAzerty", "AZERTY (ZQSD)") : LOCTEXT("LayoutQwerty", "QWERTY (WASD)");
		}

		LayoutText->SetText(FText::Format(LOCTEXT("LayoutCurrent", "ACTUELLE : {0}"), LayoutName));
	}
}

void UShooterSettingsUI::RefreshSliders()
{
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!Settings)
	{
		return;
	}

	TGuardValue<bool> Guard(bRefreshingSliders, true);

	FNumberFormattingOptions TwoDecimals;
	TwoDecimals.MinimumFractionalDigits = 2;
	TwoDecimals.MaximumFractionalDigits = 2;

	auto SetSlider = [&TwoDecimals](USlider* Slider, UTextBlock* ValueText, float Value)
	{
		if (Slider)
		{
			Slider->SetValue(Value);
		}

		if (ValueText)
		{
			ValueText->SetText(FText::AsNumber(Value, &TwoDecimals));
		}
	};

	SetSlider(SensitivityXSlider, SensitivityXText, Settings->GetMouseSensitivityX());
	SetSlider(SensitivityYSlider, SensitivityYText, Settings->GetMouseSensitivityY());
	SetSlider(AimSensitivitySlider, AimSensitivityText, Settings->GetAimSensitivity());

	if (InvertYCheckBox)
	{
		InvertYCheckBox->SetIsChecked(Settings->GetInvertMouseY());
	}

	if (FieldOfViewSlider)
	{
		FieldOfViewSlider->SetValue(Settings->GetFieldOfView());
	}

	if (FieldOfViewText)
	{
		FieldOfViewText->SetText(FText::Format(LOCTEXT("Degrees", "{0}°"), FText::AsNumber(FMath::RoundToInt(Settings->GetFieldOfView()))));
	}

	for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceVolume::Count); ++Index)
	{
		const int32 Percent = Settings->GetVolumePercent(static_cast<EStrikeForceVolume>(Index));

		if (VolumeSliders[Index])
		{
			VolumeSliders[Index]->SetValue(static_cast<float>(Percent));
		}

		if (VolumeTexts[Index])
		{
			VolumeTexts[Index]->SetText(FText::Format(LOCTEXT("Percent", "{0} %"), FText::AsNumber(Percent)));
		}
	}
}

void UShooterSettingsUI::ClearStatus()
{
	// the controls tab shows how to change a key while there is nothing else to say
	FText Help;

	if (CurrentTab == 0)
	{
		Help = LOCTEXT("KeysHelp", "Cliquez sur une touche puis appuyez sur la nouvelle. Échap annule. Une touche déjà utilisée par une autre action est échangée avec elle.");
	}
	else if (CurrentTab == 2)
	{
		Help = LOCTEXT("GraphicsHelp", "La résolution, le mode d'affichage et la qualité changent quand vous appliquez. Le champ de vision se prévisualise tout de suite.");
	}

	SetStatus(Help, ShooterUIStyle::MutedTextColor);
}

void UShooterSettingsUI::SetStatus(const FText& Message, const FLinearColor& Color)
{
	if (StatusText)
	{
		StatusText->SetText(Message);
		StatusText->SetColorAndOpacity(FSlateColor(Color));
	}
}

FText UShooterSettingsUI::GetStatusMessage() const
{
	return StatusText ? StatusText->GetText() : FText::GetEmpty();
}

FText UShooterSettingsUI::GetPendingStateMessage() const
{
	return PendingText ? PendingText->GetText() : FText::GetEmpty();
}

void UShooterSettingsUI::ResetCurrentTab()
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!Settings)
	{
		return;
	}

	CancelRebind();

	switch (CurrentTab)
	{
	case 0:
	{
		// defaults of the current preset, or of the keyboard if the keys were customized
		EStrikeForceKeyboardLayout Layout;

		if (!Settings->GetCurrentKeyboardLayout(Layout))
		{
			Layout = UStrikeForceUserSettings::DetectKeyboardLayout();
		}

		Settings->ResetKeyBindings(Layout);
		SetStatus(LOCTEXT("ResetControls", "Touches par défaut rétablies. Appliquez pour les enregistrer."), ShooterUIStyle::MutedTextColor);
		break;
	}

	case 1:
		Settings->ResetMouseSettings();
		SetStatus(LOCTEXT("ResetMouse", "Sensibilités par défaut rétablies. Appliquez pour les enregistrer."), ShooterUIStyle::MutedTextColor);
		break;

	case 2:
		Settings->ResetDisplaySettings();
		Settings->ResetGraphicsSettings();
		SetStatus(LOCTEXT("ResetDisplay", "Champ de vision et graphismes par défaut rétablis. Appliquez pour les enregistrer."), ShooterUIStyle::MutedTextColor);
		break;

	default:
		Settings->ResetAudioSettings();
		SetStatus(LOCTEXT("ResetAudio", "Volumes par défaut rétablis. Appliquez pour les enregistrer."), ShooterUIStyle::MutedTextColor);
		break;
	}

	RefreshAll();
}

void UShooterSettingsUI::ApplyChanges()
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!Settings)
	{
		return;
	}

	CancelRebind();
	ClearStatus();

	const bool bHadChanges = Settings->HasUnappliedPlayerSettings();

	// set before applying: the settings change notification refreshes the pending state
	AppliedMessageEndTime = bHadChanges ? FPlatformTime::Seconds() + AppliedMessageDuration : 0.0;

	if (bHadChanges)
	{
		Settings->ApplyPlayerSettings();
	}

	RefreshAll();
}

void UShooterSettingsUI::RevertChanges()
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!Settings)
	{
		return;
	}

	CancelRebind();

	if (Settings->HasUnappliedPlayerSettings())
	{
		Settings->RevertPlayerSettings();
		SetStatus(LOCTEXT("Reverted", "Modifications annulées : les derniers réglages enregistrés sont rétablis."), ShooterUIStyle::MutedTextColor);
	}

	RefreshAll();
}

void UShooterSettingsUI::Close()
{
	if (bClosed || bConfirmationOpen)
	{
		return;
	}

	CancelRebind();

	// never lose changes silently: ask first
	if (HasPendingChanges())
	{
		SetConfirmationOpen(true);
		return;
	}

	CloseNow();
}

void UShooterSettingsUI::ApplyAndClose()
{
	ApplyChanges();
	CloseNow();
}

void UShooterSettingsUI::DiscardAndClose()
{
	RevertChanges();
	CloseNow();
}

void UShooterSettingsUI::ContinueEditing()
{
	SetConfirmationOpen(false);
}

void UShooterSettingsUI::SetConfirmationOpen(bool bOpen)
{
	bConfirmationOpen = bOpen;

	if (ConfirmationLayer)
	{
		ConfirmationLayer->SetVisibility(bOpen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}

	// the settings behind can't be used, with the mouse or the gamepad, while the question is asked
	if (PanelContent)
	{
		PanelContent->SetIsEnabled(!bOpen);
	}

	// keyboard and gamepad on the harmless choice. Escape still reaches this screen, the parent of the buttons
	if (bOpen && ConfirmContinueButton)
	{
		ConfirmContinueButton->SetKeyboardFocus();
	}
	else if (!bOpen)
	{
		SetKeyboardFocus();
	}
}

void UShooterSettingsUI::CloseNow()
{
	if (bClosed)
	{
		return;
	}

	CancelRebind();

	bClosed = true;
	bConfirmationOpen = false;
	RemoveFromParent();

	OnClosed.Broadcast();
}

void UShooterSettingsUI::StartRebind(EStrikeForceKeyAction Action)
{
	if (Action >= EStrikeForceKeyAction::Count)
	{
		return;
	}

	bWaitingForKey = true;
	PendingAction = Action;

	SetStatus(FText::Format(LOCTEXT("WaitingForKey", "{0} : appuyez sur la nouvelle touche, ou Échap pour annuler."), UStrikeForceUserSettings::GetActionDisplayName(Action)), ShooterUIStyle::AccentColor);
	RefreshKeys();

	// the key press must reach this widget
	SetKeyboardFocus();
}

void UShooterSettingsUI::CancelRebind()
{
	if (!bWaitingForKey)
	{
		return;
	}

	bWaitingForKey = false;
	ClearStatus();
	RefreshKeys();
}

EStrikeForceRebindResult UShooterSettingsUI::SubmitRebindKey(FKey Key)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!bWaitingForKey || !Settings)
	{
		return EStrikeForceRebindResult::InvalidKey;
	}

	const EStrikeForceKeyAction Action = PendingAction;
	const FText ActionName = UStrikeForceUserSettings::GetActionDisplayName(Action);
	const FText KeyName = UStrikeForceUserSettings::GetKeyDisplayName(Key);

	EStrikeForceKeyAction SwappedAction = Action;
	const EStrikeForceRebindResult Result = Settings->RebindKey(Action, Key, SwappedAction);

	switch (Result)
	{
	case EStrikeForceRebindResult::Bound:
		bWaitingForKey = false;
		SetStatus(FText::Format(LOCTEXT("Bound", "{0} : {1}."), ActionName, KeyName), ShooterUIStyle::MutedTextColor);
		break;

	case EStrikeForceRebindResult::Swapped:
		bWaitingForKey = false;
		SetStatus(FText::Format(LOCTEXT("Swapped", "{1} était utilisée par {2} : les deux touches ont été échangées. {2} : {3}."),
			ActionName, KeyName, UStrikeForceUserSettings::GetActionDisplayName(SwappedAction), UStrikeForceUserSettings::GetKeyDisplayName(Settings->GetKey(SwappedAction))), ShooterUIStyle::WarningColor);
		break;

	case EStrikeForceRebindResult::ConflictWithFixedControl:
	{
		// name the fixed control that uses the key
		FText FixedName;

		for (const FStrikeForceFixedControl& Fixed : UStrikeForceUserSettings::GetFixedControls())
		{
			if (Fixed.Keys.Contains(Key))
			{
				FixedName = Fixed.Label;
				break;
			}
		}

		SetStatus(FText::Format(LOCTEXT("ConflictFixed", "{0} est réservée à {1} et ne peut pas être utilisée. Choisissez une autre touche, ou Échap pour annuler."), KeyName, FixedName), ShooterUIStyle::EnemyColor);
		break;
	}

	default:
		SetStatus(FText::Format(LOCTEXT("InvalidKey", "{0} ne peut pas être utilisée. Choisissez une touche du clavier, ou Échap pour annuler."), KeyName), ShooterUIStyle::EnemyColor);
		break;
	}

	RefreshKeys();

	return Result;
}

FReply UShooterSettingsUI::NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();

	if (bWaitingForKey)
	{
		// Escape and the gamepad back button cancel, the other gamepad buttons are ignored
		if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
		{
			CancelRebind();
			return FReply::Handled();
		}

		if (Key.IsGamepadKey())
		{
			return FReply::Handled();
		}

		SubmitRebindKey(Key);
		return FReply::Handled();
	}

	if (Key == EKeys::Escape)
	{
		// a held key must not answer the confirmation it just opened
		if (!InKeyEvent.IsRepeat())
		{
			// Escape on the confirmation: stay on the settings
			if (bConfirmationOpen)
			{
				ContinueEditing();
			}
			else
			{
				Close();
			}
		}

		return FReply::Handled();
	}

	return Super::NativeOnPreviewKeyDown(InGeometry, InKeyEvent);
}

FReply UShooterSettingsUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Gamepad_FaceButton_Right || InKeyEvent.GetKey() == EKeys::Gamepad_Special_Right)
	{
		if (!InKeyEvent.IsRepeat())
		{
			if (bConfirmationOpen)
			{
				ContinueEditing();
			}
			else
			{
				Close();
			}
		}

		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UShooterSettingsUI::NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bWaitingForKey)
	{
		const FKey Button = InMouseEvent.GetEffectingButton();

		// a left click can't be bound (fire): it cancels, and goes on to what was clicked, e.g. another key button
		if (Button == EKeys::LeftMouseButton)
		{
			CancelRebind();
			return FReply::Unhandled();
		}

		SubmitRebindKey(Button);
		return FReply::Handled();
	}

	return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
}

FReply UShooterSettingsUI::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	// a click on the background: keep the focus here
	return FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse);
}

//~ Widget handlers

void UShooterSettingsUI::HandleControlsTabClicked()
{
	ShowTab(0);
}

void UShooterSettingsUI::HandleMouseTabClicked()
{
	ShowTab(1);
}

void UShooterSettingsUI::HandleDisplayTabClicked()
{
	ShowTab(2);
}

void UShooterSettingsUI::HandleAudioTabClicked()
{
	ShowTab(3);
}

void UShooterSettingsUI::HandleResetClicked()
{
	ResetCurrentTab();
}

void UShooterSettingsUI::HandleBackClicked()
{
	Close();
}

void UShooterSettingsUI::HandleApplyClicked()
{
	ApplyChanges();
}

void UShooterSettingsUI::HandleRevertClicked()
{
	RevertChanges();
}

void UShooterSettingsUI::HandleConfirmApplyClicked()
{
	ApplyAndClose();
}

void UShooterSettingsUI::HandleConfirmDiscardClicked()
{
	DiscardAndClose();
}

void UShooterSettingsUI::HandleConfirmContinueClicked()
{
	ContinueEditing();
}

void UShooterSettingsUI::HandleAzertyClicked()
{
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		CancelRebind();
		Settings->ApplyKeyboardLayout(EStrikeForceKeyboardLayout::Azerty);
		SetStatus(LOCTEXT("AzertyApplied", "Déplacements sur Z, Q, S et D."), ShooterUIStyle::MutedTextColor);
		RefreshKeys();
	}
}

void UShooterSettingsUI::HandleQwertyClicked()
{
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		CancelRebind();
		Settings->ApplyKeyboardLayout(EStrikeForceKeyboardLayout::Qwerty);
		SetStatus(LOCTEXT("QwertyApplied", "Déplacements sur W, A, S et D."), ShooterUIStyle::MutedTextColor);
		RefreshKeys();
	}
}

void UShooterSettingsUI::HandleSensitivityXChanged(float Value)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!bRefreshingSliders && Settings)
	{
		Settings->SetMouseSensitivityX(Value);
		RefreshSliders();
	}
}

void UShooterSettingsUI::HandleSensitivityYChanged(float Value)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!bRefreshingSliders && Settings)
	{
		Settings->SetMouseSensitivityY(Value);
		RefreshSliders();
	}
}

void UShooterSettingsUI::HandleAimSensitivityChanged(float Value)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!bRefreshingSliders && Settings)
	{
		Settings->SetAimSensitivity(Value);
		RefreshSliders();
	}
}

void UShooterSettingsUI::HandleFieldOfViewChanged(float Value)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!bRefreshingSliders && Settings)
	{
		Settings->SetFieldOfView(Value);
		RefreshSliders();
	}
}

void UShooterSettingsUI::HandleMasterVolumeChanged(float Value)
{
	SetVolumeFromSlider(EStrikeForceVolume::Master, Value);
}

void UShooterSettingsUI::HandleEffectsVolumeChanged(float Value)
{
	SetVolumeFromSlider(EStrikeForceVolume::Effects, Value);
}

void UShooterSettingsUI::HandleAmbienceVolumeChanged(float Value)
{
	SetVolumeFromSlider(EStrikeForceVolume::Ambience, Value);
}

void UShooterSettingsUI::HandleMusicVolumeChanged(float Value)
{
	SetVolumeFromSlider(EStrikeForceVolume::Music, Value);
}

void UShooterSettingsUI::SetVolumeFromSlider(EStrikeForceVolume Channel, float Value)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	// previewed at once by the audio subsystem; saved only on apply
	if (!bRefreshingSliders && Settings)
	{
		Settings->SetVolumePercent(Channel, FMath::RoundToInt(Value));
		RefreshSliders();
	}
}

void UShooterSettingsUI::HandleInvertYChanged(bool bIsChecked)
{
	UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();

	if (!bRefreshingSliders && Settings)
	{
		Settings->SetInvertMouseY(bIsChecked);
	}
}

#undef LOCTEXT_NAMESPACE
