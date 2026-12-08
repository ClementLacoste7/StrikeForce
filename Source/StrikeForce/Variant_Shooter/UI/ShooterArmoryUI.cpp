// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterArmoryUI.h"
#include "ShooterWeaponPreview.h"
#include "ShooterWeapon.h"
#include "ShooterBalanceData.h"
#include "ShooterProgression.h"
#include "ShooterUIStyle.h"
#include "ShooterUIButton.h"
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
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

#define LOCTEXT_NAMESPACE "ShooterArmoryUI"

namespace ShooterArmoryLayout
{
	/** The picture of the stage, at the aspect ratio of its render target (1100 x 560) */
	constexpr float PreviewWidth = 960.0f;
	constexpr float PreviewHeight = 489.0f;
	constexpr float AttachmentWidth = 400.0f;
}

void UShooterArmoryUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	using namespace ShooterUIStyle;
	using namespace ShooterArmoryLayout;
	SetIsFocusable(true);

	UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = Root;

	UBorder* Backdrop = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.82f), FMargin(0.0f));
	UOverlaySlot* BackdropSlot = Root->AddChildToOverlay(Backdrop);
	BackdropSlot->SetHorizontalAlignment(HAlign_Fill);
	BackdropSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>();
	USizeBox* PageBox = WidgetTree->ConstructWidget<USizeBox>();
	PageBox->SetWidthOverride(PreviewWidth + 4.0f);
	PageBox->AddChild(Page);
	UOverlaySlot* PageSlot = Root->AddChildToOverlay(PageBox);
	PageSlot->SetHorizontalAlignment(HAlign_Center);
	PageSlot->SetVerticalAlignment(VAlign_Center);

	//~ title, and the place of the weapon in the list
	UHorizontalBox* Header = WidgetTree->ConstructWidget<UHorizontalBox>();
	UHorizontalBoxSlot* TitleSlot = Header->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("Title", "ARMURERIE"), EFont::Display, 38.0f, Text, 80));
	TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	TitleSlot->SetVerticalAlignment(VAlign_Bottom);
	CounterText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 14.0f, TextMuted, 160, ETextJustify::Right);
	Header->AddChildToHorizontalBox(CounterText)->SetVerticalAlignment(VAlign_Bottom);
	Page->AddChildToVerticalBox(Header);

	UVerticalBoxSlot* BarSlot = Page->AddChildToVerticalBox(MakeBar(WidgetTree, Accent, 64.0f, 3.0f));
	BarSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 16.0f));
	BarSlot->SetHorizontalAlignment(HAlign_Left);

	//~ the weapon, on its stage
	UBorder* Frame = MakePanel(WidgetTree, Steel.CopyWithNewOpacity(0.25f), FMargin(2.0f));
	USizeBox* PreviewBox = WidgetTree->ConstructWidget<USizeBox>();
	PreviewBox->SetWidthOverride(PreviewWidth);
	PreviewBox->SetHeightOverride(PreviewHeight);
	PreviewImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), FName("ArmoryPreviewImage"));
	PreviewBox->AddChild(PreviewImage);
	Frame->SetContent(PreviewBox);
	Page->AddChildToVerticalBox(Frame);

	//~ its card on the left, its attachments on the right
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	Page->AddChildToVerticalBox(Row)->SetPadding(FMargin(0.0f, 18.0f, 0.0f, 18.0f));

	UVerticalBox* Card = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* CardSlot = Row->AddChildToHorizontalBox(Card);
	CardSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	ClassText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, Accent, 240);
	Card->AddChildToVerticalBox(ClassText);
	NameText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 30.0f, Text, 60);
	Card->AddChildToVerticalBox(NameText)->SetPadding(FMargin(0.0f, 2.0f, 0.0f, 10.0f));
	StatLines = WidgetTree->ConstructWidget<UVerticalBox>();
	Card->AddChildToVerticalBox(StatLines);

	UVerticalBox* Attachments = WidgetTree->ConstructWidget<UVerticalBox>();
	Row->AddChildToHorizontalBox(Attachments);
	Attachments->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Attachments", "ACCESSOIRES"), EFont::Heading, 12.0f, Accent, 240))->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));

	auto AddAttachment = [this, Attachments](FName Name)
	{
		UShooterUIButton* Button = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), Name);
		Button->Setup(EShooterUIButtonStyle::Card, FText::GetEmpty(), FText::GetEmpty(), nullptr, AttachmentWidth, 54.0f);
		Attachments->AddChildToVerticalBox(Button)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));
		return Button;
	};

	GripButton = AddAttachment(FName("ArmoryGripButton"));
	GripButton->OnClicked.AddDynamic(this, &UShooterArmoryUI::HandleGrip);
	SuppressorButton = AddAttachment(FName("ArmorySuppressorButton"));
	SuppressorButton->OnClicked.AddDynamic(this, &UShooterArmoryUI::HandleSuppressor);
	SightButton = AddAttachment(FName("ArmorySightButton"));
	SightButton->OnClicked.AddDynamic(this, &UShooterArmoryUI::HandleSight);

	//~ browse, and back
	UHorizontalBox* Buttons = WidgetTree->ConstructWidget<UHorizontalBox>();
	Page->AddChildToVerticalBox(Buttons);

	UShooterUIButton* Prev = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("ArmoryPrevButton"));
	Prev->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Prev", "PRÉCÉDENTE"), FText::GetEmpty(), nullptr, 210.0f, 52.0f);
	Prev->OnClicked.AddDynamic(this, &UShooterArmoryUI::HandlePrev);
	Buttons->AddChildToHorizontalBox(Prev)->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));

	NextButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("ArmoryNextButton"));
	NextButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Next", "SUIVANTE"), FText::GetEmpty(), nullptr, 210.0f, 52.0f);
	NextButton->OnClicked.AddDynamic(this, &UShooterArmoryUI::HandleNext);
	Buttons->AddChildToHorizontalBox(NextButton);

	// the room between the browse buttons and RETOUR; the reminder has its own line under them
	USizeBox* Spacer = WidgetTree->ConstructWidget<USizeBox>();
	Buttons->AddChildToHorizontalBox(Spacer)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	UShooterUIButton* Back = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("ArmoryBackButton"));
	Back->Setup(EShooterUIButtonStyle::Primary, LOCTEXT("Back", "RETOUR"), FText::GetEmpty(), nullptr, 220.0f, 52.0f);
	Back->SetPressSound(EStrikeForceUISound::Cancel);
	Back->OnClicked.AddDynamic(this, &UShooterArmoryUI::HandleBack);
	Buttons->AddChildToHorizontalBox(Back);

	UVerticalBoxSlot* HintSlot = Page->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Hint", "LES ACCESSOIRES MONTÉS SERVENT DÈS LA PROCHAINE PARTIE"), EFont::Heading, 10.5f, TextMuted, 160));
	HintSlot->SetPadding(FMargin(0.0f, 12.0f, 0.0f, 0.0f));
}

