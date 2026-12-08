// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterMainMenuUI.h"
#include "ShooterUIStyle.h"
#include "ShooterUIButton.h"
#include "ShooterMatchSetupUI.h"
#include "ShooterClassSelectUI.h"
#include "ShooterOperatorSelectUI.h"
#include "ShooterArmoryUI.h"
#include "ShooterCreditsUI.h"
#include "ShooterMenuStage.h"
#include "ShooterOperatorData.h"
#include "ShooterProgression.h"
#include "StrikeForceGameInstance.h"
#include "StrikeForceAudioSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScaleBox.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "StrikeForce.h"

#define LOCTEXT_NAMESPACE "ShooterMainMenuUI"

namespace ShooterMainMenuLayout
{
	using namespace ShooterUIStyle;

	/** Margins of the screen (safe area included) */
	constexpr float SideMargin = 96.0f;

	/** Width of the menu column, on the right of the soldier of the background */
	constexpr float ColumnWidth = 480.0f;

	/** Duration of the background transition when the menu opens */
	constexpr float IntroDuration = 1.6f;

	/** Image filling an overlay */
	UImage* AddLayer(UWidgetTree* WidgetTree, UOverlay* Overlay, UTexture2D* Texture, const FLinearColor& Tint, EHorizontalAlignment HAlign, EVerticalAlignment VAlign)
	{
		UImage* Image = MakeImage(WidgetTree, Texture, FVector2D(8.0f, 8.0f), Tint);
		UOverlaySlot* ImageSlot = Overlay->AddChildToOverlay(Image);
		ImageSlot->SetHorizontalAlignment(HAlign);
		ImageSlot->SetVerticalAlignment(VAlign);
		return Image;
	}

	/** Gradient of a given size against one side of an overlay. Flipped to darken the other side */
	void AddShade(UWidgetTree* WidgetTree, UOverlay* Overlay, UTexture2D* Gradient, const FLinearColor& Tint, float Width, float Height, EHorizontalAlignment HAlign, EVerticalAlignment VAlign, const FVector2D& Flip)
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

		UImage* Image = MakeImage(WidgetTree, Gradient, FVector2D(8.0f, 8.0f), Tint);
		Image->SetRenderScale(Flip);
		Box->AddChild(Image);

		UOverlaySlot* BoxSlot = Overlay->AddChildToOverlay(Box);
		BoxSlot->SetHorizontalAlignment(HAlign);
		BoxSlot->SetVerticalAlignment(VAlign);
	}

	/** Label and value on one line of the next match card */
	UHorizontalBox* MakeInfoLine(UWidgetTree* WidgetTree, UTexture2D* Icon, const FText& Label, const FText& Value)
	{
		UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>();

		UHorizontalBoxSlot* IconSlot = Line->AddChildToHorizontalBox(MakeImage(WidgetTree, Icon, FVector2D(16.0f, 16.0f), Steel));
		IconSlot->SetVerticalAlignment(VAlign_Center);
		IconSlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));

		USizeBox* LabelBox = WidgetTree->ConstructWidget<USizeBox>();
		LabelBox->SetWidthOverride(120.0f);
		LabelBox->AddChild(MakeLabel(WidgetTree, Label, EFont::Heading, 12.0f, TextMuted, 160));
		Line->AddChildToHorizontalBox(LabelBox)->SetVerticalAlignment(VAlign_Center);

		UHorizontalBoxSlot* ValueSlot = Line->AddChildToHorizontalBox(MakeLabel(WidgetTree, Value, EFont::Heading, 14.0f, Text, 80));
		ValueSlot->SetVerticalAlignment(VAlign_Center);
		ValueSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		return Line;
	}

	/** Key cap followed by the action, for the input hints */
	void AddHint(UWidgetTree* WidgetTree, UHorizontalBox* Row, const FText& Key, const FText& Action)
	{
		UHorizontalBoxSlot* KeySlot = Row->AddChildToHorizontalBox(MakeKeyCap(WidgetTree, Key, 11.0f));
		KeySlot->SetVerticalAlignment(VAlign_Center);
		KeySlot->SetPadding(FMargin(22.0f, 0.0f, 8.0f, 0.0f));

		Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Action, EFont::Heading, 12.0f, TextMuted, 160))->SetVerticalAlignment(VAlign_Center);
	}
}

