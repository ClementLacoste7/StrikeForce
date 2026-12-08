// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceUserSettings.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetSystemLibrary.h"
#include "StrikeForce.h"

#if PLATFORM_WINDOWS
#include "Windows/WindowsHWrapper.h"
#endif

#define LOCTEXT_NAMESPACE "StrikeForceUserSettings"

namespace StrikeForceUserSettingsPrivate
{
	constexpr int32 NumActions = static_cast<int32>(EStrikeForceKeyAction::Count);

	/** Rounds to 2 decimals: the menus show 2 decimals, and the saved file stays readable */
	float RoundValue(float Value)
	{
		return FMath::RoundToFloat(Value * 100.0f) / 100.0f;
	}

	/** Clamps a value, replacing NaN and infinities by the default. Returns true if the value changed */
	bool SanitizeFloat(float& Value, float Min, float Max, float Default)
	{
		const float Original = Value;

		if (!FMath::IsFinite(Value))
		{
			Value = Default;
		}

		Value = RoundValue(FMath::Clamp(Value, Min, Max));

		// a value read back from the file can differ from its rounding by the last bit (0.54 written, 0.54 read, not
		// the same float): not a repair. Real changes are 0.005 or more (rounding to 2 decimals) or a clamp
		return !FMath::IsNearlyEqual(Value, Original, 0.001f);
	}

	/** Clamps a volume percentage. Returns true if it changed */
	bool SanitizeVolume(int32& Value)
	{
		const int32 Original = Value;
		Value = FMath::Clamp(Value, UStrikeForceUserSettings::MinVolume, UStrikeForceUserSettings::MaxVolume);
		return Value != Original;
	}

	int32 VolumeIndex(EStrikeForceVolume Channel)
	{
		return FMath::Clamp(static_cast<int32>(Channel), 0, static_cast<int32>(EStrikeForceVolume::Count) - 1);
	}
}

UStrikeForceUserSettings* UStrikeForceUserSettings::Get()
{
	return GEngine ? Cast<UStrikeForceUserSettings>(GEngine->GetGameUserSettings()) : nullptr;
}

//~ Pending changes

bool UStrikeForceUserSettings::HasUnappliedPlayerSettings() const
{
	return !(Current == GetSavedValues());
}

void UStrikeForceUserSettings::ApplyPlayerSettings()
{
	SanitizeValues(Current);

	// Lot 13: the video settings are applied (resolution, window, quality...) only when one of them changed
	const bool bGraphicsChanged = !Current.GraphicsEqual(GetSavedValues());

	SetSavedValues(Current);
	bKeyBindingsInitialized = true;

	if (bGraphicsChanged)
	{
		// applies and saves the engine video settings and the config properties
		ApplySettings(false);
		ApplyAntiAliasingMethod();
	}
	else
	{
		// writes the config properties, with the engine's video settings
		SaveSettings();
	}

	UE_LOG(LogStrikeForce, Log, TEXT("Player settings applied and saved to GameUserSettings.ini."));

	NotifySettingsChanged();
}

void UStrikeForceUserSettings::RevertPlayerSettings()
{
	Current = GetSavedValues();
	NotifySettingsChanged();
}

UStrikeForceUserSettings::FPlayerValues UStrikeForceUserSettings::GetSavedValues() const
{
	FPlayerValues Values;
	Values.MouseSensitivityX = MouseSensitivityX;
	Values.MouseSensitivityY = MouseSensitivityY;
	Values.AimSensitivity = AimSensitivity;
	Values.bInvertMouseY = bInvertMouseY;
	Values.FieldOfView = FieldOfView;
	Values.Volumes[static_cast<int32>(EStrikeForceVolume::Master)] = MasterVolume;
	Values.Volumes[static_cast<int32>(EStrikeForceVolume::Effects)] = EffectsVolume;
	Values.Volumes[static_cast<int32>(EStrikeForceVolume::Ambience)] = AmbienceVolume;
	Values.Volumes[static_cast<int32>(EStrikeForceVolume::Music)] = MusicVolume;
	Values.KeyBindings = KeyBindings;

	// Lot 13: graphics, as saved in the engine video settings
	Values.Resolution = GetScreenResolution();

	// never saved yet: the desktop resolution
	if (Values.Resolution.X <= 0 || Values.Resolution.Y <= 0)
	{
		Values.Resolution = GetDesktopResolution();
	}
	Values.WindowMode = static_cast<int32>(GetFullscreenMode());
	Values.Quality = ScalabilityQuality;
	Values.AntiAliasingMethod = AntiAliasingMethod;
	Values.bVSync = IsVSyncEnabled();
	Values.FrameRateLimit = GetFrameRateLimit();
	Values.bShowFPS = bShowFPS;
	return Values;
}

void UStrikeForceUserSettings::SetSavedValues(const FPlayerValues& Values)
{
	MouseSensitivityX = Values.MouseSensitivityX;
	MouseSensitivityY = Values.MouseSensitivityY;
	AimSensitivity = Values.AimSensitivity;
	bInvertMouseY = Values.bInvertMouseY;
	FieldOfView = Values.FieldOfView;
	MasterVolume = Values.Volumes[static_cast<int32>(EStrikeForceVolume::Master)];
	EffectsVolume = Values.Volumes[static_cast<int32>(EStrikeForceVolume::Effects)];
	AmbienceVolume = Values.Volumes[static_cast<int32>(EStrikeForceVolume::Ambience)];
	MusicVolume = Values.Volumes[static_cast<int32>(EStrikeForceVolume::Music)];
	KeyBindings = Values.KeyBindings;
	bShowFPS = Values.bShowFPS;

	// Lot 13: graphics, into the engine video settings (applied by ApplySettings)
	SetScreenResolution(Values.Resolution);
	SetFullscreenMode(static_cast<EWindowMode::Type>(Values.WindowMode));
	ScalabilityQuality = Values.Quality;
	AntiAliasingMethod = Values.AntiAliasingMethod;
	SetVSyncEnabled(Values.bVSync);
	SetFrameRateLimit(Values.FrameRateLimit);
}

//~ Mouse and aim

