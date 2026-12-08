// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShooterWeaponHolder.h"
#include "Animation/AnimInstance.h"
#include "ShooterWeaponTypes.h"
#include "ShooterMatchTypes.h"
#include "ShooterWeapon.generated.h"

class IShooterWeaponHolder;
class AShooterProjectile;
class AShooterShellCasing;
class USkeletalMeshComponent;
class UAnimMontage;
class UAnimSequenceBase;
class UAnimInstance;
class USoundBase;
class USoundAttenuation;
class UAudioComponent;
class UShooterMuzzleFlashComponent;
class UStaticMeshComponent;
class UShooterFPAnimSet;

/**
 *  Base class for every Strike Force weapon (assault rifle, pistol, SMG, sniper, launcher...)
 *  A new weapon is a Blueprint child of this class configured in its Class Defaults: no code needed
 *  Provides both first person and third person perspective meshes
 *  Handles firing (full or semi auto), ammo (magazine, reserve, reload), spread, recoil and equip time
 *  Interacts with the weapon owner through the ShooterWeaponHolder interface
 *  Doesn't tick: everything is driven by input, timers and values computed on demand
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterWeapon : public AActor
{
	GENERATED_BODY()

	/** First person perspective mesh */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	USkeletalMeshComponent* FirstPersonMesh;

	/** Third person perspective mesh */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	USkeletalMeshComponent* ThirdPersonMesh;

	/** Muzzle flash, attached to the muzzle of the mesh the viewer sees on the first shot */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UShooterMuzzleFlashComponent> MuzzleFlash;

