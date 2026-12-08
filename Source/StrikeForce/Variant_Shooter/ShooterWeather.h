// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterWeather.generated.h"

class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UDirectionalLightComponent;
class UAudioComponent;
class UMaterialInstanceDynamic;
class USoundBase;

/**
 *  Lot 22: the weather of a map under the rain. One actor placed by the map builder:
 *  - the rain itself, three shells of falling streaks around the eye of the player (2 m, 6 m and 14 m away). They are
 *    ordinary translucent surfaces: what stands nearer than a shell hides it, so a room shows the rain through its
 *    windows only. The nearest shell fades when something is over the head of the player (a roof, a container);
 *  - the sound of the rain, lower under a roof;
 *  - lightning: now and then a white light from the sky for a few tenths of a second, and its thunder a moment later.
 *  Lot 23: the streaks fall at the speed of real rain and lean with the wind and with the motion of the player (the drops
 *  come at a running player), and drops splash on what stands in the open around the player.
 *  Nothing of this touches the game: no collision, no effect on the bots (except BotSightScale).
 */
UCLASS()
class STRIKEFORCE_API AShooterWeather : public AActor
{
	GENERATED_BODY()

public:

	AShooterWeather();

	virtual void Tick(float DeltaSeconds) override;

	/** A lightning now (tests, captures) */
	UFUNCTION(BlueprintCallable, Category="Weather")
	void TriggerLightning();

	/** Number of lightnings since the start */
	UFUNCTION(BlueprintPure, Category="Weather")
	int32 GetLightningCount() const { return LightningCount; }

	/** Light of the lightning now, lux */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetFlashIntensity() const;

	/** Lot 23: the share of a full flash given to the clouds of the sky now (0 to 1), and the layers of clouds lit by it */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetCloudFlash() const { return CloudFlash; }

	UFUNCTION(BlueprintPure, Category="Weather")
	int32 GetCloudLayerCount() const { return CloudMaterials.Num(); }

	/** 0 in the open, 1 under a roof */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetShelter() const { return Shelter; }

	/** True when the shells of the rain have their mesh and their material */
	UFUNCTION(BlueprintPure, Category="Weather")
	bool IsRaining() const;

	/** Distance from the eye of the player to the middle of the shells, cm (tests: they follow the view) */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetDistanceToView() const;

	/** Lot 23: velocity of the drops seen from the eye of the player, cm/s: their fall, the wind, less the motion of the player */
	UFUNCTION(BlueprintPure, Category="Weather")
	FVector GetRainVelocity() const { return RainVelocity; }

	/** Lot 23: axis of the shells, toward where the drops come from (straight up when nothing moves) */
	UFUNCTION(BlueprintPure, Category="Weather")
	FVector GetRainAxis() const { return RainAxis; }

	/** Lot 23: speed of the fall of the drops, cm/s */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetRainFallSpeed() const { return RainFallSpeed; }

	/** Lot 23: the wind of this map, cm/s */
	UFUNCTION(BlueprintPure, Category="Weather")
	FVector GetWind() const { return Wind; }

	/** Lot 23: distance of each shell from the eye, cm (0 to 2, nearest first) */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetShellRadius(int32 Index) const;

	/** Lot 23: how far the streaks of a shell have run, in turns of its texture (0 to 1, the Phase of its material) */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetShellPhase(int32 Index) const { return (Index >= 0 && Index < 3) ? ShellPhase[Index] : 0.0f; }

	/** Lot 23: length of one turn of the texture of a shell along its axis, cm */
	UFUNCTION(BlueprintPure, Category="Weather")
	float GetShellPeriod(int32 Index) const;

	/** Lot 23: shows or hides one shell (tests: the motion of each shell is measured alone) */
	UFUNCTION(BlueprintCallable, Category="Weather")
	void SetShellVisible(int32 Index, bool bVisible);

	/** Lot 23: splashes placed since the start, and the place and spawn time of one of them */
	UFUNCTION(BlueprintPure, Category="Weather")
	int32 GetSplashesPlaced() const { return SplashesPlaced; }

	UFUNCTION(BlueprintPure, Category="Weather")
	int32 GetSplashSlots() const { return SplashPoints.Num(); }

	UFUNCTION(BlueprintPure, Category="Weather")
	FVector GetSplashLocation(int32 Index) const { return SplashPoints.IsValidIndex(Index) ? SplashPoints[Index] : FVector::ZeroVector; }

	UFUNCTION(BlueprintPure, Category="Weather")
	float GetSplashSpawnTime(int32 Index) const { return SplashTimes.IsValidIndex(Index) ? SplashTimes[Index] : -100.0f; }

	/** Lot 23, tests: holds the light of the lightning on (lux, from this yaw and pitch), 0 to give it back to the storm.
	 *  The water of the harbor is black at night: its waves are filmed in the glints of this light */
	UFUNCTION(BlueprintCallable, Category="Weather|Test")
	void SetTestLight(float Lux, float Yaw, float Pitch);

	/** Lot 23, tests: no lightning while a motion is filmed (a flash changes the whole picture), then the storm again */
	UFUNCTION(BlueprintCallable, Category="Weather|Test")
	void SetLightningPaused(bool bPaused);

