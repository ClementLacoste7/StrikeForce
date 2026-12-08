// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ShooterMuzzleFlashComponent.generated.h"

class UStaticMeshComponent;
class UPointLightComponent;
class UMaterialInterface;

/**
 *  Muzzle flash of a weapon: three additive quads (one facing forward, two along the barrel) and a short shadowless light.
 *  Attached to the muzzle socket of the visible weapon mesh. Shown for a few frames on each shot with a random roll and size.
 *  No Tick: a timer hides it.
 *  Lot 20: the front quad draws a star and the two long quads a tongue of flame, each drawn differently on every shot (a
 *  random seed in their custom primitive data); the light is weak enough not to wash the ground under a fixed exposure
 */
UCLASS(ClassGroup=(Shooter), meta=(BlueprintSpawnableComponent))
class STRIKEFORCE_API UShooterMuzzleFlashComponent : public USceneComponent
{
	GENERATED_BODY()

public:

	/** Additive material of the front quad (the star seen from behind the weapon) */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash")
	TSoftObjectPtr<UMaterialInterface> FlashMaterial;

	/** Lot 20: additive material of the two quads along the barrel (the tongue of flame). None: Flash Material is used */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash")
	TSoftObjectPtr<UMaterialInterface> FlashSideMaterial;

	/** Diameter of the front flash */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash", meta = (ClampMin = 0, ClampMax = 200, Units = "cm"))
	float FlashSize = 16.0f;

	/** Length of the flash along the barrel */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash", meta = (ClampMin = 0, ClampMax = 300, Units = "cm"))
	float FlashLength = 34.0f;

	/** Time the flash stays visible */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash", meta = (ClampMin = 0.01, ClampMax = 0.5, Units = "s"))
	float FlashDuration = 0.045f;

	/** Light intensity, in candelas. 0 disables the light */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash", meta = (ClampMin = 0, ClampMax = 2000))
	float LightIntensity = 4.5f;

public:

	/** Lot 21: a suppressor makes the flash smaller and takes its light away */
	void ScaleFlash(float SizeScale, float LightScale)
	{
		FlashSize *= SizeScale;
		FlashLength *= SizeScale;
		LightIntensity *= LightScale;
	}

protected:

	/** Light radius */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash", meta = (ClampMin = 0, ClampMax = 3000, Units = "cm"))
	float LightRadius = 450.0f;

	/** Light color */
	UPROPERTY(EditAnywhere, Category="Muzzle Flash")
	FLinearColor LightColor = FLinearColor(1.0f, 0.62f, 0.3f);

protected:

	/** Quads of the flash */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Quads;

	/** Light of the flash */
	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> Light;

	/** Hides the flash */
	FTimerHandle HideTimer;

	/** True once the quads and the light exist */
	bool bBuilt = false;

	/** True when drawn as a first person primitive */
	bool bFirstPerson = false;

public:

	/** Constructor */
	UShooterMuzzleFlashComponent();

	/** Attaches the flash to a mesh socket. First person flashes are only seen by the owner, the others by everyone else */
	void AttachToMuzzle(USceneComponent* Mesh, FName SocketName, bool bInFirstPerson);

	/** Shows the flash for FlashDuration */
	void Flash();

	/** Returns true once attached to a muzzle */
	bool IsAttachedToMuzzle() const { return bBuilt; }

protected:

	/** Creates the quads and the light */
	void BuildFlash();

	/** Hides the flash */
	void HideFlash();

	/** Lot 20: loads the materials as soon as the component exists: the first shot never waits for the disk */
	virtual void OnRegister() override;

	/** Removes the timer */
	virtual void OnUnregister() override;

	/** Lot 20: the loaded materials, kept while the component lives */
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> LoadedFlashMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> LoadedFlashSideMaterial;
};
