// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterCreditsUI.h"
#include "ShooterUIStyle.h"
#include "ShooterUIButton.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScrollBox.h"
#include "Components/ScrollBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "StrikeForce.h"

#define LOCTEXT_NAMESPACE "ShooterCreditsUI"

namespace ShooterCreditsLayout
{
	/** Width of the text column */
	constexpr float ListWidth = 1040.0f;

	/** Height of the scrolled list */
	constexpr float ListHeight = 640.0f;

	/** Scroll step of the arrows and of the stick, page step of Page Up / Page Down */
	constexpr float LineStep = 60.0f;
	constexpr float PageStep = 520.0f;
}

FString UShooterCreditsUI::GetCreditsFilePath()
{
	return FPaths::ProjectContentDir() / TEXT("Credits/CREDITS.txt");
}

void UShooterCreditsUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	using namespace ShooterCreditsLayout;
	SetIsFocusable(true);

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	UBorder* Backdrop = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.86f), FMargin(0.0f));
	UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
	BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
	BackdropSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	UOverlaySlot* ColumnSlot = Root->AddChildToOverlay(Column);
	ColumnSlot->SetHorizontalAlignment(HAlign_Center);
	ColumnSlot->SetVerticalAlignment(VAlign_Center);

	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Title", "CRÉDITS"), EFont::Display, 40.0f, Text, 80));
	UVerticalBoxSlot* BarSlot = Column->AddChildToVerticalBox(MakeBar(WidgetTree, Accent, 64.0f, 3.0f));
	BarSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 10.0f));
	BarSlot->SetHorizontalAlignment(HAlign_Left);
	UVerticalBoxSlot* CaptionSlot = Column->AddChildToVerticalBox(MakeLabel(WidgetTree,
		LOCTEXT("Caption", "RESSOURCES, AUTEURS ET LICENCES"), EFont::Heading, 13.0f, TextMuted, 240));
	CaptionSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 18.0f));

	// the text, on a dark panel, scrolled with the wheel, the arrows or the stick
	UBorder* Panel = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.92f), FMargin(28.0f, 20.0f));
	USizeBox* ListBox = WidgetTree->ConstructWidget<USizeBox>();
	ListBox->SetWidthOverride(ListWidth);
	ListBox->SetHeightOverride(ListHeight);
	List = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), FName("CreditsList"));
	List->SetScrollBarVisibility(ESlateVisibility::Visible);
	ListBox->AddChild(List);
	Panel->SetContent(ListBox);
	Column->AddChildToVerticalBox(Panel);

	UHorizontalBox* Footer = WidgetTree->ConstructWidget<UHorizontalBox>();
	BackButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("CreditsBackButton"));
	BackButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Back", "RETOUR"), FText::GetEmpty(), nullptr, 200.0f, 56.0f);
	BackButton->SetPressSound(EStrikeForceUISound::Cancel);
	BackButton->OnClicked.AddDynamic(this, &UShooterCreditsUI::HandleBack);
	Footer->AddChildToHorizontalBox(BackButton)->SetVerticalAlignment(VAlign_Center);

	UHorizontalBoxSlot* HintSlot = Footer->AddChildToHorizontalBox(MakeLabel(WidgetTree,
		LOCTEXT("Hint", "MOLETTE, FLÈCHES OU STICK POUR FAIRE DÉFILER"), EFont::Heading, 11.0f, TextMuted, 120));
	HintSlot->SetVerticalAlignment(VAlign_Center);
	HintSlot->SetPadding(FMargin(24.0f, 0.0f, 0.0f, 0.0f));

	UVerticalBoxSlot* FooterSlot = Column->AddChildToVerticalBox(Footer);
	FooterSlot->SetPadding(FMargin(0.0f, 20.0f, 0.0f, 0.0f));
}

