// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterMenuUI.h"
#include "ShooterSettingsUI.h"
#include "ShooterUIButton.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

UShooterMenuUI::UShooterMenuUI(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	SettingsUIClass = UShooterSettingsUI::StaticClass();
}

void UShooterMenuUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	// keyboard focus: Escape and gamepad navigation
	SetIsFocusable(true);
}

void UShooterMenuUI::NativeConstruct()
{
	Super::NativeConstruct();

	PlayEnterTransitions();
	FocusMenu();
}

void UShooterMenuUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	ShooterUIStyle::TickTweens(Tweens, InDeltaTime);
}

void UShooterMenuUI::PlayEnterTransitions()
{
	Tweens.Reset();

	for (int32 Index = 0; Index < EnterWidgets.Num(); ++Index)
	{
		if (EnterWidgets[Index])
		{
			Tweens.Add(ShooterUIStyle::MakeEnterTween(EnterWidgets[Index], FVector2D(-28.0f, 0.0f), 0.24f, 0.04f * Index));
		}
	}
}

FReply UShooterMenuUI::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	return FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse);
}

UVerticalBox* UShooterMenuUI::BuildMenuLayout(const FText& Title, const FText& Subtitle)
{
	using namespace ShooterUIStyle;

	RootOverlay = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = RootOverlay;

	// the frozen game stays visible behind, blurred and dimmed: the menu reads as a separate layer
	UBackgroundBlur* Blur = WidgetTree->ConstructWidget<UBackgroundBlur>();
	Blur->SetBlurStrength(8.0f);
	UOverlaySlot* BlurSlot = RootOverlay->AddChildToOverlay(Blur);
	BlurSlot->SetHorizontalAlignment(HAlign_Fill);
	BlurSlot->SetVerticalAlignment(VAlign_Fill);

	UBorder* Dim = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.55f), FMargin(0.0f));
	UOverlaySlot* DimSlot = RootOverlay->AddChildToOverlay(Dim);
	DimSlot->SetHorizontalAlignment(HAlign_Fill);
	DimSlot->SetVerticalAlignment(VAlign_Fill);

	// side panel, full height, on the left
	UHorizontalBox* Side = WidgetTree->ConstructWidget<UHorizontalBox>();
	MenuContent = Side;
	UOverlaySlot* SideSlot = RootOverlay->AddChildToOverlay(Side);
	SideSlot->SetHorizontalAlignment(HAlign_Left);
	SideSlot->SetVerticalAlignment(VAlign_Fill);

	UBorder* Panel = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.94f), FMargin(96.0f, 0.0f, 64.0f, 0.0f));
	Panel->SetVerticalAlignment(VAlign_Center);

	USizeBox* PanelBox = WidgetTree->ConstructWidget<USizeBox>();
	PanelBox->SetWidthOverride(640.0f);
	PanelBox->AddChild(Panel);
	Side->AddChildToHorizontalBox(PanelBox)->SetVerticalAlignment(VAlign_Fill);

	// thin orange edge of the panel
	UHorizontalBoxSlot* EdgeSlot = Side->AddChildToHorizontalBox(MakeBar(WidgetTree, Accent.CopyWithNewOpacity(0.85f), 2.0f, 0.0f));
	EdgeSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	Panel->SetContent(Column);

	// emblem and title
	UHorizontalBox* TitleRow = WidgetTree->ConstructWidget<UHorizontalBox>();

	UHorizontalBoxSlot* EmblemSlot = TitleRow->AddChildToHorizontalBox(MakeImage(WidgetTree, GetTexture(TEXT("Branding"), TEXT("T_UI_Emblem")), FVector2D(64.0f, 64.0f), FLinearColor::White));
	EmblemSlot->SetVerticalAlignment(VAlign_Center);
	EmblemSlot->SetPadding(FMargin(0.0f, 0.0f, 18.0f, 0.0f));

	UVerticalBox* TitleColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	TitleRow->AddChildToHorizontalBox(TitleColumn)->SetVerticalAlignment(VAlign_Center);

	TitleColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, Title, EFont::Display, 52.0f, Text, 120));

	if (!Subtitle.IsEmpty())
	{
		TitleColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, Subtitle, EFont::Heading, 13.0f, TextMuted, 220));
	}

	UVerticalBoxSlot* TitleSlot = Column->AddChildToVerticalBox(TitleRow);
	TitleSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 28.0f));
	EnterWidgets.Add(TitleRow);

	return Column;
}

UShooterUIButton* UShooterMenuUI::AddMenuButton(UVerticalBox* Column, const FText& Label, FName WidgetName, const FText& Caption)
{
	UShooterUIButton* Button = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), WidgetName);
	Button->Setup(EShooterUIButtonStyle::MenuItem, Label, Caption, nullptr, 440.0f, Caption.IsEmpty() ? 56.0f : 66.0f);

	UVerticalBoxSlot* ButtonSlot = Column->AddChildToVerticalBox(Button);
	ButtonSlot->SetHorizontalAlignment(HAlign_Left);
	ButtonSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));

	EnterWidgets.Add(Button);

	if (!FirstButton)
	{
		FirstButton = Button;
	}

	return Button;
}

void UShooterMenuUI::OpenSettings()
{
	if (IsSettingsOpen() || !RootOverlay || !SettingsUIClass)
	{
		return;
	}

	SettingsUI = CreateWidget<UShooterSettingsUI>(GetOwningPlayer(), SettingsUIClass);

	if (!SettingsUI)
	{
		return;
	}

	SettingsUI->OnClosed.AddUObject(this, &UShooterMenuUI::HandleSettingsClosed);

	UOverlaySlot* SettingsSlot = RootOverlay->AddChildToOverlay(SettingsUI);
	SettingsSlot->SetHorizontalAlignment(HAlign_Fill);
	SettingsSlot->SetVerticalAlignment(VAlign_Fill);

	// the settings take the place of the buttons
	if (MenuContent)
	{
		MenuContent->SetVisibility(ESlateVisibility::Hidden);
	}

	SettingsUI->SetKeyboardFocus();
}

bool UShooterMenuUI::IsSettingsOpen() const
{
	return SettingsUI && SettingsUI->GetParent() != nullptr;
}

void UShooterMenuUI::HandleSettingsClosed()
{
	SettingsUI = nullptr;

	if (MenuContent)
	{
		MenuContent->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	}

	// back from the settings: the menu slides in again
	PlayEnterTransitions();
	FocusMenu();
}

void UShooterMenuUI::FocusMenu()
{
	if (FirstButton)
	{
		FirstButton->FocusButton();
	}
	else
	{
		SetKeyboardFocus();
	}
}
