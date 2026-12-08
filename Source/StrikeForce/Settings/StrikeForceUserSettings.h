// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameUserSettings.h"
#include "InputCoreTypes.h"
#include "Scalability.h"
#include "StrikeForceUserSettings.generated.h"

/** Keyboard controls the player can rebind from the settings menu */
UENUM(BlueprintType)
enum class EStrikeForceKeyAction : uint8
{
	MoveForward,
	MoveBackward,
	MoveLeft,
	MoveRight,
	Jump,
	Sprint,
	Reload,

	/** Lot 10: tactical slide, from a sprint */
	Slide,

	/** Lot 17: crouch on / off */
	Crouch,

	Count UMETA(Hidden)
};

/** Movement key presets: ZQSD for AZERTY keyboards, WASD for QWERTY (and QWERTZ) keyboards */
UENUM(BlueprintType)
enum class EStrikeForceKeyboardLayout : uint8
{
	Azerty,
	Qwerty
};

/** Volume channels of the audio settings. Each one drives a sound class of the mix (Content/Audio/Mixes) */
UENUM(BlueprintType)
enum class EStrikeForceVolume : uint8
{
	/** Everything */
	Master,

	/** Weapons, impacts, footsteps, foley, interface */
	Effects,

	/** Background of the maps */
	Ambience,

	/** Music, when the game has some */
	Music,

	Count UMETA(Hidden)
};

/** Result of a key rebind request */
UENUM(BlueprintType)
enum class EStrikeForceRebindResult : uint8
{
	/** The key is now bound to the action */
	Bound,

	/** The key was used by another rebindable action: the two actions exchanged their keys */
	Swapped,

	/** The key is used by a control that can't be changed (fire, aim, weapons, pause...). Nothing changed */
	ConflictWithFixedControl,

	/** The key can't be bound: gamepad, mouse axis, touch, Escape or an unknown key. Nothing changed */
	InvalidKey
};

/** A rebindable action and its keyboard or mouse button key */
/** Lot 13: graphics settings shown in the settings screen. All of them are engine settings (UGameUserSettings, scalability) */
UENUM(BlueprintType)
enum class EStrikeForceGraphicsOption : uint8
{
	Resolution,
	WindowMode,
	OverallQuality,
	TextureQuality,
	ShadowQuality,
	EffectsQuality,
	PostProcessQuality,
	ViewDistance,
	AntiAliasing,
	VSync,
	FrameRateLimit,
	/** Lot 16: lighting (global illumination), reflections and anti-aliasing quality scalability groups */
	GlobalIllumination,
	Reflections,
	AntiAliasingQuality,
	/** Lot 16: the frame rate counter of the HUD (a player setting, not an engine one) */
	ShowFPS,
	Count UMETA(Hidden)
};

USTRUCT(BlueprintType)
struct FStrikeForceKeyBinding
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Controls")
	EStrikeForceKeyAction Action = EStrikeForceKeyAction::MoveForward;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Controls")
	FKey Key;

	bool operator==(const FStrikeForceKeyBinding& Other) const { return Action == Other.Action && Key == Other.Key; }
};

/** A control that can't be rebound, shown in the settings menu and protected against conflicts */
USTRUCT(BlueprintType)
struct FStrikeForceFixedControl
{
	GENERATED_BODY()

	/** Name of the control, e.g. TIRER */
	UPROPERTY(BlueprintReadOnly, Category="Controls")
	FText Label;

	/** Keys of the control */
	UPROPERTY(BlueprintReadOnly, Category="Controls")
	TArray<FKey> Keys;

	/** Set when the control is a secondary key of a rebindable action (arrow keys): binding that key to the same action is allowed */
	UPROPERTY(BlueprintReadOnly, Category="Controls")
	bool bIsSecondaryKeyOfAction = false;

	UPROPERTY(BlueprintReadOnly, Category="Controls")
	EStrikeForceKeyAction SecondaryOfAction = EStrikeForceKeyAction::MoveForward;
};

DECLARE_MULTICAST_DELEGATE(FOnStrikeForceSettingsChanged);

