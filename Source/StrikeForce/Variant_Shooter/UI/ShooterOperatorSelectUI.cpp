// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterOperatorSelectUI.h"
#include "ShooterOperatorPreview.h"
#include "ShooterOperatorData.h"
#include "ShooterUIStyle.h"
#include "ShooterUIButton.h"
#include "StrikeForceGameInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/TextureRenderTarget2D.h"

#define LOCTEXT_NAMESPACE "ShooterOperatorSelectUI"

void UShooterOperatorSelectUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	SetIsFocusable(true);

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	UBorder* Backdrop = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.6f), FMargin(0.0f));
	UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
	BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
	BackdropSlot->SetVerticalAlignment(VAlign_Fill);

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	UOverlaySlot* RowSlot = Root->AddChildToOverlay(Row);
	RowSlot->SetHorizontalAlignment(HAlign_Center);
	RowSlot->SetVerticalAlignment(VAlign_Center);

	//~ the operator, in its studio
	UBorder* Frame = MakePanel(WidgetTree, Steel.CopyWithNewOpacity(0.25f), FMargin(2.0f));
	USizeBox* PreviewBox = WidgetTree->ConstructWidget<USizeBox>();
	PreviewBox->SetWidthOverride(480.0f);
	PreviewBox->SetHeightOverride(656.0f);
	PreviewImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), FName("OperatorPreviewImage"));
	PreviewBox->AddChild(PreviewImage);
	Frame->SetContent(PreviewBox);
	Row->AddChildToHorizontalBox(Frame)->SetVerticalAlignment(VAlign_Center);

	//~ its card
	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	USizeBox* ColumnBox = WidgetTree->ConstructWidget<USizeBox>();
	ColumnBox->SetWidthOverride(520.0f);
	ColumnBox->AddChild(Column);
	UHorizontalBoxSlot* ColumnSlot = Row->AddChildToHorizontalBox(ColumnBox);
	ColumnSlot->SetPadding(FMargin(40.0f, 0.0f, 0.0f, 0.0f));
	ColumnSlot->SetVerticalAlignment(VAlign_Center);

	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Title", "OPÉRATEUR"), EFont::Display, 40.0f, Text, 80));
	UVerticalBoxSlot* BarSlot = Column->AddChildToVerticalBox(MakeBar(WidgetTree, Accent, 64.0f, 3.0f));
	BarSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 26.0f));
	BarSlot->SetHorizontalAlignment(HAlign_Left);

	FactionText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 13.0f, Accent, 240);
	Column->AddChildToVerticalBox(FactionText);
	NameText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 32.0f, Text, 60);
	Column->AddChildToVerticalBox(NameText)->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 10.0f));
	DescriptionText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Regular, 15.0f, TextMuted, 0);
	DescriptionText->SetAutoWrapText(true);
	Column->AddChildToVerticalBox(DescriptionText)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 24.0f));

	// browse
	UHorizontalBox* BrowseRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	UShooterUIButton* Prev = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("OperatorPrevButton"));
	Prev->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Prev", "PRÉCÉDENT"), FText::GetEmpty(), nullptr, 200.0f, 50.0f);
	Prev->OnClicked.AddDynamic(this, &UShooterOperatorSelectUI::HandlePrev);
	BrowseRow->AddChildToHorizontalBox(Prev);

	CounterText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 14.0f, Text, 120, ETextJustify::Center);
	USizeBox* CounterBox = WidgetTree->ConstructWidget<USizeBox>();
	CounterBox->SetWidthOverride(100.0f);
	CounterBox->AddChild(CounterText);
	BrowseRow->AddChildToHorizontalBox(CounterBox)->SetVerticalAlignment(VAlign_Center);

	UShooterUIButton* Next = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("OperatorNextButton"));
	Next->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Next", "SUIVANT"), FText::GetEmpty(), nullptr, 200.0f, 50.0f);
	Next->OnClicked.AddDynamic(this, &UShooterOperatorSelectUI::HandleNext);
	BrowseRow->AddChildToHorizontalBox(Next);
	Column->AddChildToVerticalBox(BrowseRow);

	CurrentText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, TextMuted, 160);
	Column->AddChildToVerticalBox(CurrentText)->SetPadding(FMargin(0.0f, 18.0f, 0.0f, 22.0f));

	UVerticalBoxSlot* HintSlot = Column->AddChildToVerticalBox(MakeLabel(WidgetTree,
		LOCTEXT("Hint", "APPARENCE SEULEMENT : AUCUN EFFET SUR LE JEU  ·  BRASSARDS AUX COULEURS DE L'ÉQUIPE EN PARTIE"), EFont::Heading, 11.0f, TextMuted, 120));
	HintSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 22.0f));

	UHorizontalBox* Buttons = WidgetTree->ConstructWidget<UHorizontalBox>();
	UShooterUIButton* Back = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("OperatorBackButton"));
	Back->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Back", "RETOUR"), FText::GetEmpty(), nullptr, 200.0f, 56.0f);
	Back->SetPressSound(EStrikeForceUISound::Cancel);
	Back->OnClicked.AddDynamic(this, &UShooterOperatorSelectUI::HandleBack);
	Buttons->AddChildToHorizontalBox(Back)->SetPadding(FMargin(0.0f, 0.0f, 18.0f, 0.0f));

	ConfirmButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("OperatorConfirmButton"));
	ConfirmButton->Setup(EShooterUIButtonStyle::Primary, LOCTEXT("Confirm", "CONFIRMER"), FText::GetEmpty(), nullptr, 280.0f, 56.0f);
	ConfirmButton->OnClicked.AddDynamic(this, &UShooterOperatorSelectUI::HandleConfirm);
	Buttons->AddChildToHorizontalBox(ConfirmButton);
	Column->AddChildToVerticalBox(Buttons);
}