void UShooterMainMenuUI::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (WidgetTree && !WidgetTree->RootWidget)
	{
		using namespace ShooterUIStyle;
		using namespace ShooterMainMenuLayout;

		RootOverlay = WidgetTree->ConstructWidget<UOverlay>();
		WidgetTree->RootWidget = RootOverlay;

		UOverlaySlot* BackgroundSlot = RootOverlay->AddChildToOverlay(BuildBackground());
		BackgroundSlot->SetHorizontalAlignment(HAlign_Fill);
		BackgroundSlot->SetVerticalAlignment(VAlign_Fill);

		//~ Home: identity top left, entries and next match on the right, input hints at the bottom

		UOverlay* Home = WidgetTree->ConstructWidget<UOverlay>();
		MenuContent = Home;
		UOverlaySlot* HomeSlot = RootOverlay->AddChildToOverlay(Home);
		HomeSlot->SetHorizontalAlignment(HAlign_Fill);
		HomeSlot->SetVerticalAlignment(VAlign_Fill);

		// identity: the emblem of Strike Force and its name
		UHorizontalBox* Identity = WidgetTree->ConstructWidget<UHorizontalBox>();

		UHorizontalBoxSlot* EmblemSlot = Identity->AddChildToHorizontalBox(MakeImage(WidgetTree, GetTexture(TEXT("Branding"), TEXT("T_UI_Emblem")), FVector2D(84.0f, 84.0f), FLinearColor::White));
		EmblemSlot->SetVerticalAlignment(VAlign_Center);
		EmblemSlot->SetPadding(FMargin(0.0f, 0.0f, 18.0f, 0.0f));

		UVerticalBox* Wordmark = WidgetTree->ConstructWidget<UVerticalBox>();
		Identity->AddChildToHorizontalBox(Wordmark)->SetVerticalAlignment(VAlign_Center);

		UHorizontalBox* Name = WidgetTree->ConstructWidget<UHorizontalBox>();
		Name->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("Strike", "STRIKE"), EFont::Display, 46.0f, Text, 40));
		UHorizontalBoxSlot* ForceSlot = Name->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("Force", "FORCE"), EFont::Display, 46.0f, Accent, 40));
		ForceSlot->SetPadding(FMargin(14.0f, 0.0f, 0.0f, 0.0f));
		Wordmark->AddChildToVerticalBox(Name);

		UOverlaySlot* IdentitySlot = Home->AddChildToOverlay(Identity);
		IdentitySlot->SetHorizontalAlignment(HAlign_Left);
		IdentitySlot->SetVerticalAlignment(VAlign_Top);
		IdentitySlot->SetPadding(FMargin(SideMargin - 16.0f, 52.0f, 0.0f, 0.0f));
		EnterWidgets.Add(Identity);

		// menu column, right of the soldier
		UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
		UOverlaySlot* ColumnSlot = Home->AddChildToOverlay(Column);
		ColumnSlot->SetHorizontalAlignment(HAlign_Right);
		ColumnSlot->SetVerticalAlignment(VAlign_Center);
		ColumnSlot->SetPadding(FMargin(0.0f, 60.0f, SideMargin + 10.0f, 0.0f));

		UHorizontalBox* ColumnHeader = WidgetTree->ConstructWidget<UHorizontalBox>();
		UHorizontalBoxSlot* HeaderBarSlot = ColumnHeader->AddChildToHorizontalBox(MakeBar(WidgetTree, Accent, 3.0f, 14.0f));
		HeaderBarSlot->SetVerticalAlignment(VAlign_Center);
		HeaderBarSlot->SetPadding(FMargin(0.0f, 0.0f, 10.0f, 0.0f));
		ColumnHeader->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("MenuHeader", "OPÉRATIONS"), EFont::Heading, 13.0f, TextMuted, 320))->SetVerticalAlignment(VAlign_Center);
		UVerticalBoxSlot* ColumnHeaderSlot = Column->AddChildToVerticalBox(ColumnHeader);
		ColumnHeaderSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));
		EnterWidgets.Add(ColumnHeader);

		auto AddEntry = [this, Column](EShooterUIButtonStyle Style, const FText& Label, const FText& Caption, const TCHAR* Icon, FName Name, float Height)
		{
			UShooterUIButton* Button = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), Name);
			Button->Setup(Style, Label, Caption, ShooterUIStyle::GetIcon(Icon), ColumnWidth, Height);

			UVerticalBoxSlot* EntrySlot = Column->AddChildToVerticalBox(Button);
			EntrySlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 10.0f));
			EnterWidgets.Add(Button);
			return Button;
		};

		PlayButton = AddEntry(EShooterUIButtonStyle::HeroPrimary, LOCTEXT("Play", "JOUER"), LOCTEXT("PlayCaption", "PARTIE CONTRE DES BOTS"), TEXT("Target"), FName("PlayButton"), 92.0f);
		// Lot 22: the armory, between the match and the settings
		ArmoryButton = AddEntry(EShooterUIButtonStyle::Hero, LOCTEXT("Armory", "ARMURERIE"), LOCTEXT("ArmoryCaption", "ARMES  ·  ACCESSOIRES"), TEXT("Ammo"), FName("ArmoryButton"), 70.0f);
		SettingsButton = AddEntry(EShooterUIButtonStyle::Hero, LOCTEXT("Settings", "PARAMÈTRES"), LOCTEXT("SettingsCaption", "GRAPHISMES  ·  AUDIO  ·  GAMEPLAY  ·  COMMANDES"), TEXT("Gear"), FName("SettingsButton"), 70.0f);
		QuitButton = AddEntry(EShooterUIButtonStyle::Hero, LOCTEXT("Quit", "QUITTER"), FText::GetEmpty(), TEXT("Chevron"), FName("QuitButton"), 70.0f);
		QuitButton->SetPressSound(EStrikeForceUISound::Confirm);
		FirstButton = PlayButton;

		UWidget* NextMatch = BuildNextMatchCard();
		UVerticalBoxSlot* NextMatchSlot = Column->AddChildToVerticalBox(NextMatch);
		NextMatchSlot->SetPadding(FMargin(0.0f, 22.0f, 0.0f, 0.0f));
		EnterWidgets.Add(NextMatch);

		// Lot 17: operator card, a secondary entry (the three main entries stay)
		UWidget* OperatorCard = BuildOperatorCard();
		UVerticalBoxSlot* OperatorSlot = Column->AddChildToVerticalBox(OperatorCard);
		OperatorSlot->SetPadding(FMargin(0.0f, 12.0f, 0.0f, 0.0f));
		EnterWidgets.Add(OperatorCard);

		// bottom bar: input hints on the right
		UHorizontalBox* BottomBar = WidgetTree->ConstructWidget<UHorizontalBox>();
		UOverlaySlot* BottomSlot = Home->AddChildToOverlay(BottomBar);
		BottomSlot->SetHorizontalAlignment(HAlign_Right);
		BottomSlot->SetVerticalAlignment(VAlign_Bottom);
		BottomSlot->SetPadding(FMargin(SideMargin, 0.0f, SideMargin, 40.0f));

		AddHint(WidgetTree, BottomBar, LOCTEXT("KeyEnter", "ENTRÉE  /  A"), LOCTEXT("Select", "SÉLECTIONNER"));
		AddHint(WidgetTree, BottomBar, LOCTEXT("KeyEscape", "ÉCHAP  /  B"), LOCTEXT("Back", "RETOUR"));

		// Lot 25: the credits, a small entry at the bottom left (the legal mentions of the assets of the packs)
		CreditsButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("CreditsButton"));
		CreditsButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Credits", "CRÉDITS"), FText::GetEmpty(), nullptr, 180.0f, 44.0f);
		UOverlaySlot* CreditsSlot = Home->AddChildToOverlay(CreditsButton);
		CreditsSlot->SetHorizontalAlignment(HAlign_Left);
		CreditsSlot->SetVerticalAlignment(VAlign_Bottom);
		CreditsSlot->SetPadding(FMargin(SideMargin, 0.0f, 0.0f, 32.0f));
		EnterWidgets.Add(CreditsButton);

		//~ Match setup screen, over the background

		MatchSetup = WidgetTree->ConstructWidget<UShooterMatchSetupUI>(UShooterMatchSetupUI::StaticClass(), FName("MatchSetup"));
		MatchSetup->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* SetupSlot = RootOverlay->AddChildToOverlay(MatchSetup);
		SetupSlot->SetHorizontalAlignment(HAlign_Fill);
		SetupSlot->SetVerticalAlignment(VAlign_Fill);

		//~ Lot 16: class screen, after the match setup

		ClassSelect = WidgetTree->ConstructWidget<UShooterClassSelectUI>(UShooterClassSelectUI::StaticClass(), FName("ClassSelect"));
		ClassSelect->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* ClassSlot = RootOverlay->AddChildToOverlay(ClassSelect);
		ClassSlot->SetHorizontalAlignment(HAlign_Fill);
		ClassSlot->SetVerticalAlignment(VAlign_Fill);

		//~ Lot 17: operator screen

		OperatorSelect = WidgetTree->ConstructWidget<UShooterOperatorSelectUI>(UShooterOperatorSelectUI::StaticClass(), FName("OperatorSelect"));
		OperatorSelect->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* OperatorScreenSlot = RootOverlay->AddChildToOverlay(OperatorSelect);
		OperatorScreenSlot->SetHorizontalAlignment(HAlign_Fill);
		OperatorScreenSlot->SetVerticalAlignment(VAlign_Fill);

		//~ Lot 22: armory screen

		Armory = WidgetTree->ConstructWidget<UShooterArmoryUI>(UShooterArmoryUI::StaticClass(), FName("Armory"));
		Armory->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* ArmorySlot = RootOverlay->AddChildToOverlay(Armory);
		ArmorySlot->SetHorizontalAlignment(HAlign_Fill);
		ArmorySlot->SetVerticalAlignment(VAlign_Fill);

		//~ Lot 25: credits screen

		Credits = WidgetTree->ConstructWidget<UShooterCreditsUI>(UShooterCreditsUI::StaticClass(), FName("Credits"));
		Credits->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* CreditsScreenSlot = RootOverlay->AddChildToOverlay(Credits);
		CreditsScreenSlot->SetHorizontalAlignment(HAlign_Fill);
		CreditsScreenSlot->SetVerticalAlignment(VAlign_Fill);

		//~ Loading screen, over everything

		UOverlaySlot* LoadingSlot = RootOverlay->AddChildToOverlay(BuildLoadingOverlay());
		LoadingSlot->SetHorizontalAlignment(HAlign_Fill);
		LoadingSlot->SetVerticalAlignment(VAlign_Fill);
	}

	if (PlayButton)
	{
		PlayButton->OnClicked.AddDynamic(this, &UShooterMainMenuUI::HandlePlayClicked);
	}

	if (SettingsButton)
	{
		SettingsButton->OnClicked.AddDynamic(this, &UShooterMainMenuUI::HandleSettingsClicked);
	}

	if (QuitButton)
	{
		QuitButton->OnClicked.AddDynamic(this, &UShooterMainMenuUI::HandleQuitClicked);
	}

	if (MatchSetup)
	{
		MatchSetup->OnBackRequested.AddUObject(this, &UShooterMainMenuUI::HandleSetupBack);
		MatchSetup->OnLaunchRequested.AddUObject(this, &UShooterMainMenuUI::HandleSetupLaunch);
	}

	if (ClassSelect)
	{
		ClassSelect->OnConfirmed.AddUObject(this, &UShooterMainMenuUI::HandleClassConfirm);
		ClassSelect->OnBack.AddUObject(this, &UShooterMainMenuUI::HandleClassBack);
	}

	if (OperatorButton)
	{
		OperatorButton->OnClicked.AddDynamic(this, &UShooterMainMenuUI::HandleOperatorClicked);
	}

	if (OperatorSelect)
	{
		OperatorSelect->OnClosed.AddUObject(this, &UShooterMainMenuUI::HandleOperatorClosed);
	}

	if (ArmoryButton)
	{
		ArmoryButton->OnClicked.AddDynamic(this, &UShooterMainMenuUI::HandleArmoryClicked);
	}

	if (Armory)
	{
		Armory->OnClosed.AddUObject(this, &UShooterMainMenuUI::HandleArmoryClosed);
	}

	if (CreditsButton)
	{
		CreditsButton->OnClicked.AddDynamic(this, &UShooterMainMenuUI::HandleCreditsClicked);
	}

	if (Credits)
	{
		Credits->OnClosed.AddUObject(this, &UShooterMainMenuUI::HandleCreditsClosed);
	}
}