protected:

	/** Cast pointer to the weapon owner */
	IShooterWeaponHolder* WeaponOwner;

	//~ Identity

	/** Name shown on the HUD. If empty, it is derived from the class name */
	UPROPERTY(EditAnywhere, Category="Weapon")
	FText WeaponName;

	//~ Damage

	/** Damage of each projectile. Explosive projectiles keep their own damage. 0 keeps the projectile's damage */
	UPROPERTY(EditAnywhere, Category="Damage", meta = (ClampMin = 0, ClampMax = 1000))
	float Damage = 25.0f;

	/** Maximum distance a shot can travel. Projectiles are destroyed past it */
	UPROPERTY(EditAnywhere, Category="Damage", meta = (ClampMin = 100, ClampMax = 100000, Units = "cm"))
	float MaxRange = 15000.0f;

	/**
	 *  Lot 16: damage of a shot by hit zone (head, body, limbs) and its falloff, given to each projectile.
	 *  Taken at begin play from the balance data asset (DA_SF_Balance) when it has a line for this weapon,
	 *  otherwise built from Damage (head x1.6, limbs x0.85)
	 */
	UPROPERTY(VisibleInstanceOnly, Transient, Category="Damage")
	FShooterShotDamage ShotDamage;

	/** Lot 16: speed of the projectiles of this weapon (balance data asset), 0 keeps the speed of the projectile Blueprint */
	UPROPERTY(VisibleInstanceOnly, Transient, Category="Damage")
	float ProjectileSpeed = 0.0f;

	//~ Ammo

	/** Type of projectiles this weapon will shoot */
	UPROPERTY(EditAnywhere, Category="Ammo")
	TSubclassOf<AShooterProjectile> ProjectileClass;

	/** Number of bullets in a magazine */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 1, ClampMax = 200))
	int32 MagazineSize = 10;

	/** Number of spare magazines carried. Reserve ammo = ReserveMagazines x MagazineSize */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0, ClampMax = 20))
	int32 ReserveMagazines = 3;

	/** Time to reload a magazine */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0.1, ClampMax = 10, Units = "s"))
	float ReloadTime = 2.0f;

	/** Lot 22: a reload with rounds left in the magazine (tactical) takes this share of ReloadTime: a round is still
	 *  chambered, the bolt is not handled. The reload of an empty weapon takes the whole of it and ends with the bolt */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0.5, ClampMax = 1))
	float TacticalReloadScale = 0.85f;

	/** Lot 22: the reload sounds from this share of the reload on are the handling of the bolt: a tactical reload skips them */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0, ClampMax = 1))
	float BoltSoundsFrom = 0.7f;

	/** Lot 22: the bolt sent home at the end of the reload of an empty weapon, for a weapon whose reload sounds have none */
	UPROPERTY(EditAnywhere, Category="Ammo")
	TSoftObjectPtr<USoundBase> EmptyReloadBoltSound;

	/** Lot 24: projectiles of one shot (the pellets of a shotgun). Each one carries the damage of the shot, the sound,
	 *  the flash and the recoil happen once */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 1, ClampMax = 16))
	int32 PelletCount = 1;

	/** Lot 24: half-angle of the cone the pellets of a shot open in, around the direction of the shot */
	UPROPERTY(EditAnywhere, Category="Ammo", meta = (ClampMin = 0, ClampMax = 15, Units = "Degrees"))
	float PelletSpread = 0.0f;

	/**
	 *  Lot 24: the rounds go in one by one (the tube of a pump shotgun): the left hand fetches each one, a shot stops the
	 *  reload as soon as a round is in, and an empty weapon is pumped once loaded. ReloadTime is not used: the reload
	 *  lasts RoundReloadStart + RoundReloadTime for each missing round + RoundReloadEnd
	 */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds")
	bool bReloadRoundByRound = false;

	/** Time for the left hand to leave the forend for the loading port */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound", ClampMin = 0, ClampMax = 2, Units = "s"))
	float RoundReloadStart = 0.35f;

	/** Time to fetch a round and push it in */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound", ClampMin = 0.1, ClampMax = 2, Units = "s"))
	float RoundReloadTime = 0.55f;

	/** Time for the left hand to go back to the forend */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound", ClampMin = 0, ClampMax = 2, Units = "s"))
	float RoundReloadEnd = 0.3f;

	/** Sound of a round pushed into the tube */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound"))
	TObjectPtr<USoundBase> RoundInsertSound;

	/** The round the left hand brings (a shell), seen in the first person view only */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound"))
	TObjectPtr<UStaticMesh> RoundMesh;

	/** Place of that round from the left hand of the arms (bone hand_l), in the space of the weapon mesh: it follows the
	 *  hand, along the tube */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound"))
	FTransform RoundInHand;

	/** Places of the left hand (offsets from its place on the forend, in the space of the weapon mesh): at the loading
	 *  port, at the pouch it takes the rounds from (out of view), pushing a round in */
	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound", Units = "cm"))
	FVector RoundPortHand = FVector(0.0f, -21.0f, -3.5f);

	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound", Units = "cm"))
	FVector RoundPouchHand = FVector(9.0f, -27.0f, -22.0f);

	UPROPERTY(EditAnywhere, Category="Ammo|Rounds", meta = (EditCondition = "bReloadRoundByRound", Units = "cm"))
	FVector RoundPushHand = FVector(0.0f, 3.5f, 1.2f);

	/**
	 *  Lot 24: share of the reload the reload animation of the first person arms plays in (from, to). Before it the arms
	 *  hold the weapon (the feed cover of a machine gun opens), after it they hold it again (the cover closes). The
	 *  sounds keep their fractions of the whole reload
	 */
	UPROPERTY(EditAnywhere, Category="Ammo")
	FVector2D ReloadAnimationWindow = FVector2D(0.0f, 1.0f);

	/** If true, the weapon reloads by itself when its magazine is empty */
	UPROPERTY(EditAnywhere, Category="Ammo")
	bool bAutoReloadWhenEmpty = true;

	/** If true, reloading never consumes the reserve. Used by bots */
	UPROPERTY(EditAnywhere, Category="Ammo")
	bool bInfiniteReserveAmmo = false;

	/** Number of bullets in the current magazine */
	int32 CurrentBullets = 0;

	/** Number of spare bullets */
	int32 ReserveAmmo = 0;

	//~ Fire

	/** If true, this weapon will automatically fire at the refire rate */
	UPROPERTY(EditAnywhere, Category="Refire")
	bool bFullAuto = false;

	/** Time between shots for this weapon. Affects both full auto and semi auto modes */
	UPROPERTY(EditAnywhere, Category="Refire", meta = (ClampMin = 0, ClampMax = 5, Units = "s"))
	float RefireRate = 0.5f;

	/** Time to bring the weapon up when switching to it. The weapon can't fire or reload meanwhile */
	UPROPERTY(EditAnywhere, Category="Refire", meta = (ClampMin = 0, ClampMax = 3, Units = "s"))
	float EquipTime = 0.35f;

	/**
	 *  Lot 11: time to put the weapon away when switching to another one, which comes up after it. No shot or reload
	 *  meanwhile. 0: the switch is immediate (the weapons of the template)
	 */
	UPROPERTY(EditAnywhere, Category="Refire", meta = (ClampMin = 0, ClampMax = 3, Units = "s"))
	float HolsterTime = 0.0f;

	/** Lot 11, bolt action: after each shot the weapon has to be cycled (bolt opened and closed) before it can fire again */
	UPROPERTY(EditAnywhere, Category="Refire|Cycle")
	bool bManualCycle = false;

	/** Time between the shot and the start of the cycle, while the recoil settles */
	UPROPERTY(EditAnywhere, Category="Refire|Cycle", meta = (EditCondition = "bManualCycle", ClampMin = 0, ClampMax = 2, Units = "s"))
	float CycleDelay = 0.25f;

	/**
	 *  Duration of the cycle. No shot, reload or sprint until it is done. Interrupted (weapon switch, death), it starts
	 *  again once the weapon is back up: the next round is never chambered without it
	 */
	UPROPERTY(EditAnywhere, Category="Refire|Cycle", meta = (EditCondition = "bManualCycle", ClampMin = 0.1, ClampMax = 5, Units = "s"))
	float CycleTime = 1.2f;

	/** Sounds along the cycle (bolt opened, bolt closed). Times are fractions of Cycle Time */
	UPROPERTY(EditAnywhere, Category="Refire|Cycle", meta = (EditCondition = "bManualCycle"))
	TArray<FShooterTimedSound> CycleSounds;

	/** Moment of the cycle the spent casing comes out, fraction of Cycle Time (bolt open). The shot itself ejects nothing */
	UPROPERTY(EditAnywhere, Category="Refire|Cycle", meta = (EditCondition = "bManualCycle", ClampMin = 0, ClampMax = 1))
	float CycleShellEjectRatio = 0.4f;

	//~ Spread: half-angle of the cone shots are fired in

	/** Spread when standing still and not firing */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 0, ClampMax = 30, Units = "Degrees"))
	float BaseSpread = 0.5f;

	/** Spread can't go above this value */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 0, ClampMax = 45, Units = "Degrees"))
	float MaxSpread = 4.0f;

	/** Spread added by each shot */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 0, ClampMax = 10, Units = "Degrees"))
	float SpreadPerShot = 0.25f;

	/** Speed at which the spread added by shots goes back down */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 0, ClampMax = 100))
	float SpreadRecoveryRate = 7.0f;

	/** Time after a shot before the spread starts going back down */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 0, ClampMax = 2, Units = "s"))
	float SpreadRecoveryDelay = 0.1f;

	/** Spread multiplier when moving at full speed. Scales with the movement speed */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 1, ClampMax = 10))
	float MovingSpreadMultiplier = 2.2f;

	/** Spread multiplier while in the air */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 1, ClampMax = 10))
	float AirSpreadMultiplier = 3.5f;

	/** Spread multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 0, ClampMax = 1))
	float AimingSpreadMultiplier = 0.3f;

	/** Movement speed considered as full speed for the moving spread */
	UPROPERTY(EditAnywhere, Category="Spread", meta = (ClampMin = 1, ClampMax = 2000, Units = "cm/s"))
	float FullSpreadMovementSpeed = 500.0f;

	//~ Recoil: view kick applied to the owner on each shot

	/** Upward view kick of each shot */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0, ClampMax = 10, Units = "Degrees"))
	float RecoilVertical = 0.55f;

	/** Maximum sideways view kick of each shot, picked randomly left or right */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0, ClampMax = 10, Units = "Degrees"))
	float RecoilHorizontal = 0.22f;

	/** Pushes the sideways kick to one side. -1 always left, 0 balanced, 1 always right */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = -1, ClampMax = 1))
	float RecoilHorizontalBias = 0.2f;

	/** Recoil multiplier while aiming down sights */
	UPROPERTY(EditAnywhere, Category="Recoil", meta = (ClampMin = 0, ClampMax = 1))
	float AimingRecoilMultiplier = 0.8f;

	/** Field of view while aiming down sights with this weapon. 0 uses the character's default. Lower values zoom more, e.g. 30 for a sniper */
	UPROPERTY(EditAnywhere, Category="Aim", meta = (ClampMin = 0, ClampMax = 120, Units = "Degrees"))
	float AimFieldOfView = 0.0f;

	/** If true, the HUD crosshair is hidden while aiming down sights, e.g. for a scoped sniper */
	UPROPERTY(EditAnywhere, Category="Aim")
	bool bHideCrosshairWhileAiming = false;

	/**
	 *  Lot 11: zoom levels of a variable power scope, as fields of view while aiming, from the widest to the narrowest.
	 *  Changed with the mouse wheel or the D-pad while aiming. Empty: Aim Field Of View
	 */
	UPROPERTY(EditAnywhere, Category="Aim")
	TArray<float> AimZoomFieldsOfView;

	/** Field of view while aiming during a reload or a bolt cycle: the eye leaves the scope. 0: the zoom stays */
	UPROPERTY(EditAnywhere, Category="Aim", meta = (ClampMin = 0, ClampMax = 120, Units = "Degrees"))
	float AimFieldOfViewWhileBusy = 0.0f;

	/** Scope view: once fully aimed, the HUD draws the scope and the first person arms and weapon are hidden */
	UPROPERTY(EditAnywhere, Category="Aim")
	bool bScopeOverlay = false;

	/** Lot 22: the model of the weapon carries its own sight (the holographic sight of the rifle): the sight line goes
	 *  through it and the reflex sight of the progression does not go on this weapon */
	UPROPERTY(EditAnywhere, Category="Aim")
	bool bBuiltInSight = false;

	/** Lot 24: the grip of the progression goes on this weapon (not on a pump shotgun: the left hand holds the pump) */
	UPROPERTY(EditAnywhere, Category="Attachments")
	bool bAcceptsGrip = true;

	/** Lot 22: where the left hand goes from the place the arms give it, in the space of the first person mesh of the
	 *  weapon (cm, Z up). The handguard of the rifle of the pack is slimmer than the one of the template: 1.2 cm over the
	 *  palm. Blueprints that inherit from another weapon get this value too: set it back on them */
	UPROPERTY(EditAnywhere, Category="Animation", meta = (Units = "cm"))
	FVector SupportHandOffset = FVector::ZeroVector;

	/** Lot 24: speed of the holder while this weapon is in hand (walk and sprint), a share of its usual speed: a machine
	 *  gun is heavy */
	UPROPERTY(EditAnywhere, Category="Weapon", meta = (ClampMin = 0.5, ClampMax = 1))
	float MovementSpeedScale = 1.0f;

	/** Lot 24: distances a bot holding this weapon fights from (min, max). Zero: the ones of its role. A shotgun closes in,
	 *  a machine gun holds the distance */
	UPROPERTY(EditAnywhere, Category="Weapon", meta = (Units = "cm"))
	FVector2D BotPreferredRange = FVector2D::ZeroVector;

	//~ Animation and feedback

	/** Animation montage to play when firing this weapon. Its timing is the shot: the sound and the effects play on the same frame */
	UPROPERTY(EditAnywhere, Category="Animation")
	UAnimMontage* FiringMontage;

	/** Optional animation montage to play when reloading. Not provided by the current assets */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimMontage> ReloadMontage;

	/** Optional animation montage to play when equipping. Not provided by the current assets */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimMontage> EquipMontage;

	/** Arms animation of the reload, played in WeaponAnimationSlot. Used when ReloadMontage is not set */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimSequenceBase> ReloadAnimation;

	/** If true, the reload animation is sped up or slowed down to last exactly ReloadTime */
	UPROPERTY(EditAnywhere, Category="Animation")
	bool bFitReloadAnimationToReloadTime = true;

	/**
	 *  Animation of the weapon itself during the reload (magazine out and in, slide), played on its first person mesh over
	 *  ReloadTime. Made together with the first person reload of the arms (First Person Anim Set, Reload): the magazine
	 *  follows the left hand. Stopped, back to the reference pose, when the reload ends or is interrupted
	 */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimSequenceBase> ReloadWeaponAnimation;

	/** Arms animation played when pulling the trigger on an empty weapon */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimSequenceBase> DryFireAnimation;

	/** Lot 11: animation of the weapon mesh on each shot (bolt carrier, trigger), played from the shot on its first person mesh */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimSequenceBase> FireWeaponAnimation;

	/** Lot 11: animation of the weapon mesh during the bolt cycle, played over Cycle Time on its first person mesh */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UAnimSequenceBase> CycleWeaponAnimation;

	/**
	 *  Lot 11: field of view the first person arms and weapon are drawn with while this weapon is held. 0: the camera's.
	 *  The animations of a weapon pack are made for the field of view of their camera
	 */
	UPROPERTY(EditAnywhere, Category="Animation", meta = (ClampMin = 0, ClampMax = 170, Units = "Degrees"))
	float FirstPersonFieldOfView = 0.0f;

	/** Lot 11: bone or socket of the holder's first person arms the first person mesh goes on. None: the holder's (HandGrip_R) */
	UPROPERTY(EditAnywhere, Category="Animation")
	FName FirstPersonAttachSocket;

	/** Lot 11: place of the first person mesh on that bone or socket */
	UPROPERTY(EditAnywhere, Category="Animation")
	FTransform FirstPersonAttachOffset;

	/** Lot 11: bone or socket of the holder's third person mesh the third person mesh goes on. None: the holder's */
	UPROPERTY(EditAnywhere, Category="Animation")
	FName ThirdPersonAttachSocket;

	/** Lot 11: place of the third person mesh on that bone or socket */
	UPROPERTY(EditAnywhere, Category="Animation")
	FTransform ThirdPersonAttachOffset;

	/** Lot 11: static parts added to both weapon meshes at play (magazine, iron sights), on their sockets */
	UPROPERTY(EditAnywhere, Category="Components")
	TArray<FShooterWeaponPart> AttachedParts;

	/**
	 *  Lot 22: the skeletal meshes of the weapon are not drawn, only their attached parts are. For a weapon remodelled as
	 *  static pieces on the skeleton of the first one: its animations, its sockets and the hands that hold it are kept
	 */
	UPROPERTY(EditAnywhere, Category="Components")
	bool bHideWeaponMesh = false;

	/** Slot of the first person arms Anim Blueprint the weapon animations play in */
	UPROPERTY(EditAnywhere, Category="Animation")
	FName WeaponAnimationSlot = FName("Arms");

	/** AnimInstance class to set for the first person character mesh when this weapon is active */
	UPROPERTY(EditAnywhere, Category="Animation")
	TSubclassOf<UAnimInstance> FirstPersonAnimInstanceClass;

	/** AnimInstance class to set for the third person character mesh when this weapon is active */
	UPROPERTY(EditAnywhere, Category="Animation")
	TSubclassOf<UAnimInstance> ThirdPersonAnimInstanceClass;

	/**
	 *  First person locomotion, sprint and jump animations of the arms with this weapon, layered after the arms Anim Blueprint.
	 *  None: the arms keep the pose of the Anim Blueprint, and the weapon feel component moves the weapon procedurally
	 */
	UPROPERTY(EditAnywhere, Category="Animation")
	TObjectPtr<UShooterFPAnimSet> FirstPersonAnimSet;

	/** Sound of each shot as heard by the others (bots, other players): spatialized at the muzzle, fading with the distance */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> FireSound;

	/**
	 *  Sound of each shot for the player holding the weapon: close, full, with the mechanism. Plays instead of FireSound
	 *  (never both), with its own attenuation. None: FireSound is used for the holder too
	 */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> FireSoundFirstPerson;

	/** Volume of the fire sound */
	UPROPERTY(EditAnywhere, Category="Feedback", meta = (ClampMin = 0, ClampMax = 4))
	float FireSoundVolume = 0.8f;

	/** Optional sound played when a reload starts */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> ReloadSound;

	/** Optional sound played when trying to fire with no ammo left */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> EmptySound;

	/** Random pitch range of the fire sound, so consecutive shots don't sound identical */
	UPROPERTY(EditAnywhere, Category="Feedback")
	FVector2D FireSoundPitchRange = FVector2D(0.96f, 1.04f);

	/** Distance attenuation of the shots heard by others. None plays the shots at full volume everywhere */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundAttenuation> FireSoundAttenuation;

	/** Distance attenuation of the handling sounds (reload, equip, dry fire) */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundAttenuation> FoleySoundAttenuation;

	/** Sounds played along the reload, e.g. magazine out, magazine in, bolt release. Times are fractions of ReloadTime */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TArray<FShooterTimedSound> ReloadSounds;

	/** Optional sound played when the weapon is brought up */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> EquipSound;

	/** Lot 11: optional sound played when the weapon is put away (Holster Time) */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> HolsterSound;

	/** Lot 11: optional sounds played when aiming down sights starts and stops, e.g. a scope brought to the eye */
	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> AimStartSound;

	UPROPERTY(EditAnywhere, Category="Feedback")
	TObjectPtr<USoundBase> AimStopSound;

	//~ Lot 20: report of the shot in the place it is fired from

	/** Lot 20: layered under each shot fired in the open: the report rolling over the site and coming back from its walls */
	UPROPERTY(EditAnywhere, Category="Feedback|Tail")
	TSoftObjectPtr<USoundBase> TailSoundOutdoor;

	/** Lot 20: layered under each shot fired under a roof: the short, dense ring of a room */
	UPROPERTY(EditAnywhere, Category="Feedback|Tail")
	TSoftObjectPtr<USoundBase> TailSoundIndoor;

	/** Lot 20: volume of the tail for the player holding the weapon. 0 for none */
	UPROPERTY(EditAnywhere, Category="Feedback|Tail", meta = (ClampMin = 0, ClampMax = 4))
	float TailVolume = 0.55f;

	/** Lot 20: volume of the tail of the shots of the others, before the distance attenuation of the tail sound */
	UPROPERTY(EditAnywhere, Category="Feedback|Tail", meta = (ClampMin = 0, ClampMax = 4))
	float TailVolumeOthers = 0.3f;

	/** Lot 20: a roof closer than this above the shooter's eyes makes the shot an indoor one */
	UPROPERTY(EditAnywhere, Category="Feedback|Tail", meta = (ClampMin = 100, ClampMax = 3000, Units = "cm"))
	float IndoorCeilingHeight = 650.0f;

	//~ Lot 20: smoke of the muzzle, for the player holding the weapon

	/** Lot 20: wisp of smoke left at the muzzle by each shot. Alpha is its opacity: 0 for none */
	UPROPERTY(EditAnywhere, Category="Feedback|Smoke")
	FLinearColor MuzzleSmokeColor = FLinearColor(0.55f, 0.55f, 0.55f, 0.14f);

	/** Lot 20: size of the wisp when it appears. It grows to four times that size while it fades */
	UPROPERTY(EditAnywhere, Category="Feedback|Smoke", meta = (ClampMin = 0, ClampMax = 100, Units = "cm"))
	float MuzzleSmokeSize = 7.0f;

	//~ Shell casings

	/** Casing ejected on each shot. None for no casing */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells")
	TSubclassOf<AShooterShellCasing> ShellCasingClass;

	/** Socket of the weapon mesh the casings come out of. If the mesh doesn't have it, ShellEjectOffset is used */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells")
	FName ShellEjectSocketName = FName("ShellEject");

	/** Ejection port, relative to the muzzle socket: X forward, Y right, Z up */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells")
	FVector ShellEjectOffset = FVector(-40.0f, 1.5f, -1.0f);

	/** Ejection speed, relative to the muzzle socket: X forward, Y right, Z up */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells")
	FVector ShellEjectVelocity = FVector(-40.0f, 260.0f, 60.0f);

	/** Life of a casing. Casings of the local player are drawn as first person primitives: keep it short */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells", meta = (ClampMin = 0.1, ClampMax = 10, Units = "s"))
	float ShellLifeTime = 0.6f;

	/** Lot 24: a modelled casing instead of the brass cylinder (the shell of the shotgun: axis along Z, centered, real
	 *  size), and its diameter (its rest on the floor) */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells")
	TObjectPtr<UStaticMesh> ShellCasingMesh;

	UPROPERTY(EditAnywhere, Category="Feedback|Shells", meta = (ClampMin = 0.1, ClampMax = 5, Units = "cm"))
	float ShellCasingDiameter = 2.4f;

	/** If true, bots also eject casings. Off by default: nobody sees them up close */
	UPROPERTY(EditAnywhere, Category="Feedback|Shells")
	bool bEjectShellsForBots = false;

	//~ First person feel

	/** Procedural feel of the weapon in first person: sight alignment, kick, sway, equip raise */
	UPROPERTY(EditAnywhere, Category="Weapon Feel")
	FShooterWeaponFeelSettings FeelSettings;

	//~ Muzzle

	/** Name of the first person muzzle socket where projectiles will spawn */
	UPROPERTY(EditAnywhere, Category="Aim")
	FName MuzzleSocketName;

	/** Distance ahead of the muzzle that bullets will spawn at */
	UPROPERTY(EditAnywhere, Category="Aim", meta = (ClampMin = 0, ClampMax = 1000, Units = "cm"))
	float MuzzleOffset = 10.0f;

	//~ Runtime state

	/** Game time of last shot fired, used to enforce the refire rate. Double to stay precise in long sessions */
	double TimeOfLastShot = -1000.0;

	/** Spread added by the shots, as it was right after the last shot */
	float ShotSpreadAtLastShot = 0.0f;

	/** If true, the weapon is currently firing */
	bool bIsFiring = false;

	/** If true, the weapon is being reloaded */
	bool bIsReloading = false;

	/** Lot 22: the reload going on started with an empty magazine, and how long it lasts */
	bool bEmptyReload = false;
	float ActiveReloadTime = 0.0f;

	/** If true, the weapon is being brought up */
	bool bIsEquipping = false;

	/** If true, the owner is aiming down sights */
	bool bIsAiming = false;

	/** Game time the current reload started */
	double ReloadStartTime = 0.0;

	/** Timer to handle full auto refiring */
	FTimerHandle RefireTimer;

	/** Timer to finish the reload */
	FTimerHandle ReloadTimer;

	/** Timer to finish equipping */
	FTimerHandle EquipTimer;

	/** Timers of the reload sounds */
	TArray<FTimerHandle> ReloadSoundTimers;

	//~ Lot 11 runtime state

	/** Game time the weapon started coming up */
	double EquipStartTime = 0.0;

	/** True while the weapon is being put away, before the next one comes up */
	bool bIsHolstering = false;
	double HolsterStartTime = 0.0;

	/** Bolt action: true from a shot until the cycle is complete. No shot, reload or sprint meanwhile */
	bool bNeedsCycle = false;

	/** Bolt action: true while the cycle plays */
	bool bIsCycling = false;
	double CycleStartTime = 0.0;

	/** Starts the cycle after Cycle Delay, then ends it after Cycle Time */
	FTimerHandle CycleTimer;

	/** Timers of the cycle sounds and of the casing ejection */
	TArray<FTimerHandle> CycleEventTimers;

	/** True if the last shot was fired aiming down sights. Its animation and its cycle use the aimed versions */
	bool bLastShotAimed = false;

	/** Shots fired since the weapon was spawned: the arms animation starts the fire animation again on each new one */
	int32 ShotCount = 0;

	/** Current zoom level, index in Aim Zoom Fields Of View */
	int32 AimZoomLevel = 0;

	/** True while an animation of the weapon mesh is placed by this actor (reload, cycle, shot) */
	bool bWeaponMeshAnimating = false;

	/** Sounds that stop when their action is interrupted (Stop When Interrupted) */
	TArray<TWeakObjectPtr<UAudioComponent>> InterruptibleSounds;

	/** Lot 20: tail of the last shot. The next shot fades it out and starts its own: a burst rings once, after its last shot */
	TWeakObjectPtr<UAudioComponent> TailComponent;

	/** Lot 20: true if the last shot was fired under a roof */
	bool bLastShotIndoors = false;

	/** Lot 20: the two tails, loaded when the weapon appears and kept: the first shot never waits for the disk */
	UPROPERTY(Transient)
	TObjectPtr<USoundBase> LoadedTailOutdoor;

	UPROPERTY(Transient)
	TObjectPtr<USoundBase> LoadedTailIndoor;

	/** Lot 21: attachments mounted on this weapon */
	bool bHasGrip = false;
	bool bHasSuppressor = false;
	bool bHasSight = false;

	/** Lot 21: the suppressor on the muzzle of the first person mesh. Lot 22: a modelled one */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SuppressorMesh;

	/** Lot 22: the grip and the sight on the first person mesh */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> GripMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SightMesh;

	/** Lot 22: folding iron sights of the first person mesh (parts with bHideWithSight), put away under a reflex sight */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> FoldingSightParts;

	/** Lot 23: the first person magazine parts, and where they sit on the weapon */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> MagazineParts;

	TArray<FTransform> MagazineRest;
	TArray<FName> MagazineSockets;
	bool bMagazineInHand = false;
	FTimerHandle MagazineWatchTimer;

	/** Lot 24, cycle 28: nearest the left hand came to the magazine before taking it, and whether the magazine went away
	 *  from its place since it was taken (see WatchMagazineTake) */
	float MagazineNearest = 0.0f;
	bool bMagazineWentAway = false;
	FTimerHandle MagazineTakeTimer;

	/** Lot 23: how near its place the hand brings the magazine for it to go back in the weapon (cm) */
	UPROPERTY(EditAnywhere, Category="Reload", meta = (ClampMin = 0, Units = "cm"))
	float MagazineReturnDistance = 10.0f;

	/** Lot 24: the parts that move (pump, feed cover) on both meshes, their part, and whether one of them is moving */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> MovingParts;

	TArray<int32> MovingPartIndices;
	bool bPartsMoving = false;

	/** Lot 24, tests: projectiles made by the last shot, where the first one started */
	int32 LastShotProjectileCount = 0;
	FVector LastShotStart = FVector::ZeroVector;

	/** Lot 24: rounds loaded one by one: the round in the left hand, the rounds this reload loads, those loaded so far */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> RoundInHandMesh;

	int32 RoundsToLoad = 0;
	int32 RoundsLoaded = 0;
	FTimerHandle RoundTimer;

	/** Lot 24: the cycle chambers a round without a casing to throw (the pump after loading an empty shotgun) */
	bool bCycleWithoutCasing = false;

	/** Lot 24: puts the moving parts where their motion is, starts or stops the tick that moves them */
	void UpdateMovingParts();

	/** Lot 24: how far into its motion a part is now */
	float GetPartMotionAlpha(const FShooterWeaponPart& Part) const;

	/** Lot 24: one round goes in (round by round reload) */
	void LoadOneRound();

	/** Lot 24: end of a round by round reload, finished or stopped: an empty weapon is pumped */
	void EndRoundReload(bool bResumeFiring);

	/** Lot 24: the offset of the left hand fetching the rounds, from its place on the forend */
	FVector GetRoundReloadHandOffset() const;

	/**
	 *  Lot 22: where the sight and the grip sit on the first person mesh, in the space of that mesh at rest. The X of each
	 *  place runs along the barrel toward the muzzle and its Z is the up of the weapon. Measured for each weapon by
	 *  Tools/AssetSetup/setup_lot22_weapons.py. bHasAttachmentMounts off: the attachments change the handling but are not shown
	 */
	UPROPERTY(EditAnywhere, Category="Attachments")
	bool bHasAttachmentMounts = false;

	/** Middle of the base of the sight, on the top of the weapon */
	UPROPERTY(EditAnywhere, Category="Attachments", meta = (EditCondition = "bHasAttachmentMounts"))
	FTransform SightMount;

	/** Middle of the top of the grip, under the handguard */
	UPROPERTY(EditAnywhere, Category="Attachments", meta = (EditCondition = "bHasAttachmentMounts"))
	FTransform GripMount;

	/** Place of the suppressor on the muzzle socket (its rear face on the muzzle, its length along the X of the socket) */
	UPROPERTY(EditAnywhere, Category="Attachments")
	FTransform SuppressorMount;

	/** Adds a modelled attachment on a mesh of the weapon, on a bone or a socket */
	UStaticMeshComponent* AddAttachmentMesh(USkeletalMeshComponent* Parent, const TCHAR* MeshPath, FName Socket, const FTransform& Place, bool bFirstPerson);

	/** Cast pawn pointer to the owner for AI perception system interactions */
	UPROPERTY(Transient)
	TObjectPtr<APawn> PawnOwner;

	/** Loudness of the shot for AI perception system interactions */
	UPROPERTY(EditAnywhere, Category="Perception", meta = (ClampMin = 0, ClampMax = 100))
	float ShotLoudness = 1.0f;

	/** Max range of shot AI perception noise */
	UPROPERTY(EditAnywhere, Category="Perception", meta = (ClampMin = 0, ClampMax = 100000, Units = "cm"))
	float ShotNoiseRange = 3000.0f;

	/** Tag to apply to noise generated by shooting this weapon */
	UPROPERTY(EditAnywhere, Category="Perception")
	FName ShotNoiseTag = FName("Shot");