	/** Lot 23: puts a splash at a place now (tests: one splash is filmed while its ring widens) */
	UFUNCTION(BlueprintCallable, Category="Weather")
	void PlaceSplashAt(const FVector& Location, const FVector& Normal);

	/** Lot 23: wind of the world, cm/s: the wind of its weather actor, else the breeze every map has */
	static FVector GetWorldWind(const UObject* WorldContext);

	/** Lot 23: gives the wind of the world to the materials (MPC_SF_Wind: Wind = x, y in cm/s, 0, strength 0 to 1): the
	 *  water, the flags and the grass move with it. Called by the game mode and by the weather actor */
	static void PushWorldWind(const UObject* WorldContext);

	/** How well the bots see in the weather of this world: 1 without a weather actor (a clear day) */
	static float GetBotSightScale(const UObject* WorldContext);

protected:

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<USceneComponent> Root;

	/** The three shells of the rain, nearest first */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TArray<TObjectPtr<UStaticMeshComponent>> Shells;

	/** The light of the lightning */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UDirectionalLightComponent> Flash;

	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UAudioComponent> RainAudio;

	/** Lot 23: the splashes of the drops, in world space (one instance per splash, its spawn time in its custom data) */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UInstancedStaticMeshComponent> Splashes;

	/** Lot 23: speed of the fall of the drops, cm/s (heavy rain falls at 8 to 9 m/s) */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 100, Units = "cm/s"))
	float RainFallSpeed = 900.0f;

	/** Lot 23: the wind, cm/s, horizontal. The rain leans with it; smoke, flags and grass of the map follow it too */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (Units = "cm/s"))
	FVector Wind = FVector(260.0f, 70.0f, 0.0f);

	/** Lot 23: splashes alive at once, their life, and how far from the player they fall */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0, ClampMax = 400))
	int32 SplashCount = 140;

	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0.1, Units = "s"))
	float SplashLife = 0.45f;

	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 100, Units = "cm"))
	float SplashRadius = 1400.0f;

	/** How strong the rain is drawn, 0 to 1 */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0, ClampMax = 1))
	float RainAmount = 0.75f;

	/** How well the bots see in this weather: multiplies how fast they make out an enemy and how far they see (1: a clear
	 *  day). At night in the rain a bot needs longer to spot a target; a shot gives its author away as before. It changes
	 *  nothing to what the player sees */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0.3, ClampMax = 1))
	float BotSightScale = 0.7f;

	/** Volume of the rain in the open, and its share under a roof */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0, ClampMax = 2))
	float RainVolume = 0.55f;

	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0, ClampMax = 1))
	float ShelterVolume = 0.45f;

	/** Seconds between two lightnings (0 and 0: never) */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0, Units = "s"))
	float LightningMin = 22.0f;

	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0, Units = "s"))
	float LightningMax = 50.0f;

	/** Light of a lightning at its brightest, lux (the moon of the map gives a fraction of a lux) */
	UPROPERTY(EditAnywhere, Category="Weather", meta = (ClampMin = 0))
	float FlashLux = 5.0f;

	UPROPERTY(EditAnywhere, Category="Weather")
	TSoftObjectPtr<USoundBase> RainSound;

	UPROPERTY(EditAnywhere, Category="Weather")
	TSoftObjectPtr<USoundBase> ThunderSound;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> ShellMaterials;

	/** Lot 23: the materials of the layers of clouds of the map (actors tagged SF_CloudLayer), lit by the flashes */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> CloudMaterials;

	float CloudFlash = 0.0f;

	/** Lot 23: while a flash lights the air, the volumetric fog keeps less of its previous frames. With its usual history
	 *  (0.9) the sky stayed lit between the two strokes and for more than half a second after the flash, measured frame
	 *  by frame; at 0.3 it follows the strokes. Its usual value comes back a moment after the light is gone */
	float FogHistoryDuringFlash = 0.3f;
	float SavedFogHistory = -1.0f;
	double LastFlashLightTime = -100.0;
	void UpdateFogHistory(float Light, double Now);
	void RestoreFogHistory();

	/** Lot 23: lean and speed of the streaks */
	FVector RainVelocity = FVector(0.0, 0.0, -900.0);
	FVector RainAxis = FVector::UpVector;
	FVector SmoothedPlayerVelocity = FVector::ZeroVector;
	float ShellPhase[3] = { 0.0f, 0.0f, 0.0f };
	float TestLightLux = 0.0f;
	bool bLightningPaused = false;

	/** Lot 23: the splashes */
	TArray<FVector> SplashPoints;
	TArray<float> SplashTimes;
	int32 NextSplash = 0;
	int32 SplashesPlaced = 0;
	float SplashCarry = 0.0f;

	void UpdateRainLean(float DeltaSeconds, const APlayerController* PC);
	void UpdateSplashes(float DeltaSeconds, const FVector& Eye);
	void PlaceSplash(const FVector& Location, const FVector& Normal, double Now);

	double NextLightning = 0.0;
	double FlashStart = -100.0;
	double ThunderTime = -1.0;
	int32 LightningCount = 0;
	float Shelter = 0.0f;
	double NextShelterCheck = 0.0;
	float ShelterTarget = 0.0f;

	/** Light of a lightning a time after its start: two strokes, the second weaker */
	static float FlashEnvelope(float Time);
};