UWidget* UShooterMainMenuUI::BuildBackground()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMainMenuLayout;

	UOverlay* Layer = WidgetTree->ConstructWidget<UOverlay>();

	// Lot 22: the scene of the menu, when it stands: the view of the player is its camera, the menu is drawn over it. No
	// backdrop and no picture then, only the shades that keep the menu readable and a black veil that lifts at the opening
	const AShooterMenuStage* Stage = AShooterMenuStage::GetOrSpawn(GetWorld());
	bStageBackground = Stage && Stage->IsStageReady();

	if (bStageBackground)
	{
		UTexture2D* ShadeH = GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientH"));
		UTexture2D* ShadeV = GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientV"));
		AddShade(WidgetTree, Layer, ShadeH, Background.CopyWithNewOpacity(0.8f), 900.0f, 0.0f, HAlign_Right, VAlign_Fill, FVector2D(-1.0f, 1.0f));
		AddShade(WidgetTree, Layer, ShadeV, Background.CopyWithNewOpacity(0.7f), 0.0f, 240.0f, HAlign_Fill, VAlign_Top, FVector2D(1.0f, -1.0f));
		AddShade(WidgetTree, Layer, ShadeV, Background.CopyWithNewOpacity(0.85f), 0.0f, 220.0f, HAlign_Fill, VAlign_Bottom, FVector2D(1.0f, 1.0f));
		AddLayer(WidgetTree, Layer, GetTexture(TEXT("Shapes"), TEXT("T_UI_Vignette")), FLinearColor(0.0f, 0.0f, 0.0f, 0.35f), HAlign_Fill, VAlign_Fill);

		UBorder* Veil = MakePanel(WidgetTree, FLinearColor::Black, FMargin(0.0f));
		Veil->SetVisibility(ESlateVisibility::HitTestInvisible);
		UOverlaySlot* VeilSlot = Layer->AddChildToOverlay(Veil);
		VeilSlot->SetHorizontalAlignment(HAlign_Fill);
		VeilSlot->SetVerticalAlignment(VAlign_Fill);
		BackgroundLayer = Veil;
		return Layer;
	}

	// solid backdrop, in case the picture is missing
	UBorder* Base = MakePanel(WidgetTree, Background, FMargin(0.0f));
	UOverlaySlot* BaseSlot = Layer->AddChildToOverlay(Base);
	BaseSlot->SetHorizontalAlignment(HAlign_Fill);
	BaseSlot->SetVerticalAlignment(VAlign_Fill);

	// the picture of the warehouse, whole: scaled to fit the screen at its own aspect ratio (NativeTick sizes its frame), centered,
	// never stretched, cropped or zoomed. Another aspect ratio than the picture's leaves dark bands of the backdrop on two sides.
	// Lot 25: the picture of Lot 13, made in the game (the soldier picture of Lot 14 is of unknown origin)
	UTexture2D* Picture = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Textures/Branding/T_UI_MainMenu_Background.T_UI_MainMenu_Background"));
	// its size: the imported picture (1920 x 1080). In the editor the platform data of the texture can still be compiling when the
	// menu is built, and GetSizeX/Y then return the size of a placeholder (square): the picture would be drawn square, stretched
	// and zoomed. The editor reads the size of the source; a packaged game has the platform data at once
	FVector2D PictureSize(1920.0f, 1080.0f);

	if (Picture)
	{
#if WITH_EDITORONLY_DATA
		if (Picture->Source.IsValid() && Picture->Source.GetSizeX() > 0 && Picture->Source.GetSizeY() > 0)
		{
			PictureSize = FVector2D(Picture->Source.GetSizeX(), Picture->Source.GetSizeY());
		}
		else
#endif
		if (Picture->GetSizeX() > 64 && Picture->GetSizeY() > 64)
		{
			PictureSize = FVector2D(Picture->GetSizeX(), Picture->GetSizeY());
		}
	}

	BackgroundAspect = PictureSize.X / PictureSize.Y;

	BackgroundFrame = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName("MenuBackground"));
	BackgroundFrame->SetWidthOverride(PictureSize.X);
	BackgroundFrame->SetHeightOverride(PictureSize.Y);
	BackgroundFrame->AddChild(MakeImage(WidgetTree, Picture, PictureSize, FLinearColor::White));
	UOverlaySlot* FrameSlot = Layer->AddChildToOverlay(BackgroundFrame);
	FrameSlot->SetHorizontalAlignment(HAlign_Center);
	FrameSlot->SetVerticalAlignment(VAlign_Center);
	BackgroundLayer = BackgroundFrame;

	// cinematic treatment: the right side, where the menu stands, darkened; top and bottom bands for the identity and the hints
	UTexture2D* GradientH = GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientH"));
	UTexture2D* GradientV = GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientV"));

	AddShade(WidgetTree, Layer, GradientH, Background.CopyWithNewOpacity(0.86f), 940.0f, 0.0f, HAlign_Right, VAlign_Fill, FVector2D(-1.0f, 1.0f));
	AddShade(WidgetTree, Layer, GradientV, Background.CopyWithNewOpacity(0.78f), 0.0f, 260.0f, HAlign_Fill, VAlign_Top, FVector2D(1.0f, -1.0f));
	AddShade(WidgetTree, Layer, GradientV, Background.CopyWithNewOpacity(0.9f), 0.0f, 240.0f, HAlign_Fill, VAlign_Bottom, FVector2D(1.0f, 1.0f));
	AddLayer(WidgetTree, Layer, GetTexture(TEXT("Shapes"), TEXT("T_UI_Vignette")), FLinearColor(0.0f, 0.0f, 0.0f, 0.45f), HAlign_Fill, VAlign_Fill);

	return Layer;
}

