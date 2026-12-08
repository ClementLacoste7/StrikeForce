// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "GameFramework/Actor.h"
#include "ShooterReplaySubsystem.generated.h"

class UPoseableMeshComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USkeletalMesh;
class UStaticMesh;
class UMaterialInterface;
class USoundBase;
class USoundAttenuation;
class ACameraActor;
class APlayerController;
class AStrikeForceCharacter;
class AShooterWeapon;

/** Lot 22: a bone of a recorded pose, in the space of its mesh */
struct FShooterReplayBone
{
	FQuat4f Rotation = FQuat4f::Identity;
	FVector3f Location = FVector3f::ZeroVector;
};

/** Lot 22: a combatant at one instant */
struct FShooterReplayFrame
{
	double Time = 0.0;

	/** Its body mesh in the world, and the pose of that mesh */
	FTransform Mesh;
	TArray<FShooterReplayBone> Bones;

	/** The mesh of the weapon it holds, in the world, and which of the weapons of the track it is */
	FTransform Weapon;
	int32 WeaponLook = INDEX_NONE;

	/** What it wears on the body (team armbands), in the world */
	TArray<FTransform, TInlineAllocator<2>> Extras;

	/** Where it looks from, and where to */
	FVector Eye = FVector::ZeroVector;
	FRotator Aim = FRotator::ZeroRotator;

	bool bShown = true;
};

/** Lot 22: a static mesh shown with a recorded body or weapon */
struct FShooterReplayPart
{
	TWeakObjectPtr<UStaticMesh> Mesh;
	TArray<TWeakObjectPtr<UMaterialInterface>> Materials;

	/** Place on the mesh of the weapon (parts of a weapon) */
	FTransform Relative;
};

/** Lot 22: a weapon as it was seen in a track */
struct FShooterReplayWeaponLook
{
	TWeakObjectPtr<const AShooterWeapon> Weapon;
	TWeakObjectPtr<USkeletalMesh> Mesh;
	TArray<TWeakObjectPtr<UMaterialInterface>> Materials;
	TArray<FShooterReplayPart> Parts;
};

/** Lot 22: the last seconds of a combatant */
struct FShooterReplayTrack
{
	TWeakObjectPtr<AStrikeForceCharacter> Character;

	/** Never reused: finds the track again once the character is gone */
	uint32 Id = 0;

	//~ What it looked like
	TWeakObjectPtr<USkeletalMesh> BodyMesh;
	TArray<TWeakObjectPtr<UMaterialInterface>> BodyMaterials;
	TArray<FShooterReplayPart> Extras;
	TArray<FShooterReplayWeaponLook> Weapons;

	/** Oldest first */
	TArray<FShooterReplayFrame> Frames;
};

/** Lot 22: a shot fired, replayed as a streak and a sound */
struct FShooterReplayShot
{
	double Time = 0.0;
	uint32 TrackId = 0;
	FVector Start = FVector::ZeroVector;
	FVector Direction = FVector::ForwardVector;
	float Speed = 30000.0f;
	TWeakObjectPtr<USoundBase> Sound;
	TWeakObjectPtr<USoundAttenuation> Attenuation;
	float Volume = 1.0f;
};

/**
 *  Lot 22: a combatant of a replay. A poseable copy of its body, given the recorded pose of each instant, with the weapon it
 *  held and what it wore. No collision, no logic: only something to look at
 */
UCLASS(NotPlaceable)
class STRIKEFORCE_API AShooterReplayPuppet : public AActor
{
	GENERATED_BODY()

public:

	AShooterReplayPuppet();

	/** Takes the look of a track */
	void Setup(const FShooterReplayTrack& Track);

	/** Shows the instant between two frames of its track */
	void Apply(const FShooterReplayFrame& A, const FShooterReplayFrame& B, float Alpha);

	uint32 TrackId = 0;

protected:

	UPROPERTY(VisibleAnywhere, Category="Replay")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category="Replay")
	TObjectPtr<UPoseableMeshComponent> Body;

	/** One per weapon of the track: only the one held is shown */
	UPROPERTY(Transient)
	TArray<TObjectPtr<USkeletalMeshComponent>> WeaponMeshes;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> ExtraMeshes;
};

/**
 *  Lot 22: the replay of the last seconds of the match. Records all the time, thirty times a second, the pose of every
 *  combatant, the weapon it holds, where it looks and the shots fired, and keeps a few seconds of it. A replay shows that
 *  record again with puppets, seen from over the shoulder of one of the combatants (the killcam: the one who eliminated the
 *  player), while the match goes on unseen: the real combatants are hidden from the viewer for that time, nothing else of
 *  the game changes
 */