/**
 *  Player settings of Strike Force: controls, mouse and aim, display.
 *  Single place where the player's preferences live. Saved in GameUserSettings.ini (Saved/Config/<Platform>)
 *  with the engine's own video settings, through the native UGameUserSettings system.
 *  Set as the project's game user settings class in DefaultEngine.ini (GameUserSettingsClassName).
 *
 *  Two sets of values:
 *  - the values in use, returned by the getters. Every setter validates its value and broadcasts OnSettingsChanged,
 *    so the character, the camera and the input preview the change immediately;
 *  - the saved values, the config properties written to GameUserSettings.ini.
 *  A change stays pending until ApplyPlayerSettings() saves it, or RevertPlayerSettings() goes back to the saved values.
 *  The engine also saves this file by itself (on exit, UGameEngine::PreExit, and in ApplySettings): it only ever
 *  writes the saved values, so a change the player didn't apply is never written behind their back.
 *  Invalid or missing values in the file (manual edit, older version) are replaced by the defaults when loading.
 */
UCLASS(config=GameUserSettings, configdonotcheckdefaults)
class STRIKEFORCE_API UStrikeForceUserSettings : public UGameUserSettings
{
	GENERATED_BODY()

public:

	//~ Value ranges, also used by the settings menu sliders

	static constexpr float MinMouseSensitivity = 0.1f;
	static constexpr float MaxMouseSensitivity = 5.0f;
	static constexpr float DefaultMouseSensitivity = 1.0f;

	static constexpr float MinAimSensitivity = 0.1f;
	static constexpr float MaxAimSensitivity = 2.0f;

	/** Same value as the aim component used before the settings existed: no change for the player by default */
	static constexpr float DefaultAimSensitivity = 0.7f;

	static constexpr float MinFieldOfView = 70.0f;
	static constexpr float MaxFieldOfView = 110.0f;

	/** Horizontal field of view of the character's camera before the settings existed */
	static constexpr float DefaultFieldOfView = 90.0f;

	/** Volumes are whole percentages: exact in the saved file, no rounding drift */
	static constexpr int32 MinVolume = 0;
	static constexpr int32 MaxVolume = 100;
	static constexpr int32 DefaultVolume = 100;
	static constexpr int32 DefaultMusicVolume = 70;

	/** One set of player settings: the values in use, or the saved values */
	struct FPlayerValues
	{
		float MouseSensitivityX = DefaultMouseSensitivity;
		float MouseSensitivityY = DefaultMouseSensitivity;
		float AimSensitivity = DefaultAimSensitivity;
		bool bInvertMouseY = false;
		float FieldOfView = DefaultFieldOfView;

		/** Percentages, one per EStrikeForceVolume */
		int32 Volumes[static_cast<int32>(EStrikeForceVolume::Count)] = { DefaultVolume, DefaultVolume, DefaultVolume, DefaultMusicVolume };

		/** One entry per rebindable action */
		TArray<FStrikeForceKeyBinding> KeyBindings;

		//~ Lot 13: graphics (engine video settings)
		FIntPoint Resolution = FIntPoint(1920, 1080);
		int32 WindowMode = 0;
		Scalability::FQualityLevels Quality;
		/** r.AntiAliasingMethod: -1 keeps the project setting, 0 none, 1 FXAA, 2 TAA, 4 TSR */
		int32 AntiAliasingMethod = -1;
		bool bVSync = false;
		float FrameRateLimit = 0.0f;

		/** Lot 16: frame rate counter of the HUD */
		bool bShowFPS = false;

		bool GraphicsEqual(const FPlayerValues& Other) const
		{
			return Resolution == Other.Resolution && WindowMode == Other.WindowMode && Quality == Other.Quality && AntiAliasingMethod == Other.AntiAliasingMethod
				&& bVSync == Other.bVSync && FrameRateLimit == Other.FrameRateLimit;
		}