UWidget* UShooterMainMenuUI::BuildNextMatchCard()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMainMenuLayout;

	USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
	Box->SetWidthOverride(ColumnWidth);

	UBorder* Card = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.8f), FMargin(0.0f));
	Box->AddChild(Card);

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	Card->SetContent(Row);

	UHorizontalBoxSlot* EdgeSlot = Row->AddChildToHorizontalBox(MakeBar(WidgetTree, Accent, 3.0f, 0.0f));
	EdgeSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* ColumnSlot = Row->AddChildToHorizontalBox(Column);
	ColumnSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	ColumnSlot->SetPadding(FMargin(22.0f, 16.0f, 22.0f, 16.0f));

	UVerticalBoxSlot* TitleSlot = Column->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("NextMatch", "PROCHAINE PARTIE"), EFont::Heading, 12.0f, Accent, 260));
	TitleSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 10.0f));

	NextMatchLines = WidgetTree->ConstructWidget<UVerticalBox>();
	Column->AddChildToVerticalBox(NextMatchLines);

	return Box;
}

UWidget* UShooterMainMenuUI::BuildOperatorCard()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMainMenuLayout;

	USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
	Box->SetWidthOverride(ColumnWidth);

	UBorder* Card = MakePanel(WidgetTree, Background.CopyWithNewOpacity(0.8f), FMargin(22.0f, 12.0f, 12.0f, 12.0f));
	Box->AddChild(Card);

	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	Card->SetContent(Row);

	UVerticalBox* TextColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* TextSlot = Row->AddChildToHorizontalBox(TextColumn);
	TextSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	TextSlot->SetVerticalAlignment(VAlign_Center);
	TextColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("OperatorCard", "OPÉRATEUR"), EFont::Heading, 12.0f, Accent, 260));
	OperatorNameText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 17.0f, ShooterUIStyle::Text, 60);
	TextColumn->AddChildToVerticalBox(OperatorNameText)->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));

	// Lot 21: level of the player and the experience left to the next one
	if (const UShooterProgression* Progression = UShooterProgression::Get(this))
	{
		const int32 Level = Progression->GetLevel();
		const FText LevelLine = Level >= UShooterProgression::MaxLevel
			? FText::Format(LOCTEXT("LevelMax", "NIVEAU {0}"), FText::AsNumber(Level))
			: FText::Format(LOCTEXT("LevelLine", "NIVEAU {0}  ·  {1} / {2} XP"), FText::AsNumber(Level), FText::AsNumber(Progression->GetTotalXP()), FText::AsNumber(UShooterProgression::GetXPForLevel(Level + 1)));
		TextColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LevelLine, EFont::Heading, 10.5f, TextMuted, 140))->SetPadding(FMargin(0.0f, 5.0f, 0.0f, 0.0f));
	}

	OperatorButton = WidgetTree->ConstructWidget<UShooterUIButton>(UShooterUIButton::StaticClass(), FName("OperatorButton"));
	OperatorButton->Setup(EShooterUIButtonStyle::Secondary, LOCTEXT("Customize", "PERSONNALISER"), FText::GetEmpty(), nullptr, 190.0f, 46.0f);
	Row->AddChildToHorizontalBox(OperatorButton)->SetVerticalAlignment(VAlign_Center);

	RefreshOperatorCard();
	return Box;
}

