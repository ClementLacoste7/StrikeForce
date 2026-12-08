// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterClassSelectUI.h"
#include "ShooterProgression.h"
#include "ShooterUIStyle.h"
#include "ShooterUIButton.h"
#include "ShooterWeapon.h"
#include "ShooterCharacter.h"
#include "ShooterBalanceData.h"
#include "StrikeForceGameInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"

#define LOCTEXT_NAMESPACE "ShooterClassSelectUI"

namespace ShooterClassSelectLayout
{
	using namespace ShooterUIStyle;

	constexpr float CardWidth = 440.0f;

	/** Label and value on one line of a weapon block */
	UHorizontalBox* MakeStatLine(UWidgetTree* WidgetTree, const FText& Label, const FText& Value)
	{
		UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>();

		USizeBox* LabelBox = WidgetTree->ConstructWidget<USizeBox>();
		LabelBox->SetWidthOverride(176.0f);
		LabelBox->AddChild(MakeLabel(WidgetTree, Label, EFont::Heading, 12.0f, TextMuted, 120));
		Line->AddChildToHorizontalBox(LabelBox)->SetVerticalAlignment(VAlign_Center);

		UHorizontalBoxSlot* ValueSlot = Line->AddChildToHorizontalBox(MakeLabel(WidgetTree, Value, EFont::Heading, 14.0f, Text, 40));
		ValueSlot->SetVerticalAlignment(VAlign_Center);
		ValueSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		return Line;
	}

	/** BP_ShooterWeapon_SMG_C -> SMG */
	FString WeaponKey(const UClass* WeaponClass)
	{
		FString Key = WeaponClass ? WeaponClass->GetName() : FString();
		Key.RemoveFromStart(TEXT("BP_ShooterWeapon_"));
		Key.RemoveFromEnd(TEXT("_C"));
		return Key;
	}
}

void UShooterClassChoiceProxy::HandleClicked()
{
	if (UShooterClassSelectUI* Screen = Owner.Get())
	{
		if (OptionIndex == INDEX_NONE)
		{
			Screen->SelectClass(Index);
		}
		else
		{
			Screen->SelectPrimary(Index, OptionIndex);
		}
	}
}

void UShooterClassSelectUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	using namespace ShooterClassSelectLayout;

	SetIsFocusable(true);
	bInMatchMode = IsDeathScreen();

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	// backdrop: the menu (or the match) shows through, dimmed
	UBorder* Backdrop = MakePanel(WidgetTree, Background.CopyWithNewOpacity(bInMatchMode ? 0.62f : 0.55f), FMargin(0.0f));
	UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
	BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
	BackdropSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	UOverlaySlot* ColumnSlot = Root->AddChildToOverlay(Column);
	ColumnSlot->SetHorizontalAlignment(HAlign_Center);
	ColumnSlot->SetVerticalAlignment(VAlign_Center);

	//~ Title, and on the death screen who eliminated the player and the respawn countdown

	if (bInMatchMode)
	{
		DeathText = MakeLabel(WidgetTree, LOCTEXT("Eliminated", "ÉLIMINÉ"), EFont::Display, 34.0f, Enemy, 80, ETextJustify::Center);
		Column->AddChildToVerticalBox(DeathText)->SetHorizontalAlignment(HAlign_Center);

		RespawnText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 16.0f, Text, 120, ETextJustify::Center);
		UVerticalBoxSlot* RespawnSlot = Column->AddChildToVerticalBox(RespawnText);
		RespawnSlot->SetHorizontalAlignment(HAlign_Center);
		RespawnSlot->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 18.0f));
	}

	UVerticalBoxSlot* TitleSlot = Column->AddChildToVerticalBox(MakeLabel(WidgetTree, bInMatchMode ? LOCTEXT("ChangeClass", "CHANGER DE CLASSE") : LOCTEXT("ChooseClass", "CHOIX DE LA CLASSE"),
		EFont::Display, bInMatchMode ? 22.0f : 40.0f, Text, 80, ETextJustify::Center));
	TitleSlot->SetHorizontalAlignment(HAlign_Center);

	UVerticalBoxSlot* LineSlot = Column->AddChildToVerticalBox(MakeBar(WidgetTree, Accent, 64.0f, 3.0f));
	LineSlot->SetHorizontalAlignment(HAlign_Center);
	LineSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 8.0f));

	UVerticalBoxSlot* HintSlot = Column->AddChildToVerticalBox(MakeLabel(WidgetTree, bInMatchMode
		? LOCTEXT("HintMatch", "UNE ARME PRINCIPALE AU CHOIX ET UN PISTOLET  ·  LA CLASSE CHOISIE S'APPLIQUE À LA RÉAPPARITION")
		: LOCTEXT("HintMenu", "UNE ARME PRINCIPALE AU CHOIX ET UN PISTOLET  ·  MODIFIABLE À CHAQUE MORT"), EFont::Heading, 12.0f, TextMuted, 160, ETextJustify::Center));
	HintSlot->SetHorizontalAlignment(HAlign_Center);
	HintSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 22.0f));

	//~ The cards

	UHorizontalBox* Cards = WidgetTree->ConstructWidget<UHorizontalBox>();
	Column->AddChildToVerticalBox(Cards)->SetHorizontalAlignment(HAlign_Center);

	const TArray<FShooterClassInfo>& Classes = UShooterBalanceData::Get()->Classes;

	for (int32 Index = 0; Index < Classes.Num(); ++Index)
	{
		UHorizontalBoxSlot* CardSlot = Cards->AddChildToHorizontalBox(BuildClassCard(Classes[Index], Index));
		CardSlot->SetPadding(FMargin(Index > 0 ? 18.0f : 0.0f, 0.0f, 0.0f, 0.0f));
		CardSlot->SetVerticalAlignment(VAlign_Top);
	}

	//~ Bottom: selected class, buttons

	SelectedText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 14.0f, Accent, 140, ETextJustify::Center);
	UVerticalBoxSlot* SelectedSlot = Column->AddChildToVerticalBox(SelectedText);
	SelectedSlot->SetHorizontalAlignment(HAlign_Center);
	SelectedSlot->SetPadding(FMargin(0.0f, 22.0f, 0.0f, 14.0f));

	UHorizontalBox* Buttons = WidgetTree->ConstructWidget<UHorizontalBox>();
	Column->AddChildToVerticalBox(Buttons)->SetHorizontalAlignment(HAlign_Center);

	if (!bInMatchMode)
	{
		BackButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("ClassBackButton"));
		BackButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Back", "RETOUR"), FText::GetEmpty(), nullptr, 220.0f, 56.0f);
		BackButton->SetPressSound(EStrikeForceUISound::Cancel);
		Buttons->AddChildToHorizontalBox(BackButton)->SetPadding(FMargin(0.0f, 0.0f, 18.0f, 0.0f));
		BackButton->OnClicked.AddDynamic(this, &UShooterClassSelectUI::HandleBackClicked);
	}

	ConfirmButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("ClassConfirmButton"));
	ConfirmButton->Setup(EShooterUIButtonStyle::Primary, bInMatchMode ? LOCTEXT("Confirm", "CONFIRMER") : LOCTEXT("Launch", "LANCER LA PARTIE"), FText::GetEmpty(), nullptr, 320.0f, 56.0f);
	Buttons->AddChildToHorizontalBox(ConfirmButton);
	ConfirmButton->OnClicked.AddDynamic(this, &UShooterClassSelectUI::HandleConfirmClicked);

	Refresh();
}

