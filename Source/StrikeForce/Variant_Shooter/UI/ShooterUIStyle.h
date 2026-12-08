// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateColorBrush.h"
#include "Components/Button.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "Sound/SlateSound.h"
#include "StrikeForceAudioSettings.h"

class UBorder;
class UImage;
class UProgressBar;
class UTexture2D;
class UVerticalBox;
class UHorizontalBox;
class UWidget;

/**
 *  Shared look of the Strike Force UI built in C++ (menus, settings, match HUD, scoreboard, end of match screen).
 *  Lot 13: palette and typography of the art direction board (Docs/ArtDirection), and the reusable pieces every screen
 *  is made of: texts, panels, section headers, separators, icons, bars, badges, buttons, tweens.
 *  Palette: graphite surfaces, steel greys, orange for the active elements and the important actions, blue for the allies,
 *  red-orange for the enemies and the alerts. The colors are used with a hierarchy: orange stays rare.
 */
namespace ShooterUIStyle
{
	/** Linear color from an sRGB hex code, as written in the art direction */
	inline FLinearColor FromHex(const TCHAR* Hex, float Alpha = 1.0f)
	{
		return FLinearColor::FromSRGBColor(FColor::FromHex(Hex)).CopyWithNewOpacity(Alpha);
	}

	//~ Palette (art direction board)

	/** Very dark graphite: backgrounds */
	inline const FLinearColor Background = FromHex(TEXT("141719"));

	/** Secondary surface: panels, buttons */
	inline const FLinearColor Surface = FromHex(TEXT("202529"));

	/** Light surface: hovered rows and buttons */
	inline const FLinearColor SurfaceLight = FromHex(TEXT("30383E"));

	/** Steel grey: icons, borders, inactive elements */
	inline const FLinearColor Steel = FromHex(TEXT("8C969E"));

	/** Main text */
	inline const FLinearColor Text = FromHex(TEXT("E9EDF0"));

	/** Secondary text: labels, descriptions */
	inline const FLinearColor TextMuted = FromHex(TEXT("9AA4AC"));

	/** Main orange: active elements, important actions */
	inline const FLinearColor Accent = FromHex(TEXT("F28C18"));

	/** Allies */
	inline const FLinearColor Ally = FromHex(TEXT("55B8F0"));

	/** Enemies and alerts */
	inline const FLinearColor Enemy = FromHex(TEXT("EB654D"));

	/** Confirmations (objective reached, settings applied) */
	inline const FLinearColor Success = FromHex(TEXT("5CC98A"));

	//~ Names used by the screens written before Lot 13: they now follow the palette

	inline const FLinearColor AllyColor = Ally;
	inline const FLinearColor EnemyColor = Enemy;
	inline const FLinearColor TextColor = Text;
	inline const FLinearColor MutedTextColor = TextMuted;
	inline const FLinearColor WarningColor = Accent;
	inline const FLinearColor PanelColor = Background.CopyWithNewOpacity(0.72f);
	inline const FLinearColor SeparatorColor(1.0f, 1.0f, 1.0f, 0.10f);
	inline const FLinearColor AccentColor = Accent;
	inline const FLinearColor MenuPanelColor = Background.CopyWithNewOpacity(0.97f);
	inline const FLinearColor ButtonColor = Surface.CopyWithNewOpacity(0.96f);
	inline const FLinearColor ButtonHoverColor = SurfaceLight;

	//~ Typography: Roboto (engine font, Apache 2.0), imported in /Game/UI/Fonts so that it is cooked with the game

	enum class EFont : uint8
	{
		/** Black: titles, logo, big numbers */
		Display,
		/** Bold condensed: headings, labels, numbers of the HUD */
		Heading,
		/** Bold: buttons, values */
		Bold,
		/** Medium: list rows */
		Medium,
		/** Regular: descriptions */
		Regular,
		/** Light: large secondary numbers */
		Light
	};

	/** Font of the Strike Force UI. Falls back to the engine default font if the font faces are missing */
	STRIKEFORCE_API FSlateFontInfo GetFont(EFont Font, float Size, int32 LetterSpacing = 0);

	/** Creates a centered text block (bold or regular). Kept for the screens written before Lot 13 */
	STRIKEFORCE_API UTextBlock* MakeText(UWidgetTree* WidgetTree, const FText& InText, float Size, const FLinearColor& Color, bool bBold = true, int32 LetterSpacing = 0);

	/** Creates a text block with a font of the UI, aligned as asked */
	STRIKEFORCE_API UTextBlock* MakeLabel(UWidgetTree* WidgetTree, const FText& InText, EFont Font, float Size, const FLinearColor& Color, int32 LetterSpacing = 0, ETextJustify::Type Justify = ETextJustify::Left, bool bShadow = true);

	//~ Textures of /Game/UI/Textures (loaded once, kept alive)

	/** Returns a texture of /Game/UI/Textures/<Folder>/<Name>, or nullptr */
	STRIKEFORCE_API UTexture2D* GetTexture(const TCHAR* Folder, const TCHAR* Name);

	/** Icon of /Game/UI/Textures/Icons/T_UI_Icon_<Name> */
	inline UTexture2D* GetIcon(const TCHAR* Name) { return GetTexture(TEXT("Icons"), *FString::Printf(TEXT("T_UI_Icon_%s"), Name)); }

	//~ Building blocks

