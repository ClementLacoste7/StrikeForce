// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterFlag.generated.h"

class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class APawn;

/**
 *  Lot 21: a flag of the Domination mode. A team takes it by standing alone in its zone for the capture time; the fighters of
 *  both teams in the zone contest it and nothing moves. The game mode spawns the flags at the start of the match, gives the
 *  points of the flags held and hears about the captures. The flag only knows its zone, its owner and its capture
 */
UCLASS()
class STRIKEFORCE_API AShooterFlag : public AActor
{
	GENERATED_BODY()

protected:

	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Pole;

	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Banner;

	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UStaticMeshComponent> Base;

	/** Line of the zone on the ground */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UInstancedStaticMeshComponent> Ring;

	/** Lot 24, cycle 43: the dashes of the line already taken by the team capturing the flag, in its color */
	UPROPERTY(VisibleAnywhere, Category="Components")
	TObjectPtr<UInstancedStaticMeshComponent> RingTaken;

	/** Radius of the zone around the pole */
	UPROPERTY(EditAnywhere, Category="Flag", meta = (ClampMin = 100, Units = "cm"))
	float ZoneRadius = 450.0f;

	/** A fighter counts when its feet are within this height of the foot of the pole (not the floor above or below) */
	UPROPERTY(EditAnywhere, Category="Flag", meta = (ClampMin = 50, Units = "cm"))
	float ZoneHalfHeight = 260.0f;

	/** Time for one fighter alone to take a flag nobody holds, and a flag the other team holds */
	UPROPERTY(EditAnywhere, Category="Flag", meta = (ClampMin = 0.5, Units = "s"))
	float NeutralCaptureTime = 5.0f;

	UPROPERTY(EditAnywhere, Category="Flag", meta = (ClampMin = 0.5, Units = "s"))
	float EnemyCaptureTime = 8.0f;

	/** Each fighter after the first speeds the capture up by this share, up to twice as fast */
	UPROPERTY(EditAnywhere, Category="Flag", meta = (ClampMin = 0, ClampMax = 1))
	float ExtraFighterSpeed = 0.5f;

	/** Time for a capture left alone to fall back to nothing */
	UPROPERTY(EditAnywhere, Category="Flag", meta = (ClampMin = 0.5, Units = "s"))
	float DecayTime = 3.0f;

	/** 0, 1, 2: A, B, C */
	int32 FlagIndex = 0;

	/** Team that holds the flag, INDEX_NONE when nobody does */
	int32 OwnerTeam = INDEX_NONE;

	/** Team taking the flag right now, INDEX_NONE when nobody is */
	int32 CapturingTeam = INDEX_NONE;

	/** 0 to 1: progress of the capture */
	float Progress = 0.0f;

	/** Living fighters of each team in the zone */
	int32 TeamCounts[2] = { 0, 0 };

	/** Fighters in the zone, at the last count */
	TArray<TWeakObjectPtr<APawn>> Occupants;

	/** Captures of this flag since the start of the match (tests) */
	int32 CaptureCount = 0;

	/** Time since the zone was counted last (ten times a second) */
	float CountElapsed = 0.0f;

	/** Counts the fighters in the zone and moves the capture */
	void UpdateCapture(float DeltaSeconds);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> Materials;

	/** Color shown: the owner on the banner, the plate and the line, the line filling dash by dash with the color of the
	 *  team taking the flag */
	void UpdateColor();

	/** Lays the line of the zone on the ground under it */
	void BuildRing();

	/** Lot 24, cycle 43: where the dashes of the line lie (world), in their order around the pole */
	TArray<FTransform> RingDashes;

	/** Lot 24, cycle 43: how many dashes RingTaken shows, -1 before the first split */
	int32 RingTakenCount = -1;

	/** Lot 24, cycle 43: the first Count dashes in RingTaken, the others in Ring */
	void SplitRing(int32 Count);

	/** Lot 24, cycle 43, tests: the capture is held where TestSetCapture put it */
	bool bTestHold = false;

	/** Lot 23: the banner is a cloth that flies downwind and flutters (SM_SF_FlagBanner, M_SF_FlagBanner). Without these
	 *  assets it is the flat box of Lot 21, turned to the view */
	bool bClothBanner = false;

	/** Lot 23: direction the banner flies to (the wind of the map), and the slow swing around it */
	float WindYaw = 0.0f;
	float SwingSeed = 0.0f;

	virtual void BeginPlay() override;

public:

	AShooterFlag();

	virtual void Tick(float DeltaSeconds) override;

	/** Called by the game mode right after the spawn */
	void SetFlagIndex(int32 InIndex) { FlagIndex = InIndex; }

	UFUNCTION(BlueprintPure, Category="Flag")
	int32 GetFlagIndex() const { return FlagIndex; }

	/** A, B or C */
	UFUNCTION(BlueprintPure, Category="Flag")
	FText GetLetter() const;

	UFUNCTION(BlueprintPure, Category="Flag")
	int32 GetOwnerTeam() const { return OwnerTeam; }

	UFUNCTION(BlueprintPure, Category="Flag")
	int32 GetCapturingTeam() const { return CapturingTeam; }

	UFUNCTION(BlueprintPure, Category="Flag")
	float GetProgress() const { return Progress; }

	/** Fighters of both teams stand in the zone */
	UFUNCTION(BlueprintPure, Category="Flag")
	bool IsContested() const { return TeamCounts[0] > 0 && TeamCounts[1] > 0; }

	UFUNCTION(BlueprintPure, Category="Flag")
	int32 GetTeamCount(int32 Team) const { return (Team == 0 || Team == 1) ? TeamCounts[Team] : 0; }

	UFUNCTION(BlueprintPure, Category="Flag")
	float GetZoneRadius() const { return ZoneRadius; }

	UFUNCTION(BlueprintPure, Category="Flag")
	int32 GetCaptureCount() const { return CaptureCount; }

	/** Lot 23, tests: the banner flies downwind; its direction from the pole, and whether it is the cloth */
	UFUNCTION(BlueprintPure, Category="Flag|Test")
	FVector GetBannerDirection() const;

	UFUNCTION(BlueprintPure, Category="Flag|Test")
	bool HasClothBanner() const { return bClothBanner; }

	UFUNCTION(BlueprintPure, Category="Flag|Test")
	FVector GetBannerLocation() const;

	/** True when this point is in the zone (feet of a fighter, or its center) */
	bool IsLocationInZone(const FVector& Location) const;

	/** True when this fighter stands in the zone */
	UFUNCTION(BlueprintPure, Category="Flag")
	bool IsActorInZone(const AActor* Actor) const;

	/** Tests: gives the flag to a team at once (INDEX_NONE: to nobody), without the capture */
	UFUNCTION(BlueprintCallable, Category="Flag|Test")
	void TestSetOwner(int32 Team);

	/** Lot 24, cycle 43, tests: a capture by this team at this progress (0 to 1), held there until a team below 0 lets
	 *  the capture run again */
	UFUNCTION(BlueprintCallable, Category="Flag|Test")
	void TestSetCapture(int32 Team, float InProgress);

	/** Lot 24, cycle 43, tests: the dashes of the line of the zone, and how many of them show the team taking the flag */
	UFUNCTION(BlueprintPure, Category="Flag|Test")
	int32 GetRingDashCount() const { return RingDashes.Num(); }

	UFUNCTION(BlueprintPure, Category="Flag|Test")
	int32 GetRingTakenCount() const { return FMath::Max(RingTakenCount, 0); }
};
