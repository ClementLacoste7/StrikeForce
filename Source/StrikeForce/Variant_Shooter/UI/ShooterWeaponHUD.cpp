// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterWeaponHUD.h"
#include "ShooterUIStyle.h"
#include "ShooterCharacter.h"
#include "ShooterWeapon.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/Image.h"
#include "Engine/Texture2D.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "GameFramework/PlayerController.h"
#include "Components/ProgressBar.h"
#include "StrikeForceUserSettings.h"
#include "StrikeForceGameInstance.h"
#include "ShooterMatchTypes.h"
#include "TimerManager.h"

/** Lot 16: average frame rate of the engine (UnrealEngine.cpp), the value of stat fps */
extern ENGINE_API float GAverageFPS;

#define LOCTEXT_NAMESPACE "ShooterWeaponHUD"

namespace ShooterWeaponHUDLayout
{
	/** Crosshair and hit marker color */
	const FLinearColor ReticleColor(1.0f, 1.0f, 1.0f, 0.9f);

	/** Lot 20: the hit marker appears this much larger than its size and settles over this time */
	constexpr float HitMarkerPop = 0.45f;
	constexpr float HitMarkerPopTime = 0.07f;

	/** Plain colored rectangle */
	/** Lot 21: radius of the lens of the scope, as a share of the radius of the whole scope texture (the rest is its body) */
	constexpr float ScopeLensShare = 0.84f;

	UBorder* MakeRect(UWidgetTree* WidgetTree, const FLinearColor& Color)
	{
		UBorder* Rect = WidgetTree->ConstructWidget<UBorder>();
		Rect->SetBrushColor(Color);
		Rect->SetPadding(FMargin(0.0f));
		return Rect;
	}

	/** Small canvas centered on the screen, holding the crosshair or the hit marker */
	UCanvasPanel* MakeCenteredCanvas(UWidgetTree* WidgetTree, UCanvasPanel* Root)
	{
		UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>();

		UCanvasPanelSlot* CanvasSlot = Root->AddChildToCanvas(Canvas);
		CanvasSlot->SetAnchors(FAnchors(0.5f, 0.5f));
		CanvasSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		CanvasSlot->SetPosition(FVector2D::ZeroVector);
		CanvasSlot->SetSize(FVector2D(1.0f, 1.0f));

		return Canvas;
	}

	/** Adds a rectangle centered on the given offset from the canvas center */
	UCanvasPanelSlot* AddCenteredRect(UCanvasPanel* Canvas, UWidget* Rect, const FVector2D& Size, const FVector2D& Offset)
	{
		UCanvasPanelSlot* RectSlot = Canvas->AddChildToCanvas(Rect);
		RectSlot->SetAnchors(FAnchors(0.5f, 0.5f));
		RectSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		RectSlot->SetSize(Size);
		RectSlot->SetPosition(Offset);
		return RectSlot;
	}
}