void UShooterMainMenuUI::RefreshOperatorCard()
{
	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
	const FShooterOperatorSkin* Skin = GameInstance ? UShooterOperatorData::Get()->FindSkin(GameInstance->GetSelectedSkinId()) : nullptr;

	if (OperatorNameText)
	{
		OperatorNameText->SetText(Skin ? Skin->DisplayName : FText::GetEmpty());
	}
}

void UShooterMainMenuUI::HandleOperatorClicked()
{
	ShowOperatorSelect(true);
}

void UShooterMainMenuUI::HandleOperatorClosed()
{
	ShowOperatorSelect(false);
}

void UShooterMainMenuUI::ShowOperatorSelect(bool bShow)
{
	if (!OperatorSelect || !MenuContent || bLaunching)
	{
		return;
	}

	OperatorSelect->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	MenuContent->SetVisibility(bShow ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);

	if (bShow)
	{
		OperatorSelect->Open();
		OperatorSelect->FocusDefault();
	}
	else
	{
		OperatorSelect->Close();
		RefreshOperatorCard();
		PlayEnterTransitions();

		if (OperatorButton)
		{
			OperatorButton->FocusButton();
		}
	}
}

bool UShooterMainMenuUI::IsOperatorSelectShown() const
{
	return OperatorSelect && OperatorSelect->GetVisibility() != ESlateVisibility::Collapsed;
}

