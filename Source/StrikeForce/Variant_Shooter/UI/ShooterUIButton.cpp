// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterUIButton.h"
#include "ShooterUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

namespace ShooterUIButtonLook
{
	/** Time of a state transition */
	constexpr float TransitionTime = 0.12f;

	/** Background at rest and highlighted, per style */
	FLinearColor RestBackground(EShooterUIButtonStyle Style)
	{
		switch (Style)
		{
		case EShooterUIButtonStyle::MenuItem: return ShooterUIStyle::Background.CopyWithNewOpacity(0.0f);
		case EShooterUIButtonStyle::Tab: return ShooterUIStyle::Surface.CopyWithNewOpacity(0.78f);
		case EShooterUIButtonStyle::Primary: return ShooterUIStyle::Accent * FLinearColor(0.80f, 0.80f, 0.80f, 1.0f);
		case EShooterUIButtonStyle::Hero: return ShooterUIStyle::Background.CopyWithNewOpacity(0.62f);
		case EShooterUIButtonStyle::HeroPrimary: return ShooterUIStyle::Accent * FLinearColor(0.78f, 0.78f, 0.78f, 1.0f);
		case EShooterUIButtonStyle::Card: return ShooterUIStyle::Surface.CopyWithNewOpacity(0.82f);
		default: return ShooterUIStyle::Surface.CopyWithNewOpacity(0.96f);
		}
	}

	FLinearColor HighlightBackground(EShooterUIButtonStyle Style)
	{
		switch (Style)
		{
		case EShooterUIButtonStyle::MenuItem: return ShooterUIStyle::Background.CopyWithNewOpacity(0.0f);
		case EShooterUIButtonStyle::Tab: return ShooterUIStyle::SurfaceLight;
		case EShooterUIButtonStyle::Primary: return ShooterUIStyle::Accent;
		case EShooterUIButtonStyle::Hero: return ShooterUIStyle::SurfaceLight.CopyWithNewOpacity(0.86f);
		case EShooterUIButtonStyle::HeroPrimary: return ShooterUIStyle::Accent;
		case EShooterUIButtonStyle::Card: return ShooterUIStyle::SurfaceLight.CopyWithNewOpacity(0.92f);
		default: return ShooterUIStyle::SurfaceLight;
		}
	}

	bool IsHero(EShooterUIButtonStyle Style)
	{
		return Style == EShooterUIButtonStyle::Hero || Style == EShooterUIButtonStyle::HeroPrimary;
	}

	FLinearColor Mix(const FLinearColor& A, const FLinearColor& B, float Alpha)
	{
		return FMath::Lerp(A, B, Alpha);
	}
}

void UShooterUIButton::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	// the inner button takes the focus, not this widget
	SetIsFocusable(false);

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	RootBox = WidgetTree->ConstructWidget<USizeBox>();
	WidgetTree->RootWidget = RootBox;

	// outline (secondary buttons), then the background
	UBorder* Outline = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName("Outline"));
	Outline->SetBrushColor(FLinearColor::Transparent);
	Outline->SetPadding(FMargin(1.0f));
	RootBox->AddChild(Outline);

	UOverlay* Layers = WidgetTree->ConstructWidget<UOverlay>();
	Outline->SetContent(Layers);

	Background = WidgetTree->ConstructWidget<UBorder>();
	Background->SetPadding(FMargin(0.0f));
	UOverlaySlot* BackgroundSlot = Layers->AddChildToOverlay(Background);
	BackgroundSlot->SetHorizontalAlignment(HAlign_Fill);
	BackgroundSlot->SetVerticalAlignment(VAlign_Fill);

	// menu entries: orange gradient fading to the right, shown with the highlight
	IconImage = nullptr;

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	UOverlaySlot* RowSlot = Layers->AddChildToOverlay(Row);
	RowSlot->SetHorizontalAlignment(HAlign_Fill);
	RowSlot->SetVerticalAlignment(VAlign_Fill);

	// left accent bar
	AccentBox = ShooterUIStyle::MakeBar(WidgetTree, ShooterUIStyle::Accent, 3.0f, 0.0f, nullptr);
	Accent = Cast<UBorder>(AccentBox->GetContent());
	UHorizontalBoxSlot* AccentSlot = Row->AddChildToHorizontalBox(AccentBox);
	AccentSlot->SetVerticalAlignment(VAlign_Fill);

	// the click and focus area covers everything, transparent
	FButtonStyle Transparent;
	Transparent.SetNormal(FSlateNoResource());
	Transparent.SetHovered(FSlateNoResource());
	Transparent.SetPressed(FSlateColorBrush(FLinearColor(0.0f, 0.0f, 0.0f, 0.18f)));
	Transparent.SetDisabled(FSlateNoResource());
	Transparent.SetNormalPadding(FMargin(0.0f));
	Transparent.SetPressedPadding(FMargin(0.0f));

	Button = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), FName("InnerButton"));
	Button->SetStyle(Transparent);
	ShooterUIStyle::SetButtonSounds(Button, EStrikeForceUISound::Select);

	UOverlaySlot* ButtonSlot = Layers->AddChildToOverlay(Button);
	ButtonSlot->SetHorizontalAlignment(HAlign_Fill);
	ButtonSlot->SetVerticalAlignment(VAlign_Fill);

	Button->OnClicked.AddDynamic(this, &UShooterUIButton::HandleClicked);
	Button->OnHovered.AddDynamic(this, &UShooterUIButton::HandleHovered);
	Button->OnUnhovered.AddDynamic(this, &UShooterUIButton::HandleUnhovered);

	// label and caption, filled by Setup. The row is built there, once the style is known
	LabelText = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Heading, 18.0f, ShooterUIStyle::Text, 140);
	CaptionText = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Regular, 11.0f, ShooterUIStyle::TextMuted, 40);
	CaptionText->SetVisibility(ESlateVisibility::Collapsed);
}