void UShooterWeaponHUD::NativeOnInitialized()
{
	Super::NativeOnInitialized();

	if (!WidgetTree || WidgetTree->RootWidget)
	{
		return;
	}

	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>();
	WidgetTree->RootWidget = Root;

	// the HUD never takes mouse input
	SetVisibility(ESlateVisibility::HitTestInvisible);

	using namespace ShooterUIStyle;

	//~ Lot 13: damage feedback, full screen, under everything

	DamageVignette = MakeImage(WidgetTree, GetTexture(TEXT("Shapes"), TEXT("T_UI_Vignette")), FVector2D(256.0f, 256.0f), Enemy);
	DamageVignette->SetRenderOpacity(0.0f);
	UCanvasPanelSlot* VignetteSlot = Root->AddChildToCanvas(DamageVignette);
	VignetteSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
	VignetteSlot->SetOffsets(FMargin(0.0f));
	VignetteSlot->SetZOrder(-2);

	//~ Lot 13: soft dark gradients behind the bottom corners: the values stay readable over a bright scene

	// a band darkening the bottom of the screen, fading upward: no hard edge
	UImage* BottomShade = MakeImage(WidgetTree, GetTexture(TEXT("Shapes"), TEXT("T_UI_GradientV")), FVector2D(8.0f, 8.0f), Background.CopyWithNewOpacity(0.58f));
	UCanvasPanelSlot* BottomShadeSlot = Root->AddChildToCanvas(BottomShade);
	BottomShadeSlot->SetAnchors(FAnchors(0.0f, 1.0f, 1.0f, 1.0f));
	BottomShadeSlot->SetAlignment(FVector2D(0.0f, 1.0f));
	BottomShadeSlot->SetOffsets(FMargin(0.0f, 0.0f, 0.0f, 300.0f));
	BottomShadeSlot->SetZOrder(-1);

	//~ Lot 13: weapon panel, bottom right. No box: the values sit on the soft dark gradient, like the art direction

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	AmmoPanel = Column;

	UCanvasPanelSlot* PanelSlot = Root->AddChildToCanvas(Column);
	PanelSlot->SetAnchors(FAnchors(1.0f, 1.0f));
	PanelSlot->SetAlignment(FVector2D(1.0f, 1.0f));
	PanelSlot->SetPosition(FVector2D(-56.0f, -44.0f));
	PanelSlot->SetAutoSize(true);

	// silhouette of the weapon, from its mesh
	WeaponIcon = MakeImage(WidgetTree, nullptr, FVector2D(176.0f, 66.0f), Text.CopyWithNewOpacity(0.92f));
	UVerticalBoxSlot* IconSlot = Column->AddChildToVerticalBox(WeaponIcon);
	IconSlot->SetHorizontalAlignment(HAlign_Right);
	IconSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 2.0f));

	// Lot 18: class of the player, a small orange tag above the weapon
	ClassText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 11.0f, Accent, 260, ETextJustify::Right);
	ClassText->SetVisibility(ESlateVisibility::Collapsed);
	Column->AddChildToVerticalBox(ClassText)->SetHorizontalAlignment(HAlign_Right);

	// name, then type and fire mode
	WeaponNameText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 18.0f, Text, 160, ETextJustify::Right);
	Column->AddChildToVerticalBox(WeaponNameText)->SetHorizontalAlignment(HAlign_Right);

	WeaponTypeText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Medium, 11.0f, TextMuted, 120, ETextJustify::Right);
	UVerticalBoxSlot* TypeSlot = Column->AddChildToVerticalBox(WeaponTypeText);
	TypeSlot->SetHorizontalAlignment(HAlign_Right);
	TypeSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 4.0f));

	// magazine (large) and reserve (small), separated by a thin bar
	UHorizontalBox* AmmoRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	Column->AddChildToVerticalBox(AmmoRow)->SetHorizontalAlignment(HAlign_Right);

	MagazineText = MakeLabel(WidgetTree, FText::AsNumber(0), EFont::Display, 60.0f, Text, 0, ETextJustify::Right);
	AmmoRow->AddChildToHorizontalBox(MagazineText)->SetVerticalAlignment(VAlign_Bottom);

	UHorizontalBoxSlot* BarSlot = AmmoRow->AddChildToHorizontalBox(MakeBar(WidgetTree, Steel.CopyWithNewOpacity(0.7f), 2.0f, 40.0f));
	BarSlot->SetVerticalAlignment(VAlign_Bottom);
	BarSlot->SetPadding(FMargin(10.0f, 0.0f, 10.0f, 12.0f));

	UVerticalBox* ReserveColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	UHorizontalBoxSlot* ReserveSlot = AmmoRow->AddChildToHorizontalBox(ReserveColumn);
	ReserveSlot->SetVerticalAlignment(VAlign_Bottom);
	ReserveSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 11.0f));

	ReserveText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 26.0f, TextMuted, 0);
	ReserveColumn->AddChildToVerticalBox(ReserveText);
	ReserveColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("ReserveLabel", "RÉSERVE"), EFont::Heading, 9.0f, TextMuted, 200));

	// scope zoom (weapons with zoom levels)
	ZoomText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, Accent, 200, ETextJustify::Right);
	ZoomText->SetVisibility(ESlateVisibility::Collapsed);
	Column->AddChildToVerticalBox(ZoomText)->SetHorizontalAlignment(HAlign_Right);

	// empty magazine: the reload key of the player settings
	ReloadHintText = MakeLabel(WidgetTree, FText::GetEmpty(), EFont::Heading, 12.0f, Enemy, 200, ETextJustify::Right);
	ReloadHintText->SetVisibility(ESlateVisibility::Collapsed);
	Column->AddChildToVerticalBox(ReloadHintText)->SetHorizontalAlignment(HAlign_Right);

	// reload indicator, hidden until a reload starts
	UVerticalBox* ReloadColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	ReloadColumn->SetVisibility(ESlateVisibility::Collapsed);
	ReloadRow = ReloadColumn;

	UVerticalBoxSlot* ReloadSlot = Column->AddChildToVerticalBox(ReloadColumn);
	ReloadSlot->SetHorizontalAlignment(HAlign_Right);
	ReloadSlot->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));

	ReloadColumn->AddChildToVerticalBox(MakeLabel(WidgetTree, LOCTEXT("Reloading", "RECHARGEMENT"), EFont::Heading, 11.0f, Accent, 240, ETextJustify::Right))->SetHorizontalAlignment(HAlign_Right);

	USizeBox* ReloadBarBox = WidgetTree->ConstructWidget<USizeBox>();
	ReloadBarBox->SetWidthOverride(ReloadBarWidth + 90.0f);
	ReloadBarBox->SetHeightOverride(4.0f);
	ReloadBar = MakeProgressBar(WidgetTree, Accent, SeparatorColor);
	ReloadBar->SetPercent(0.0f);
	ReloadBarBox->AddChild(ReloadBar);

	UVerticalBoxSlot* ReloadBarSlot = ReloadColumn->AddChildToVerticalBox(ReloadBarBox);
	ReloadBarSlot->SetHorizontalAlignment(HAlign_Right);
	ReloadBarSlot->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));

	//~ Lot 13: health panel, bottom left

	UHorizontalBox* HealthRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	HealthPanel = HealthRow;

	UCanvasPanelSlot* HealthSlot = Root->AddChildToCanvas(HealthRow);
	HealthSlot->SetAnchors(FAnchors(0.0f, 1.0f));
	HealthSlot->SetAlignment(FVector2D(0.0f, 1.0f));
	HealthSlot->SetPosition(FVector2D(56.0f, -48.0f));
	HealthSlot->SetAutoSize(true);

	HealthIcon = MakeImage(WidgetTree, GetIcon(TEXT("Soldier")), FVector2D(40.0f, 40.0f), Steel);
	UHorizontalBoxSlot* HealthIconSlot = HealthRow->AddChildToHorizontalBox(HealthIcon);
	HealthIconSlot->SetVerticalAlignment(VAlign_Bottom);
	HealthIconSlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 10.0f));

	UVerticalBox* HealthColumn = WidgetTree->ConstructWidget<UVerticalBox>();
	HealthRow->AddChildToHorizontalBox(HealthColumn)->SetVerticalAlignment(VAlign_Bottom);

	CriticalText = MakeLabel(WidgetTree, LOCTEXT("Critical", "ÉTAT CRITIQUE"), EFont::Heading, 11.0f, Enemy, 240);
	CriticalText->SetVisibility(ESlateVisibility::Hidden);
	HealthColumn->AddChildToVerticalBox(CriticalText);

	// Lot 18: spawn protection (ends when the player shoots)
	ProtectionText = MakeLabel(WidgetTree, LOCTEXT("Protection", "PROTECTION DE RÉAPPARITION"), EFont::Heading, 11.0f, Ally, 240);
	ProtectionText->SetVisibility(ESlateVisibility::Collapsed);
	HealthColumn->AddChildToVerticalBox(ProtectionText);

	UHorizontalBox* HealthValueRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	HealthColumn->AddChildToVerticalBox(HealthValueRow);

	HealthText = MakeLabel(WidgetTree, FText::AsNumber(0), EFont::Display, 48.0f, Text, 0);
	HealthValueRow->AddChildToHorizontalBox(HealthText)->SetVerticalAlignment(VAlign_Bottom);

	UHorizontalBoxSlot* HealthUnitSlot = HealthValueRow->AddChildToHorizontalBox(MakeLabel(WidgetTree, LOCTEXT("HealthUnit", "PV"), EFont::Heading, 12.0f, TextMuted, 200));
	HealthUnitSlot->SetVerticalAlignment(VAlign_Bottom);
	HealthUnitSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 12.0f));

	// bar: the trail (damage just taken) under the value
	USizeBox* HealthBarBox = WidgetTree->ConstructWidget<USizeBox>();
	HealthBarBox->SetWidthOverride(280.0f);
	HealthBarBox->SetHeightOverride(6.0f);

	UOverlay* HealthBars = WidgetTree->ConstructWidget<UOverlay>();
	HealthBarBox->AddChild(HealthBars);

	HealthTrailBar = MakeProgressBar(WidgetTree, Enemy.CopyWithNewOpacity(0.85f), Background.CopyWithNewOpacity(0.65f));
	UOverlaySlot* TrailSlot = HealthBars->AddChildToOverlay(HealthTrailBar);
	TrailSlot->SetHorizontalAlignment(HAlign_Fill);
	TrailSlot->SetVerticalAlignment(VAlign_Fill);

	HealthBar = MakeProgressBar(WidgetTree, Text, FLinearColor::Transparent, FName("HealthBar"));
	UOverlaySlot* HealthBarSlot = HealthBars->AddChildToOverlay(HealthBar);
	HealthBarSlot->SetHorizontalAlignment(HAlign_Fill);
	HealthBarSlot->SetVerticalAlignment(VAlign_Fill);

	UVerticalBoxSlot* HealthBarColumnSlot = HealthColumn->AddChildToVerticalBox(HealthBarBox);
	HealthBarColumnSlot->SetPadding(FMargin(0.0f, 2.0f, 0.0f, 0.0f));

	HealthPanel->SetVisibility(ESlateVisibility::Collapsed);

	//~ Crosshair, screen center: center dot and four lines placed by UpdateCrosshair

	Crosshair = ShooterWeaponHUDLayout::MakeCenteredCanvas(WidgetTree, Root);

	ShooterWeaponHUDLayout::AddCenteredRect(Crosshair, ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterWeaponHUDLayout::ReticleColor), FVector2D(2.0f, 2.0f), FVector2D::ZeroVector);

	const FVector2D VerticalLine(CrosshairLineThickness, CrosshairLineLength);
	const FVector2D HorizontalLine(CrosshairLineLength, CrosshairLineThickness);

	CrosshairLineSlots.Add(ShooterWeaponHUDLayout::AddCenteredRect(Crosshair, ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterWeaponHUDLayout::ReticleColor), VerticalLine, FVector2D::ZeroVector));
	CrosshairLineSlots.Add(ShooterWeaponHUDLayout::AddCenteredRect(Crosshair, ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterWeaponHUDLayout::ReticleColor), VerticalLine, FVector2D::ZeroVector));
	CrosshairLineSlots.Add(ShooterWeaponHUDLayout::AddCenteredRect(Crosshair, ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterWeaponHUDLayout::ReticleColor), HorizontalLine, FVector2D::ZeroVector));
	CrosshairLineSlots.Add(ShooterWeaponHUDLayout::AddCenteredRect(Crosshair, ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterWeaponHUDLayout::ReticleColor), HorizontalLine, FVector2D::ZeroVector));

	//~ Hit marker, screen center: four diagonal lines

	HitMarker = ShooterWeaponHUDLayout::MakeCenteredCanvas(WidgetTree, Root);
	HitMarker->SetVisibility(ESlateVisibility::Collapsed);

	const FVector2D MarkerLine(11.0f, 2.0f);
	const float MarkerOffset = 10.0f;

	const FVector2D MarkerOffsets[] = {
		FVector2D(-MarkerOffset, -MarkerOffset), FVector2D(MarkerOffset, -MarkerOffset),
		FVector2D(-MarkerOffset, MarkerOffset), FVector2D(MarkerOffset, MarkerOffset) };
	const float MarkerAngles[] = { 45.0f, -45.0f, -45.0f, 45.0f };

	for (int32 Index = 0; Index < 4; ++Index)
	{
		UBorder* Line = ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterWeaponHUDLayout::ReticleColor);
		Line->SetRenderTransformAngle(MarkerAngles[Index]);

		ShooterWeaponHUDLayout::AddCenteredRect(HitMarker, Line, MarkerLine, MarkerOffsets[Index]);
		HitMarkerLines.Add(Line);
	}

	//~ Lot 18: damage direction: three short segments forming an arc on a circle around the crosshair, turned toward
	// the shooter (relative to the view), fading out

	DamageIndicator = ShooterWeaponHUDLayout::MakeCenteredCanvas(WidgetTree, Root);
	DamageIndicator->SetVisibility(ESlateVisibility::Collapsed);

	for (int32 Index = 0; Index < 3; ++Index)
	{
		UBorder* Bar = ShooterWeaponHUDLayout::MakeRect(WidgetTree, ShooterUIStyle::Enemy);
		ShooterWeaponHUDLayout::AddCenteredRect(DamageIndicator, Bar, FVector2D(Index == 1 ? 34.0f : 22.0f, 5.0f), FVector2D::ZeroVector);
		DamageIndicatorBars.Add(Bar);
	}

	//~ Lot 16: HEADSHOT, short and discreet, under the crosshair

	HeadshotText = ShooterUIStyle::MakeLabel(WidgetTree, LOCTEXT("Headshot", "HEADSHOT"), ShooterUIStyle::EFont::Display, 15.0f, ShooterUIStyle::Accent, 260, ETextJustify::Center);
	HeadshotText->SetVisibility(ESlateVisibility::Collapsed);
	UCanvasPanelSlot* HeadshotSlot = Root->AddChildToCanvas(HeadshotText);
	HeadshotSlot->SetAnchors(FAnchors(0.5f, 0.5f));
	HeadshotSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	HeadshotSlot->SetAutoSize(true);
	HeadshotSlot->SetPosition(FVector2D(0.0f, 34.0f));

	//~ Lot 16: frame rate counter, top left corner

	FpsText = ShooterUIStyle::MakeLabel(WidgetTree, FText::GetEmpty(), ShooterUIStyle::EFont::Heading, 14.0f, ShooterUIStyle::Text, 60);
	FpsText->SetVisibility(ESlateVisibility::Collapsed);
	UCanvasPanelSlot* FpsSlot = Root->AddChildToCanvas(FpsText);
	FpsSlot->SetAnchors(FAnchors(0.0f, 0.0f));
	FpsSlot->SetAutoSize(true);
	FpsSlot->SetPosition(FVector2D(22.0f, 16.0f));

	//~ Lot 11: scope, under the ammo panel and the hit marker. Placed and sized in UpdateScope

	ScopePanel = WidgetTree->ConstructWidget<UCanvasPanel>();
	UCanvasPanelSlot* ScopeSlot = Root->AddChildToCanvas(ScopePanel);
	ScopeSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
	ScopeSlot->SetOffsets(FMargin(0.0f));
	ScopeSlot->SetZOrder(-1);

	ScopeImage = WidgetTree->ConstructWidget<UImage>();
	ScopeTexture = CreateScopeTexture();

	if (ScopeTexture)
	{
		ScopeImage->SetBrushFromTexture(ScopeTexture);
	}

	ScopePanel->AddChildToCanvas(ScopeImage);

	ScopeZoomText = ShooterUIStyle::MakeText(WidgetTree, FText::GetEmpty(), 11.0f, ShooterUIStyle::MutedTextColor, true, 300);
	UCanvasPanelSlot* ZoomSlot = ScopePanel->AddChildToCanvas(ScopeZoomText);
	ZoomSlot->SetAnchors(FAnchors(0.5f, 0.5f));
	ZoomSlot->SetAlignment(FVector2D(0.5f, 0.0f));
	ZoomSlot->SetAutoSize(true);

	ScopePanel->SetVisibility(ESlateVisibility::Collapsed);

	// Lot 21: the zoom is read in the weapon panel, at the bottom right; in the lens it sat on the lower post of the reticle
	ScopeZoomText->SetVisibility(ESlateVisibility::Collapsed);

	// nothing to show until a weapon is equipped
	AmmoPanel->SetVisibility(ESlateVisibility::Collapsed);
	Crosshair->SetVisibility(ESlateVisibility::Collapsed);
}