UWidget* UShooterClassSelectUI::BuildClassCard(const FShooterClassInfo& Info, int32 Index)
{
	using namespace ShooterUIStyle;
	using namespace ShooterClassSelectLayout;

	// frame: orange when the class is selected
	UBorder* Frame = MakePanel(WidgetTree, Steel.CopyWithNewOpacity(0.25f), FMargin(2.0f));
	UVerticalBox* Card = WidgetTree->ConstructWidget<UVerticalBox>();
	Frame->SetContent(Card);

	UShooterUIButton* Button = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName(*FString::Printf(TEXT("ClassCard_%d"), Index)));
	Button->Setup(EShooterUIButtonStyle::Card, Info.DisplayName, Info.Description, nullptr, CardWidth - 4.0f, 84.0f);
	Card->AddChildToVerticalBox(Button);

	UShooterClassChoiceProxy* Proxy = NewObject<UShooterClassChoiceProxy>(this);
	Proxy->Owner = this;
	Proxy->Index = Index;
	ChoiceProxies.Add(Proxy);
	Button->OnClicked.AddDynamic(Proxy, &UShooterClassChoiceProxy::HandleClicked);

	UBorder* Body = MakePanel(WidgetTree, Surface.CopyWithNewOpacity(0.92f), FMargin(18.0f, 14.0f));
	USizeBox* BodyBox = WidgetTree->ConstructWidget<USizeBox>();
	BodyBox->SetWidthOverride(CardWidth - 4.0f);
	BodyBox->AddChild(Body);
	Card->AddChildToVerticalBox(BodyBox);

	UVerticalBox* Content = WidgetTree->ConstructWidget<UVerticalBox>();
	Body->SetContent(Content);

	// Lot 17: the primary weapons the class allows, one at a time (the choice is kept in the profile)
	const TArray<TSoftClassPtr<AShooterWeapon>> Options = UShooterBalanceData::GetPrimaryOptions(Info);
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const int32 Chosen = GameInstance ? GameInstance->GetSelectedPrimaryIndex(Info.Id) : 0;

	if (Options.Num() > 1)
	{
		UHorizontalBox* Choices = WidgetTree->ConstructWidget<UHorizontalBox>();
		UVerticalBoxSlot* ChoicesSlot = Content->AddChildToVerticalBox(Choices);
		ChoicesSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));

		for (int32 Option = 0; Option < Options.Num(); ++Option)
		{
			const UClass* OptionClass = Options[Option].LoadSynchronous();
			const AShooterWeapon* OptionWeapon = OptionClass ? OptionClass->GetDefaultObject<AShooterWeapon>() : nullptr;

			UShooterUIButton* Choice = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName(*FString::Printf(TEXT("WeaponOption_%d_%d"), Index, Option)));
			// Lot 21: a weapon the level of the player has not unlocked says so and cannot be chosen
			const UShooterProgression* Progression = UShooterProgression::Get(this);
			const FName WeaponKey = UShooterProgression::GetWeaponKey(Options[Option]);
			const bool bLocked = Progression && !Progression->IsUnlocked(WeaponKey);
			const FText OptionName = OptionWeapon ? OptionWeapon->GetWeaponName() : FText::FromString(Options[Option].GetAssetName());

			Choice->Setup(EShooterUIButtonStyle::Card, bLocked ? FText::Format(LOCTEXT("LockedWeapon", "{0}  ·  NIVEAU {1}"), OptionName, FText::AsNumber(UShooterProgression::GetUnlockLevel(WeaponKey))) : OptionName,
				FText::GetEmpty(), nullptr, (CardWidth - 40.0f - 10.0f * (Options.Num() - 1)) / Options.Num(), 40.0f);
			Choice->SetIsEnabled(!bLocked);
			UHorizontalBoxSlot* ChoiceSlot = Choices->AddChildToHorizontalBox(Choice);
			ChoiceSlot->SetPadding(FMargin(Option > 0 ? 10.0f : 0.0f, 0.0f, 0.0f, 0.0f));

			UShooterClassChoiceProxy* OptionProxy = NewObject<UShooterClassChoiceProxy>(this);
			OptionProxy->Owner = this;
			OptionProxy->Index = Index;
			OptionProxy->OptionIndex = Option;
			ChoiceProxies.Add(OptionProxy);
			Choice->OnClicked.AddDynamic(OptionProxy, &UShooterClassChoiceProxy::HandleClicked);

			OptionButtons.Add(Choice);
			OptionKeys.Add(FIntPoint(Index, Option));
		}
	}

	UVerticalBox* PrimaryHolder = WidgetTree->ConstructWidget<UVerticalBox>();
	Content->AddChildToVerticalBox(PrimaryHolder);
	PrimaryHolder->AddChildToVerticalBox(BuildWeaponBlock(Options.IsValidIndex(Chosen) ? Options[Chosen] : Info.PrimaryWeapon, true));
	PrimaryHolders.SetNum(FMath::Max(PrimaryHolders.Num(), Index + 1));
	PrimaryHolders[Index] = PrimaryHolder;
	ShownPrimary.SetNum(FMath::Max(ShownPrimary.Num(), Index + 1));
	ShownPrimary[Index] = Chosen;

	// Lot 21: attachments of the primary weapon: the ones the level gives are mounted, the others say their level
	if (const UShooterProgression* Progression = UShooterProgression::Get(this))
	{
		FString Line;

		for (const FShooterUnlock& Unlock : UShooterProgression::GetUnlocks())
		{
			if (Unlock.bWeapon)
			{
				continue;
			}

			Line += Line.IsEmpty() ? TEXT("") : TEXT("  ·  ");
			Line += Progression->IsUnlocked(Unlock.Id) ? Unlock.Name.ToString() : FString::Printf(TEXT("%s (NIVEAU %d)"), *Unlock.Name.ToString(), Unlock.Level);
		}

		UVerticalBoxSlot* AttachmentSlot = Content->AddChildToVerticalBox(MakeLabel(WidgetTree, FText::FromString(TEXT("ACCESSOIRES  ") + Line), EFont::Heading, 9.5f, TextMuted, 120));
		AttachmentSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 0.0f));
	}

	UVerticalBoxSlot* SeparatorSlot = Content->AddChildToVerticalBox(MakeSeparator(WidgetTree, false, 0.0f));
	SeparatorSlot->SetPadding(FMargin(0.0f, 12.0f, 0.0f, 12.0f));

	Content->AddChildToVerticalBox(BuildWeaponBlock(Info.SecondaryWeapon, false));

	ClassButtons.Add(Button);
	ClassFrames.Add(Frame);
	return Frame;
}