void UShooterMainMenuUI::HandleArmoryClicked()
{
	ShowArmory(true);
}

void UShooterMainMenuUI::HandleArmoryClosed()
{
	ShowArmory(false);
}

void UShooterMainMenuUI::ShowArmory(bool bShow)
{
	if (!Armory || !MenuContent || bLaunching)
	{
		return;
	}

	Armory->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	MenuContent->SetVisibility(bShow ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);

	if (bShow)
	{
		Armory->Open();
		Armory->FocusDefault();
	}
	else
	{
		Armory->Close();
		PlayEnterTransitions();

		if (ArmoryButton)
		{
			ArmoryButton->FocusButton();
		}
	}
}

bool UShooterMainMenuUI::IsArmoryShown() const
{
	return Armory && Armory->GetVisibility() != ESlateVisibility::Collapsed;
}

void UShooterMainMenuUI::HandleCreditsClicked()
{
	ShowCredits(true);
}

void UShooterMainMenuUI::HandleCreditsClosed()
{
	ShowCredits(false);
}

void UShooterMainMenuUI::ShowCredits(bool bShow)
{
	if (!Credits || !MenuContent || bLaunching)
	{
		return;
	}

	Credits->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	MenuContent->SetVisibility(bShow ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);

	if (bShow)
	{
		Credits->Open();
		Credits->FocusDefault();
	}
	else
	{
		PlayEnterTransitions();

		if (CreditsButton)
		{
			CreditsButton->FocusButton();
		}
	}
}

bool UShooterMainMenuUI::IsCreditsShown() const
{
	return Credits && Credits->GetVisibility() != ESlateVisibility::Collapsed;
}

void UShooterMainMenuUI::RefreshNextMatchCard()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMainMenuLayout;

	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);

	if (!NextMatchLines || !GameInstance)
	{
		return;
	}

	const FShooterMatchSettings& Settings = GameInstance->GetMatchSettings();
	const FShooterMapInfo* Map = GameInstance->FindMap(Settings.MapId);

	int32 Allies = 0;
	int32 Enemies = 0;
	Settings.GetTeamSizes(Allies, Enemies);

	const FText Bots = Settings.Mode != EShooterMatchMode::Deathmatch
		? FText::Format(LOCTEXT("NextBotsTeams", "{0} CONTRE {1}"), FText::AsNumber(Allies + 1), FText::AsNumber(Enemies))
		: FText::Format(LOCTEXT("NextBotsDM", "{0} ADVERSAIRES"), FText::AsNumber(Enemies));

	FText Limits = LOCTEXT("NextNoLimit", "SANS LIMITE");

	if (Settings.bUseScoreLimit && Settings.bUseTimeLimit)
	{
		Limits = FText::Format(Settings.Mode == EShooterMatchMode::Domination ? LOCTEXT("NextBothPoints", "{0} POINTS OU {1} MIN") : LOCTEXT("NextBoth", "{0} ÉLIMINATIONS OU {1} MIN"),
			FText::AsNumber(Settings.ScoreLimit), FText::AsNumber(Settings.TimeLimitMinutes));
	}
	else if (Settings.bUseScoreLimit)
	{
		Limits = FText::Format(Settings.Mode == EShooterMatchMode::Domination ? LOCTEXT("NextScorePoints", "{0} POINTS") : LOCTEXT("NextScore", "{0} ÉLIMINATIONS"),
			FText::AsNumber(Settings.ScoreLimit));
	}
	else if (Settings.bUseTimeLimit)
	{
		Limits = FText::Format(LOCTEXT("NextTime", "{0} MINUTES"), FText::AsNumber(Settings.TimeLimitMinutes));
	}

	NextMatchLines->ClearChildren();

	auto AddLine = [this](UTexture2D* Icon, const FText& Label, const FText& Value)
	{
		UVerticalBoxSlot* LineSlot = NextMatchLines->AddChildToVerticalBox(MakeInfoLine(WidgetTree, Icon, Label, Value));
		LineSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));
	};

	AddLine(GetIcon(TEXT("Shield")), LOCTEXT("NextMap", "CARTE"), Map ? Map->DisplayName : FText::FromName(Settings.MapId));
	AddLine(GetIcon(TEXT("Target")), LOCTEXT("NextMode", "MODE"), UStrikeForceGameInstance::GetModeName(Settings.Mode));
	AddLine(GetIcon(TEXT("Soldier")), LOCTEXT("NextBots", "BOTS"), FText::Format(LOCTEXT("NextBotsValue", "{0}  ·  {1}"), Bots, UStrikeForceGameInstance::GetDifficultyName(Settings.Difficulty)));
	AddLine(GetIcon(TEXT("Clock")), LOCTEXT("NextEnd", "FIN"), Limits);
}

