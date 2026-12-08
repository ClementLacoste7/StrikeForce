// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterUIStyle.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ProgressBar.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/FontFace.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "UObject/GCObject.h"

namespace ShooterUIStyle
{
	namespace
	{
		/** Assets the UI loaded: font faces and textures, kept alive for the whole session (a few hundred KB) */
		class FUIAssetCache : public FGCObject
		{
		public:
			TMap<FString, TObjectPtr<UObject>> Assets;
			TSharedPtr<const FCompositeFont> Font;
			bool bFontTried = false;

			static FUIAssetCache& Get()
			{
				static FUIAssetCache Cache;
				return Cache;
			}

			virtual void AddReferencedObjects(FReferenceCollector& Collector) override
			{
				Collector.AddReferencedObjects(Assets);
			}

			virtual FString GetReferencerName() const override
			{
				return TEXT("ShooterUIStyle::FUIAssetCache");
			}

			UObject* Load(const FString& Path)
			{
				if (TObjectPtr<UObject>* Found = Assets.Find(Path))
				{
					return *Found;
				}

				UObject* Asset = FSoftObjectPath(Path).TryLoad();
				Assets.Add(Path, Asset);
				return Asset;
			}
		};

		/** Typeface names of the composite font */
		const TCHAR* FontTypefaceName(EFont Font)
		{
			switch (Font)
			{
			case EFont::Display: return TEXT("Black");
			case EFont::Heading: return TEXT("BoldCondensed");
			case EFont::Bold: return TEXT("Bold");
			case EFont::Medium: return TEXT("Medium");
			case EFont::Light: return TEXT("Light");
			default: return TEXT("Regular");
			}
		}

		/** Composite font made of the Roboto faces of /Game/UI/Fonts. Null if one is missing */
		TSharedPtr<const FCompositeFont> GetCompositeFont()
		{
			FUIAssetCache& Cache = FUIAssetCache::Get();

			if (Cache.bFontTried)
			{
				return Cache.Font;
			}

			Cache.bFontTried = true;

			TSharedPtr<FCompositeFont> Composite = MakeShared<FCompositeFont>();
			const TCHAR* Styles[] = { TEXT("Black"), TEXT("BoldCondensed"), TEXT("Bold"), TEXT("Medium"), TEXT("Regular"), TEXT("Light") };

			for (const TCHAR* Style : Styles)
			{
				const FString Path = FString::Printf(TEXT("/Game/UI/Fonts/FF_Roboto_%s.FF_Roboto_%s"), Style, Style);
				UFontFace* Face = Cast<UFontFace>(Cache.Load(Path));

				if (!Face)
				{
					return nullptr;
				}

				FTypefaceEntry& Entry = Composite->DefaultTypeface.Fonts.Emplace_GetRef(FName(Style));
				Entry.Font = FFontData(Face);
			}

			Cache.Font = Composite;
			return Cache.Font;
		}
	}

	FSlateFontInfo GetFont(EFont Font, float Size, int32 LetterSpacing)
	{
		FSlateFontInfo Info;

		if (TSharedPtr<const FCompositeFont> Composite = GetCompositeFont())
		{
			Info = FSlateFontInfo(Composite, Size, FName(FontTypefaceName(Font)));
		}
		else
		{
			const bool bBold = Font == EFont::Display || Font == EFont::Heading || Font == EFont::Bold;
			Info = FCoreStyle::GetDefaultFontStyle(bBold ? FName("Bold") : FName("Regular"), Size);
		}

		Info.LetterSpacing = LetterSpacing;
		return Info;
	}

	UTextBlock* MakeLabel(UWidgetTree* WidgetTree, const FText& InText, EFont Font, float Size, const FLinearColor& Color, int32 LetterSpacing, ETextJustify::Type Justify, bool bShadow)
	{
		UTextBlock* TextBlock = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass());
		TextBlock->SetFont(GetFont(Font, Size, LetterSpacing));
		TextBlock->SetText(InText);
		TextBlock->SetColorAndOpacity(FSlateColor(Color));
		TextBlock->SetJustification(Justify);

		if (bShadow)
		{
			// soft shadow to keep the text readable over bright scenes
			TextBlock->SetShadowOffset(FVector2D(1.0f, 1.0f));
			TextBlock->SetShadowColorAndOpacity(FLinearColor(0.0f, 0.0f, 0.0f, 0.55f));
		}