		bool operator==(const FPlayerValues& Other) const
		{
			return MouseSensitivityX == Other.MouseSensitivityX && MouseSensitivityY == Other.MouseSensitivityY && AimSensitivity == Other.AimSensitivity
				&& bInvertMouseY == Other.bInvertMouseY && FieldOfView == Other.FieldOfView && KeyBindings == Other.KeyBindings
				&& FMemory::Memcmp(Volumes, Other.Volumes, sizeof(Volumes)) == 0 && GraphicsEqual(Other) && bShowFPS == Other.bShowFPS;
		}
	};

	/** Broadcast after any change of the values in use, including an apply or a revert */
	FOnStrikeForceSettingsChanged OnSettingsChanged;

	/** Returns the project's user settings, or nullptr if the project isn't set to use this class */
	static UStrikeForceUserSettings* Get();

	//~ Pending changes

	/** Returns true if the values in use differ from the saved values: changes previewed but not applied yet */
	UFUNCTION(BlueprintPure, Category="Settings")
	bool HasUnappliedPlayerSettings() const;

	/** The values in use become the saved values, written to GameUserSettings.ini */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void ApplyPlayerSettings();

	/** Goes back to the saved values, key bindings included */
	UFUNCTION(BlueprintCallable, Category="Settings")
	void RevertPlayerSettings();

	//~ Mouse and aim

	UFUNCTION(BlueprintPure, Category="Settings|Mouse")
	float GetMouseSensitivityX() const { return Current.MouseSensitivityX; }

	UFUNCTION(BlueprintPure, Category="Settings|Mouse")
	float GetMouseSensitivityY() const { return Current.MouseSensitivityY; }

	/** Look sensitivity multiplier while aiming down sights, on top of the hip fire sensitivity. Mouse and gamepad */
	UFUNCTION(BlueprintPure, Category="Settings|Mouse")
	float GetAimSensitivity() const { return Current.AimSensitivity; }

	UFUNCTION(BlueprintPure, Category="Settings|Mouse")
	bool GetInvertMouseY() const { return Current.bInvertMouseY; }

	UFUNCTION(BlueprintCallable, Category="Settings|Mouse")
	void SetMouseSensitivityX(float Value);

	UFUNCTION(BlueprintCallable, Category="Settings|Mouse")
	void SetMouseSensitivityY(float Value);

	UFUNCTION(BlueprintCallable, Category="Settings|Mouse")
	void SetAimSensitivity(float Value);

	UFUNCTION(BlueprintCallable, Category="Settings|Mouse")
	void SetInvertMouseY(bool bValue);

	/** Mouse and aim back to their defaults */
	UFUNCTION(BlueprintCallable, Category="Settings|Mouse")
	void ResetMouseSettings();

	//~ Display

	/** Horizontal field of view outside aiming down sights. The sprint widens it temporarily on top of this value */
	UFUNCTION(BlueprintPure, Category="Settings|Display")
	float GetFieldOfView() const { return Current.FieldOfView; }

	UFUNCTION(BlueprintCallable, Category="Settings|Display")
	void SetFieldOfView(float Value);

	UFUNCTION(BlueprintCallable, Category="Settings|Display")
	void ResetDisplaySettings();

	/** Lot 16: frame rate counter in a corner of the HUD */
	UFUNCTION(BlueprintPure, Category="Settings|Display")
	bool GetShowFPS() const { return Current.bShowFPS; }

	UFUNCTION(BlueprintCallable, Category="Settings|Display")
	void SetShowFPS(bool bValue);

	/** Lot 16: the quality presets of the menu (FAIBLE, MOYEN, ÉLEVÉ, ULTRA): the engine scalability levels 0 to 3 (Epic) */
	static constexpr int32 NumQualityPresets = 4;

	//~ Audio

	/** Volume of a channel in use, 0 to 100 */
	UFUNCTION(BlueprintPure, Category="Settings|Audio")
	int32 GetVolumePercent(EStrikeForceVolume Channel) const;

	/** Volume of a channel in use, 0 to 1, as applied to the sound mix */
	UFUNCTION(BlueprintPure, Category="Settings|Audio")
	float GetVolume(EStrikeForceVolume Channel) const { return GetVolumePercent(Channel) / 100.0f; }