UWidget* UShooterClassSelectUI::BuildWeaponBlock(const TSoftClassPtr<AShooterWeapon>& WeaponClassPtr, bool bPrimary)
{
	using namespace ShooterUIStyle;
	using namespace ShooterClassSelectLayout;

	UVerticalBox* Block = WidgetTree->ConstructWidget<UVerticalBox>();
	Block->AddChildToVerticalBox(MakeLabel(WidgetTree, bPrimary ? LOCTEXT("Primary", "ARME PRINCIPALE  ·  1") : LOCTEXT("Secondary", "ARME SECONDAIRE  ·  2"), EFont::Heading, 11.0f, Accent, 200));

	const UClass* WeaponClass = WeaponClassPtr.LoadSynchronous();
	const AShooterWeapon* Weapon = WeaponClass ? WeaponClass->GetDefaultObject<AShooterWeapon>() : nullptr;

	if (!Weapon)
	{
		Block->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("NoWeapon", "AUCUNE"), EFont::Heading, 18.0f, TextMuted, 40));
		return Block;
	}

	// silhouette and name (the real data of the weapon and of the balance data asset, nothing invented)
	UHorizontalBox* Identity = WidgetTree->ConstructWidget<UHorizontalBox>();
	UVerticalBoxSlot* IdentitySlot = Block->AddChildToVerticalBox(Identity);
	IdentitySlot->SetPadding(FMargin(0.0f, 6.0f, 0.0f, 8.0f));

	UTexture2D* Silhouette = GetTexture(TEXT("Weapons"), *FString::Printf(TEXT("T_UI_Weapon_%s"), *WeaponKey(WeaponClass)));
	const FVector2D IconSize = bPrimary ? FVector2D(176.0f, 66.0f) : FVector2D(110.0f, 42.0f);

	USizeBox* IconBox = WidgetTree->ConstructWidget<USizeBox>();
	IconBox->SetWidthOverride(bPrimary ? 190.0f : 124.0f);
	IconBox->SetHeightOverride(IconSize.Y);
	if (Silhouette)
	{
		IconBox->AddChild(MakeImage(WidgetTree, Silhouette, IconSize, Text.CopyWithNewOpacity(0.92f)));
	}
	Identity->AddChildToHorizontalBox(IconBox)->SetVerticalAlignment(VAlign_Center);

	UHorizontalBoxSlot* NameSlot = Identity->AddChildToHorizontalBox(MakeLabel(WidgetTree, Weapon->GetWeaponName(), EFont::Display, bPrimary ? 22.0f : 18.0f, Text, 40));
	NameSlot->SetVerticalAlignment(VAlign_Center);
	NameSlot->SetPadding(FMargin(12.0f, 0.0f, 0.0f, 0.0f));

	float Speed = 0.0f;
	const FShooterShotDamage Damage = AShooterWeapon::GetClassShotDamage(WeaponClass, &Speed);
	const float MaxHP = UShooterBalanceData::Get()->CombatantMaxHP;
	const int32 BodyShots = Damage.Body > 0.0f ? FMath::CeilToInt(MaxHP / Damage.Body) : 0;
	const int32 HeadShots = Damage.Head > 0.0f ? FMath::CeilToInt(MaxHP / Damage.Head) : 0;

	auto AddStat = [this, Block](const FText& Label, const FText& Value)
	{
		UVerticalBoxSlot* StatSlot = Block->AddChildToVerticalBox(MakeStatLine(WidgetTree, Label, Value));
		StatSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 4.0f));
	};

	AddStat(LOCTEXT("Damage", "DÉGÂTS"), FText::Format(LOCTEXT("DamageValue", "{0} CORPS  ·  {1} TÊTE"), FText::AsNumber(FMath::RoundToInt(Damage.Body)), FText::AsNumber(FMath::RoundToInt(Damage.Head))));
	AddStat(LOCTEXT("ShotsToKill", "POUR ÉLIMINER"), FText::Format(LOCTEXT("ShotsValue", "{0} AU CORPS  ·  {1} À LA TÊTE"), FText::AsNumber(BodyShots), FText::AsNumber(HeadShots)));

	if (bPrimary)
	{
		AddStat(LOCTEXT("Rate", "CADENCE"), FText::Format(LOCTEXT("RateValue", "{0} COUPS/MIN  ·  {1}"), FText::AsNumber(FMath::RoundToInt(Weapon->GetRoundsPerMinute())),
			Weapon->IsFullAuto() ? LOCTEXT("Auto", "AUTO") : LOCTEXT("Semi", "COUP PAR COUP")));
		AddStat(LOCTEXT("Magazine", "CHARGEUR"), FText::AsNumber(Weapon->GetMagazineSize()));

		const FShooterWeaponBalance* Balance = UShooterBalanceData::Get()->FindWeapon(WeaponClass);
		if (Balance && !Balance->RangeLabel.IsEmpty())
		{
			AddStat(LOCTEXT("Range", "PORTÉE"), Balance->RangeLabel);
		}
	}

	return Block;
}