void UShooterCreditsUI::Open()
{
	TArray<FString> Lines;
	const FString Path = GetCreditsFilePath();

	if (!FFileHelper::LoadFileToStringArray(Lines, *Path))
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("Credits: the file '%s' is missing, the credits screen shows a notice only. Make it with Tools/Publish/make_credits.py."), *Path);
		Lines.Reset();
		Lines.Add(TEXT("# Strike Force"));
		Lines.Add(FString());
		Lines.Add(TEXT("Le fichier des crédits est absent (Content/Credits/CREDITS.txt). Les crédits complets sont dans Docs/CREDITS.md."));
		LineCount = 0;
	}
	else
	{
		LineCount = Lines.Num();
	}

	Fill(Lines);

	if (List)
	{
		List->ScrollToStart();
	}
}

void UShooterCreditsUI::Fill(const TArray<FString>& Lines)
{
	using namespace ShooterUIStyle;

	if (!List)
	{
		return;
	}

	List->ClearChildren();

	for (const FString& RawLine : Lines)
	{
		const FString Line = RawLine.TrimEnd();

		if (Line.IsEmpty())
		{
			USpacer* Gap = WidgetTree->ConstructWidget<USpacer>();
			Gap->SetSize(FVector2D(1.0f, 10.0f));
			List->AddChild(Gap);
			continue;
		}

		UTextBlock* Label = nullptr;
		FMargin LinePadding(0.0f, 0.0f, 24.0f, 4.0f);

		if (Line.StartsWith(TEXT("## ")))
		{
			Label = MakeLabel(WidgetTree, FText::FromString(Line.Mid(3)), EFont::Heading, 15.0f, Accent, 120);
			LinePadding = FMargin(0.0f, 10.0f, 24.0f, 6.0f);
		}
		else if (Line.StartsWith(TEXT("# ")))
		{
			Label = MakeLabel(WidgetTree, FText::FromString(Line.Mid(2)), EFont::Display, 24.0f, Text, 60);
			LinePadding = FMargin(0.0f, 4.0f, 24.0f, 8.0f);
		}
		else
		{
			Label = MakeLabel(WidgetTree, FText::FromString(Line), EFont::Regular, 14.0f, TextMuted, 0, ETextJustify::Left, false);
			Label->SetAutoWrapText(true);
		}

		if (UScrollBoxSlot* LineSlot = Cast<UScrollBoxSlot>(List->AddChild(Label)))
		{
			LineSlot->SetPadding(LinePadding);
		}
	}
}

void UShooterCreditsUI::FocusDefault()
{
	if (BackButton)
	{
		BackButton->FocusButton();
	}
}

FReply UShooterCreditsUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	using namespace ShooterCreditsLayout;
	const FKey Key = InKeyEvent.GetKey();

	if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
	{
		if (!InKeyEvent.IsRepeat())
		{
			HandleBack();
		}
		return FReply::Handled();
	}

	if (List)
	{
		float Step = 0.0f;

		if (Key == EKeys::Down || Key == EKeys::Gamepad_DPad_Down || Key == EKeys::Gamepad_RightStick_Down || Key == EKeys::Gamepad_LeftStick_Down)
		{
			Step = LineStep;
		}
		else if (Key == EKeys::Up || Key == EKeys::Gamepad_DPad_Up || Key == EKeys::Gamepad_RightStick_Up || Key == EKeys::Gamepad_LeftStick_Up)
		{
			Step = -LineStep;
		}
		else if (Key == EKeys::PageDown || Key == EKeys::Gamepad_RightShoulder)
		{
			Step = PageStep;
		}
		else if (Key == EKeys::PageUp || Key == EKeys::Gamepad_LeftShoulder)
		{
			Step = -PageStep;
		}

		if (Step != 0.0f)
		{
			List->SetScrollOffset(FMath::Clamp(List->GetScrollOffset() + Step, 0.0f, List->GetScrollOffsetOfEnd()));
			return FReply::Handled();
		}
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterCreditsUI::HandleBack()
{
	OnClosed.Broadcast();
}

#undef LOCTEXT_NAMESPACE