	UFUNCTION(BlueprintCallable, Category="Settings|Audio")
	void SetVolumePercent(EStrikeForceVolume Channel, int32 Value);

	/** Every volume back to its default */
	UFUNCTION(BlueprintCallable, Category="Settings|Audio")
	void ResetAudioSettings();

	/** Name of a volume channel for the menus, e.g. VOLUME GÉNÉRAL */
	static FText GetVolumeDisplayName(EStrikeForceVolume Channel);

	//~ Lot 13: graphics. Pending like the other settings; applied with ApplySettings (resolution, scalability, V-Sync,
	//~ frame rate) only when one of them changed

	/** Index of the current value of an option in its list of values, INDEX_NONE when it matches none (custom quality) */
	UFUNCTION(BlueprintPure, Category="Settings|Graphics")
	int32 GetGraphicsOptionIndex(EStrikeForceGraphicsOption Option) const;

	/** Number of values of an option */
	UFUNCTION(BlueprintPure, Category="Settings|Graphics")
	int32 GetGraphicsOptionCount(EStrikeForceGraphicsOption Option) const;

	/** Current value of an option, as shown */
	UFUNCTION(BlueprintPure, Category="Settings|Graphics")
	FText GetGraphicsOptionText(EStrikeForceGraphicsOption Option) const;

	/** Moves an option to the previous (-1) or next (+1) value of its list. Pending until applied */
	UFUNCTION(BlueprintCallable, Category="Settings|Graphics")
	void StepGraphicsOption(EStrikeForceGraphicsOption Option, int32 Delta);

	/** Display name of an option */
	static FText GetGraphicsOptionDisplayName(EStrikeForceGraphicsOption Option);

	/** Graphics back to their defaults: desktop resolution, borderless window, high quality, project anti-aliasing */
	UFUNCTION(BlueprintCallable, Category="Settings|Graphics")
	void ResetGraphicsSettings();

	/**
	 *  Takes the graphics in use from the engine video settings. The engine can change them after the load (-ResX/-ResY
	 *  command line, window mode toggled): called when the settings menu opens, where nothing is pending yet (leaving
	 *  the menu applies or discards the changes), so that it doesn't show an engine change as a change of the player
	 */
	UFUNCTION(BlueprintCallable, Category="Settings|Graphics")
	void SyncGraphicsFromEngine();

	//~ Controls

	/** Returns the key bound to a rebindable action */
	UFUNCTION(BlueprintPure, Category="Settings|Controls")
	FKey GetKey(EStrikeForceKeyAction Action) const;

	/** Binds a key to an action. A key already used by another rebindable action is exchanged with it */
	UFUNCTION(BlueprintCallable, Category="Settings|Controls")
	EStrikeForceRebindResult RebindKey(EStrikeForceKeyAction Action, FKey NewKey, EStrikeForceKeyAction& OutSwappedAction);

	/** Binds the movement keys of a layout preset, the other controls are kept */
	UFUNCTION(BlueprintCallable, Category="Settings|Controls")
	void ApplyKeyboardLayout(EStrikeForceKeyboardLayout Layout);

	/** Every rebindable control back to its default, with the movement keys of the given layout */
	UFUNCTION(BlueprintCallable, Category="Settings|Controls")
	void ResetKeyBindings(EStrikeForceKeyboardLayout Layout);

	/** Returns the preset matching the current movement keys. False if they were customized */
	UFUNCTION(BlueprintPure, Category="Settings|Controls")
	bool GetCurrentKeyboardLayout(EStrikeForceKeyboardLayout& OutLayout) const;

	/** Guesses the layout of the keyboard from the operating system. AZERTY when it can't be told */
	UFUNCTION(BlueprintPure, Category="Settings|Controls")
	static EStrikeForceKeyboardLayout DetectKeyboardLayout();

	/** Default key of an action for a layout */
	static FKey GetDefaultKey(EStrikeForceKeyAction Action, EStrikeForceKeyboardLayout Layout);

