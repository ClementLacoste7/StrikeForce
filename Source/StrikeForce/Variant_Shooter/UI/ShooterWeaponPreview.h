// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterWeaponPreview.generated.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class UPointLightComponent;
class AShooterWeapon;

/**
 *  Lot 22: the presentation stage of the armory screen. Spawned far below the menu level, like the stage of the operator
 *  screen: the first person mesh of a weapon with its own parts and the attachments asked for, mounted where the game
 *  mounts them, three studio lights, a dark backdrop, and a scene capture that only sees this stage and draws it into a
 *  render target shown by the UI. The weapon lies across the picture and swings slowly
 */
UCLASS()
class STRIKEFORCE_API AShooterWeaponPreview : public AActor
{
	GENERATED_BODY()

public:

	AShooterWeaponPreview();

	/** Shows this weapon with these attachments. False if the class has no first person mesh */
	bool ShowWeapon(TSubclassOf<AShooterWeapon> WeaponClass, bool bGrip, bool bSuppressor, bool bSight);

	/** Picture of the stage, for an image widget */
	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget; }

	/** Captures every frame while shown */
	void SetCapturing(bool bCapturing);

	/** What is on the stage (tests): "weapon class: grip suppressor sight", the attachments that have a mesh there */
	FString DescribeShown() const { return Shown; }

	/** The preview of the menu world (spawned on first use) */
	static AShooterWeaponPreview* GetOrSpawn(UWorld* World);

protected:

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<USceneComponent> Root;

	/** Turns the weapon */
	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<USceneComponent> Pivot;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<USkeletalMeshComponent> WeaponMesh;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<USceneCaptureComponent2D> Capture;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<UPointLightComponent> KeyLight;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<UPointLightComponent> FillLight;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<UPointLightComponent> RimLight;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<UStaticMeshComponent> Backdrop;

	/** Parts of the weapon and attachments on the stage */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Parts;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> RenderTarget;

	FString Shown;
	float Turn = 0.0f;

	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, FName Socket, const FTransform& Place);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
};