UCLASS()
class STRIKEFORCE_API UShooterReplaySubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:

	static UShooterReplaySubsystem* Get(const UObject* WorldContextObject);

	/** Lot 24: where a camera over a shoulder of its subject goes (eye, forward and right of its subject, back, aside and
	 *  up by these distances): on the shoulder of InOutSide (1 right, -1 left) unless the other one is clearly freer of
	 *  walls, InOutSide then the side taken; always 20 cm from any static surface. Used by the replay and the live killcam */
	static FVector PlaceShoulderCamera(const UWorld* World, const FVector& Eye, const FVector& Forward, const FVector& Right, float Back, float Aside, float Up, float& InOutSide);

	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UShooterReplaySubsystem, STATGROUP_Tickables); }

	/** Seconds of the match kept */
	static constexpr float KeepSeconds = 7.0f;

	/** Records per second */
	static constexpr float RecordRate = 30.0f;

	/** A shot fired by a weapon (called by the weapon) */
	void NotifyShot(const AShooterWeapon* Weapon, const AActor* Shooter, const FVector& Start, const FVector& Direction, float Speed, USoundBase* Sound, USoundAttenuation* Attenuation, float Volume);

	/** Seconds recorded for this combatant before now */
	UFUNCTION(BlueprintPure, Category="Replay")
	float GetRecordedSeconds(const AActor* Combatant) const;

	/**
	 *  Shows the seconds before now again, then the seconds that follow, from over the shoulder of Subject, with Camera
	 *  (moved by the replay; the caller looks through it). The combatants are hidden from Viewer meanwhile.
	 *  False when nothing of Subject was recorded
	 */
	bool StartReplay(AActor* Subject, APlayerController* Viewer, ACameraActor* Camera, float SecondsBefore, float SecondsAfter);

	/** Ends the replay: puppets removed, combatants shown again */
	UFUNCTION(BlueprintCallable, Category="Replay")
	void StopReplay();

	UFUNCTION(BlueprintPure, Category="Replay")
	bool IsReplaying() const { return bReplaying; }

	//~ Tests

	/** Combatants being recorded */
	UFUNCTION(BlueprintPure, Category="Replay|Test")
	int32 GetTrackCount() const { return Tracks.Num(); }

	/** Puppets on the stage of the replay being shown */
	UFUNCTION(BlueprintPure, Category="Replay|Test")
	int32 GetPuppetCount() const { return Puppets.Num(); }

	/** Actors of the present hidden from the viewer by the replay being shown */
	UFUNCTION(BlueprintPure, Category="Replay|Test")
	int32 GetHiddenCount() const { return HiddenForReplay.Num(); }

	/** Shots replayed since the start of the replay being shown, or of the last one */
	UFUNCTION(BlueprintPure, Category="Replay|Test")
	int32 GetReplayedShots() const { return ReplayedShots; }

	/** Replays shown since the start of the match */
	UFUNCTION(BlueprintPure, Category="Replay|Test")
	int32 GetReplayCount() const { return ReplayCount; }

	/** Lot 24: frames of the replay camera since the start of the match, those closer than 1 m to the eye of the subject,
	 *  and the nearest it came (cm, 0 when no frame): how often a killcam sits against the head of the killer */
	void GetCameraStats(int32& OutFrames, int32& OutClose, float& OutNearest) const { OutFrames = CameraFrames; OutClose = CameraClose; OutNearest = CameraFrames ? CameraNearest : 0.0f; }

	/** Lot 24, cycle 34: frames where the camera, brought late to its place, would have gone through a wall and was stopped
	 *  in front of it */
	int32 GetCameraWallFrames() const { return CameraWall; }

	/** Lot 24, cycle 49: frames whose camera line toward the point 3 m ahead of the eye of the subject meets a wall while
	 *  the line of the eye itself does not */
	int32 GetCameraBlindFrames() const { return CameraBlind; }

	/** Instant of the match the replay shows now (seconds of the world), 0 when none */
	UFUNCTION(BlueprintPure, Category="Replay|Test")
	float GetReplayTime() const { return bReplaying ? static_cast<float>(PlayTime) : 0.0f; }

	/** Recording can be switched off (tests: its cost) */
	UFUNCTION(BlueprintCallable, Category="Replay|Test")
	void SetRecording(bool bEnabled) { bRecording = bEnabled; }

protected:

	TArray<FShooterReplayTrack> Tracks;
	TArray<FShooterReplayShot> Shots;
	uint32 NextTrackId = 1;
	double NextRecord = 0.0;
	bool bRecording = true;

	//~ Replay being shown
	bool bReplaying = false;
	double PlayTime = 0.0;
	double PlayEnd = 0.0;
	uint32 SubjectTrack = 0;
	int32 NextShot = 0;
	int32 ReplayedShots = 0;
	int32 ReplayCount = 0;
	bool bCameraPlaced = false;

	/** Lot 24: the shoulder the camera of this replay is over (1 right, -1 left) */
	float CameraSide = 1.0f;

	/** Lot 24: see GetCameraStats */
	int32 CameraFrames = 0;
	int32 CameraClose = 0;
	float CameraNearest = 0.0f;
	int32 CameraWall = 0;
	int32 CameraBlind = 0;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AShooterReplayPuppet>> Puppets;

	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> ReplayCamera;

	UPROPERTY(Transient)
	TObjectPtr<APlayerController> ReplayViewer;

	/** What the replay hid from its viewer */
	UPROPERTY(Transient)
	TArray<TObjectPtr<AActor>> HiddenForReplay;

	struct FStreak
	{
		TWeakObjectPtr<UStaticMeshComponent> Mesh;
		FVector Start = FVector::ZeroVector;
		FVector Direction = FVector::ForwardVector;
		float Speed = 0.0f;
		double Time = 0.0;
	};

	TArray<FStreak> Streaks;

	void Record(double Now);
	FShooterReplayTrack* FindTrack(const AActor* Combatant);
	const FShooterReplayTrack* FindTrack(uint32 Id) const;
	void CaptureLook(FShooterReplayTrack& Track, AStrikeForceCharacter* Character, USkeletalMeshComponent* Body);
	int32 FindWeaponLook(FShooterReplayTrack& Track, const AShooterWeapon* Weapon);
	void HideCombatants();
	void UpdateReplay(float DeltaTime);
	void UpdateCamera(const FShooterReplayTrack& Track, float DeltaTime);
	void UpdateStreaks();

	/** Frames around an instant of a track. False when the track has nothing there */
	static bool Sample(const FShooterReplayTrack& Track, double Time, int32& OutA, int32& OutB, float& OutAlpha);
};