UTexture2D* UShooterWeaponHUD::CreateScopeTexture()
{
	// Lot 21: a square holding the body of the scope seen from the eye (a dark ring with a bevel), the shadow that the tube
	// leaves at the edge of the lens, a faint reflection on the glass and a fine reticle with mil dots. Clear outside the
	// body: the view around the scope stays visible, blurred and darkened by the scope view material of the character
	constexpr int32 Size = 1024;
	UTexture2D* Texture = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8);

	if (!Texture || !Texture->GetPlatformData() || Texture->GetPlatformData()->Mips.Num() == 0)
	{
		return nullptr;
	}

	Texture->SRGB = true;
	Texture->Filter = TF_Bilinear;
	Texture->LODGroup = TEXTUREGROUP_UI;

	FTexture2DMipMap& Mip = Texture->GetPlatformData()->Mips[0];
	FColor* Pixels = static_cast<FColor*>(Mip.BulkData.Lock(LOCK_READ_WRITE));

	const float Center = (Size - 1) * 0.5f;
	const float Outer = Size * 0.5f - 2.0f;
	const float Lens = Size * 0.5f * ShooterWeaponHUDLayout::ScopeLensShare;

	for (int32 Y = 0; Y < Size; ++Y)
	{
		for (int32 X = 0; X < Size; ++X)
		{
			const float DX = X - Center;
			const float DY = Y - Center;
			const float Distance = FMath::Sqrt(DX * DX + DY * DY);

			float Shade = 0.0f;
			float Alpha = 0.0f;

			if (Distance >= Lens)
			{
				// body of the scope: nearly black, a lighter bevel just outside the lens, a touch of light on its upper left rim
				const float Bevel = FMath::Exp(-FMath::Square((Distance - (Lens + 7.0f)) / 5.0f));
				const float TowardLight = FMath::Max((-0.6f * DX - 0.8f * DY) / FMath::Max(Distance, 1.0f), 0.0f);
				const float Rim = FMath::Square(TowardLight) * FMath::Exp(-FMath::Square((Distance - (Outer - 5.0f)) / 4.0f));

				Shade = 0.035f + 0.10f * Bevel + 0.12f * Rim;
				Alpha = FMath::Clamp(Outer - Distance, 0.0f, 1.0f);
			}
			else
			{
				// shadow of the tube at the edge of the lens
				Alpha = 0.82f * FMath::SmoothStep(Lens * 0.80f, Lens, Distance);

				// reflection on the glass: a thin arc on the upper left, barely there
				const float Arc = FMath::Exp(-FMath::Square((Distance - Lens * 0.93f) / 5.0f)) * FMath::Square(FMath::Max((-0.7f * DX - 0.7f * DY) / FMath::Max(Distance, 1.0f), 0.0f));

				if (Arc > 0.02f)
				{
					Shade = FMath::Lerp(Shade, 0.9f, 0.10f * Arc);
					Alpha = FMath::Max(Alpha, 0.10f * Arc);
				}

				// reticle: a fine cross, a dot every seven hundredths of the radius, posts that widen toward the edge
				const float Along = FMath::Max(FMath::Abs(DX), FMath::Abs(DY));
				const float Across = FMath::Min(FMath::Abs(DX), FMath::Abs(DY));
				float Reticle = 0.0f;

				if (Along > Lens * 0.012f && Along <= Lens * 0.55f)
				{
					Reticle = FMath::Clamp(1.4f - Across, 0.0f, 1.0f);

					const float Step = Lens * 0.07f;
					const float ToDot = FMath::Abs(Along - FMath::RoundToFloat(Along / Step) * Step);
					Reticle = FMath::Max(Reticle, FMath::Clamp(3.2f - FMath::Sqrt(ToDot * ToDot + Across * Across), 0.0f, 1.0f));
				}
				else if (Along > Lens * 0.55f)
				{
					const float HalfWidth = FMath::Lerp(1.4f, 6.0f, FMath::Clamp((Along - Lens * 0.55f) / (Lens * 0.12f), 0.0f, 1.0f));
					Reticle = FMath::Clamp(HalfWidth + 0.5f - Across, 0.0f, 1.0f);
				}

				// center dot
				Reticle = FMath::Max(Reticle, FMath::Clamp(2.2f - Distance, 0.0f, 1.0f));

				if (Reticle > 0.0f)
				{
					Shade = FMath::Lerp(Shade, 0.0f, Reticle);
					Alpha = FMath::Max(Alpha, 0.96f * Reticle);
				}
			}

			const uint8 Value = static_cast<uint8>(FMath::RoundToInt(FMath::Clamp(Shade, 0.0f, 1.0f) * 255.0f));
			Pixels[Y * Size + X] = FColor(Value, Value, Value, static_cast<uint8>(FMath::RoundToInt(FMath::Clamp(Alpha, 0.0f, 1.0f) * 255.0f)));
		}
	}

	Mip.BulkData.Unlock();
	Texture->UpdateResource();

	return Texture;
}

