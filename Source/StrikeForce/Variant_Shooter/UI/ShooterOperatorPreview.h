// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterOperatorPreview.generated.h"

class USkeletalMeshComponent;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class UPointLightComponent;
class UStaticMeshComponent;
class UShooterOperatorComponent;

/**
 *  Lot 17: the presentation stage of the operator screen of the main menu. Spawned far below the menu level: a mannequin
 *  in its idle animation dressed in the skin shown (the real skeletal mesh of the game, its retarget and its team
 *  armbands), three studio lights, a dark backdrop, and a scene capture that only sees this stage and draws it into a
 *  render target shown by the UI. The operator turns slowly
 */
UCLASS()
class STRIKEFORCE_API AShooterOperatorPreview : public AActor
{
	GENERATED_BODY()

public:

	AShooterOperatorPreview();

	/** Dresses the operator in this skin. False if it could not */
	bool ShowSkin(FName SkinId);

	/** Picture of the stage, for an image widget */
	UTextureRenderTarget2D* GetRenderTarget() const { return RenderTarget; }

	/** Captures every frame while shown */
	void SetCapturing(bool bCapturing);

	/** Skin shown */
	FName GetShownSkin() const { return ShownSkin; }

	/** The preview of the main menu world (spawned on first use) */
	static AShooterOperatorPreview* GetOrSpawn(UWorld* World);

protected:

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<USkeletalMeshComponent> Mannequin;

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<UShooterOperatorComponent> Operator;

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

	UPROPERTY(VisibleAnywhere, Category="Preview")
	TObjectPtr<UStaticMeshComponent> Floor;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> RenderTarget;

	FName ShownSkin;
	float Turn = 0.0f;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
};