void UShooterUIButton::Setup(EShooterUIButtonStyle InStyle, const FText& InLabel, const FText& InCaption, UTexture2D* InIcon, float Width, float Height)
{
	ButtonStyle = InStyle;

	if (!RootBox || !AccentBox)
	{
		return;
	}

	UHorizontalBox* Row = Cast<UHorizontalBox>(AccentBox->GetParent());

	const bool bMenuItem = InStyle == EShooterUIButtonStyle::MenuItem;
	const bool bTab = InStyle == EShooterUIButtonStyle::Tab;
	const bool bHero = ShooterUIButtonLook::IsHero(InStyle);
	const bool bCard = InStyle == EShooterUIButtonStyle::Card;
	const bool bCentered = !bMenuItem && !bTab && !bHero && !bCard;

	// default sizes
	const float DefaultWidth = bHero ? 470.0f : (bCard ? 300.0f : (bMenuItem ? 420.0f : (bTab ? 240.0f : 220.0f)));
	const float DefaultHeight = bHero ? 78.0f : (bCard ? 76.0f : (bMenuItem ? 56.0f : (bTab ? 50.0f : 48.0f)));
	const float BoxHeight = Height > 0.0f ? Height : DefaultHeight;
	RootBox->SetWidthOverride(Width > 0.0f ? Width : DefaultWidth);
	RootBox->SetHeightOverride(BoxHeight);

	if (bCentered || bHero)
	{
		AccentBox->SetVisibility(ESlateVisibility::Collapsed);
	}

	// Lot 14: hero entries, an icon cell as wide as the button is high, then a thin separator
	if (bHero && Row)
	{
		USizeBox* IconCell = WidgetTree->ConstructWidget<USizeBox>();
		IconCell->SetWidthOverride(BoxHeight);
		Row->AddChildToHorizontalBox(IconCell)->SetVerticalAlignment(VAlign_Fill);

		if (InIcon)
		{
			IconImage = ShooterUIStyle::MakeImage(WidgetTree, InIcon, FVector2D(BoxHeight * 0.36f, BoxHeight * 0.36f), ShooterUIStyle::Steel);

			if (USizeBoxSlot* IconCellSlot = Cast<USizeBoxSlot>(IconCell->AddChild(IconImage)))
			{
				IconCellSlot->SetHorizontalAlignment(HAlign_Center);
				IconCellSlot->SetVerticalAlignment(VAlign_Center);
			}
		}

		IconSeparator = ShooterUIStyle::MakeBar(WidgetTree, ShooterUIStyle::Steel.CopyWithNewOpacity(0.35f), 1.0f, 0.0f);
		UHorizontalBoxSlot* SeparatorSlot = Row->AddChildToHorizontalBox(IconSeparator);
		SeparatorSlot->SetVerticalAlignment(VAlign_Fill);
		SeparatorSlot->SetPadding(FMargin(0.0f, 12.0f));
	}

	// menu entries: a wide orange gradient behind the label (art direction: active entry)
	if (bMenuItem)
	{
		UImage* Gradient = ShooterUIStyle::MakeImage(WidgetTree, ShooterUIStyle::GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientH")), FVector2D(8.0f, 8.0f), ShooterUIStyle::Accent.CopyWithNewOpacity(0.92f));
		Gradient->SetRenderOpacity(0.0f);
		Background->SetContent(Gradient);
		Background->SetPadding(FMargin(0.0f));
	}

	// icon or chevron (hero entries have theirs in the icon cell)
	UTexture2D* Icon = bHero ? nullptr : (InIcon ? InIcon : (bMenuItem ? ShooterUIStyle::GetIcon(TEXT("Chevron")) : nullptr));

	if (Icon && Row)
	{
		const float IconSize = bMenuItem ? 12.0f : 18.0f;
		IconImage = ShooterUIStyle::MakeImage(WidgetTree, Icon, FVector2D(IconSize, IconSize), ShooterUIStyle::Steel);
		UHorizontalBoxSlot* IconSlot = Row->AddChildToHorizontalBox(IconImage);
		IconSlot->SetVerticalAlignment(VAlign_Center);
		IconSlot->SetPadding(FMargin(bMenuItem ? 18.0f : 16.0f, 0.0f, 0.0f, 0.0f));
	}

	// label column
	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();

	const float LabelSize = bHero ? 30.0f : (bCard ? 17.0f : (bMenuItem ? 22.0f : (bTab ? 16.0f : 15.0f)));
	LabelText->SetFont(ShooterUIStyle::GetFont(ShooterUIStyle::EFont::Heading, LabelSize, bHero ? 90 : (bMenuItem ? 160 : 120)));

	if (bCard)
	{
		// the caption of a card describes the choice: it wraps inside the card
		CaptionText->SetFont(ShooterUIStyle::GetFont(ShooterUIStyle::EFont::Regular, 12.0f, 0));
		CaptionText->SetAutoWrapText(true);
	}
	LabelText->SetJustification(bCentered ? ETextJustify::Center : ETextJustify::Left);
	LabelText->SetText(InLabel);

	UVerticalBoxSlot* LabelSlot = Column->AddChildToVerticalBox(LabelText);
	LabelSlot->SetHorizontalAlignment(bCentered ? HAlign_Center : HAlign_Left);

	// the caption of a card takes the width of the card: a wrapping text given only its own width wraps tighter at each
	// layout, down to one word per line (seen in the armory, the captions ran over the next button)
	UVerticalBoxSlot* CaptionSlot = Column->AddChildToVerticalBox(CaptionText);
	CaptionSlot->SetHorizontalAlignment(bCard ? HAlign_Fill : HAlign_Left);
	SetCaption(InCaption);

	if (Row)
	{
		UHorizontalBoxSlot* ColumnSlot = Row->AddChildToHorizontalBox(Column);
		ColumnSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		ColumnSlot->SetVerticalAlignment(VAlign_Center);
		ColumnSlot->SetHorizontalAlignment(bCentered ? HAlign_Center : HAlign_Fill);
		ColumnSlot->SetPadding(FMargin(bCentered ? 12.0f : (bHero ? 24.0f : (bCard ? 16.0f : 14.0f)), 0.0f, 12.0f, 0.0f));
	}

	if (bHero)
	{
		SetPressSound(InStyle == EShooterUIButtonStyle::HeroPrimary ? EStrikeForceUISound::Confirm : EStrikeForceUISound::Select);
	}

	// buttons with their own meaning
	if (InStyle == EShooterUIButtonStyle::Primary)
	{
		SetPressSound(EStrikeForceUISound::Confirm);
	}

	AppliedHighlight = -1.0f;
	ApplyVisuals();
}

void UShooterUIButton::SetLabel(const FText& InLabel)
{
	if (LabelText)
	{
		LabelText->SetText(InLabel);
	}
}

void UShooterUIButton::SetLabelFont(float Size, int32 LetterSpacing)
{
	if (LabelText)
	{
		LabelText->SetFont(ShooterUIStyle::GetFont(ShooterUIStyle::EFont::Heading, Size, LetterSpacing));
	}
}

void UShooterUIButton::SetCaption(const FText& InCaption)
{
	if (CaptionText)
	{
		CaptionText->SetText(InCaption);
		CaptionText->SetVisibility(InCaption.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
	}
}

void UShooterUIButton::SetSelected(bool bInSelected)
{
	bSelected = bInSelected;
}

void UShooterUIButton::SetPressSound(EStrikeForceUISound Sound)
{
	ShooterUIStyle::SetButtonSounds(Button, Sound);
}

void UShooterUIButton::FocusButton()
{
	if (Button)
	{
		Button->SetKeyboardFocus();
	}
}

void UShooterUIButton::Click()
{
	HandleClicked();
}

void UShooterUIButton::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	// the keyboard focus of the inner button, also when it was given before this widget was on screen
	if (Button)
	{
		bFocused = Button->HasKeyboardFocus();
	}

	const bool bEnabled = GetIsEnabled();
	const float Target = (bEnabled && (bHovered || bFocused || bSelected)) ? 1.0f : 0.0f;

	// a hitch must not skip the transition
	const float Step = FMath::Min(InDeltaTime, 1.0f / 30.0f) / ShooterUIButtonLook::TransitionTime;
	Highlight = FMath::Clamp(Highlight + (Target > Highlight ? Step : -Step), FMath::Min(Highlight, Target), FMath::Max(Highlight, Target));

	if (Highlight != AppliedHighlight || bEnabled != bAppliedEnabled)
	{
		ApplyVisuals();
	}
}

void UShooterUIButton::ApplyVisuals()
{
	if (!Background || !LabelText)
	{
		return;
	}

	using namespace ShooterUIButtonLook;

	const bool bEnabled = GetIsEnabled();
	AppliedHighlight = Highlight;
	bAppliedEnabled = bEnabled;

	const float H = Highlight;
	const bool bMenuItem = ButtonStyle == EShooterUIButtonStyle::MenuItem;
	const bool bHero = IsHero(ButtonStyle);
	const bool bHeroPrimary = ButtonStyle == EShooterUIButtonStyle::HeroPrimary;
	const bool bCard = ButtonStyle == EShooterUIButtonStyle::Card;

	// Lot 14: a selected card stays lit; only the hover and the focus add to it
	const float HoverH = bCard ? ((bHovered || bFocused) ? H : 0.0f) : H;

	// background
	FLinearColor BackgroundColor = Mix(RestBackground(ButtonStyle), HighlightBackground(ButtonStyle), HoverH);

	if (bCard && bSelected)
	{
		BackgroundColor = Mix(BackgroundColor, ShooterUIStyle::Accent.CopyWithNewOpacity(BackgroundColor.A), 0.05f);
	}

	if (!bEnabled)
	{
		BackgroundColor = ShooterUIStyle::Surface.CopyWithNewOpacity(bMenuItem ? 0.0f : 0.5f);
	}

	Background->SetBrushColor(BackgroundColor);

	if (bMenuItem)
	{
		if (UWidget* Gradient = Background->GetContent())
		{
			Gradient->SetRenderOpacity(H);
		}
	}

	// outline: secondary buttons only
	if (UBorder* Outline = Cast<UBorder>(RootBox->GetContent()))
	{
		const bool bOutlined = ButtonStyle == EShooterUIButtonStyle::Secondary || ButtonStyle == EShooterUIButtonStyle::Hero;

		if (bCard)
		{
			// selected: thick orange frame; hovered or focused: light frame
			const FLinearColor Frame = bSelected ? ShooterUIStyle::Accent : Mix(ShooterUIStyle::Steel.CopyWithNewOpacity(0.22f), ShooterUIStyle::Steel.CopyWithNewOpacity(0.8f), HoverH);
			Outline->SetBrushColor(bEnabled ? Frame : ShooterUIStyle::Steel.CopyWithNewOpacity(0.1f));
			Outline->SetPadding(FMargin(bSelected ? 2.0f : 1.0f));
		}
		else if (bHeroPrimary)
		{
			Outline->SetBrushColor(Mix(FLinearColor::Transparent, ShooterUIStyle::Text.CopyWithNewOpacity(0.9f), H));
		}
		else
		{
			Outline->SetBrushColor(bOutlined ? Mix(ShooterUIStyle::Steel.CopyWithNewOpacity(bHero ? 0.28f : 0.35f), ShooterUIStyle::Accent, H) : FLinearColor::Transparent);
		}
	}

	// accent bar: grows with the highlight (menu entries, tabs)
	if (AccentBox)
	{
		const float Width = bMenuItem ? FMath::Lerp(2.0f, 5.0f, H) : (bSelected ? 3.0f : FMath::Lerp(0.0f, 3.0f, H));
		AccentBox->SetWidthOverride(FMath::Max(Width, 0.01f));

		if (Accent)
		{
			const FLinearColor RestAccent = bMenuItem ? ShooterUIStyle::Steel.CopyWithNewOpacity(0.5f) : ShooterUIStyle::Accent;
			Accent->SetBrushColor(bEnabled ? Mix(RestAccent, bMenuItem ? ShooterUIStyle::Text : ShooterUIStyle::Accent, H) : ShooterUIStyle::Surface);
		}
	}

	// label
	FLinearColor LabelColor = ShooterUIStyle::Text;

	if (!bEnabled)
	{
		LabelColor = ShooterUIStyle::TextMuted * FLinearColor(0.55f, 0.55f, 0.55f, 1.0f);
	}
	else if (ButtonStyle == EShooterUIButtonStyle::Tab)
	{
		LabelColor = bSelected ? ShooterUIStyle::Text : Mix(ShooterUIStyle::TextMuted, ShooterUIStyle::Text, H);
	}
	else if (bMenuItem || (bHero && !bHeroPrimary))
	{
		LabelColor = Mix(ShooterUIStyle::Text * FLinearColor(0.86f, 0.86f, 0.86f, 1.0f), ShooterUIStyle::Text, H);
	}
	else if (bHeroPrimary)
	{
		LabelColor = ShooterUIStyle::Background;
	}
	else if (bCard)
	{
		LabelColor = bSelected ? ShooterUIStyle::Text : Mix(ShooterUIStyle::Text * FLinearColor(0.82f, 0.82f, 0.82f, 1.0f), ShooterUIStyle::Text, HoverH);
	}

	LabelText->SetColorAndOpacity(FSlateColor(LabelColor));

	if (CaptionText)
	{
		FLinearColor CaptionColor = bMenuItem ? Mix(ShooterUIStyle::TextMuted, ShooterUIStyle::Text, H * 0.8f) : ShooterUIStyle::TextMuted;

		// Lot 14: dark caption on the orange entry
		if (bHeroPrimary)
		{
			CaptionColor = ShooterUIStyle::Background.CopyWithNewOpacity(0.8f);
		}

		CaptionText->SetColorAndOpacity(FSlateColor(CaptionColor));
	}

	if (IconImage)
	{
		const FLinearColor RestIcon = ButtonStyle == EShooterUIButtonStyle::Tab && bSelected ? ShooterUIStyle::Accent : ShooterUIStyle::Steel;

		if (bHeroPrimary)
		{
			IconImage->SetColorAndOpacity(ShooterUIStyle::Background);
		}
		else
		{
			IconImage->SetColorAndOpacity(bEnabled ? Mix(RestIcon, bMenuItem ? ShooterUIStyle::Text : ShooterUIStyle::Accent, bSelected ? 1.0f : H) : ShooterUIStyle::Surface);
		}
	}

	if (UBorder* SeparatorBorder = IconSeparator ? Cast<UBorder>(IconSeparator->GetContent()) : nullptr)
	{
		SeparatorBorder->SetBrushColor(bHeroPrimary ? ShooterUIStyle::Background.CopyWithNewOpacity(0.35f) : Mix(ShooterUIStyle::Steel.CopyWithNewOpacity(0.3f), ShooterUIStyle::Accent.CopyWithNewOpacity(0.7f), H));
	}

	// menu entries slide a little to the right when highlighted
	if ((bMenuItem || bHero) && LabelText->GetParent())
	{
		LabelText->GetParent()->SetRenderTranslation(FVector2D(FMath::Lerp(0.0f, bHero ? 6.0f : 8.0f, H), 0.0f));
	}

	// Lot 14: the accent bar of a card marks the selection
	if (bCard && AccentBox)
	{
		AccentBox->SetWidthOverride(bSelected ? 4.0f : 0.01f);
	}
}

void UShooterUIButton::NativeOnAddedToFocusPath(const FFocusEvent& InFocusEvent)
{
	Super::NativeOnAddedToFocusPath(InFocusEvent);
	bFocused = true;
}

void UShooterUIButton::NativeOnRemovedFromFocusPath(const FFocusEvent& InFocusEvent)
{
	Super::NativeOnRemovedFromFocusPath(InFocusEvent);
	bFocused = false;
}

void UShooterUIButton::HandleClicked()
{
	if (GetIsEnabled())
	{
		OnClicked.Broadcast();
	}
}

void UShooterUIButton::HandleHovered()
{
	bHovered = true;
}

void UShooterUIButton::HandleUnhovered()
{
	bHovered = false;
}