void UShooterArmoryUI::BuildWeaponList()
{
	Weapons.Reset();
	const UShooterBalanceData* Balance = UShooterBalanceData::Get();

	auto AddWeapon = [this](const TSoftClassPtr<AShooterWeapon>& Soft, const FText& ClassName, bool bPrimary)
	{
		UClass* Class = Soft.LoadSynchronous();
		const FName Key = UShooterProgression::GetWeaponKey(Class);

		if (Class && !Weapons.ContainsByPredicate([Key](const FEntry& Entry) { return Entry.Key == Key; }))
		{
			FEntry& Entry = Weapons.AddDefaulted_GetRef();
			Entry.Class = Class;
			Entry.Key = Key;
			Entry.ClassName = ClassName;
			Entry.bPrimary = bPrimary;
		}
	};

	// the primary weapons of each class, in the order of the classes, then the sidearms
	for (const FShooterClassInfo& Info : Balance->Classes)
	{
		for (const TSoftClassPtr<AShooterWeapon>& Option : UShooterBalanceData::GetPrimaryOptions(Info))
		{
			AddWeapon(Option, Info.DisplayName, true);
		}
	}

	for (const FShooterClassInfo& Info : Balance->Classes)
	{
		AddWeapon(Info.SecondaryWeapon, LOCTEXT("Sidearm", "ARME SECONDAIRE"), false);
	}
}

void UShooterArmoryUI::Open()
{
	BuildWeaponList();
	Index = FMath::Clamp(Index, 0, FMath::Max(Weapons.Num() - 1, 0));

	Preview = AShooterWeaponPreview::GetOrSpawn(GetWorld());
	if (AShooterWeaponPreview* Stage = Preview.Get())
	{
		Stage->SetCapturing(true);
		if (PreviewImage && Stage->GetRenderTarget())
		{
			PreviewImage->SetBrushResourceObject(Stage->GetRenderTarget());
		}
	}

	Refresh();
}

void UShooterArmoryUI::Close()
{
	if (AShooterWeaponPreview* Stage = Preview.Get())
	{
		Stage->SetCapturing(false);
	}
}

