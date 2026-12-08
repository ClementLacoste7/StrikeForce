// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterUITestLibrary.h"
#include "Components/Widget.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "InputKeyEventArgs.h"
#include "Layout/Geometry.h"

bool UShooterUITestLibrary::GetWidgetDesktopPosition(const UWidget* Widget, FVector2D Fraction, FVector2D& OutPosition)
{
	OutPosition = FVector2D::ZeroVector;

	if (!Widget)
	{
		return false;
	}

	// tick geometry: absolute coordinates are desktop pixels
	const FGeometry& Geometry = Widget->GetCachedGeometry();
	const FVector2D Size = Geometry.GetLocalSize();

	if (Size.IsNearlyZero())
	{
		return false;
	}

	OutPosition = Geometry.LocalToAbsolute(Size * Fraction);
	return true;
}

bool UShooterUITestLibrary::SendKey(const UObject* WorldContextObject, FKey Key, bool bPressed)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameViewportClient* ViewportClient = World ? World->GetGameViewport() : nullptr;

	if (!ViewportClient || !ViewportClient->Viewport)
	{
		return false;
	}

	// the same entry the window uses for a real key: the viewport, then the player input and its mappings
	const FInputKeyEventArgs Args(ViewportClient->Viewport, FInputDeviceId::CreateFromInternalId(0), Key, bPressed ? IE_Pressed : IE_Released, FPlatformTime::Cycles64());
	return ViewportClient->InputKey(Args);
}

bool UShooterUITestLibrary::SendAxis(const UObject* WorldContextObject, FKey Key, float Value)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameViewportClient* ViewportClient = World ? World->GetGameViewport() : nullptr;

	if (!ViewportClient || !ViewportClient->Viewport)
	{
		return false;
	}

	// a stick or a trigger held at this value for this frame: to be sent every frame while it is held
	FInputKeyEventArgs Args(ViewportClient->Viewport, FInputDeviceId::CreateFromInternalId(0), Key, IE_Axis, Value, false, FPlatformTime::Cycles64());
	Args.DeltaTime = World->GetDeltaSeconds();
	Args.NumSamples = 1;
	return ViewportClient->InputAxis(Args);
}
