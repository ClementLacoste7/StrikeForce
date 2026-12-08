// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterPauseMenuUI.h"
#include "ShooterPlayerController.h"
#include "ShooterGameState.h"
#include "ShooterUIStyle.h"
#include "ShooterUIButton.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/World.h"

#define LOCTEXT_NAMESPACE "ShooterPauseMenuUI"

void UShooterPauseMenuUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (WidgetTree && !WidgetTree->RootWidget)
	{
		using namespace ShooterUIStyle;

		// the frozen match stays visible behind, blurred
		UVerticalBox* Column = BuildMenuLayout(LOCTEXT("Title", "PAUSE"), LOCTEXT("Subtitle", "LE MATCH EST SUSPENDU"));

		// state of the match, filled when the menu opens
		UBorder* StatePanel = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.9f), FMargin(18.0f, 12.0f));
		UHorizontalBox* StateRow = WidgetTree->ConstructWidget<UHorizontalBox>();
		StatePanel->SetContent(StateRow);

		UHorizontalBoxSlot* StateIconSlot = StateRow->AddChildToHorizontalBox(MakeImage(WidgetTree, GetIcon(TEXT("Target")), FVector2D(18.0f, 18.0f), Accent));
		StateIconSlot->SetVerticalAlignment(VAlign_Center);
		StateIconSlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));

		MatchStateText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 15.0f, Text, 120);
		StateRow->AddChildToHorizontalBox(MatchStateText)->SetVerticalAlignment(VAlign_Center);

		UVerticalBoxSlot* StateSlot = Column->AddChildToVerticalBox(StatePanel);
		StateSlot->SetHorizontalAlignment(HAlign_Left);
		StateSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 30.0f));
		EnterWidgets.Add(StatePanel);

		ResumeButton = AddMenuButton(Column, LOCTEXT("Resume", "REPRENDRE"), FName("ResumeButton"));
		SettingsButton = AddMenuButton(Column, LOCTEXT("Settings", "PARAMÈTRES"), FName("SettingsButton"), LOCTEXT("SettingsCaption", "GRAPHISMES  ·  AUDIO  ·  GAMEPLAY  ·  COMMANDES"));
		MenuButton = AddMenuButton(Column, LOCTEXT("MainMenu", "MENU PRINCIPAL"), FName("MenuButton"), LOCTEXT("MainMenuCaption", "QUITTE LE MATCH EN COURS"));

		ResumeButton->SetPressSound(EStrikeForceUISound::Cancel);
		MenuButton->SetPressSound(EStrikeForceUISound::Confirm);

		// input hints
		UHorizontalBox* Hints = WidgetTree->ConstructWidget<UHorizontalBox>();
		Hints->AddChildToHorizontalBox(MakeKeyCap(WidgetTree, LOCTEXT("KeyResume", "ÉCHAP  /  START"), 11.0f))->SetVerticalAlignment(VAlign_Center);
		UHorizontalBoxSlot* HintSlot = Hints->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("HintResume", "REPRENDRE"), EFont::Heading, 12.0f, TextMuted, 160));
		HintSlot->SetVerticalAlignment(VAlign_Center);
		HintSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));

		UVerticalBoxSlot* HintsSlot = Column->AddChildToVerticalBox(Hints);
		HintsSlot->SetPadding(FMargin(0.0f, 30.0f, 0.0f, 0.0f));
		EnterWidgets.Add(Hints);
	}

	if (ResumeButton)
	{
		ResumeButton->OnClicked.AddDynamic(this, &UShooterPauseMenuUI::HandleResumeClicked);
	}

	if (SettingsButton)
	{
		SettingsButton->OnClicked.AddDynamic(this, &UShooterPauseMenuUI::HandleSettingsClicked);
	}

	if (MenuButton)
	{
		MenuButton->OnClicked.AddDynamic(this, &UShooterPauseMenuUI::HandleMenuClicked);
	}
}

void UShooterPauseMenuUI::NativeConstruct()
{
	Super::NativeConstruct();

	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;
	const AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer());

	if (MatchStateText && GameState)
	{
		const uint8 AllyTeam = ShooterPC ? ShooterPC->GetPlayerTeamByte() : 0;
		const uint8 EnemyTeam = ShooterTeams::GetOpposingTeam(AllyTeam);

		MatchStateText->SetText(FText::Format(LOCTEXT("MatchState", "{0} {1}  –  {2} {3}   ·   {4} RESTANTES   ·   OBJECTIF {5}"),
			AShooterGameState::GetTeamName(AllyTeam), FText::AsNumber(GameState->GetTeamScore(AllyTeam)),
			FText::AsNumber(GameState->GetTeamScore(EnemyTeam)), AShooterGameState::GetTeamName(EnemyTeam),
			ShooterUIStyle::FormatTime(FMath::CeilToInt(GameState->GetRemainingMatchTime())), FText::AsNumber(GameState->GetTargetScore())));
	}
}

void UShooterPauseMenuUI::SetCanReturnToMenu(bool bCanReturnToMenu)
{
	if (MenuButton)
	{
		MenuButton->SetLabel(bCanReturnToMenu ? LOCTEXT("MainMenu", "MENU PRINCIPAL") : LOCTEXT("Quit", "QUITTER LE JEU"));
	}
}

FReply UShooterPauseMenuUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();

	// a held Escape repeats: it must not close the menu it just opened
	if (InKeyEvent.IsRepeat())
	{
		return FReply::Handled();
	}

	if (!IsSettingsOpen() && (Key == EKeys::Escape || Key == EKeys::P || Key == EKeys::Gamepad_Special_Right || Key == EKeys::Gamepad_FaceButton_Right))
	{
		Resume();
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterPauseMenuUI::Resume()
{
	if (AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer()))
	{
		ShooterPC->ClosePauseMenu();
	}
}

void UShooterPauseMenuUI::ReturnToMainMenu()
{
	// no second click while the level loads
	if (MenuButton)
	{
		MenuButton->SetIsEnabled(false);
	}

	if (AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(GetOwningPlayer()))
	{
		ShooterPC->RequestReturnToMainMenu();
	}
}

void UShooterPauseMenuUI::HandleResumeClicked()
{
	Resume();
}

void UShooterPauseMenuUI::HandleSettingsClicked()
{
	OpenSettings();
}

void UShooterPauseMenuUI::HandleMenuClicked()
{
	ReturnToMainMenu();
}

#undef LOCTEXT_NAMESPACE