void UShooterArmoryUI::RefreshAttachment(UShooterUIButton* Button, FName Attachment, const FText& Effect)
{
	if (!Button || !Weapons.IsValidIndex(Index))
	{
		return;
	}

	const FEntry& Entry = Weapons[Index];
	const UShooterProgression* Progression = UShooterProgression::Get(this);
	const AShooterWeapon* Weapon = Entry.Class->GetDefaultObject<AShooterWeapon>();
	FText Name;

	for (const FShooterUnlock& Unlock : UShooterProgression::GetUnlocks())
	{
		if (Unlock.Id == Attachment)
		{
			Name = Unlock.Name;
		}
	}

	Button->SetLabel(Name);

	// a sidearm takes none; a weapon that has its own scope keeps it. Lot 24: no grip under the pump of a shotgun
	const bool bPumpHand = Attachment == UShooterProgression::Grip && !Weapon->AcceptsGrip();
	const bool bFits = Entry.bPrimary && !(Attachment == UShooterProgression::Sight && Weapon->HasOwnSight()) && !bPumpHand;
	const bool bUnlocked = Progression && Progression->IsUnlocked(Attachment);
	const bool bMounted = bFits && Progression && Progression->IsAttachmentMounted(Entry.Key, Attachment);

	Button->SetIsEnabled(bFits && bUnlocked);
	Button->SetSelected(bMounted);

	if (!bFits)
	{
		// its own optic stays: the scope of a marksman rifle, or the sight the model of the weapon carries
		Button->SetCaption(!Entry.bPrimary ? LOCTEXT("NoFit", "ARME PRINCIPALE SEULEMENT")
			: bPumpHand ? LOCTEXT("PumpHand", "MAIN SUR LA POMPE")
			: (Weapon->HasScopeOverlay() ? LOCTEXT("OwnScope", "LUNETTE D'ORIGINE") : LOCTEXT("OwnSight", "VISEUR D'ORIGINE")));
	}
	else if (!bUnlocked)
	{
		Button->SetCaption(FText::Format(LOCTEXT("Locked", "NIVEAU {0}"), FText::AsNumber(UShooterProgression::GetUnlockLevel(Attachment))));
	}
	else
	{
		Button->SetCaption(bMounted ? FText::Format(LOCTEXT("Mounted", "MONTÉ  ·  {0}"), Effect) : LOCTEXT("Removed", "RETIRÉ"));
	}
}

void UShooterArmoryUI::Refresh()
{
	if (!Weapons.IsValidIndex(Index))
	{
		return;
	}

	using namespace ShooterUIStyle;
	const FEntry& Entry = Weapons[Index];
	const AShooterWeapon* Weapon = Entry.Class->GetDefaultObject<AShooterWeapon>();
	const UShooterProgression* Progression = UShooterProgression::Get(this);
	const bool bLocked = Progression && !Progression->IsUnlocked(Entry.Key);

	NameText->SetText(Weapon->GetWeaponName());
	ClassText->SetText(bLocked ? FText::Format(LOCTEXT("ClassLocked", "{0}  ·  NIVEAU {1}"), Entry.ClassName, FText::AsNumber(UShooterProgression::GetUnlockLevel(Entry.Key))) : Entry.ClassName);
	CounterText->SetText(FText::Format(LOCTEXT("Counter", "{0} / {1}"), FText::AsNumber(Index + 1), FText::AsNumber(Weapons.Num())));

	// the real numbers of the weapon, as on the class screen
	StatLines->ClearChildren();

	auto AddStat = [this](const FText& Label, const FText& Value)
	{
		UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
		USizeBox* LabelBox = WidgetTree->ConstructWidget<USizeBox>();
		LabelBox->SetWidthOverride(170.0f);
		LabelBox->AddChild(MakeLabel(WidgetTree, Label, EFont::Heading, 12.0f, TextMuted, 120));
		Line->AddChildToHorizontalBox(LabelBox)->SetVerticalAlignment(VAlign_Center);
		Line->AddChildToHorizontalBox(MakeLabel(WidgetTree, Value, EFont::Heading, 14.0f, Text, 40))->SetVerticalAlignment(VAlign_Center);
		StatLines->AddChildToVerticalBox(Line)->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 5.0f));
	};

	const FShooterShotDamage Damage = AShooterWeapon::GetClassShotDamage(Entry.Class);
	AddStat(LOCTEXT("Damage", "DÉGÂTS"), FText::Format(LOCTEXT("DamageValue", "{0} CORPS  ·  {1} TÊTE"), FText::AsNumber(FMath::RoundToInt(Damage.Body)), FText::AsNumber(FMath::RoundToInt(Damage.Head))));
	AddStat(LOCTEXT("Rate", "CADENCE"), FText::Format(LOCTEXT("RateValue", "{0} COUPS/MIN  ·  {1}"), FText::AsNumber(FMath::RoundToInt(Weapon->GetRoundsPerMinute())),
		Weapon->IsFullAuto() ? LOCTEXT("Auto", "AUTO") : LOCTEXT("Semi", "COUP PAR COUP")));
	AddStat(LOCTEXT("Magazine", "CHARGEUR"), FText::AsNumber(Weapon->GetMagazineSize()));

	const FShooterWeaponBalance* WeaponBalance = UShooterBalanceData::Get()->FindWeapon(Entry.Class);
	if (WeaponBalance && !WeaponBalance->RangeLabel.IsEmpty())
	{
		AddStat(LOCTEXT("Range", "PORTÉE"), WeaponBalance->RangeLabel);
	}

	RefreshAttachment(GripButton, UShooterProgression::Grip, LOCTEXT("GripEffect", "RECUL RÉDUIT"));
	RefreshAttachment(SuppressorButton, UShooterProgression::Suppressor, LOCTEXT("SuppressorEffect", "TIR DISCRET"));
	RefreshAttachment(SightButton, UShooterProgression::Sight, LOCTEXT("SightEffect", "VISÉE RAPIDE"));

	if (AShooterWeaponPreview* Stage = Preview.Get())
	{
		const bool bGrip = Entry.bPrimary && Progression && Progression->IsAttachmentMounted(Entry.Key, UShooterProgression::Grip);
		const bool bSuppressor = Entry.bPrimary && Progression && Progression->IsAttachmentMounted(Entry.Key, UShooterProgression::Suppressor);
		const bool bSight = Entry.bPrimary && Progression && Progression->IsAttachmentMounted(Entry.Key, UShooterProgression::Sight);
		Stage->ShowWeapon(Entry.Class, bGrip, bSuppressor, bSight);
	}
}

