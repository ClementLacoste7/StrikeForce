// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ShooterUIStyle.h"
#include "ShooterWeaponHUD.generated.h"

class UTextBlock;
class UBorder;
class USizeBox;
class UCanvasPanel;
class UCanvasPanelSlot;
class UWidget;
class UImage;
class UTexture2D;
class UProgressBar;
class AShooterWeapon;

/**
 *  Weapon HUD of the local player, part of the Strike Force match UI built in C++
 *  - Lot 13: weapon panel (silhouette, name, type and fire mode, magazine, reserve, scope zoom, reload progress), bottom right
 *  - Lot 13: health panel (value, bar with the damage trail, critical state) and damage feedback (red screen edges), bottom left
 *  - Ammo panel: weapon name, magazine and reserve ammo, reload progress
 *  - Dynamic crosshair: opens up with the weapon spread
 *  - Hit marker: shown when a shot hits an enemy, red on a kill
 *  - Scope (Lot 11): with a scoped weapon fully aimed, the scope reticle over a black mask, and its zoom
 *  Reads the equipped weapon of the possessed character and only updates the widgets whose values changed
 */
UCLASS()
class STRIKEFORCE_API UShooterWeaponHUD : public UUserWidget
{
	GENERATED_BODY()

protected:

	/** Distance between the crosshair lines and the screen center when the spread is zero */
	UPROPERTY(EditAnywhere, Category="Crosshair", meta = (ClampMin = 0, ClampMax = 50))
	float CrosshairMinGap = 4.0f;

	/** Crosshair lines length */
	UPROPERTY(EditAnywhere, Category="Crosshair", meta = (ClampMin = 1, ClampMax = 50))
	float CrosshairLineLength = 9.0f;

	/** Crosshair lines thickness */
	UPROPERTY(EditAnywhere, Category="Crosshair", meta = (ClampMin = 1, ClampMax = 10))
	float CrosshairLineThickness = 2.0f;

	/** How long the hit marker stays on screen */
	UPROPERTY(EditAnywhere, Category="Hit Marker", meta = (ClampMin = 0.05, ClampMax = 2, Units = "s"))
	float HitMarkerDuration = 0.2f;

	/** How long the hit marker stays on screen for a kill */
	UPROPERTY(EditAnywhere, Category="Hit Marker", meta = (ClampMin = 0.05, ClampMax = 2, Units = "s"))
	float KillMarkerDuration = 0.45f;