void UShooterClassSelectUI::Refresh()
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const FName Selected = GameInstance ? GameInstance->GetSelectedClassId() : NAME_None;
	const TArray<FShooterClassInfo>& Classes = UShooterBalanceData::Get()->Classes;

	for (int32 Index = 0; Index < ClassButtons.Num() && Index < Classes.Num(); ++Index)
	{
		const bool bSelected = Classes[Index].Id == Selected;
		ClassButtons[Index]->SetSelected(bSelected);
		ClassFrames[Index]->SetBrushColor(bSelected ? ShooterUIStyle::Accent : ShooterUIStyle::Steel.CopyWithNewOpacity(0.25f));

		// Lot 17: the weapon chosen in this class
		const int32 Chosen = GameInstance ? GameInstance->GetSelectedPrimaryIndex(Classes[Index].Id) : 0;
		const TArray<TSoftClassPtr<AShooterWeapon>> Options = UShooterBalanceData::GetPrimaryOptions(Classes[Index]);

		if (PrimaryHolders.IsValidIndex(Index) && PrimaryHolders[Index] && ShownPrimary.IsValidIndex(Index) && ShownPrimary[Index] != Chosen && Options.IsValidIndex(Chosen))
		{
			PrimaryHolders[Index]->ClearChildren();
			PrimaryHolders[Index]->AddChildToVerticalBox(BuildWeaponBlock(Options[Chosen], true));
			ShownPrimary[Index] = Chosen;
		}

		if (bSelected && SelectedText)
		{
			const UClass* PrimaryClass = Options.IsValidIndex(Chosen) ? Options[Chosen].LoadSynchronous() : nullptr;
			const AShooterWeapon* Primary = PrimaryClass ? PrimaryClass->GetDefaultObject<AShooterWeapon>() : nullptr;
			SelectedText->SetText(FText::Format(bInMatchMode ? LOCTEXT("NextClassWeapon", "CLASSE À LA RÉAPPARITION : {0}  ·  {1}") : LOCTEXT("ChosenClassWeapon", "CLASSE CHOISIE : {0}  ·  {1}"),
				Classes[Index].DisplayName, Primary ? Primary->GetWeaponName() : FText::GetEmpty()));
		}
	}

	for (int32 Button = 0; Button < OptionButtons.Num() && Button < OptionKeys.Num(); ++Button)
	{
		const FIntPoint Key = OptionKeys[Button];
		if (Classes.IsValidIndex(Key.X))
		{
			OptionButtons[Button]->SetSelected(GameInstance && GameInstance->GetSelectedPrimaryIndex(Classes[Key.X].Id) == Key.Y);
		}
	}
}