UWidget* UShooterMainMenuUI::BuildLoadingOverlay()
{
	using namespace ShooterUIStyle;
	using namespace ShooterMainMenuLayout;

	UOverlay* Loading = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), FName("LoadingOverlay"));
	LoadingOverlay = Loading;
	Loading->SetVisibility(ESlateVisibility::Collapsed);

	// opaque: nothing of the menu shows through; the picture of the map, dimmed, behind the name
	UBorder* Base = MakePanel(WidgetTree, Background, FMargin(0.0f));
	UOverlaySlot* BaseSlot = Loading->AddChildToOverlay(Base);
	BaseSlot->SetHorizontalAlignment(HAlign_Fill);
	BaseSlot->SetVerticalAlignment(VAlign_Fill);

	UScaleBox* PreviewScale = WidgetTree->ConstructWidget<UScaleBox>();
	PreviewScale->SetStretch(EStretch::ScaleToFill);
	LoadingPreview = MakeImage(WidgetTree, nullptr, FVector2D(1920.0f, 1080.0f), FLinearColor(0.55f, 0.55f, 0.55f, 1.0f));
	PreviewScale->AddChild(LoadingPreview);
	UOverlaySlot* PreviewSlot = Loading->AddChildToOverlay(PreviewScale);
	PreviewSlot->SetHorizontalAlignment(HAlign_Fill);
	PreviewSlot->SetVerticalAlignment(VAlign_Fill);

	AddShade(WidgetTree, Loading, GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientV")), Background.CopyWithNewOpacity(0.95f), 0.0f, 520.0f, HAlign_Fill, VAlign_Bottom, FVector2D(1.0f, 1.0f));

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	UOverlaySlot* ColumnSlot = Loading->AddChildToOverlay(Column);
	ColumnSlot->SetHorizontalAlignment(HAlign_Left);
	ColumnSlot->SetVerticalAlignment(VAlign_Bottom);
	ColumnSlot->SetPadding(FMargin(SideMargin + 24.0f, 0.0f, 0.0f, 120.0f));

	Column->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Loading", "CHARGEMENT DE LA CARTE"), EFont::Heading, 14.0f, Accent, 300));
	LoadingMapText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Display, 64.0f, Text, 60);
	Column->AddChildToVerticalBox(LoadingMapText);
	LoadingRulesText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 14.0f, TextMuted, 200);
	Column->AddChildToVerticalBox(LoadingRulesText);

	USizeBox* BarBox = WidgetTree->ConstructWidget<USizeBox>();
	BarBox->SetWidthOverride(460.0f);
	BarBox->SetHeightOverride(3.0f);
	UProgressBar* Bar = MakeProgressBar(WidgetTree, Accent, SurfaceLight);
	Bar->SetIsMarquee(true);
	BarBox->AddChild(Bar);
	UVerticalBoxSlot* BarSlot = Column->AddChildToVerticalBox(BarBox);
	BarSlot->SetPadding(FMargin(0.0f, 20.0f, 0.0f, 0.0f));

	return Loading;
}

void UShooterMainMenuUI::NativeConstruct()
{
	Super::NativeConstruct();

	RefreshNextMatchCard();

	// the background comes out of black (a fade only: the picture is never zoomed)
	IntroTime = 0.0f;

	if (BackgroundLayer)
	{
		BackgroundLayer->SetRenderOpacity(bStageBackground ? 1.0f : 0.0f);
	}

	// Lot 22: the operator and the weapon of the profile, when the menu comes back from a match
	if (AShooterMenuStage* Stage = bStageBackground ? AShooterMenuStage::GetOrSpawn(GetWorld()) : nullptr)
	{
		Stage->Refresh();
	}
}

void UShooterMainMenuUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	// the frame of the picture: the largest rectangle at the aspect ratio of the picture that fits the screen
	const FVector2D Area = MyGeometry.GetLocalSize();

	if (BackgroundFrame && Area.X > 1.0f && Area.Y > 1.0f && !Area.Equals(BackgroundFittedSize, 0.5f))
	{
		BackgroundFittedSize = Area;
		const float Width = FMath::Min(Area.X, Area.Y * BackgroundAspect);
		BackgroundFrame->SetWidthOverride(Width);
		BackgroundFrame->SetHeightOverride(Width / BackgroundAspect);
	}

	if (BackgroundLayer && IntroTime < ShooterMainMenuLayout::IntroDuration)
	{
		// real time: the transition lasts the same at any frame rate (a long first frame only skips part of it)
		IntroTime = FMath::Min(IntroTime + FMath::Min(InDeltaTime, 0.1f), ShooterMainMenuLayout::IntroDuration);

		const float Alpha = IntroTime / ShooterMainMenuLayout::IntroDuration;
		const float Shown = FMath::Clamp(Alpha * 1.6f, 0.0f, 1.0f);

		// the picture comes out of the black; over the scene it is a black veil that lifts
		BackgroundLayer->SetRenderOpacity(bStageBackground ? 1.0f - Shown : Shown);
	}
}