	/** Controls that can't be rebound: fire, aim, weapon slots, mouse wheel, pause, arrow keys */
	static const TArray<FStrikeForceFixedControl>& GetFixedControls();

	/** Returns true if a key can be bound to a rebindable action: keyboard key or extra mouse button */
	static bool IsBindableKey(const FKey& Key);

	/** Returns true for keyboard keys, as opposed to mouse, gamepad and touch inputs */
	static bool IsKeyboardKey(const FKey& Key);

	/** Name of a rebindable action, e.g. AVANCER */
	static FText GetActionDisplayName(EStrikeForceKeyAction Action);

	/** Short name of a key for the menus, in French for the common keys, e.g. MAJ GAUCHE */
	static FText GetKeyDisplayName(const FKey& Key);

	//~ UGameUserSettings interface

	/** Video defaults of the engine, then the defaults of Strike Force */
	virtual void SetToDefaults() override;

	/** Loads the saved values, repairs invalid ones and puts them in use */
	virtual void LoadSettings(bool bForceReload = false) override;

	/** Repairs invalid values */
	virtual void ValidateSettings() override;
	virtual void ApplyNonResolutionSettings() override;

protected:

	/** Clamps the values and repairs the key bindings. Returns true if something was changed */
	static bool SanitizeValues(FPlayerValues& Values);

	/** Returns the preset matching movement keys. False if they were customized */
	static bool FindKeyboardLayout(const TArray<FStrikeForceKeyBinding>& Bindings, EStrikeForceKeyboardLayout& OutLayout);

	/** Every rebindable control with its default key for a layout */
	static TArray<FStrikeForceKeyBinding> MakeDefaultKeyBindings(EStrikeForceKeyboardLayout Layout);

	/** The config properties, as a set of values */
	FPlayerValues GetSavedValues() const;

	/** Sets the config properties. Doesn't write the file */
	void SetSavedValues(const FPlayerValues& Values);

	/** Calls OnSettingsChanged */
	void NotifySettingsChanged();

	/** Values in use: previewed by the game, saved by ApplyPlayerSettings */
	FPlayerValues Current;

	//~ Saved values, as in GameUserSettings.ini. Defaults keep the feel the game had before the settings existed

	UPROPERTY(config)
	float MouseSensitivityX = DefaultMouseSensitivity;

	UPROPERTY(config)
	float MouseSensitivityY = DefaultMouseSensitivity;

	UPROPERTY(config)
	float AimSensitivity = DefaultAimSensitivity;

	UPROPERTY(config)
	bool bInvertMouseY = false;

	UPROPERTY(config)
	float FieldOfView = DefaultFieldOfView;

	//~ Volumes, percentages

	UPROPERTY(config)
	int32 MasterVolume = DefaultVolume;

	UPROPERTY(config)
	int32 EffectsVolume = DefaultVolume;

	UPROPERTY(config)
	int32 AmbienceVolume = DefaultVolume;

	UPROPERTY(config)
	int32 MusicVolume = DefaultMusicVolume;

	/** One entry per rebindable action */
	UPROPERTY(config)
	TArray<FStrikeForceKeyBinding> KeyBindings;

	/** False until the default key bindings have been chosen for this keyboard, on first launch */
	UPROPERTY(config)
	bool bKeyBindingsInitialized = false;

	/** Lot 13: anti-aliasing method chosen in the settings (r.AntiAliasingMethod), -1 keeps the project setting */
	UPROPERTY(config)
	int32 AntiAliasingMethod = -1;

	/** Lot 16: frame rate counter of the HUD */
	UPROPERTY(config)
	bool bShowFPS = false;

	/** Lot 13: resolutions offered by the settings (supported fullscreen resolutions, 1280 x 720 at least) */
	TArray<FIntPoint> GetResolutionChoices() const;

	/** Lot 13: sets r.AntiAliasingMethod for the chosen method (above the project setting), nothing for -1 */
	void ApplyAntiAliasingMethod() const;
};