void UShooterOperatorSelectUI::Open()
{
	Skins = UShooterOperatorData::Get()->GetSelectableSkins();

	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const FName Saved = GameInstance ? GameInstance->GetSelectedSkinId() : NAME_None;
	Index = FMath::Max(0, Skins.IndexOfByKey(Saved));

	Preview = AShooterOperatorPreview::GetOrSpawn(GetWorld());
	if (AShooterOperatorPreview* Stage = Preview.Get())
	{
		Stage->SetCapturing(true);
		if (PreviewImage && Stage->GetRenderTarget())
		{
			PreviewImage->SetBrushResourceObject(Stage->GetRenderTarget());
		}
	}

	Refresh();
}

void UShooterOperatorSelectUI::Close()
{
	if (AShooterOperatorPreview* Stage = Preview.Get())
	{
		Stage->SetCapturing(false);
	}
}

void UShooterOperatorSelectUI::Refresh()
{
	if (!Skins.IsValidIndex(Index))
	{
		return;
	}

	const FShooterOperatorSkin* Skin = UShooterOperatorData::Get()->FindSkin(Skins[Index]);
	if (!Skin)
	{
		return;
	}

	NameText->SetText(Skin->DisplayName);
	FactionText->SetText(Skin->Faction);
	DescriptionText->SetText(Skin->Description);
	CounterText->SetText(FText::Format(LOCTEXT("Counter", "{0} / {1}"), FText::AsNumber(Index + 1), FText::AsNumber(Skins.Num())));

	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const FName Saved = GameInstance ? GameInstance->GetSelectedSkinId() : NAME_None;
	const FShooterOperatorSkin* SavedSkin = UShooterOperatorData::Get()->FindSkin(Saved);
	CurrentText->SetText(FText::Format(LOCTEXT("Current", "OPÉRATEUR ACTUEL : {0}"), SavedSkin ? SavedSkin->DisplayName : FText::GetEmpty()));

	if (AShooterOperatorPreview* Stage = Preview.Get())
	{
		Stage->ShowSkin(Skins[Index]);
	}
}

void UShooterOperatorSelectUI::Browse(int32 Direction)
{
	if (Skins.Num() > 0)
	{
		Index = (Index + Direction + Skins.Num()) % Skins.Num();
		Refresh();
	}
}

void UShooterOperatorSelectUI::Confirm()
{
	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this); GameInstance && Skins.IsValidIndex(Index))
	{
		GameInstance->SetSelectedSkin(Skins[Index]);
	}

	Refresh();
}

FName UShooterOperatorSelectUI::GetShownSkin() const
{
	return Skins.IsValidIndex(Index) ? Skins[Index] : NAME_None;
}

void UShooterOperatorSelectUI::FocusDefault()
{
	if (ConfirmButton)
	{
		ConfirmButton->FocusButton();
	}
}

FReply UShooterOperatorSelectUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();

	if (!InKeyEvent.IsRepeat())
	{
		if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
		{
			HandleBack();
			return FReply::Handled();
		}
		if (Key == EKeys::Left || Key == EKeys::Gamepad_DPad_Left || Key == EKeys::Gamepad_LeftShoulder)
		{
			Browse(-1);
			return FReply::Handled();
		}
		if (Key == EKeys::Right || Key == EKeys::Gamepad_DPad_Right || Key == EKeys::Gamepad_RightShoulder)
		{
			Browse(1);
			return FReply::Handled();
		}
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterOperatorSelectUI::HandlePrev()
{
	Browse(-1);
}

void UShooterOperatorSelectUI::HandleNext()
{
	Browse(1);
}

void UShooterOperatorSelectUI::HandleConfirm()
{
	Confirm();
	Close();
	OnClosed.Broadcast();
}

void UShooterOperatorSelectUI::HandleBack()
{
	Close();
	OnClosed.Broadcast();
}

#undef LOCTEXT_NAMESPACE