	/** Image of a texture at a given size, tinted */
	STRIKEFORCE_API UImage* MakeImage(UWidgetTree* WidgetTree, UTexture2D* Texture, const FVector2D& Size, const FLinearColor& Tint);

	/** Flat panel */
	STRIKEFORCE_API UBorder* MakePanel(UWidgetTree* WidgetTree, const FLinearColor& Color, const FMargin& Padding);

	/** Solid rectangle of a given size (accent bars, separators, swatches) */
	STRIKEFORCE_API USizeBox* MakeBar(UWidgetTree* WidgetTree, const FLinearColor& Color, float Width, float Height, UBorder** OutBorder = nullptr);

	/** Thin separator line. Width or height 0 fills */
	STRIKEFORCE_API USizeBox* MakeSeparator(UWidgetTree* WidgetTree, bool bVertical, float Length);

	/** Section header: orange accent bar, title, line under it */
	STRIKEFORCE_API UVerticalBox* MakeSectionHeader(UWidgetTree* WidgetTree, const FText& Title, UTexture2D* Icon = nullptr);

	/** Flat progress bar (health, reload): background and fill colors */
	STRIKEFORCE_API UProgressBar* MakeProgressBar(UWidgetTree* WidgetTree, const FLinearColor& FillColor, const FLinearColor& BackgroundColor, FName Name = NAME_None);

	/** Keyboard or gamepad key cap: a small framed label (input hints, key lists) */
	STRIKEFORCE_API UBorder* MakeKeyCap(UWidgetTree* WidgetTree, const FText& Key, float Size = 11.0f);

	/** Status badge: colored icon and label on a dark panel, with a colored left edge */
	STRIKEFORCE_API UBorder* MakeBadge(UWidgetTree* WidgetTree, UTexture2D* Icon, const FText& Label, const FLinearColor& Color);

	//~ Buttons (UButton based, for dense controls: key rows, selectors, footer)

	/** Slate sound of an interface sound of the audio settings. Empty if the asset is missing */
	STRIKEFORCE_API FSlateSound GetInterfaceSlateSound(EStrikeForceUISound Sound);

	/**
	 *  Sounds of a button: a light tick when it gets the focus, PressSound when it is pressed. Slate plays them, as
	 *  interface sounds (also while the game is paused). One sound per press: a button with its own meaning (apply,
	 *  back...) gets that sound instead of the generic one
	 */
	STRIKEFORCE_API void SetButtonSounds(UButton* Button, EStrikeForceUISound PressSound);

	/** Style of the UI buttons: dark surface, lighter with an orange outline when hovered, orange when pressed */
	STRIKEFORCE_API FButtonStyle MakeButtonStyle(bool bPrimary = false);

	/**
	 *  Button with a text label, in a box of the given size. Returns the box to add to the layout.
	 *  The name lets Blueprints and tests find the button (UUserWidget::GetWidgetFromName). HoverColor is kept for the
	 *  screens written before Lot 13 and no longer used: all the buttons share the same hover state
	 */
	STRIKEFORCE_API USizeBox* MakeButton(UWidgetTree* WidgetTree, const FText& Label, const FLinearColor& HoverColor, UButton*& OutButton, UTextBlock** OutLabel = nullptr, float Width = 240.0f, float Height = 50.0f, float FontSize = 14.0f, FName WidgetName = NAME_None);

	/** Gives a button the look of the main action of a screen (orange) */
	STRIKEFORCE_API void MakePrimaryButton(UButton* Button);

	/**
	 *  Keyboard and gamepad focus of the UButtons: Slate shows the focused button with the hovered look only when the mouse
	 *  is over it. Update() gives the hovered look to the focused button, and its normal look back when it loses the focus.
	 *  Called by the screens while they are open (cheap: one focus test per button)
	 */
	struct STRIKEFORCE_API FFocusHighlighter
	{
		void Add(UButton* Button);
		void Update();
		void Reset();

	private:
		struct FEntry
		{
			TWeakObjectPtr<UButton> Button;
			FButtonStyle NormalStyle;
			bool bHighlighted = false;
		};
		TArray<FEntry> Entries;
	};

	//~ Tweens: short, eased transitions (panels appearing, pages, notifications). Render transform and opacity only

	struct STRIKEFORCE_API FTween
	{
		TWeakObjectPtr<UWidget> Widget;
		float Delay = 0.0f;
		float Duration = 0.2f;
		float Time = 0.0f;
		FVector2D FromOffset = FVector2D::ZeroVector;
		FVector2D ToOffset = FVector2D::ZeroVector;
		float FromOpacity = 0.0f;
		float ToOpacity = 1.0f;

		/** Advances the tween, applies it. Returns false once finished */
		bool Tick(float DeltaTime);

		/** Applies the start state right away */
		void ApplyStart();
	};

	/** Fade and slide in of a widget, from an offset */
	STRIKEFORCE_API FTween MakeEnterTween(UWidget* Widget, const FVector2D& FromOffset, float Duration = 0.22f, float Delay = 0.0f);

	/** Ticks a list of tweens and drops the finished ones */
	STRIKEFORCE_API void TickTweens(TArray<FTween>& Tweens, float DeltaTime);

	/** Formats a duration in seconds as MM:SS */
	inline FText FormatTime(int32 TotalSeconds)
	{
		TotalSeconds = FMath::Max(0, TotalSeconds);
		return FText::FromString(FString::Printf(TEXT("%02d:%02d"), TotalSeconds / 60, TotalSeconds % 60));
	}
}