public:

	/** Constructor */
	AShooterWeapon();

protected:

	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Gameplay Cleanup */
	virtual void EndPlay(EEndPlayReason::Type EndPlayReason) override;

	/** Only enabled while the reload animation of the weapon mesh plays: keeps it on the reload progress */
	virtual void Tick(float DeltaSeconds) override;

protected:

	/** Called when the weapon's owner is destroyed */
	UFUNCTION()
	void OnOwnerDestroyed(AActor* DestroyedActor);

public:

	/** Activates this weapon and gets it ready to fire after the equip time */
	void ActivateWeapon();

	/** Deactivates this weapon. Cancels any reload without losing ammo */
	void DeactivateWeapon();

	/** Start firing this weapon */
	void StartFiring();

	/** Stop firing this weapon */
	void StopFiring();

	/** Starts reloading if the magazine isn't full and there is ammo left. Returns true if a reload started */
	bool StartReload();

	/** Cancels the current reload. No ammo is lost, since ammo is only moved when the reload completes */
	void CancelReload();

	/** Refills the reserve ammo, e.g. from a pickup */
	void RefillAmmo();

	/** Lot 24, cycle 29: ammo from a weapon on the ground (AShooterWeaponDrop): the reserve full again, with a sound of gear
	 *  when bSound. False when it was full already, or never runs out */
	bool TakeDroppedAmmo(bool bSound);

	/** Tells the weapon whether its owner is aiming down sights. Plays the aim sounds when it changes */
	void SetAiming(bool bNewAiming);

	/** Lot 11: starts putting the weapon away (Holster Time). Stops firing and cancels the reload; the owner switches after it */
	void StartHolster();

	/** Lot 11: steps through the zoom levels of the scope, +1 narrower, -1 wider. Returns true if the zoom changed */
	bool ChangeAimZoom(int32 Direction);

	/** Makes reloading free. Used for bots */
	void SetInfiniteReserveAmmo(bool bInfinite) { bInfiniteReserveAmmo = bInfinite; }

	/** Lot 24, cycle 26: sets the spare rounds (tests of the automatic player, SF_AUTO_DRYTEST; probes, cycle 29) */
	UFUNCTION(BlueprintCallable, Category="Weapon")
	void SetReserveAmmo(int32 Amount) { ReserveAmmo = FMath::Max(Amount, 0); }