void UShooterClassSelectUI::SelectClass(int32 ClassIndex)
{
	const TArray<FShooterClassInfo>& Classes = UShooterBalanceData::Get()->Classes;

	if (!Classes.IsValidIndex(ClassIndex))
	{
		return;
	}

	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		GameInstance->SetSelectedClass(Classes[ClassIndex].Id);
	}

	Refresh();
}

void UShooterClassSelectUI::SelectPrimary(int32 ClassIndex, int32 OptionIndex)
{
	const TArray<FShooterClassInfo>& Classes = UShooterBalanceData::Get()->Classes;

	if (!Classes.IsValidIndex(ClassIndex))
	{
		return;
	}

	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		GameInstance->SetSelectedPrimaryIndex(Classes[ClassIndex].Id, OptionIndex);
		GameInstance->SetSelectedClass(Classes[ClassIndex].Id);
	}

	Refresh();
}

FName UShooterClassSelectUI::GetSelectedClassId() const
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	return GameInstance ? GameInstance->GetSelectedClassId() : NAME_None;
}

void UShooterClassSelectUI::SetDeathInfo(const FText& KillerName, bool bHeadshot)
{
	if (!DeathText)
	{
		return;
	}

	if (KillerName.IsEmpty())
	{
		DeathText->SetText(bHeadshot ? LOCTEXT("EliminatedPlainHead", "ÉLIMINÉ  ·  HEADSHOT") : LOCTEXT("EliminatedPlain", "ÉLIMINÉ"));
	}
	else
	{
		DeathText->SetText(FText::Format(bHeadshot ? LOCTEXT("EliminatedByHead", "ÉLIMINÉ PAR {0}  ·  HEADSHOT") : LOCTEXT("EliminatedBy", "ÉLIMINÉ PAR {0}"), KillerName));
	}
}

void UShooterClassSelectUI::FocusDefault()
{
	if (ConfirmButton)
	{
		ConfirmButton->FocusButton();
	}
}

void UShooterClassSelectUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	// death screen: the time before the respawn, from the dead character
	if (RespawnText)
	{
		const APlayerController* PC = GetOwningPlayer();
		const AShooterCharacter* Dead = PC ? Cast<AShooterCharacter>(PC->GetPawn()) : nullptr;
		const float TimeLeft = Dead ? Dead->GetRespawnTimeLeft() : 0.0f;

		RespawnText->SetText(TimeLeft > 0.05f
			? FText::Format(LOCTEXT("RespawnIn", "RÉAPPARITION DANS {0} S"), FText::AsNumber(FMath::CeilToInt(TimeLeft)))
			: LOCTEXT("Respawning", "RÉAPPARITION..."));
	}
}

FReply UShooterClassSelectUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (!InKeyEvent.IsRepeat() && (InKeyEvent.GetKey() == EKeys::Escape || InKeyEvent.GetKey() == EKeys::Gamepad_FaceButton_Right))
	{
		HandleBackClicked();
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterClassSelectUI::HandleConfirmClicked()
{
	OnConfirmed.Broadcast();
}

void UShooterClassSelectUI::HandleBackClicked()
{
	OnBack.Broadcast();
}

#undef LOCTEXT_NAMESPACE