void UShooterWeaponHUD::UpdateScope(AShooterWeapon* Weapon)
{
	if (!ScopePanel || !ScopeImage)
	{
		return;
	}

	const APlayerController* PlayerController = GetOwningPlayer();
	AShooterCharacter* ShooterCharacter = PlayerController ? Cast<AShooterCharacter>(PlayerController->GetPawn()) : nullptr;
	const bool bShowScope = Weapon && ShooterCharacter && ShooterCharacter->IsScopeViewActive();

	if (bShowScope != bDisplayedScope)
	{
		bDisplayedScope = bShowScope;
		ScopePanel->SetVisibility(bShowScope ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		DisplayedZoomLevel = INDEX_NONE;
	}

	if (!bShowScope)
	{
		return;
	}

	// Lot 21: the view around the lens is blurred and darkened by the character, which needs the radius of the lens on screen
	ShooterCharacter->SetScopeLensRadius(0.5f * ScopeScreenHeightRatio * ShooterWeaponHUDLayout::ScopeLensShare);

	// the body of the scope is a little larger than the screen is high: its lens fills nearly all of the height
	const FVector2D ViewportSize = UWidgetLayoutLibrary::GetViewportSize(this);
	const float ViewportScale = UWidgetLayoutLibrary::GetViewportScale(this);

	if (ViewportScale > 0.0f)
	{
		const FVector2D Screen = ViewportSize / ViewportScale;

		if (!Screen.Equals(DisplayedScopeScreen, 0.5f))
		{
			DisplayedScopeScreen = Screen;

			const float Diameter = Screen.Y * ScopeScreenHeightRatio;
			const float Left = (Screen.X - Diameter) * 0.5f;
			const float Top = (Screen.Y - Diameter) * 0.5f;

			if (UCanvasPanelSlot* ImageSlot = Cast<UCanvasPanelSlot>(ScopeImage->Slot))
			{
				ImageSlot->SetPosition(FVector2D(Left, Top));
				ImageSlot->SetSize(FVector2D(Diameter, Diameter));
			}

			if (UCanvasPanelSlot* ZoomSlot = ScopeZoomText ? Cast<UCanvasPanelSlot>(ScopeZoomText->Slot) : nullptr)
			{
				ZoomSlot->SetPosition(FVector2D(0.0f, Diameter * 0.27f));
			}
		}
	}

	// zoom: magnification against the reference field of view
	const int32 ZoomLevel = Weapon->GetAimZoomLevel();

	if (ScopeZoomText && ZoomLevel != DisplayedZoomLevel)
	{
		DisplayedZoomLevel = ZoomLevel;
		const float FieldOfView = FMath::Max(Weapon->GetAimFieldOfView(), 1.0f);
		const float Magnification = FMath::Tan(FMath::DegreesToRadians(ScopeMagnificationReference * 0.5f)) / FMath::Tan(FMath::DegreesToRadians(FieldOfView * 0.5f));

		ScopeZoomText->SetText(Weapon->HasAimZoomLevels()
			? FText::Format(LOCTEXT("ScopeZoom", "x{0}   {1}/{2}"), FText::AsNumber(FMath::RoundToInt(Magnification)), FText::AsNumber(ZoomLevel + 1), FText::AsNumber(Weapon->GetNumAimZoomLevels()))
			: FText::Format(LOCTEXT("ScopeFixed", "x{0}"), FText::AsNumber(FMath::RoundToInt(Magnification))));
	}
}

void UShooterWeaponHUD::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	AShooterWeapon* Weapon = GetDisplayedWeapon();

	UpdateAmmo(Weapon);
	UpdateCrosshair(Weapon);
	UpdateScope(Weapon);
	UpdateHitMarker(InDeltaTime);
	UpdateHealth(InDeltaTime);
	UpdateDamageIndicator();

	ShooterUIStyle::TickTweens(Tweens, InDeltaTime);
}