void UShooterMainMenuUI::ShowSetup(bool bShow)
{
	if (!MatchSetup || !MenuContent || bLaunching)
	{
		return;
	}

	MatchSetup->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	MenuContent->SetVisibility(bShow ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);

	if (bShow)
	{
		MatchSetup->Refresh();
		MatchSetup->FocusDefault();
	}
	else
	{
		// the card shows the choices just made
		RefreshNextMatchCard();
		PlayEnterTransitions();

		if (PlayButton)
		{
			PlayButton->FocusButton();
		}
	}
}

bool UShooterMainMenuUI::IsSetupShown() const
{
	return MatchSetup && MatchSetup->GetVisibility() != ESlateVisibility::Collapsed;
}

FReply UShooterMainMenuUI::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();

	if (!InKeyEvent.IsRepeat() && !IsSettingsOpen() && (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right))
	{
		if (IsSetupShown())
		{
			ShowSetup(false);
			return FReply::Handled();
		}
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UShooterMainMenuUI::Play()
{
	ShowSetup(true);
}

void UShooterMainMenuUI::LaunchMatch()
{
	if (bLaunching)
	{
		return;
	}

	const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);

	if (!GameInstance)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s': the game instance is not a UStrikeForceGameInstance, no match can be launched."), *GetNameSafe(this));
		return;
	}

	bLaunching = true;

	if (MatchSetup)
	{
		MatchSetup->SetLaunching(true);
	}

	// what is loading
	const FShooterMatchSettings& Settings = GameInstance->GetMatchSettings();
	const FShooterMapInfo* Map = GameInstance->FindMap(Settings.MapId);

	if (LoadingMapText)
	{
		LoadingMapText->SetText(Map ? Map->DisplayName : FText::FromName(Settings.MapId));
	}

	if (LoadingPreview)
	{
		UTexture2D* Preview = Map ? Map->Preview.LoadSynchronous() : nullptr;
		LoadingPreview->SetBrushFromTexture(Preview, false);
		LoadingPreview->SetVisibility(Preview ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	if (LoadingRulesText)
	{
		LoadingRulesText->SetText(FText::Format(LOCTEXT("LoadingRules", "{0}  ·  {1} BOTS  ·  {2}"), UStrikeForceGameInstance::GetModeName(Settings.Mode),
			FText::AsNumber(Settings.BotCount), UStrikeForceGameInstance::GetDifficultyName(Settings.Difficulty)));
	}

	// the loading screen is drawn first and the music fades out; the level opens after (its load blocks the game thread)
	if (LoadingOverlay)
	{
		LoadingOverlay->SetVisibility(ESlateVisibility::Visible);
		Tweens.Add(ShooterUIStyle::MakeEnterTween(LoadingOverlay, FVector2D::ZeroVector, 0.25f));
	}

	UStrikeForceAudioSubsystem::StopMenuMusic(this, 0.9f);

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(OpenLevelTimer, FTimerDelegate::CreateUObject(this, &UShooterMainMenuUI::OpenMatchLevel), 0.95f, false);
	}
	else
	{
		OpenMatchLevel();
	}
}

void UShooterMainMenuUI::OpenMatchLevel()
{
	// the game viewport keeps the UI only input mode across level loads: give the input back to the game
	if (APlayerController* PlayerController = GetOwningPlayer())
	{
		PlayerController->SetInputMode(FInputModeGameOnly());
		PlayerController->SetShowMouseCursor(false);
	}

	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
	{
		if (!GameInstance->LaunchMatch())
		{
			// the map can't be played: back to the setup
			bLaunching = false;

			if (LoadingOverlay)
			{
				LoadingOverlay->SetVisibility(ESlateVisibility::Collapsed);
			}

			if (MatchSetup)
			{
				MatchSetup->SetLaunching(false);
			}

			UStrikeForceAudioSubsystem::PlayMenuMusic(this, 1.0f);
		}
	}
}

void UShooterMainMenuUI::Quit()
{
	UKismetSystemLibrary::QuitGame(this, GetOwningPlayer(), EQuitPreference::Quit, false);
}

void UShooterMainMenuUI::HandlePlayClicked()
{
	Play();
}

void UShooterMainMenuUI::HandleSettingsClicked()
{
	OpenSettings();
}

void UShooterMainMenuUI::HandleQuitClicked()
{
	Quit();
}

void UShooterMainMenuUI::HandleSetupBack()
{
	ShowSetup(false);
}

void UShooterMainMenuUI::HandleSetupLaunch()
{
	// Lot 16: the class of the player is chosen before the match
	ShowClassSelect(true);
}

void UShooterMainMenuUI::HandleClassConfirm()
{
	LaunchMatch();
}

void UShooterMainMenuUI::HandleClassBack()
{
	ShowClassSelect(false);
}

void UShooterMainMenuUI::ShowClassSelect(bool bShow)
{
	if (!ClassSelect || !MatchSetup || bLaunching)
	{
		return;
	}

	ClassSelect->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	MatchSetup->SetVisibility(bShow ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);

	if (bShow)
	{
		ClassSelect->Refresh();
		ClassSelect->FocusDefault();
	}
	else
	{
		MatchSetup->Refresh();
		MatchSetup->FocusDefault();
	}
}

bool UShooterMainMenuUI::IsClassSelectShown() const
{
	return ClassSelect && ClassSelect->GetVisibility() != ESlateVisibility::Collapsed;
}

#undef LOCTEXT_NAMESPACE