protected:

	/** Fire the weapon */
	virtual void Fire();

	/** Called when the refire rate time has passed while shooting semi auto weapons */
	void FireCooldownExpired();

	/** Fire a projectile towards the target location */
	virtual void FireProjectile(const FVector& TargetLocation);

	/** Calculates the spawn transform for projectiles shot by this weapon, including the spread */
	FTransform CalculateProjectileSpawnTransform(const FVector& TargetLocation) const;

	/** Called from the reload timer: moves the ammo from the reserve to the magazine */
	void FinishReload();

	/** Called from the equip timer: the weapon is ready */
	void FinishEquip();

	/** Resumes firing after a reload or an equip if the trigger is still held */
	void ResumeFiring();

	/** Returns true if the weapon is able to shoot right now */
	bool CanFire() const;

	/** Spread added by the shots right now, after recovery */
	float GetShotSpread() const;

	/** Applies the view kick of a shot to the owner */
	void ApplyRecoil();

	/** Muzzle flash and casing of a shot */
	void PlayShotEffects();

	/** Lot 20: plays the tail of the shot for the place the shooter stands in */
	void PlayShotTail(const FVector& Location);

	/** Lot 20: true when the shooter has a roof over the head */
	bool IsShooterUnderRoof() const;

	/** Lot 20: wisp of smoke at the muzzle of the first person weapon */
	void SpawnMuzzleSmoke();

	/** Click and dry fire animation of an empty weapon */
	void PlayDryFire();

	/** Plays one of the reload sounds */
	void PlayReloadSound(int32 SoundIndex);

	/** Lot 22: the bolt going home at the end of the reload of an empty weapon */
	void PlayEmptyReloadBolt();

	/** Clears the pending reload sounds */
	void ClearReloadSounds();

	/**
	 *  Lot 11: places the animation of the first person weapon mesh for this frame: reload (at its progress), then bolt
	 *  cycle, then the shot. Back to the reference pose when none plays. The weapon ticks only while one plays
	 */
	void UpdateWeaponMeshAnimation();

	/** Plays a handling sound at the weapon */
	void PlayFoleySound(USoundBase* Sound, float Volume = 1.0f) const;

	/** Lot 11: plays a timed sound. Kept, to be stopped if its action is interrupted, when it asks for it */
	void PlayTimedSound(const FShooterTimedSound& TimedSound);

	/** Lot 11: stops the sounds of an interrupted action */
	void StopInterruptibleSounds();

	/** Lot 11: spent casing out of the ejection port (on the shot, or during the bolt cycle) */
	void EjectShell();

	/** Lot 11: creates the static parts on both weapon meshes */
	void CreateAttachedParts();

	/** Lot 23: the magazine goes into the left hand of the arms, and back on the weapon */
	void TakeMagazine();
	void ReturnMagazine();

	/** Lot 23: puts the magazine back once the hand has brought it near its place (checked every frame from the moment
	 *  of the sound of the magazine going in) */
	void WatchMagazineReturn();

	/** Lot 24, cycle 28: takes the magazine as the left hand leaves it (checked every frame from a little before the sound
	 *  of the magazine going out, taken at that sound at the latest) */
	void WatchMagazineTake();

	/** Lot 24, cycle 28: the reload sounds give the moments of the magazine (SF_MAG_TAKE=0: only them, as before) */
	static bool UsesSoundMomentsOnly();

	/** Lot 23: share of the reload at which a reload sound whose name holds Key plays, or Fallback */
	float ReloadMomentOf(const TCHAR* Key, float Fallback) const;

	/** Lot 11, bolt action: starts the cycle (called after Cycle Delay, or when the weapon is back up) */
	void StartCycle();

	/** Lot 11, bolt action: the cycle is complete, the weapon can fire */
	void FinishCycle();

	/** Lot 11, bolt action: stops a cycle in progress (weapon switch, death). It will start again from the beginning */
	void InterruptCycle();

	/** Lot 11: plays one of the cycle sounds */
	void PlayCycleSound(int32 SoundIndex);

	/** Returns true if the owner sees this weapon in first person */
	bool IsFirstPersonView() const;