void UShooterWeaponHUD::ShowWeaponIdentity(AShooterWeapon* Weapon)
{
	// Lot 18: the class of the player (class mode only)
	if (ClassText)
	{
		const UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this);
		const FShooterClassInfo* ClassInfo = GameInstance ? GameInstance->GetSelectedClassInfo() : nullptr;
		ClassText->SetText(ClassInfo ? FText::Format(LOCTEXT("ClassTag", "CLASSE {0}"), ClassInfo->DisplayName) : FText::GetEmpty());
		ClassText->SetVisibility(ClassInfo ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	// BP_ShooterWeapon_SMG_C -> SMG: silhouette T_UI_Weapon_SMG and the type of the weapon
	FString Key = Weapon->GetClass()->GetName();
	Key.RemoveFromStart(TEXT("BP_ShooterWeapon_"));
	Key.RemoveFromEnd(TEXT("_C"));

	if (WeaponIcon)
	{
		UTexture2D* Silhouette = ShooterUIStyle::GetTexture(TEXT("Weapons"), *FString::Printf(TEXT("T_UI_Weapon_%s"), *Key));
		WeaponIcon->SetVisibility(Silhouette ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);

		if (Silhouette)
		{
			WeaponIcon->SetBrushFromTexture(Silhouette, false);

			FSlateBrush Brush = WeaponIcon->GetBrush();
			Brush.ImageSize = FVector2D(176.0f, 66.0f);
			WeaponIcon->SetBrush(Brush);
		}
	}

	if (WeaponTypeText)
	{
		FText Type;

		if (Key == TEXT("Rifle"))
		{
			Type = LOCTEXT("TypeRifle", "FUSIL D'ASSAUT");
		}
		else if (Key == TEXT("Pistol"))
		{
			Type = LOCTEXT("TypePistol", "PISTOLET");
		}
		else if (Key == TEXT("SMG"))
		{
			Type = LOCTEXT("TypeSMG", "PISTOLET-MITRAILLEUR");
		}
		else if (Key == TEXT("SR96"))
		{
			Type = LOCTEXT("TypeSniper", "FUSIL DE PRÉCISION");
		}
		else if (Key == TEXT("AK47") || Key == TEXT("AKS"))
		{
			Type = LOCTEXT("TypeAK", "FUSIL D'ASSAUT");
		}
		else if (Key == TEXT("GrenadeLauncher"))
		{
			Type = LOCTEXT("TypeLauncher", "LANCE-GRENADES");
		}
		else if (Key == TEXT("Shotgun"))
		{
			Type = LOCTEXT("TypeShotgun", "FUSIL À POMPE");
		}
		else if (Key == TEXT("LMG"))
		{
			Type = LOCTEXT("TypeLMG", "MITRAILLEUSE LÉGÈRE");
		}

		// fire mode from the weapon itself; the SR96 cycles its bolt by hand, the shotgun is pumped
		const FText Mode = Weapon->IsFullAuto() ? LOCTEXT("ModeAuto", "AUTO")
			: (Key == TEXT("SR96") ? LOCTEXT("ModeBolt", "À VERROU") : (Key == TEXT("Shotgun") ? LOCTEXT("ModePump", "À POMPE") : LOCTEXT("ModeSemi", "SEMI-AUTO")));

		WeaponTypeText->SetText(Type.IsEmpty() ? Mode : FText::Format(LOCTEXT("TypeAndMode", "{0}  ·  {1}"), Type, Mode));
	}
}

void UShooterWeaponHUD::UpdateHealth(float DeltaTime)
{
	const APlayerController* PlayerController = GetOwningPlayer();
	const AShooterCharacter* ShooterCharacter = PlayerController ? Cast<AShooterCharacter>(PlayerController->GetPawn()) : nullptr;

	const bool bShow = ShooterCharacter != nullptr;

	if (HealthPanel && bShow != bDisplayedHealthPanel)
	{
		bDisplayedHealthPanel = bShow;
		HealthPanel->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	// Lot 18: spawn protection
	if (ProtectionText)
	{
		const ESlateVisibility Protection = (ShooterCharacter && ShooterCharacter->IsSpawnProtected()) ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
		if (ProtectionText->GetVisibility() != Protection)
		{
			ProtectionText->SetVisibility(Protection);
		}
	}

	const float Step = FMath::Min(DeltaTime, 1.0f / 30.0f);

	if (!ShooterCharacter || !HealthText || !HealthBar)
	{
		DamageFlash = 0.0f;

		if (DamageVignette)
		{
			DamageVignette->SetRenderOpacity(0.0f);
		}

		return;
	}

	const float MaxHP = FMath::Max(ShooterCharacter->GetMaxHP(), 1.0f);
	const float HP = FMath::Max(ShooterCharacter->GetCurrentHP(), 0.0f);
	const float Ratio = HP / MaxHP;
	const bool bCritical = Ratio > 0.0f && Ratio <= CriticalHealthRatio;

	if (HP != DisplayedHealth)
	{
		// damage taken: flash the screen edges, in proportion to the loss (a respawn refills without a flash)
		if (DisplayedHealth >= 0.0f && HP < DisplayedHealth)
		{
			// Lot 20: a quieter flash (it reached three quarters of the full red on the edges after two hits)
			DamageFlash = FMath::Clamp(DamageFlash + 0.28f + 1.2f * (DisplayedHealth - HP) / MaxHP, 0.0f, 1.0f);
		}
		else
		{
			HealthTrail = Ratio;
		}

		DisplayedHealth = HP;

		HealthText->SetText(FText::AsNumber(FMath::CeilToInt(HP)));
		HealthBar->SetPercent(Ratio);

		const FLinearColor BarColor = bCritical || Ratio <= 0.0f ? ShooterUIStyle::Enemy : (Ratio <= 0.5f ? ShooterUIStyle::Accent : ShooterUIStyle::Text);
		HealthBar->SetFillColorAndOpacity(BarColor);
		HealthText->SetColorAndOpacity(FSlateColor(bCritical ? ShooterUIStyle::Enemy : ShooterUIStyle::Text));

		if (HealthIcon)
		{
			HealthIcon->SetColorAndOpacity(bCritical ? ShooterUIStyle::Enemy : ShooterUIStyle::Steel);
		}

		if (CriticalText)
		{
			CriticalText->SetVisibility(bCritical ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Hidden);
		}
	}

	// the trail catches up with the health after a short hold
	if (HealthTrail > Ratio && HealthTrailBar)
	{
		HealthTrail = FMath::Max(Ratio, HealthTrail - Step * 0.6f);
		HealthTrailBar->SetPercent(HealthTrail);
	}
	else if (HealthTrailBar && HealthTrailBar->GetPercent() != Ratio)
	{
		HealthTrail = Ratio;
		HealthTrailBar->SetPercent(Ratio);
	}

	// screen edges: the flash fades out; a slow, discreet pulse while critical
	DamageFlash = FMath::Max(0.0f, DamageFlash - Step * 1.6f);
	float Edges = DamageFlash * 0.5f;

	if (bCritical)
	{
		CriticalPulseTime += Step;
		Edges = FMath::Max(Edges, 0.15f + 0.06f * FMath::Sin(CriticalPulseTime * 4.0f));
	}
	else
	{
		CriticalPulseTime = 0.0f;
	}

	if (DamageVignette && !FMath::IsNearlyEqual(DamageVignette->GetRenderOpacity(), Edges, 0.002f))
	{
		DamageVignette->SetRenderOpacity(Edges);
	}
}

AShooterWeapon* UShooterWeaponHUD::GetDisplayedWeapon() const
{
	const APlayerController* PlayerController = GetOwningPlayer();
	const AShooterCharacter* ShooterCharacter = PlayerController ? Cast<AShooterCharacter>(PlayerController->GetPawn()) : nullptr;

	if (!ShooterCharacter || ShooterCharacter->IsDead())
	{
		return nullptr;
	}

	AShooterWeapon* Weapon = ShooterCharacter->GetCurrentWeapon();
	return IsValid(Weapon) ? Weapon : nullptr;
}

void UShooterWeaponHUD::UpdateAmmo(AShooterWeapon* Weapon)
{
	if (!AmmoPanel)
	{
		return;
	}

	// show or hide the weapon widgets
	const bool bEquipped = Weapon != nullptr;

	if (bEquipped != bDisplayedEquipped)
	{
		bDisplayedEquipped = bEquipped;

		AmmoPanel->SetVisibility(bEquipped ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	if (!bEquipped)
	{
		DisplayedWeapon.Reset();
		return;
	}

	// weapon switched: refresh everything, short slide in of the panel
	if (DisplayedWeapon.Get() != Weapon)
	{
		DisplayedWeapon = Weapon;
		WeaponNameText->SetText(Weapon->GetWeaponName());
		ShowWeaponIdentity(Weapon);

		Tweens.Add(ShooterUIStyle::MakeEnterTween(AmmoPanel, FVector2D(36.0f, 0.0f), 0.2f));

		DisplayedMagazine = INDEX_NONE;
		DisplayedReserve = INDEX_NONE;
		DisplayedGap = -1.0f;
	}

	const int32 Magazine = Weapon->GetBulletCount();

	if (Magazine != DisplayedMagazine)
	{
		DisplayedMagazine = Magazine;
		MagazineText->SetText(FText::AsNumber(Magazine));

		// empty and low magazine warnings
		const int32 LowAmmoThreshold = FMath::CeilToInt(Weapon->GetMagazineSize() * LowAmmoRatio);
		const FLinearColor& AmmoColor = (Magazine <= 0) ? ShooterUIStyle::EnemyColor : ((Magazine <= LowAmmoThreshold) ? ShooterUIStyle::WarningColor : ShooterUIStyle::TextColor);
		MagazineText->SetColorAndOpacity(FSlateColor(AmmoColor));
	}

	// INDEX_NONE - 1 stands for an infinite reserve
	const int32 Reserve = Weapon->HasInfiniteReserveAmmo() ? INDEX_NONE - 1 : Weapon->GetReserveAmmo();

	if (Reserve != DisplayedReserve)
	{
		DisplayedReserve = Reserve;

		ReserveText->SetText(Weapon->HasInfiniteReserveAmmo()
			? FText::FromString(TEXT("/ ∞"))
			: FText::Format(LOCTEXT("Reserve", "/ {0}"), FText::AsNumber(Reserve)));
	}

	// reload progress
	const bool bReloading = Weapon->IsReloading();

	if (bReloading != bDisplayedReloading)
	{
		bDisplayedReloading = bReloading;
		ReloadRow->SetVisibility(bReloading ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	if (bReloading && ReloadBar)
	{
		ReloadBar->SetPercent(Weapon->GetReloadProgress());
	}

	// empty magazine and no reload yet: the reload key of the player
	if (ReloadHintText)
	{
		// Lot 18: also when the magazine runs low (orange), the empty one stays red
		const bool bCanReload = !bReloading && (Weapon->HasInfiniteReserveAmmo() || Weapon->GetReserveAmmo() > 0);
		const bool bEmpty = Magazine <= 0 && bCanReload;
		const bool bLow = !bEmpty && bCanReload && Weapon->GetMagazineSize() > 3 && Magazine <= FMath::CeilToInt(Weapon->GetMagazineSize() * LowAmmoRatio);
		const bool bShowHint = bEmpty || bLow;
		const ESlateVisibility HintVisibility = bShowHint ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;

		if (ReloadHintText->GetVisibility() != HintVisibility || (bShowHint && bLow != bLowAmmoHint))
		{
			if (bShowHint)
			{
				const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();
				const FKey Key = Settings ? Settings->GetKey(EStrikeForceKeyAction::Reload) : EKeys::R;
				const FText KeyName = UStrikeForceUserSettings::GetKeyDisplayName(Key);
				ReloadHintText->SetText(bLow ? FText::Format(LOCTEXT("LowAmmoHint", "MUNITIONS FAIBLES · RECHARGER [{0}]"), KeyName)
					: FText::Format(LOCTEXT("ReloadHint", "CHARGEUR VIDE · RECHARGER [{0}]"), KeyName));
				ReloadHintText->SetColorAndOpacity(FSlateColor(bLow ? ShooterUIStyle::WarningColor : ShooterUIStyle::EnemyColor));
				bLowAmmoHint = bLow;
			}

			ReloadHintText->SetVisibility(HintVisibility);
		}
	}

	// scope zoom level, while the scoped weapon is held
	if (ZoomText)
	{
		const bool bZoom = Weapon->HasAimZoomLevels();
		const ESlateVisibility ZoomVisibility = bZoom ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;

		if (ZoomText->GetVisibility() != ZoomVisibility)
		{
			ZoomText->SetVisibility(ZoomVisibility);
		}

		if (bZoom)
		{
			const float FieldOfView = FMath::Max(Weapon->GetAimFieldOfView(), 1.0f);
			const float Magnification = FMath::Tan(FMath::DegreesToRadians(ScopeMagnificationReference * 0.5f)) / FMath::Tan(FMath::DegreesToRadians(FieldOfView * 0.5f));
			ZoomText->SetText(FText::Format(LOCTEXT("ZoomLevel", "LUNETTE x{0} · NIVEAU {1}/{2}"), FText::AsNumber(FMath::RoundToInt(Magnification)),
				FText::AsNumber(Weapon->GetAimZoomLevel() + 1), FText::AsNumber(Weapon->GetNumAimZoomLevels())));
		}
	}
}

void UShooterWeaponHUD::UpdateCrosshair(AShooterWeapon* Weapon)
{
	if (!Crosshair || CrosshairLineSlots.Num() != 4)
	{
		return;
	}

	// no crosshair without a weapon, nor while aiming with a scoped weapon
	const bool bShowCrosshair = Weapon && !(Weapon->IsAiming() && Weapon->ShouldHideCrosshairWhileAiming());

	if (bShowCrosshair != bDisplayedCrosshair)
	{
		bDisplayedCrosshair = bShowCrosshair;
		Crosshair->SetVisibility(bShowCrosshair ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	if (!bShowCrosshair)
	{
		return;
	}

	// the crosshair fades out while sprinting: no firing from a sprint
	const APlayerController* PlayerController = GetOwningPlayer();
	const AShooterCharacter* ShooterCharacter = PlayerController ? Cast<AShooterCharacter>(PlayerController->GetPawn()) : nullptr;
	const float CrosshairOpacity = ShooterCharacter ? 1.0f - ShooterCharacter->GetSprintAlpha() : 1.0f;

	if (!FMath::IsNearlyEqual(Crosshair->GetRenderOpacity(), CrosshairOpacity, 0.01f))
	{
		Crosshair->SetRenderOpacity(CrosshairOpacity);
	}

	// project the spread cone on the screen
	const float FieldOfView = (PlayerController && PlayerController->PlayerCameraManager) ? PlayerController->PlayerCameraManager->GetFOVAngle() : 90.0f;

	const FVector2D ViewportSize = UWidgetLayoutLibrary::GetViewportSize(this);
	const float ViewportScale = UWidgetLayoutLibrary::GetViewportScale(this);

	if (ViewportSize.X <= 0.0f || ViewportScale <= 0.0f || FieldOfView <= 0.0f)
	{
		return;
	}

	const float HalfScreenWidth = (ViewportSize.X / ViewportScale) * 0.5f;
	const float SpreadTan = FMath::Tan(FMath::DegreesToRadians(Weapon->GetCurrentSpread()));
	const float HalfFovTan = FMath::Tan(FMath::DegreesToRadians(FieldOfView * 0.5f));

	const float Gap = FMath::Clamp(CrosshairMinGap + HalfScreenWidth * SpreadTan / HalfFovTan, CrosshairMinGap, 250.0f);

	// skip sub-pixel changes
	if (FMath::Abs(Gap - DisplayedGap) < 0.25f)
	{
		return;
	}

	DisplayedGap = Gap;

	const float LineCenter = Gap + CrosshairLineLength * 0.5f;

	CrosshairLineSlots[0]->SetPosition(FVector2D(0.0f, -LineCenter));
	CrosshairLineSlots[1]->SetPosition(FVector2D(0.0f, LineCenter));
	CrosshairLineSlots[2]->SetPosition(FVector2D(-LineCenter, 0.0f));
	CrosshairLineSlots[3]->SetPosition(FVector2D(LineCenter, 0.0f));
}

void UShooterWeaponHUD::ShowHitMarker(bool bKill, bool bHeadshot)
{
	if (!HitMarker)
	{
		return;
	}

	HitMarkerShownDuration = bKill ? KillMarkerDuration : (bHeadshot ? KillMarkerDuration : HitMarkerDuration);
	HitMarkerTimeLeft = HitMarkerShownDuration;

	// Lot 16: a headshot is orange and wider; a kill stays red
	const FLinearColor& MarkerColor = bKill ? ShooterUIStyle::EnemyColor : (bHeadshot ? ShooterUIStyle::Accent : ShooterWeaponHUDLayout::ReticleColor);

	// Lot 20: the marker pops: it appears larger and settles to its size in a few frames (UpdateHitMarker). Wider for a kill
	HitMarkerBaseScale = bHeadshot ? 1.45f : (bKill ? 1.3f : 1.0f);
	HitMarker->SetRenderScale(FVector2D(HitMarkerBaseScale * (1.0f + ShooterWeaponHUDLayout::HitMarkerPop)));

	if (bHeadshot && HeadshotText)
	{
		HeadshotTimeLeft = 0.9f;
		HeadshotText->SetRenderOpacity(1.0f);
		HeadshotText->SetVisibility(ESlateVisibility::HitTestInvisible);
	}

	for (UBorder* Line : HitMarkerLines)
	{
		Line->SetBrushColor(MarkerColor);
	}

	HitMarker->SetRenderOpacity(1.0f);
	HitMarker->SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UShooterWeaponHUD::UpdateHitMarker(float DeltaTime)
{
	// Lot 16: HEADSHOT fades in its last third
	if (HeadshotTimeLeft > 0.0f && HeadshotText)
	{
		HeadshotTimeLeft -= DeltaTime;

		if (HeadshotTimeLeft <= 0.0f)
		{
			HeadshotText->SetVisibility(ESlateVisibility::Collapsed);
		}
		else
		{
			HeadshotText->SetRenderOpacity(FMath::Clamp(HeadshotTimeLeft / 0.3f, 0.0f, 1.0f));
		}
	}

	if (HitMarkerTimeLeft <= 0.0f || !HitMarker)
	{
		return;
	}

	HitMarkerTimeLeft -= DeltaTime;

	if (HitMarkerTimeLeft <= 0.0f)
	{
		HitMarker->SetVisibility(ESlateVisibility::Collapsed);
		return;
	}

	// Lot 20: settles from its popped size, then fades out over the second half of its time
	const float Age = HitMarkerShownDuration - HitMarkerTimeLeft;
	const float Pop = FMath::Square(1.0f - FMath::Clamp(Age / ShooterWeaponHUDLayout::HitMarkerPopTime, 0.0f, 1.0f));
	HitMarker->SetRenderScale(FVector2D(HitMarkerBaseScale * (1.0f + ShooterWeaponHUDLayout::HitMarkerPop * Pop)));
	HitMarker->SetRenderOpacity(FMath::Clamp(2.0f * HitMarkerTimeLeft / HitMarkerShownDuration, 0.0f, 1.0f));
}

void UShooterWeaponHUD::NativeConstruct()
{
	Super::NativeConstruct();

	// Lot 16: the frame rate counter follows its setting, refreshed by a timer (no work per frame)
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		FpsSettingsHandle = Settings->OnSettingsChanged.AddUObject(this, &UShooterWeaponHUD::HandleSettingsChanged);
	}

	HandleSettingsChanged();
}

void UShooterWeaponHUD::NativeDestruct()
{
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		Settings->OnSettingsChanged.Remove(FpsSettingsHandle);
	}

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(FpsTimer);
	}

	Super::NativeDestruct();
}

void UShooterWeaponHUD::HandleSettingsChanged()
{
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();
	const bool bShow = Settings && Settings->GetShowFPS();
	UWorld* World = GetWorld();

	if (!FpsText || !World)
	{
		return;
	}

	if (bShow && !World->GetTimerManager().IsTimerActive(FpsTimer))
	{
		World->GetTimerManager().SetTimer(FpsTimer, this, &UShooterWeaponHUD::UpdateFpsCounter, 0.5f, true);
	}
	else if (!bShow)
	{
		World->GetTimerManager().ClearTimer(FpsTimer);
	}

	FpsText->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	UpdateFpsCounter();
}

void UShooterWeaponHUD::UpdateDamageIndicator()
{
	const APlayerController* PlayerController = GetOwningPlayer();
	const AShooterCharacter* ShooterCharacter = PlayerController ? Cast<AShooterCharacter>(PlayerController->GetPawn()) : nullptr;

	if (!DamageIndicator || DamageIndicatorBars.Num() != 3)
	{
		return;
	}

	const UWorld* World = GetWorld();
	const float Age = (ShooterCharacter && World) ? static_cast<float>(World->GetTimeSeconds() - ShooterCharacter->GetLastDamageTime()) : 1000.0f;
	const FVector Direction = ShooterCharacter ? ShooterCharacter->GetLastDamageDirection() : FVector::ZeroVector;
	const bool bShow = Age < DamageIndicatorDuration && !Direction.IsNearlyZero() && !ShooterCharacter->IsDead();

	if (!bShow)
	{
		if (DamageIndicator->GetVisibility() != ESlateVisibility::Collapsed)
		{
			DamageIndicator->SetVisibility(ESlateVisibility::Collapsed);
		}
		return;
	}

	DamageIndicator->SetVisibility(ESlateVisibility::HitTestInvisible);

	// angle of the source relative to the view: 0 ahead (top of the screen), clockwise
	const float ViewYaw = PlayerController->GetControlRotation().Yaw;
	const float SourceYaw = FMath::RadiansToDegrees(FMath::Atan2(Direction.Y, Direction.X));
	const float Relative = FMath::DegreesToRadians(FRotator::NormalizeAxis(SourceYaw - ViewYaw));

	// three segments along the arc, the middle one longer
	const float Spread = 0.20f;
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float Angle = Relative + (Index - 1) * Spread;
		const FVector2D Offset(FMath::Sin(Angle) * DamageIndicatorRadius, -FMath::Cos(Angle) * DamageIndicatorRadius);

		if (UCanvasPanelSlot* BarSlot = Cast<UCanvasPanelSlot>(DamageIndicatorBars[Index]->Slot))
		{
			BarSlot->SetPosition(Offset);
		}
		DamageIndicatorBars[Index]->SetRenderTransformAngle(FMath::RadiansToDegrees(Angle));
	}

	// full for a moment, then fades
	const float Fade = FMath::Clamp(1.0f - (Age - 0.35f) / FMath::Max(DamageIndicatorDuration - 0.35f, 0.1f), 0.0f, 1.0f);
	DamageIndicator->SetRenderOpacity(0.9f * Fade);
}

void UShooterWeaponHUD::UpdateFpsCounter()
{
	if (!FpsText || FpsText->GetVisibility() == ESlateVisibility::Collapsed)
	{
		return;
	}

	// the engine's average frame rate (the one stat fps shows), real game frames
	FpsText->SetText(FText::Format(LOCTEXT("FpsCounter", "FPS : {0}"), FText::AsNumber(FMath::RoundToInt(GAverageFPS))));
}

FText UShooterWeaponHUD::GetFpsCounterText() const
{
	return FpsText && FpsText->GetVisibility() != ESlateVisibility::Collapsed ? FpsText->GetText() : FText::GetEmpty();
}

#undef LOCTEXT_NAMESPACE