void UShooterArmoryUI::Browse(int32 Direction)
{
	if (Weapons.Num() > 0)
	{
		Index = (Index + Direction + Weapons.Num()) % Weapons.Num();
		Refresh();
	}
}

bool UShooterArmoryUI::ToggleAttachment(FName Attachment)
{
	UShooterProgression* Progression = UShooterProgression::Get(this);

	if (!Progression || !Weapons.IsValidIndex(Index) || !Weapons[Index].bPrimary)
	{
		return false;
	}

	const FName Key = Weapons[Index].Key;
	const bool bMount = !Progression->IsAttachmentMounted(Key, Attachment);
	const bool bDone = Progression->SetAttachmentMounted(Key, Attachment, bMount);

	// locked on its rail, or taken off
	if (bDone)
	{
		const TCHAR* Path = bMount ? TEXT("/Game/Audio/UI/Waves/SW_SF_Armory_Equip.SW_SF_Armory_Equip") : TEXT("/Game/Audio/UI/Waves/SW_SF_Armory_Remove.SW_SF_Armory_Remove");

		if (USoundBase* Sound = LoadObject<USoundBase>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			UGameplayStatics::PlaySound2D(this, Sound, 0.8f);
		}
	}

	Refresh();
	return bDone;
}

FName UShooterArmoryUI::GetShownWeapon() const
{
	return Weapons.IsValidIndex(Index) ? Weapons[Index].Key : NAME_None;
}

FString UShooterArmoryUI::DescribePreview() const
{
	const AShooterWeaponPreview* Stage = Preview.Get();
	return Stage ? Stage->DescribeShown() : FString();
}

void UShooterArmoryUI::FocusDefault()
{
	if (NextButton)
	{
		NextButton->FocusButton();
	}
}

FReply UShooterArmoryUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();

	if (!InKeyEvent.IsRepeat())
	{
		if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
		{
			HandleBack();
			return FReply::Handled();
		}
		if (Key == EKeys::Gamepad_LeftShoulder || Key == EKeys::Q)
		{
			Browse(-1);
			return FReply::Handled();
		}
		if (Key == EKeys::Gamepad_RightShoulder || Key == EKeys::E)
		{
			Browse(1);
			return FReply::Handled();
		}
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterArmoryUI::HandlePrev()
{
	Browse(-1);
}

void UShooterArmoryUI::HandleNext()
{
	Browse(1);
}

void UShooterArmoryUI::HandleBack()
{
	Close();
	OnClosed.Broadcast();
}

void UShooterArmoryUI::HandleGrip()
{
	ToggleAttachment(UShooterProgression::Grip);
}

void UShooterArmoryUI::HandleSuppressor()
{
	ToggleAttachment(UShooterProgression::Suppressor);
}

void UShooterArmoryUI::HandleSight()
{
	ToggleAttachment(UShooterProgression::Sight);
}

#undef LOCTEXT_NAMESPACE