		return TextBlock;
	}

	UTextBlock* MakeText(UWidgetTree* WidgetTree, const FText& InText, float Size, const FLinearColor& Color, bool bBold, int32 LetterSpacing)
	{
		// the condensed bold keeps the long labels of the menus compact
		return MakeLabel(WidgetTree, InText, bBold ? EFont::Heading : EFont::Regular, Size * (bBold ? 1.08f : 1.0f), Color, LetterSpacing, ETextJustify::Center);
	}

	UTexture2D* GetTexture(const TCHAR* Folder, const TCHAR* Name)
	{
		return Cast<UTexture2D>(FUIAssetCache::Get().Load(FString::Printf(TEXT("/Game/UI/Textures/%s/%s.%s"), Folder, Name, Name)));
	}

	UImage* MakeImage(UWidgetTree* WidgetTree, UTexture2D* Texture, const FVector2D& Size, const FLinearColor& Tint)
	{
		UImage* Image = WidgetTree->ConstructWidget<UImage>();

		if (Texture)
		{
			Image->SetBrushFromTexture(Texture, false);
		}

		// the brush size is the desired size of the image (a desired size override is lost before the Slate widget exists)
		FSlateBrush Brush = Image->GetBrush();
		Brush.ImageSize = Size;
		Image->SetBrush(Brush);
		Image->SetColorAndOpacity(Tint);
		return Image;
	}

	UBorder* MakePanel(UWidgetTree* WidgetTree, const FLinearColor& Color, const FMargin& Padding)
	{
		UBorder* Panel = WidgetTree->ConstructWidget<UBorder>();
		Panel->SetBrushColor(Color);
		Panel->SetPadding(Padding);
		return Panel;
	}

	USizeBox* MakeBar(UWidgetTree* WidgetTree, const FLinearColor& Color, float Width, float Height, UBorder** OutBorder)
	{
		UBorder* Fill = WidgetTree->ConstructWidget<UBorder>();
		Fill->SetBrushColor(Color);
		Fill->SetPadding(FMargin(0.0f));

		USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();

		if (Width > 0.0f)
		{
			Box->SetWidthOverride(Width);
		}

		if (Height > 0.0f)
		{
			Box->SetHeightOverride(Height);
		}

		Box->AddChild(Fill);

		if (OutBorder)
		{
			*OutBorder = Fill;
		}

		return Box;
	}

	USizeBox* MakeSeparator(UWidgetTree* WidgetTree, bool bVertical, float Length)
	{
		return bVertical ? MakeBar(WidgetTree, SeparatorColor, 1.0f, Length) : MakeBar(WidgetTree, SeparatorColor, Length, 1.0f);
	}

	UVerticalBox* MakeSectionHeader(UWidgetTree* WidgetTree, const FText& Title, UTexture2D* Icon)
	{
		UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>();

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();

		UHorizontalBoxSlot* BarSlot = Row->AddChildToHorizontalBox(MakeBar(WidgetTree, Accent, 3.0f, 14.0f));
		BarSlot->SetVerticalAlignment(VAlign_Center);
		BarSlot->SetPadding(FMargin(0.0f, 0.0f, 10.0f, 0.0f));

		if (Icon)
		{
			UHorizontalBoxSlot* IconSlot = Row->AddChildToHorizontalBox(MakeImage(WidgetTree, Icon, FVector2D(16.0f, 16.0f), Steel));
			IconSlot->SetVerticalAlignment(VAlign_Center);
			IconSlot->SetPadding(FMargin(0.0f, 0.0f, 8.0f, 0.0f));
		}

		UHorizontalBoxSlot* TitleSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Title, EFont::Heading, 14.0f, Text, 220));
		TitleSlot->SetVerticalAlignment(VAlign_Center);

		Box->AddChildToVerticalBox(Row);

		UVerticalBoxSlot* LineSlot = Box->AddChildToVerticalBox(MakeSeparator(WidgetTree, false, 0.0f));
		LineSlot->SetHorizontalAlignment(HAlign_Fill);
		LineSlot->SetPadding(FMargin(0.0f, 8.0f, 0.0f, 10.0f));

		return Box;
	}

	UProgressBar* MakeProgressBar(UWidgetTree* WidgetTree, const FLinearColor& FillColor, const FLinearColor& BackgroundColor, FName Name)
	{
		UProgressBar* Bar = WidgetTree->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(), Name);

		FProgressBarStyle Style;
		Style.SetBackgroundImage(FSlateColorBrush(BackgroundColor));
		Style.SetFillImage(FSlateColorBrush(FLinearColor::White));
		Style.SetMarqueeImage(FSlateColorBrush(FLinearColor::White));
		Bar->SetWidgetStyle(Style);
		Bar->SetFillColorAndOpacity(FillColor);
		Bar->SetPercent(1.0f);

		return Bar;
	}

	UBorder* MakeKeyCap(UWidgetTree* WidgetTree, const FText& Key, float Size)
	{
		UBorder* Cap = WidgetTree->ConstructWidget<UBorder>();
		Cap->SetBrush(FSlateRoundedBoxBrush(SurfaceLight, 3.0f, Steel.CopyWithNewOpacity(0.6f), 1.0f));
		Cap->SetPadding(FMargin(7.0f, 2.0f));
		Cap->SetHorizontalAlignment(HAlign_Center);
		Cap->SetVerticalAlignment(VAlign_Center);
		Cap->SetContent(MakeLabel(WidgetTree, Key, EFont::Bold, Size, Text, 40, ETextJustify::Center, false));
		return Cap;
	}

	UBorder* MakeBadge(UWidgetTree* WidgetTree, UTexture2D* Icon, const FText& Label, const FLinearColor& Color)
	{
		UBorder* Badge = WidgetTree->ConstructWidget<UBorder>();
		Badge->SetBrushColor(Background.CopyWithNewOpacity(0.82f));
		Badge->SetPadding(FMargin(0.0f));

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
		Badge->SetContent(Row);

		UHorizontalBoxSlot* EdgeSlot = Row->AddChildToHorizontalBox(MakeBar(WidgetTree, Color, 3.0f, 0.0f));
		EdgeSlot->SetVerticalAlignment(VAlign_Fill);

		if (Icon)
		{
			UHorizontalBoxSlot* IconSlot = Row->AddChildToHorizontalBox(MakeImage(WidgetTree, Icon, FVector2D(18.0f, 18.0f), Color));
			IconSlot->SetVerticalAlignment(VAlign_Center);
			IconSlot->SetPadding(FMargin(12.0f, 8.0f, 0.0f, 8.0f));
		}

		UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(MakeLabel(WidgetTree, Label, EFont::Heading, 14.0f, Text, 80));
		LabelSlot->SetVerticalAlignment(VAlign_Center);
		LabelSlot->SetPadding(FMargin(10.0f, 8.0f, 16.0f, 8.0f));

		return Badge;
	}

	FSlateSound GetInterfaceSlateSound(EStrikeForceUISound Sound)
	{
		FSlateSound SlateSound;

		if (UObject* Asset = UStrikeForceAudioSettings::Get()->InterfaceSounds[static_cast<int32>(Sound)].LoadSynchronous())
		{
			SlateSound.SetResourceObject(Asset);
		}

		return SlateSound;
	}

	void SetButtonSounds(UButton* Button, EStrikeForceUISound PressSound)
	{
		if (!Button)
		{
			return;
		}

		FButtonStyle Style = Button->GetStyle();
		Style.SetHoveredSound(GetInterfaceSlateSound(EStrikeForceUISound::Navigate));
		Style.SetPressedSound(GetInterfaceSlateSound(PressSound));
		Button->SetStyle(Style);
	}

	FButtonStyle MakeButtonStyle(bool bPrimary)
	{
		const FLinearColor NormalFill = bPrimary ? Accent * FLinearColor(0.78f, 0.78f, 0.78f, 1.0f) : Surface.CopyWithNewOpacity(0.96f);
		const FLinearColor HoverFill = bPrimary ? Accent : SurfaceLight;

		FButtonStyle Style;
		Style.SetNormal(FSlateRoundedBoxBrush(NormalFill, 2.0f, bPrimary ? Accent : Steel.CopyWithNewOpacity(0.18f), 1.0f));
		Style.SetHovered(FSlateRoundedBoxBrush(HoverFill, 2.0f, Accent, 1.0f));
		Style.SetPressed(FSlateRoundedBoxBrush(Accent * FLinearColor(0.6f, 0.6f, 0.6f, 1.0f), 2.0f, Accent, 1.0f));
		Style.SetDisabled(FSlateRoundedBoxBrush(Surface.CopyWithNewOpacity(0.55f), 2.0f, FLinearColor::Transparent, 0.0f));
		Style.SetNormalPadding(FMargin(0.0f));
		Style.SetPressedPadding(FMargin(0.0f));
		return Style;
	}

	USizeBox* MakeButton(UWidgetTree* WidgetTree, const FText& Label, const FLinearColor& HoverColor, UButton*& OutButton, UTextBlock** OutLabel, float Width, float Height, float FontSize, FName WidgetName)
	{
		OutButton = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), WidgetName);
		OutButton->SetStyle(MakeButtonStyle(false));
		SetButtonSounds(OutButton, EStrikeForceUISound::Select);

		UTextBlock* LabelText = MakeLabel(WidgetTree, Label, EFont::Heading, FontSize * 1.08f, Text, 160, ETextJustify::Center, false);
		OutButton->AddChild(LabelText);

		if (OutLabel)
		{
			*OutLabel = LabelText;
		}

		USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();

		if (Width > 0.0f)
		{
			Box->SetWidthOverride(Width);
		}

		Box->SetHeightOverride(Height);
		Box->AddChild(OutButton);

		return Box;
	}

	void MakePrimaryButton(UButton* Button)
	{
		if (!Button)
		{
			return;
		}

		// keeps the sounds of the button
		const FButtonStyle Current = Button->GetStyle();
		FButtonStyle Style = MakeButtonStyle(true);
		Style.SetHoveredSound(Current.HoveredSlateSound);
		Style.SetPressedSound(Current.PressedSlateSound);
		Button->SetStyle(Style);
	}

	void FFocusHighlighter::Add(UButton* Button)
	{
		if (Button)
		{
			FEntry& Entry = Entries.AddDefaulted_GetRef();
			Entry.Button = Button;
			Entry.NormalStyle = Button->GetStyle();
		}
	}

	void FFocusHighlighter::Update()
	{
		for (FEntry& Entry : Entries)
		{
			UButton* Button = Entry.Button.Get();

			if (!Button)
			{
				continue;
			}

			const bool bFocused = Button->HasKeyboardFocus() && Button->GetIsEnabled();

			if (bFocused == Entry.bHighlighted)
			{
				continue;
			}

			// the style may have changed meanwhile (primary button): take it again when the focus arrives
			if (bFocused)
			{
				Entry.NormalStyle = Button->GetStyle();
				FButtonStyle Focused = Entry.NormalStyle;
				Focused.SetNormal(Entry.NormalStyle.Hovered);
				Button->SetStyle(Focused);
			}
			else
			{
				Button->SetStyle(Entry.NormalStyle);
			}

			Entry.bHighlighted = bFocused;
		}
	}

	void FFocusHighlighter::Reset()
	{
		Entries.Reset();
	}

	bool FTween::Tick(float DeltaTime)
	{
		UWidget* Target = Widget.Get();

		if (!Target)
		{
			return false;
		}

		Time += DeltaTime;

		const float Alpha = FMath::Clamp((Time - Delay) / FMath::Max(Duration, KINDA_SMALL_NUMBER), 0.0f, 1.0f);

		// ease out cubic: fast start, soft landing
		const float Eased = 1.0f - FMath::Pow(1.0f - Alpha, 3.0f);

		Target->SetRenderTranslation(FMath::Lerp(FromOffset, ToOffset, Eased));
		Target->SetRenderOpacity(FMath::Lerp(FromOpacity, ToOpacity, Eased));

		return Alpha < 1.0f;
	}

	void FTween::ApplyStart()
	{
		if (UWidget* Target = Widget.Get())
		{
			Target->SetRenderTranslation(FromOffset);
			Target->SetRenderOpacity(FromOpacity);
		}
	}

	FTween MakeEnterTween(UWidget* Widget, const FVector2D& FromOffset, float Duration, float Delay)
	{
		FTween Tween;
		Tween.Widget = Widget;
		Tween.FromOffset = FromOffset;
		Tween.Duration = Duration;
		Tween.Delay = Delay;
		Tween.ApplyStart();
		return Tween;
	}

	void TickTweens(TArray<FTween>& Tweens, float DeltaTime)
	{
		// a hitch (first frame of a level, shader compilation) must not skip a transition: the step is clamped
		const float Step = FMath::Min(DeltaTime, 1.0f / 30.0f);

		for (int32 Index = Tweens.Num() - 1; Index >= 0; --Index)
		{
			if (!Tweens[Index].Tick(Step))
			{
				Tweens.RemoveAtSwap(Index);
			}
		}
	}
}