	/** Magazine ratio under which the ammo count turns to the warning color */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0, ClampMax = 1))
	float LowAmmoRatio = 0.25f;

	/** Width of the reload progress bar */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 20, ClampMax = 400))
	float ReloadBarWidth = 130.0f;

	//~ Widgets

	UPROPERTY(Transient)
	TObjectPtr<UWidget> AmmoPanel;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> WeaponNameText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> MagazineText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ReserveText;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> ReloadRow;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> ReloadBar;

	//~ Lot 13: weapon panel

	UPROPERTY(Transient)
	TObjectPtr<UImage> WeaponIcon;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> WeaponTypeText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ZoomText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ReloadHintText;

	/** Lot 18: class of the player, above the weapon name */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ClassText;

	/** Lot 18: spawn protection, above the health */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ProtectionText;

	/** Lot 18: damage direction indicator around the crosshair: an arc segment pointing toward the shooter */
	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> DamageIndicator;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> DamageIndicatorBars;

	/** Seconds the damage direction indicator stays */
	UPROPERTY(EditAnywhere, Category="Health", meta = (ClampMin = 0.2, ClampMax = 5, Units = "s"))
	float DamageIndicatorDuration = 1.6f;

	/** Distance of the indicator from the center of the screen */
	UPROPERTY(EditAnywhere, Category="Health", meta = (ClampMin = 40, ClampMax = 400))
	float DamageIndicatorRadius = 150.0f;

	/** Low ammo hint shown (not the empty one) */
	bool bLowAmmoHint = false;

	void UpdateDamageIndicator();

	//~ Lot 13: health panel and damage feedback

	/** Health under which the player is in a critical state (share of the maximum) */
	UPROPERTY(EditAnywhere, Category="Health", meta = (ClampMin = 0, ClampMax = 1))
	float CriticalHealthRatio = 0.25f;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> HealthPanel;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> HealthText;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> HealthBar;

	/** Trail behind the health bar: shows the damage just taken, then catches up */
	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> HealthTrailBar;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> CriticalText;

	UPROPERTY(Transient)
	TObjectPtr<UImage> HealthIcon;

	/** Red screen edges on damage and in the critical state */
	UPROPERTY(Transient)
	TObjectPtr<UImage> DamageVignette;

	float DisplayedHealth = -1.0f;
	float HealthTrail = 1.0f;
	float DamageFlash = 0.0f;
	float CriticalPulseTime = 0.0f;
	bool bDisplayedHealthPanel = false;

	/** Short transitions (weapon switch) */
	TArray<ShooterUIStyle::FTween> Tweens;

	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> Crosshair;

	/** Crosshair lines: up, down, left, right */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UCanvasPanelSlot>> CrosshairLineSlots;

	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> HitMarker;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> HitMarkerLines;

	//~ Lot 11: scope view

	/** Diameter of the scope on screen, body included, as a share of the screen height */
	UPROPERTY(EditAnywhere, Category="Scope", meta = (ClampMin = 0.5, ClampMax = 1.4))
	float ScopeScreenHeightRatio = 1.14f;

	/** Reference field of view of the magnification shown (x4 means 4 times narrower than this) */
	UPROPERTY(EditAnywhere, Category="Scope", meta = (ClampMin = 30, ClampMax = 120, Units = "Degrees"))
	float ScopeMagnificationReference = 90.0f;

	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> ScopePanel;

	UPROPERTY(Transient)
	TObjectPtr<UImage> ScopeImage;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> ScopeZoomText;

	/** Lot 21: body of the scope around the lens, shadow at the edge of the lens and reticle, drawn once in memory */
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> ScopeTexture;

	//~ Displayed values, to only update what changed

	TWeakObjectPtr<AShooterWeapon> DisplayedWeapon;
	int32 DisplayedMagazine = INDEX_NONE;
	int32 DisplayedReserve = INDEX_NONE;
	bool bDisplayedReloading = false;
	bool bDisplayedEquipped = false;
	bool bDisplayedCrosshair = false;
	float DisplayedGap = -1.0f;
	bool bDisplayedScope = false;
	FVector2D DisplayedScopeScreen = FVector2D::ZeroVector;
	int32 DisplayedZoomLevel = INDEX_NONE;

	/** Remaining hit marker time */
	float HitMarkerTimeLeft = 0.0f;

	/** Duration of the hit marker currently shown */
	float HitMarkerShownDuration = 0.0f;

	/** Lot 20: size of the hit marker once settled (larger for a headshot or a kill) */
	float HitMarkerBaseScale = 1.0f;

	/** Lot 16: HEADSHOT under the crosshair, and its remaining time */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> HeadshotText;

	float HeadshotTimeLeft = 0.0f;

	/** Lot 16: frame rate counter (Paramètres > Graphismes > Afficher les FPS), refreshed twice a second by a timer */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> FpsText;

	FTimerHandle FpsTimer;

	FDelegateHandle FpsSettingsHandle;

	/** Lot 16: shows or hides the frame rate counter as the settings say, and refreshes it */
	void UpdateFpsCounter();

	/** Lot 16: the setting of the frame rate counter changed */
	void HandleSettingsChanged();

	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

public:

	/** Shows the hit marker. Red and longer for a kill; orange, bigger, with HEADSHOT for a headshot */
	void ShowHitMarker(bool bKill, bool bHeadshot = false);

	/** Lot 16: text of the frame rate counter, empty when hidden (tests) */
	UFUNCTION(BlueprintPure, Category="HUD")
	FText GetFpsCounterText() const;

	/** Lot 16: true while HEADSHOT is on screen (tests) */
	UFUNCTION(BlueprintPure, Category="HUD")
	bool IsHeadshotShown() const { return HeadshotTimeLeft > 0.0f; }

protected:

	/** Builds the layout */
	virtual void NativeOnInitialized() override;

	/** Updates the values that changed */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/** Returns the weapon of the possessed character, if any */
	AShooterWeapon* GetDisplayedWeapon() const;

	/** Updates the ammo panel */
	void UpdateAmmo(AShooterWeapon* Weapon);

	/** Lot 13: updates the health panel and the damage feedback */
	void UpdateHealth(float DeltaTime);

	/** Lot 13: shows the silhouette, type and fire mode of a weapon */
	void ShowWeaponIdentity(AShooterWeapon* Weapon);

	/** Places the crosshair lines for the weapon spread */
	void UpdateCrosshair(AShooterWeapon* Weapon);

	/** Fades the hit marker */
	void UpdateHitMarker(float DeltaTime);

	/** Lot 11: shows or hides the scope, sized to the screen, with the current zoom */
	void UpdateScope(AShooterWeapon* Weapon);

	/** Lot 11: draws the scope mask and reticle in a texture */
	UTexture2D* CreateScopeTexture();
};