public:

	/** Returns the first person mesh */
	UFUNCTION(BlueprintPure, Category="Weapon")
	USkeletalMeshComponent* GetFirstPersonMesh() const { return FirstPersonMesh; };

	/**
	 *  Lot 21: attachments unlocked by the progression of the player, mounted when the weapon is given to him. Each one
	 *  changes how the weapon behaves:
	 *  - the grip steadies it: less recoil of the view, a smaller kick of the weapon;
	 *  - the suppressor hides the shot: a quieter report, heard by the bots from much closer, a small flash without light,
	 *    for a little less range before the damage falls off (shorter maximum range);
	 *  - the sight brings the target closer and comes to the eye faster: narrower aimed view, shorter aim time, tighter
	 *    aimed spread. A weapon with a scope keeps its scope
	 */
	void ApplyAttachments(bool bGrip, bool bSuppressor, bool bSight);

	UFUNCTION(BlueprintPure, Category="Attachments")
	bool HasGrip() const { return bHasGrip; }

	UFUNCTION(BlueprintPure, Category="Attachments")
	bool HasSuppressor() const { return bHasSuppressor; }

	UFUNCTION(BlueprintPure, Category="Attachments")
	bool HasSight() const { return bHasSight; }

	/** Lot 22: height of the middle of the window of the reflex sight over its base, as modelled (cm) */
	static constexpr float SightLensHeight = 2.85f;

	/** Lot 22: the attachments shown on this weapon (tests): "grip suppressor sight" for those that have a mesh */
	UFUNCTION(BlueprintPure, Category="Weapon|Attachments")
	FString DescribeAttachmentMeshes() const;

	/** Lot 22: places of the attachments on the first person mesh (the armory preview mounts them the same way) */
	bool HasAttachmentMounts() const { return bHasAttachmentMounts; }
	const FTransform& GetSightMount() const { return SightMount; }
	const FTransform& GetGripMount() const { return GripMount; }
	const FTransform& GetSuppressorMount() const { return SuppressorMount; }
	FName GetMuzzleSocketName() const { return MuzzleSocketName; }
	const TArray<FShooterWeaponPart>& GetAttachedParts() const { return AttachedParts; }

	/** Lot 22: true when only the attached parts of the weapon are drawn */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool HidesWeaponMesh() const { return bHideWeaponMesh; }

	/** Lot 22: the material that draws nothing, given to the hidden meshes (their pose is still computed for the parts) */
	static UMaterialInterface* GetHiddenMeshMaterial();

	/** Lot 21, tests: values the attachments change, as "name=value" pairs */
	UFUNCTION(BlueprintPure, Category="Attachments")
	FString DescribeHandling() const;

	/** Returns the third person mesh */
	UFUNCTION(BlueprintPure, Category="Weapon")
	USkeletalMeshComponent* GetThirdPersonMesh() const { return ThirdPersonMesh; };

	/** Returns the first person anim instance class */
	const TSubclassOf<UAnimInstance>& GetFirstPersonAnimInstanceClass() const;

	/** Returns the third person anim instance class */
	const TSubclassOf<UAnimInstance>& GetThirdPersonAnimInstanceClass() const;

	/** Returns the name shown on the HUD */
	UFUNCTION(BlueprintPure, Category="Weapon")
	FText GetWeaponName() const;

	/** Returns the magazine size */
	UFUNCTION(BlueprintPure, Category="Weapon")
	int32 GetMagazineSize() const { return MagazineSize; };

	/** Returns the current bullet count */
	UFUNCTION(BlueprintPure, Category="Weapon")
	int32 GetBulletCount() const { return CurrentBullets; }

	/** Returns the spare bullet count */
	UFUNCTION(BlueprintPure, Category="Weapon")
	int32 GetReserveAmmo() const { return ReserveAmmo; }

	/** Returns true if reloading never consumes the reserve */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool HasInfiniteReserveAmmo() const { return bInfiniteReserveAmmo; }

	/** Returns true while reloading */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsReloading() const { return bIsReloading; }

	/** Lot 23, tests: the first person magazine is in the left hand (between magazine out and magazine in) */
	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	bool IsMagazineInHand() const { return bMagazineInHand; }

	/** Lot 24, cycle 28: the left hand carries a magazine away from the weapon and back: while the first person magazine
	 *  is in it, or for a weapon without one, between the sounds of the magazine going out and in */
	bool IsMagazineTrip() const;

	/** Lot 23, tests: where the first person magazine is, and where it sits when on the weapon */
	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	FVector GetMagazineLocation() const;

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	FVector GetMagazineRestLocation() const;

	/** Returns true while the trigger is held */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsFiring() const { return bIsFiring; }

	/** Returns the reload progress, from 0 to 1. 0 when not reloading */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetReloadProgress() const;

	/** Lot 22: true when the reload going on (or the last one) started with an empty magazine */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsEmptyReload() const { return bEmptyReload; }

	/** Lot 22: duration of the reload going on (or of the last one), s */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetActiveReloadTime() const { return ActiveReloadTime; }

	/** Returns true while the weapon is being brought up */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsEquipping() const { return bIsEquipping; }

	/** Returns the current spread half-angle in degrees, taking the owner's movement into account */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetCurrentSpread() const;

	/** Returns the maximum distance a shot can travel */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetMaxRange() const { return MaxRange; }

	/** Returns true if the weapon fires automatically while the trigger is held */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsFullAuto() const { return bFullAuto; }

	/**
	 *  Returns the field of view to use while aiming down sights, or 0 for the character's default. With zoom levels, the
	 *  current level; during a reload or a bolt cycle, Aim Field Of View While Busy if set
	 */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetAimFieldOfView() const;

	/** Lot 11: returns true if the scope has several zoom levels */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool HasAimZoomLevels() const { return AimZoomFieldsOfView.Num() > 1; }

	/** Lot 11: current zoom level, from 0 (widest) */
	UFUNCTION(BlueprintPure, Category="Weapon")
	int32 GetAimZoomLevel() const { return AimZoomLevel; }

	/** Lot 11: number of zoom levels */
	UFUNCTION(BlueprintPure, Category="Weapon")
	int32 GetNumAimZoomLevels() const { return AimZoomFieldsOfView.Num(); }

	/** Lot 11: returns true if the HUD draws a scope once fully aimed */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool HasScopeOverlay() const { return bScopeOverlay; }

	/** Lot 22: true when the weapon has its own optic, a scope or a sight on its model: the reflex sight does not fit */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool HasOwnSight() const { return bScopeOverlay || bBuiltInSight; }

	/** Lot 24: false when the grip does not fit (the left hand works the pump of a shotgun) */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool AcceptsGrip() const { return bAcceptsGrip; }

	/** Lot 22: where the left hand goes from the place the arms give it, cm, in the space of the first person mesh.
	 *  Lot 24: with the pump it holds, and fetching the rounds of a round by round reload */
	UFUNCTION(BlueprintPure, Category="Weapon")
	FVector GetSupportHandOffset() const;

	/** Lot 24: progress of the reload animation of the first person arms (the reload, in its window) */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetArmsReloadProgress() const;

	/** Lot 24: the first person arms play their reload animation (not on a round by round reload, the hand is led) */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool UsesArmsReloadAnimation() const { return !bReloadRoundByRound; }

	/** Lot 24: speed of the holder with this weapon in hand, a share of its usual speed */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetMovementSpeedScale() const { return MovementSpeedScale; }

	/** Lot 24: distances a bot holding it fights from (zero: those of its role) */
	FVector2D GetBotPreferredRange() const { return BotPreferredRange; }

	/** Lot 24, tests: pellets of a shot, rounds loaded by the current reload, the round in the left hand shown, how far
	 *  the moving parts are into their motion (the first one) */
	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	int32 GetPelletCount() const { return PelletCount; }

	/** Lot 24, tests: projectiles made by the last shot, and where the first one started */
	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	int32 GetLastShotProjectileCount() const { return LastShotProjectileCount; }

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	FVector GetLastShotStart() const { return LastShotStart; }

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	int32 GetRoundsLoaded() const { return RoundsLoaded; }

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	bool IsRoundInHand() const;

	/** Lot 24, cycle 33: a reload round by round whose last round is in: the left hand goes back to the forend */
	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	bool IsRoundReloadEnding() const;

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	float GetMovingPartAlpha() const;

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	FVector GetMovingPartLocation() const;

	/** Lot 24, tests: the moving parts of the first person mesh, their places in the space of that mesh and how far into
	 *  their motion each is, in the order of the parts */
	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	TArray<FVector> GetMovingPartPlaces() const;

	UFUNCTION(BlueprintPure, Category="Weapon|Test")
	TArray<float> GetMovingPartAlphas() const;

	/** Lot 22: changes it on this weapon (tests: the probe measures the hand with and without it) */
	UFUNCTION(BlueprintCallable, Category="Weapon")
	void SetSupportHandOffset(const FVector& Offset) { SupportHandOffset = Offset; }

	/** Lot 11: field of view of the first person arms and weapon with this weapon, or 0 for the camera's */
	float GetFirstPersonFieldOfView() const { return FirstPersonFieldOfView; }

	/** Lot 11: attachment of the meshes to the holder. None: the holder's own sockets */
	FName GetFirstPersonAttachSocket() const { return FirstPersonAttachSocket; }
	const FTransform& GetFirstPersonAttachOffset() const { return FirstPersonAttachOffset; }
	FName GetThirdPersonAttachSocket() const { return ThirdPersonAttachSocket; }
	const FTransform& GetThirdPersonAttachOffset() const { return ThirdPersonAttachOffset; }

	/** Lot 11: time to put the weapon away. 0: immediate switch */
	float GetHolsterTime() const { return HolsterTime; }

	/** Lot 11: returns true while the weapon is being put away */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsHolstering() const { return bIsHolstering; }

	/** Lot 11: progress of the holster, from 0 to 1. 0 when not holstering */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetHolsterProgress() const;

	/** Lot 11: progress of the equip, from 0 to 1. 1 once the weapon is up */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetEquipProgress() const;

	/** Lot 11, bolt action: returns true from a shot until the cycle is complete */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool NeedsCycle() const { return bNeedsCycle; }

	/** Lot 11, bolt action: returns true while the cycle plays */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsCycling() const { return bIsCycling; }

	/** Lot 11, bolt action: progress of the cycle, from 0 to 1. 0 when not cycling */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetCycleProgress() const;

	/** Lot 11: time since the last shot, large if none */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetTimeSinceLastShot() const;

	/** Lot 11: returns true if the last shot was fired aiming down sights */
	bool WasLastShotAimed() const { return bLastShotAimed; }

	/** Lot 20: true if the last shot was fired under a roof (it rang with the indoor tail) */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool WasLastShotIndoors() const { return bLastShotIndoors; }

	/** Lot 11: number of shots fired by this weapon */
	UFUNCTION(BlueprintPure, Category="Weapon")
	int32 GetShotCount() const { return ShotCount; }

	/** Lot 11: refire time, for the tests and the documentation */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetRefireRate() const { return RefireRate; }

	/** Lot 11: damage of each shot */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetDamage() const { return Damage; }

	/** Lot 16: damage of a shot by hit zone and its falloff */
	UFUNCTION(BlueprintPure, Category="Weapon")
	FShooterShotDamage GetShotDamage() const { return ShotDamage; }

	/** Lot 22: the bullet this weapon fires (the armed drone fires the bullet of the rifle) */
	TSubclassOf<AShooterProjectile> GetProjectileClass() const { return ProjectileClass; }

	/** Lot 16: shots per minute (full auto rate, or the fastest semi-auto / bolt rhythm) */
	UFUNCTION(BlueprintPure, Category="Weapon")
	float GetRoundsPerMinute() const;

	/** Lot 16: damage of a weapon class (balance data asset, or its Damage) and the speed of its projectiles. For the class screen */
	static FShooterShotDamage GetClassShotDamage(const UClass* WeaponClass, float* OutProjectileSpeed = nullptr);

	/** Returns true if the crosshair should be hidden while aiming down sights */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool ShouldHideCrosshairWhileAiming() const { return bHideCrosshairWhileAiming; }

	/** Returns true while the owner aims down sights with this weapon */
	UFUNCTION(BlueprintPure, Category="Weapon")
	bool IsAiming() const { return bIsAiming; }

	/** Returns the time to bring the weapon up */
	float GetEquipTime() const { return EquipTime; }

	/** Returns the first person feel settings */
	const FShooterWeaponFeelSettings& GetFeelSettings() const { return FeelSettings; }

	/** First person arms animations of this weapon. None without */
	UFUNCTION(BlueprintPure, Category="Weapon")
	UShooterFPAnimSet* GetFirstPersonAnimSet() const { return FirstPersonAnimSet; }
};