void UStrikeForceUserSettings::SetMouseSensitivityX(float Value)
{
	Current.MouseSensitivityX = Value;
	StrikeForceUserSettingsPrivate::SanitizeFloat(Current.MouseSensitivityX, MinMouseSensitivity, MaxMouseSensitivity, DefaultMouseSensitivity);
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::SetMouseSensitivityY(float Value)
{
	Current.MouseSensitivityY = Value;
	StrikeForceUserSettingsPrivate::SanitizeFloat(Current.MouseSensitivityY, MinMouseSensitivity, MaxMouseSensitivity, DefaultMouseSensitivity);
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::SetAimSensitivity(float Value)
{
	Current.AimSensitivity = Value;
	StrikeForceUserSettingsPrivate::SanitizeFloat(Current.AimSensitivity, MinAimSensitivity, MaxAimSensitivity, DefaultAimSensitivity);
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::SetInvertMouseY(bool bValue)
{
	Current.bInvertMouseY = bValue;
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::ResetMouseSettings()
{
	Current.MouseSensitivityX = DefaultMouseSensitivity;
	Current.MouseSensitivityY = DefaultMouseSensitivity;
	Current.AimSensitivity = DefaultAimSensitivity;
	Current.bInvertMouseY = false;
	NotifySettingsChanged();
}

//~ Display

void UStrikeForceUserSettings::SetFieldOfView(float Value)
{
	Current.FieldOfView = Value;
	StrikeForceUserSettingsPrivate::SanitizeFloat(Current.FieldOfView, MinFieldOfView, MaxFieldOfView, DefaultFieldOfView);

	// whole degrees
	Current.FieldOfView = FMath::RoundToFloat(Current.FieldOfView);
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::ResetDisplaySettings()
{
	Current.FieldOfView = DefaultFieldOfView;
	NotifySettingsChanged();
}

//~ Audio

int32 UStrikeForceUserSettings::GetVolumePercent(EStrikeForceVolume Channel) const
{
	return Current.Volumes[StrikeForceUserSettingsPrivate::VolumeIndex(Channel)];
}

void UStrikeForceUserSettings::SetVolumePercent(EStrikeForceVolume Channel, int32 Value)
{
	int32& Volume = Current.Volumes[StrikeForceUserSettingsPrivate::VolumeIndex(Channel)];
	Volume = Value;
	StrikeForceUserSettingsPrivate::SanitizeVolume(Volume);
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::ResetAudioSettings()
{
	const FPlayerValues Defaults;
	FMemory::Memcpy(Current.Volumes, Defaults.Volumes, sizeof(Current.Volumes));
	NotifySettingsChanged();
}

FText UStrikeForceUserSettings::GetVolumeDisplayName(EStrikeForceVolume Channel)
{
	switch (Channel)
	{
	case EStrikeForceVolume::Master:	return LOCTEXT("VolumeMaster", "VOLUME GÉNÉRAL");
	case EStrikeForceVolume::Effects:	return LOCTEXT("VolumeEffects", "EFFETS");
	case EStrikeForceVolume::Ambience:	return LOCTEXT("VolumeAmbience", "AMBIANCE");
	case EStrikeForceVolume::Music:		return LOCTEXT("VolumeMusic", "MUSIQUE");
	default:							return FText::GetEmpty();
	}
}

//~ Controls

FKey UStrikeForceUserSettings::GetDefaultKey(EStrikeForceKeyAction Action, EStrikeForceKeyboardLayout Layout)
{
	const bool bAzerty = (Layout == EStrikeForceKeyboardLayout::Azerty);

	switch (Action)
	{
	case EStrikeForceKeyAction::MoveForward:	return bAzerty ? EKeys::Z : EKeys::W;
	case EStrikeForceKeyAction::MoveBackward:	return EKeys::S;
	case EStrikeForceKeyAction::MoveLeft:		return bAzerty ? EKeys::Q : EKeys::A;
	case EStrikeForceKeyAction::MoveRight:		return EKeys::D;
	case EStrikeForceKeyAction::Jump:			return EKeys::SpaceBar;
	case EStrikeForceKeyAction::Sprint:			return EKeys::LeftShift;
	case EStrikeForceKeyAction::Reload:			return EKeys::R;
	case EStrikeForceKeyAction::Slide:			return EKeys::LeftControl;
	case EStrikeForceKeyAction::Crouch:			return EKeys::C;
	default:									return EKeys::Invalid;
	}
}

FKey UStrikeForceUserSettings::GetKey(EStrikeForceKeyAction Action) const
{
	for (const FStrikeForceKeyBinding& Binding : Current.KeyBindings)
	{
		if (Binding.Action == Action)
		{
			return Binding.Key;
		}
	}

	// not loaded yet: AZERTY default, as on the development keyboard
	return GetDefaultKey(Action, EStrikeForceKeyboardLayout::Azerty);
}

EStrikeForceRebindResult UStrikeForceUserSettings::RebindKey(EStrikeForceKeyAction Action, FKey NewKey, EStrikeForceKeyAction& OutSwappedAction)
{
	OutSwappedAction = Action;

	if (Action >= EStrikeForceKeyAction::Count || !IsBindableKey(NewKey))
	{
		return EStrikeForceRebindResult::InvalidKey;
	}

	// keys of the fixed controls can't be taken. An arrow key can still be bound to its own direction
	for (const FStrikeForceFixedControl& Fixed : GetFixedControls())
	{
		if (Fixed.Keys.Contains(NewKey) && !(Fixed.bIsSecondaryKeyOfAction && Fixed.SecondaryOfAction == Action))
		{
			return EStrikeForceRebindResult::ConflictWithFixedControl;
		}
	}

	SanitizeValues(Current);

	FStrikeForceKeyBinding* Target = Current.KeyBindings.FindByPredicate([Action](const FStrikeForceKeyBinding& Binding) { return Binding.Action == Action; });
	FStrikeForceKeyBinding* Other = Current.KeyBindings.FindByPredicate([Action, &NewKey](const FStrikeForceKeyBinding& Binding) { return Binding.Action != Action && Binding.Key == NewKey; });

	if (!Target)
	{
		return EStrikeForceRebindResult::InvalidKey;
	}

	EStrikeForceRebindResult Result = EStrikeForceRebindResult::Bound;

	// the key was used by another action: that action takes the old key, so no action is left without a key
	if (Other)
	{
		Other->Key = Target->Key;
		OutSwappedAction = Other->Action;
		Result = EStrikeForceRebindResult::Swapped;
	}

	Target->Key = NewKey;

	NotifySettingsChanged();

	return Result;
}

void UStrikeForceUserSettings::ApplyKeyboardLayout(EStrikeForceKeyboardLayout Layout)
{
	SanitizeValues(Current);

	const EStrikeForceKeyAction MovementActions[] = { EStrikeForceKeyAction::MoveForward, EStrikeForceKeyAction::MoveBackward, EStrikeForceKeyAction::MoveLeft, EStrikeForceKeyAction::MoveRight };

	for (EStrikeForceKeyAction Action : MovementActions)
	{
		const FKey LayoutKey = GetDefaultKey(Action, Layout);

		for (FStrikeForceKeyBinding& Binding : Current.KeyBindings)
		{
			if (Binding.Action == Action)
			{
				Binding.Key = LayoutKey;
			}
			else if (Binding.Key == LayoutKey)
			{
				// another control used a key of the preset, e.g. Sprint on Q when switching to AZERTY: it goes back to its default
				Binding.Key = GetDefaultKey(Binding.Action, Layout);
			}
		}
	}

	// two controls could still share a key after the step above: repair
	SanitizeValues(Current);

	NotifySettingsChanged();
}

TArray<FStrikeForceKeyBinding> UStrikeForceUserSettings::MakeDefaultKeyBindings(EStrikeForceKeyboardLayout Layout)
{
	TArray<FStrikeForceKeyBinding> Bindings;

	for (int32 Index = 0; Index < StrikeForceUserSettingsPrivate::NumActions; ++Index)
	{
		const EStrikeForceKeyAction Action = static_cast<EStrikeForceKeyAction>(Index);
		Bindings.Add({ Action, GetDefaultKey(Action, Layout) });
	}

	return Bindings;
}

void UStrikeForceUserSettings::ResetKeyBindings(EStrikeForceKeyboardLayout Layout)
{
	Current.KeyBindings = MakeDefaultKeyBindings(Layout);

	NotifySettingsChanged();
}

bool UStrikeForceUserSettings::GetCurrentKeyboardLayout(EStrikeForceKeyboardLayout& OutLayout) const
{
	return FindKeyboardLayout(Current.KeyBindings, OutLayout);
}

bool UStrikeForceUserSettings::FindKeyboardLayout(const TArray<FStrikeForceKeyBinding>& Bindings, EStrikeForceKeyboardLayout& OutLayout)
{
	const EStrikeForceKeyboardLayout Layouts[] = { EStrikeForceKeyboardLayout::Azerty, EStrikeForceKeyboardLayout::Qwerty };
	const EStrikeForceKeyAction MovementActions[] = { EStrikeForceKeyAction::MoveForward, EStrikeForceKeyAction::MoveBackward, EStrikeForceKeyAction::MoveLeft, EStrikeForceKeyAction::MoveRight };

	for (EStrikeForceKeyboardLayout Layout : Layouts)
	{
		bool bMatches = true;

		for (EStrikeForceKeyAction Action : MovementActions)
		{
			const FStrikeForceKeyBinding* Binding = Bindings.FindByPredicate([Action](const FStrikeForceKeyBinding& Candidate) { return Candidate.Action == Action; });
			bMatches &= (Binding && Binding->Key == GetDefaultKey(Action, Layout));
		}

		if (bMatches)
		{
			OutLayout = Layout;
			return true;
		}
	}

	return false;
}

EStrikeForceKeyboardLayout UStrikeForceUserSettings::DetectKeyboardLayout()
{
#if PLATFORM_WINDOWS
	// the key under the left ring finger (scan code 0x11, W on QWERTY) gives Z on an AZERTY keyboard.
	// Unreal names its letter keys after the character they type, so this tells which preset puts the movement keys under the fingers
	const HKL KeyboardLayout = ::GetKeyboardLayout(0);
	const UINT ForwardKey = ::MapVirtualKeyExW(0x11, MAPVK_VSC_TO_VK, KeyboardLayout);
	const UINT LeftKey = ::MapVirtualKeyExW(0x1E, MAPVK_VSC_TO_VK, KeyboardLayout);

	if (ForwardKey == 'W' && LeftKey == 'A')
	{
		return EStrikeForceKeyboardLayout::Qwerty;
	}

	if (ForwardKey == 'Z' && LeftKey == 'Q')
	{
		return EStrikeForceKeyboardLayout::Azerty;
	}
#endif

	// unknown layout (Dvorak...) or another platform: the brief's default, ZQSD. The player can switch in the settings
	return EStrikeForceKeyboardLayout::Azerty;
}

const TArray<FStrikeForceFixedControl>& UStrikeForceUserSettings::GetFixedControls()
{
	static TArray<FStrikeForceFixedControl> FixedControls;

	if (FixedControls.Num() == 0)
	{
		auto AddFixed = [](const FText& Label, TArray<FKey> Keys)
		{
			FStrikeForceFixedControl& Control = FixedControls.AddDefaulted_GetRef();
			Control.Label = Label;
			Control.Keys = MoveTemp(Keys);
			return &Control;
		};

		AddFixed(LOCTEXT("Fire", "TIRER"), { EKeys::LeftMouseButton });
		AddFixed(LOCTEXT("Aim", "VISER"), { EKeys::RightMouseButton });

		// AZERTY top row without Shift types & and é: both are mapped
		AddFixed(LOCTEXT("Weapon1", "ARME 1"), { EKeys::One, EKeys::Ampersand });
		AddFixed(LOCTEXT("Weapon2", "ARME 2"), { EKeys::Two, EKeys::E_AccentAigu });

		// Lot 11: SMG and sniper. AZERTY reports 3 and 4 as " and '
		AddFixed(LOCTEXT("Weapon3", "ARME 3"), { EKeys::Three, EKeys::Quote });
		AddFixed(LOCTEXT("Weapon4", "ARME 4"), { EKeys::Four, EKeys::Apostrophe });
		AddFixed(LOCTEXT("NextWeapon", "CHANGER D'ARME"), { EKeys::MouseScrollUp, EKeys::MouseScrollDown });
		// while aiming with a scope, the wheel zooms instead of switching weapons
		AddFixed(LOCTEXT("ScopeZoom", "ZOOM LUNETTE"), { EKeys::MouseScrollUp, EKeys::MouseScrollDown });

		// P works in the editor too, where Escape stops the play session
		AddFixed(LOCTEXT("Pause", "PAUSE"), { EKeys::Escape, EKeys::P });

		// Lot 13: scoreboard, held
		AddFixed(LOCTEXT("Scoreboard", "TABLEAU DES SCORES"), { EKeys::Tab });

		// arrow keys: secondary movement keys, kept from the template
		const EStrikeForceKeyAction ArrowActions[] = { EStrikeForceKeyAction::MoveForward, EStrikeForceKeyAction::MoveBackward, EStrikeForceKeyAction::MoveLeft, EStrikeForceKeyAction::MoveRight };
		const FKey ArrowKeys[] = { EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right };

		for (int32 Index = 0; Index < 4; ++Index)
		{
			FStrikeForceFixedControl* Arrow = AddFixed(FText::Format(LOCTEXT("ArrowFormat", "{0} (SECONDAIRE)"), GetActionDisplayName(ArrowActions[Index])), { ArrowKeys[Index] });
			Arrow->bIsSecondaryKeyOfAction = true;
			Arrow->SecondaryOfAction = ArrowActions[Index];
		}

		// console keys, AZERTY and QWERTY
		AddFixed(LOCTEXT("Console", "CONSOLE"), { EKeys::Tilde, FKey(FName(TEXT("²"))) });
	}

	return FixedControls;
}

bool UStrikeForceUserSettings::IsKeyboardKey(const FKey& Key)
{
	return Key.IsValid() && !Key.IsGamepadKey() && !Key.IsMouseButton() && !Key.IsTouch() && !Key.IsGesture()
		&& !Key.IsAxis1D() && !Key.IsAxis2D() && !Key.IsAxis3D();
}

bool UStrikeForceUserSettings::IsBindableKey(const FKey& Key)
{
	if (!Key.IsValid() || !Key.IsDigital() || Key == EKeys::Escape || Key == EKeys::AnyKey)
	{
		return false;
	}

	// keyboard keys and the mouse buttons that aren't fire and aim (middle and thumb buttons)
	if (Key.IsMouseButton())
	{
		return Key == EKeys::MiddleMouseButton || Key == EKeys::ThumbMouseButton || Key == EKeys::ThumbMouseButton2;
	}

	return IsKeyboardKey(Key);
}

FText UStrikeForceUserSettings::GetActionDisplayName(EStrikeForceKeyAction Action)
{
	switch (Action)
	{
	case EStrikeForceKeyAction::MoveForward:	return LOCTEXT("MoveForward", "AVANCER");
	case EStrikeForceKeyAction::MoveBackward:	return LOCTEXT("MoveBackward", "RECULER");
	case EStrikeForceKeyAction::MoveLeft:		return LOCTEXT("MoveLeft", "GAUCHE");
	case EStrikeForceKeyAction::MoveRight:		return LOCTEXT("MoveRight", "DROITE");
	case EStrikeForceKeyAction::Jump:			return LOCTEXT("Jump", "SAUTER");
	case EStrikeForceKeyAction::Sprint:			return LOCTEXT("Sprint", "SPRINT");
	case EStrikeForceKeyAction::Reload:			return LOCTEXT("Reload", "RECHARGER");
	case EStrikeForceKeyAction::Slide:			return LOCTEXT("Slide", "GLISSADE");
	case EStrikeForceKeyAction::Crouch:			return LOCTEXT("Crouch", "S'ACCROUPIR");
	default:									return FText::GetEmpty();
	}
}

FText UStrikeForceUserSettings::GetKeyDisplayName(const FKey& Key)
{
	static const TMap<FKey, FText> FrenchNames = {
		{ EKeys::LeftShift, LOCTEXT("LeftShift", "MAJ GAUCHE") },
		{ EKeys::RightShift, LOCTEXT("RightShift", "MAJ DROITE") },
		{ EKeys::LeftControl, LOCTEXT("LeftControl", "CTRL GAUCHE") },
		{ EKeys::RightControl, LOCTEXT("RightControl", "CTRL DROIT") },
		{ EKeys::LeftAlt, LOCTEXT("LeftAlt", "ALT") },
		{ EKeys::RightAlt, LOCTEXT("RightAlt", "ALT GR") },
		{ EKeys::SpaceBar, LOCTEXT("SpaceBar", "ESPACE") },
		{ EKeys::Enter, LOCTEXT("Enter", "ENTRÉE") },
		{ EKeys::Tab, LOCTEXT("Tab", "TAB") },
		{ EKeys::CapsLock, LOCTEXT("CapsLock", "VERR. MAJ") },
		{ EKeys::BackSpace, LOCTEXT("BackSpace", "RETOUR ARRIÈRE") },
		{ EKeys::Escape, LOCTEXT("Escape", "ÉCHAP") },
		{ EKeys::Up, LOCTEXT("Up", "FLÈCHE HAUT") },
		{ EKeys::Down, LOCTEXT("Down", "FLÈCHE BAS") },
		{ EKeys::Left, LOCTEXT("Left", "FLÈCHE GAUCHE") },
		{ EKeys::Right, LOCTEXT("Right", "FLÈCHE DROITE") },
		{ EKeys::LeftMouseButton, LOCTEXT("LeftMouseButton", "CLIC GAUCHE") },
		{ EKeys::RightMouseButton, LOCTEXT("RightMouseButton", "CLIC DROIT") },
		{ EKeys::MiddleMouseButton, LOCTEXT("MiddleMouseButton", "CLIC MOLETTE") },
		{ EKeys::ThumbMouseButton, LOCTEXT("ThumbMouseButton", "BOUTON SOURIS 4") },
		{ EKeys::ThumbMouseButton2, LOCTEXT("ThumbMouseButton2", "BOUTON SOURIS 5") },
		{ EKeys::MouseScrollUp, LOCTEXT("MouseScrollUp", "MOLETTE HAUT") },
		{ EKeys::MouseScrollDown, LOCTEXT("MouseScrollDown", "MOLETTE BAS") },
		{ EKeys::Ampersand, FText::FromString(TEXT("&")) },
		{ EKeys::E_AccentAigu, FText::FromString(TEXT("É")) },
		{ EKeys::Quote, FText::FromString(TEXT("\"")) },
		{ EKeys::Apostrophe, FText::FromString(TEXT("'")) },
	};

	if (const FText* Name = FrenchNames.Find(Key))
	{
		return *Name;
	}

	return Key.IsValid() ? FText::FromString(Key.GetDisplayName().ToString().ToUpper()) : LOCTEXT("NoKey", "—");
}

//~ UGameUserSettings interface

void UStrikeForceUserSettings::SetToDefaults()
{
	Super::SetToDefaults();

	MouseSensitivityX = DefaultMouseSensitivity;
	MouseSensitivityY = DefaultMouseSensitivity;
	AimSensitivity = DefaultAimSensitivity;
	bInvertMouseY = false;
	FieldOfView = DefaultFieldOfView;
	MasterVolume = EffectsVolume = AmbienceVolume = DefaultVolume;
	MusicVolume = DefaultMusicVolume;

	// the key bindings are chosen for the keyboard at the next load
	KeyBindings.Reset();
	bKeyBindingsInitialized = false;

	Current = GetSavedValues();
}

void UStrikeForceUserSettings::LoadSettings(bool bForceReload)
{
	Super::LoadSettings(bForceReload);

	// first launch: movement keys under the fingers for this keyboard. They count as saved: the file gets them at its next write
	if (!bKeyBindingsInitialized)
	{
		const EStrikeForceKeyboardLayout Layout = DetectKeyboardLayout();
		KeyBindings = MakeDefaultKeyBindings(Layout);
		bKeyBindingsInitialized = true;

		UE_LOG(LogStrikeForce, Log, TEXT("First launch: %s movement keys for this keyboard."), Layout == EStrikeForceKeyboardLayout::Azerty ? TEXT("ZQSD (AZERTY)") : TEXT("WASD (QWERTY)"));
	}

	FPlayerValues Saved = GetSavedValues();

	// controls added since the file was written (Lot 10: slide) get their default key. Not an error: the warning below
	// stays for values that are really invalid
	EStrikeForceKeyboardLayout SavedLayout = EStrikeForceKeyboardLayout::Azerty;

	if (!FindKeyboardLayout(Saved.KeyBindings, SavedLayout))
	{
		SavedLayout = DetectKeyboardLayout();
	}

	for (int32 Index = 0; Index < StrikeForceUserSettingsPrivate::NumActions; ++Index)
	{
		const EStrikeForceKeyAction Action = static_cast<EStrikeForceKeyAction>(Index);

		// Lot 22: a control never stays without a key. Its default key, or the first free key of a short list when another
		// control already holds it (the crouch was left without any key in the files where the slide had been moved to C)
		auto FirstFreeKey = [&Saved](const FKey& Preferred)
		{
			for (const FKey& Candidate : { Preferred, EKeys::LeftControl, EKeys::LeftAlt, EKeys::X, EKeys::V })
			{
				if (Candidate.IsValid() && !Saved.KeyBindings.ContainsByPredicate([&Candidate](const FStrikeForceKeyBinding& Binding) { return Binding.Key == Candidate; }))
				{
					return Candidate;
				}
			}

			return FKey();
		};

		FStrikeForceKeyBinding* Existing = Saved.KeyBindings.FindByPredicate([Action](const FStrikeForceKeyBinding& Binding) { return Binding.Action == Action; });

		if (!Existing)
		{
			const FKey NewKey = FirstFreeKey(GetDefaultKey(Action, SavedLayout));
			Saved.KeyBindings.Add({ Action, NewKey });
			UE_LOG(LogStrikeForce, Log, TEXT("New control %s: key %s."), *GetActionDisplayName(Action).ToString(), *NewKey.ToString());
		}
		else if (!Existing->Key.IsValid())
		{
			Existing->Key = FirstFreeKey(GetDefaultKey(Action, SavedLayout));
			UE_LOG(LogStrikeForce, Log, TEXT("Control %s had no key: key %s."), *GetActionDisplayName(Action).ToString(), *Existing->Key.ToString());
		}
	}

	const FPlayerValues Loaded = Saved;

	if (SanitizeValues(Saved))
	{
		// what was repaired, so the warning can be checked against the file
		TArray<FString> Repairs;

		if (Loaded.MouseSensitivityX != Saved.MouseSensitivityX || Loaded.MouseSensitivityY != Saved.MouseSensitivityY || Loaded.AimSensitivity != Saved.AimSensitivity)
		{
			Repairs.Add(FString::Printf(TEXT("sensitivities %g %g %g -> %g %g %g"), Loaded.MouseSensitivityX, Loaded.MouseSensitivityY, Loaded.AimSensitivity, Saved.MouseSensitivityX, Saved.MouseSensitivityY, Saved.AimSensitivity));
		}

		if (Loaded.FieldOfView != Saved.FieldOfView)
		{
			Repairs.Add(FString::Printf(TEXT("field of view %g -> %g"), Loaded.FieldOfView, Saved.FieldOfView));
		}

		for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceVolume::Count); ++Index)
		{
			if (Loaded.Volumes[Index] != Saved.Volumes[Index])
			{
				Repairs.Add(FString::Printf(TEXT("volume %d: %d -> %d"), Index, Loaded.Volumes[Index], Saved.Volumes[Index]));
			}
		}

		if (!(Loaded.KeyBindings == Saved.KeyBindings))
		{
			auto Describe = [](const TArray<FStrikeForceKeyBinding>& Bindings)
			{
				TArray<FString> Parts;

				for (const FStrikeForceKeyBinding& Binding : Bindings)
				{
					Parts.Add(FString::Printf(TEXT("%d=%s"), static_cast<int32>(Binding.Action), *Binding.Key.ToString()));
				}

				return FString::Join(Parts, TEXT(" "));
			};

			Repairs.Add(FString::Printf(TEXT("keys [%s] -> [%s]"), *Describe(Loaded.KeyBindings), *Describe(Saved.KeyBindings)));
		}

		UE_LOG(LogStrikeForce, Warning, TEXT("Invalid player settings in GameUserSettings.ini were repaired: out of range values clamped, invalid or duplicate keys reset to their defaults. %s"), *FString::Join(Repairs, TEXT("; ")));
	}

	SetSavedValues(Saved);

	// what was saved is what the game uses: nothing pending after a load
	Current = Saved;
}

void UStrikeForceUserSettings::ApplyNonResolutionSettings()
{
	Super::ApplyNonResolutionSettings();
	ApplyAntiAliasingMethod();
}

void UStrikeForceUserSettings::ApplyAntiAliasingMethod() const
{
	if (AntiAliasingMethod < 0)
	{
		return;
	}

	// above the project setting (DefaultEngine.ini): the player's choice wins
	if (IConsoleVariable* Variable = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod")))
	{
		Variable->Set(AntiAliasingMethod, ECVF_SetByGameOverride);
	}
}

TArray<FIntPoint> UStrikeForceUserSettings::GetResolutionChoices() const
{
	TArray<FIntPoint> Resolutions;
	UKismetSystemLibrary::GetSupportedFullscreenResolutions(Resolutions);

	Resolutions.RemoveAll([](const FIntPoint& Resolution) { return Resolution.X < 1280 || Resolution.Y < 720; });

	// the current choice is always offered
	Resolutions.AddUnique(Current.Resolution);

	Resolutions.Sort([](const FIntPoint& A, const FIntPoint& B) { return A.X != B.X ? A.X < B.X : A.Y < B.Y; });

	// unique sizes (several refresh rates give the same size)
	for (int32 Index = Resolutions.Num() - 1; Index > 0; --Index)
	{
		if (Resolutions[Index] == Resolutions[Index - 1])
		{
			Resolutions.RemoveAt(Index);
		}
	}

	return Resolutions;
}

namespace StrikeForceGraphics
{
	/** Values of the anti-aliasing method, in the order of the choices */
	constexpr int32 AntiAliasingMethods[] = { -1, 0, 1, 2, 4 };

	/** Frame rate limits, 0 = none */
	constexpr float FrameRateLimits[] = { 0.0f, 30.0f, 60.0f, 120.0f, 144.0f, 165.0f, 240.0f };

	/** Quality level of a scalability group of the quality levels */
	int32* QualityOf(Scalability::FQualityLevels& Quality, EStrikeForceGraphicsOption Option)
	{
		switch (Option)
		{
		case EStrikeForceGraphicsOption::TextureQuality: return &Quality.TextureQuality;
		case EStrikeForceGraphicsOption::ShadowQuality: return &Quality.ShadowQuality;
		case EStrikeForceGraphicsOption::EffectsQuality: return &Quality.EffectsQuality;
		case EStrikeForceGraphicsOption::PostProcessQuality: return &Quality.PostProcessQuality;
		case EStrikeForceGraphicsOption::ViewDistance: return &Quality.ViewDistanceQuality;
		case EStrikeForceGraphicsOption::GlobalIllumination: return &Quality.GlobalIlluminationQuality;
		case EStrikeForceGraphicsOption::Reflections: return &Quality.ReflectionQuality;
		case EStrikeForceGraphicsOption::AntiAliasingQuality: return &Quality.AntiAliasingQuality;
		default: return nullptr;
		}
	}

	FText QualityName(int32 Level)
	{
		switch (Level)
		{
		// Lot 16: the presets of the menu are the engine levels Low, Medium, High and Epic (the best game level of the engine;
		// Cinematic is meant for offline rendering and is not offered)
		case 0: return LOCTEXT("QualityLow", "FAIBLE");
		case 1: return LOCTEXT("QualityMedium", "MOYEN");
		case 2: return LOCTEXT("QualityHigh", "ÉLEVÉ");
		case 3: return LOCTEXT("QualityEpic", "ULTRA");
		default: return LOCTEXT("QualityCustom", "PERSONNALISÉ");
		}
	}
}

FText UStrikeForceUserSettings::GetGraphicsOptionDisplayName(EStrikeForceGraphicsOption Option)
{
	switch (Option)
	{
	case EStrikeForceGraphicsOption::Resolution: return LOCTEXT("OptionResolution", "RÉSOLUTION");
	case EStrikeForceGraphicsOption::WindowMode: return LOCTEXT("OptionWindowMode", "MODE D'AFFICHAGE");
	case EStrikeForceGraphicsOption::OverallQuality: return LOCTEXT("OptionOverall", "QUALITÉ GLOBALE");
	case EStrikeForceGraphicsOption::TextureQuality: return LOCTEXT("OptionTextures", "TEXTURES");
	case EStrikeForceGraphicsOption::ShadowQuality: return LOCTEXT("OptionShadows", "OMBRES");
	case EStrikeForceGraphicsOption::EffectsQuality: return LOCTEXT("OptionEffects", "EFFETS");
	case EStrikeForceGraphicsOption::PostProcessQuality: return LOCTEXT("OptionPostProcess", "POST-TRAITEMENT");
	case EStrikeForceGraphicsOption::ViewDistance: return LOCTEXT("OptionViewDistance", "DISTANCE D'AFFICHAGE");
	case EStrikeForceGraphicsOption::AntiAliasing: return LOCTEXT("OptionAntiAliasing", "ANTICRÉNELAGE");
	case EStrikeForceGraphicsOption::VSync: return LOCTEXT("OptionVSync", "SYNCHRONISATION VERTICALE");
	case EStrikeForceGraphicsOption::FrameRateLimit: return LOCTEXT("OptionFrameRate", "LIMITE D'IMAGES PAR SECONDE");
	case EStrikeForceGraphicsOption::GlobalIllumination: return LOCTEXT("OptionLighting", "ÉCLAIRAGE");
	case EStrikeForceGraphicsOption::Reflections: return LOCTEXT("OptionReflections", "RÉFLEXIONS");
	case EStrikeForceGraphicsOption::AntiAliasingQuality: return LOCTEXT("OptionAAQuality", "QUALITÉ DE L'ANTICRÉNELAGE");
	case EStrikeForceGraphicsOption::ShowFPS: return LOCTEXT("OptionShowFPS", "AFFICHER LES FPS");
	default: return FText::GetEmpty();
	}
}

int32 UStrikeForceUserSettings::GetGraphicsOptionCount(EStrikeForceGraphicsOption Option) const
{
	switch (Option)
	{
	case EStrikeForceGraphicsOption::Resolution: return GetResolutionChoices().Num();
	case EStrikeForceGraphicsOption::WindowMode: return 3;
	case EStrikeForceGraphicsOption::AntiAliasing: return UE_ARRAY_COUNT(StrikeForceGraphics::AntiAliasingMethods);
	case EStrikeForceGraphicsOption::VSync: return 2;
	case EStrikeForceGraphicsOption::FrameRateLimit: return UE_ARRAY_COUNT(StrikeForceGraphics::FrameRateLimits);
	case EStrikeForceGraphicsOption::ShowFPS: return 2;
	default: return NumQualityPresets;
	}
}

int32 UStrikeForceUserSettings::GetGraphicsOptionIndex(EStrikeForceGraphicsOption Option) const
{
	switch (Option)
	{
	case EStrikeForceGraphicsOption::Resolution: return GetResolutionChoices().IndexOfByKey(Current.Resolution);
	case EStrikeForceGraphicsOption::WindowMode: return FMath::Clamp(Current.WindowMode, 0, 2);
	case EStrikeForceGraphicsOption::OverallQuality:
	{
		// one level for every scalability group (the screen percentage of the resolution group is not a level)
		const Scalability::FQualityLevels& Q = Current.Quality;
		const int32 Levels[] = { Q.ViewDistanceQuality, Q.AntiAliasingQuality, Q.ShadowQuality, Q.GlobalIlluminationQuality, Q.ReflectionQuality,
			Q.PostProcessQuality, Q.TextureQuality, Q.EffectsQuality, Q.FoliageQuality, Q.ShadingQuality, Q.LandscapeQuality };

		for (const int32 Level : Levels)
		{
			if (Level != Levels[0])
			{
				return INDEX_NONE;
			}
		}

		return Levels[0] >= 0 && Levels[0] < NumQualityPresets ? Levels[0] : INDEX_NONE;
	}
	case EStrikeForceGraphicsOption::ShowFPS: return Current.bShowFPS ? 1 : 0;
	case EStrikeForceGraphicsOption::AntiAliasing:
	{
		for (int32 Index = 0; Index < UE_ARRAY_COUNT(StrikeForceGraphics::AntiAliasingMethods); ++Index)
		{
			if (StrikeForceGraphics::AntiAliasingMethods[Index] == Current.AntiAliasingMethod)
			{
				return Index;
			}
		}
		return INDEX_NONE;
	}
	case EStrikeForceGraphicsOption::VSync: return Current.bVSync ? 1 : 0;
	case EStrikeForceGraphicsOption::FrameRateLimit:
	{
		for (int32 Index = 0; Index < UE_ARRAY_COUNT(StrikeForceGraphics::FrameRateLimits); ++Index)
		{
			if (FMath::IsNearlyEqual(StrikeForceGraphics::FrameRateLimits[Index], Current.FrameRateLimit))
			{
				return Index;
			}
		}
		return INDEX_NONE;
	}
	default:
	{
		Scalability::FQualityLevels Quality = Current.Quality;
		const int32* Level = StrikeForceGraphics::QualityOf(Quality, Option);
		return Level && *Level >= 0 && *Level < NumQualityPresets ? *Level : INDEX_NONE;
	}
	}
}

FText UStrikeForceUserSettings::GetGraphicsOptionText(EStrikeForceGraphicsOption Option) const
{
	const int32 Index = GetGraphicsOptionIndex(Option);

	switch (Option)
	{
	case EStrikeForceGraphicsOption::Resolution:
		return FText::Format(LOCTEXT("ResolutionValue", "{0} × {1}"), FText::AsNumber(Current.Resolution.X, &FNumberFormattingOptions::DefaultNoGrouping()),
			FText::AsNumber(Current.Resolution.Y, &FNumberFormattingOptions::DefaultNoGrouping()));

	case EStrikeForceGraphicsOption::WindowMode:
		return Index == 0 ? LOCTEXT("Fullscreen", "PLEIN ÉCRAN") : (Index == 1 ? LOCTEXT("Borderless", "FENÊTRÉ PLEIN ÉCRAN") : LOCTEXT("Windowed", "FENÊTRÉ"));

	case EStrikeForceGraphicsOption::AntiAliasing:
		switch (Current.AntiAliasingMethod)
		{
		case 0: return LOCTEXT("AANone", "AUCUN");
		case 1: return LOCTEXT("AAFXAA", "FXAA");
		case 2: return LOCTEXT("AATAA", "TAA");
		case 4: return LOCTEXT("AATSR", "TSR");
		default: return LOCTEXT("AAProject", "RÉGLAGE DU PROJET");
		}

	case EStrikeForceGraphicsOption::VSync:
		return Current.bVSync ? LOCTEXT("On", "ACTIVÉE") : LOCTEXT("Off", "DÉSACTIVÉE");

	case EStrikeForceGraphicsOption::ShowFPS:
		return Current.bShowFPS ? LOCTEXT("ShowFpsOn", "ACTIVÉ") : LOCTEXT("ShowFpsOff", "DÉSACTIVÉ");

	case EStrikeForceGraphicsOption::FrameRateLimit:
		return Current.FrameRateLimit <= 0.0f ? LOCTEXT("Unlimited", "ILLIMITÉE") : FText::Format(LOCTEXT("FrameRateValue", "{0} IPS"), FText::AsNumber(FMath::RoundToInt(Current.FrameRateLimit)));

	default:
		return StrikeForceGraphics::QualityName(Index);
	}
}

void UStrikeForceUserSettings::StepGraphicsOption(EStrikeForceGraphicsOption Option, int32 Delta)
{
	const int32 Count = GetGraphicsOptionCount(Option);

	if (Count <= 0 || Delta == 0)
	{
		return;
	}

	const int32 Current_ = GetGraphicsOptionIndex(Option);

	// from a value outside the list (custom quality), the first step lands on the nearest end
	const int32 Next = Current_ == INDEX_NONE ? (Delta > 0 ? 0 : Count - 1) : FMath::Clamp(Current_ + Delta, 0, Count - 1);

	if (Next == Current_)
	{
		return;
	}

	switch (Option)
	{
	case EStrikeForceGraphicsOption::Resolution:
	{
		const TArray<FIntPoint> Resolutions = GetResolutionChoices();
		Current.Resolution = Resolutions[Next];
		break;
	}
	case EStrikeForceGraphicsOption::WindowMode: Current.WindowMode = Next; break;
	case EStrikeForceGraphicsOption::OverallQuality: Current.Quality.SetFromSingleQualityLevel(Next); break;
	case EStrikeForceGraphicsOption::AntiAliasing: Current.AntiAliasingMethod = StrikeForceGraphics::AntiAliasingMethods[Next]; break;
	case EStrikeForceGraphicsOption::VSync: Current.bVSync = Next == 1; break;
	case EStrikeForceGraphicsOption::ShowFPS: Current.bShowFPS = Next == 1; break;
	case EStrikeForceGraphicsOption::FrameRateLimit: Current.FrameRateLimit = StrikeForceGraphics::FrameRateLimits[Next]; break;
	default:
		if (int32* Level = StrikeForceGraphics::QualityOf(Current.Quality, Option))
		{
			*Level = Next;
		}
		break;
	}

	NotifySettingsChanged();
}

void UStrikeForceUserSettings::SetShowFPS(bool bValue)
{
	if (Current.bShowFPS != bValue)
	{
		Current.bShowFPS = bValue;
		NotifySettingsChanged();
	}
}

void UStrikeForceUserSettings::ResetGraphicsSettings()
{
	Current.Resolution = GetDesktopResolution();
	Current.WindowMode = static_cast<int32>(EWindowMode::WindowedFullscreen);
	Current.Quality.SetFromSingleQualityLevel(2);
	Current.AntiAliasingMethod = -1;
	Current.bVSync = false;
	Current.FrameRateLimit = 0.0f;
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::SyncGraphicsFromEngine()
{
	const FPlayerValues Saved = GetSavedValues();

	if (Current.GraphicsEqual(Saved))
	{
		return;
	}

	Current.Resolution = Saved.Resolution;
	Current.WindowMode = Saved.WindowMode;
	Current.Quality = Saved.Quality;
	Current.AntiAliasingMethod = Saved.AntiAliasingMethod;
	Current.bVSync = Saved.bVSync;
	Current.FrameRateLimit = Saved.FrameRateLimit;
	NotifySettingsChanged();
}

void UStrikeForceUserSettings::ValidateSettings()
{
	Super::ValidateSettings();

	FPlayerValues Saved = GetSavedValues();
	SanitizeValues(Saved);
	SetSavedValues(Saved);

	SanitizeValues(Current);
}

bool UStrikeForceUserSettings::SanitizeValues(FPlayerValues& Values)
{
	using namespace StrikeForceUserSettingsPrivate;

	bool bChanged = false;

	bChanged |= SanitizeFloat(Values.MouseSensitivityX, MinMouseSensitivity, MaxMouseSensitivity, DefaultMouseSensitivity);
	bChanged |= SanitizeFloat(Values.MouseSensitivityY, MinMouseSensitivity, MaxMouseSensitivity, DefaultMouseSensitivity);
	bChanged |= SanitizeFloat(Values.AimSensitivity, MinAimSensitivity, MaxAimSensitivity, DefaultAimSensitivity);
	bChanged |= SanitizeFloat(Values.FieldOfView, MinFieldOfView, MaxFieldOfView, DefaultFieldOfView);

	for (int32& Volume : Values.Volumes)
	{
		bChanged |= SanitizeVolume(Volume);
	}

	// key bindings: exactly one valid key per action, no key shared by two actions, no key of a fixed control
	EStrikeForceKeyboardLayout Layout = EStrikeForceKeyboardLayout::Azerty;

	if (!FindKeyboardLayout(Values.KeyBindings, Layout))
	{
		Layout = DetectKeyboardLayout();
	}

	TArray<FStrikeForceKeyBinding> Repaired;
	TSet<FKey> UsedKeys;

	for (int32 Index = 0; Index < NumActions; ++Index)
	{
		const EStrikeForceKeyAction Action = static_cast<EStrikeForceKeyAction>(Index);
		const FStrikeForceKeyBinding* Saved = Values.KeyBindings.FindByPredicate([Action](const FStrikeForceKeyBinding& Binding) { return Binding.Action == Action; });

		FKey Key = Saved ? Saved->Key : FKey();

		bool bKeyValid = IsBindableKey(Key) && !UsedKeys.Contains(Key);

		for (const FStrikeForceFixedControl& Fixed : GetFixedControls())
		{
			bKeyValid &= !(Fixed.Keys.Contains(Key) && !(Fixed.bIsSecondaryKeyOfAction && Fixed.SecondaryOfAction == Action));
		}

		if (!bKeyValid)
		{
			Key = GetDefaultKey(Action, Layout);

			// the default is taken by another action: leave this one unbound rather than sharing a key
			if (UsedKeys.Contains(Key))
			{
				Key = EKeys::Invalid;
			}
		}

		if (Key.IsValid())
		{
			UsedKeys.Add(Key);
		}

		Repaired.Add({ Action, Key });
	}

	bChanged |= !(Repaired == Values.KeyBindings);

	Values.KeyBindings = MoveTemp(Repaired);

	return bChanged;
}

void UStrikeForceUserSettings::NotifySettingsChanged()
{
	OnSettingsChanged.Broadcast();
}

#undef LOCTEXT_NAMESPACE
