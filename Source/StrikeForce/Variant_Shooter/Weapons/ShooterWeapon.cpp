// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterWeapon.h"
#include "ShooterProjectilePool.h"
#include "ShooterReplaySubsystem.h"
#include "StrikeForceAudioSubsystem.h"
#include "ShooterBalanceData.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "ShooterProjectile.h"
#include "ShooterWeaponHolder.h"
#include "Components/SceneComponent.h"
#include "TimerManager.h"
#include "Animation/AnimInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "Animation/AnimSequenceBase.h"
#include "ShooterMuzzleFlashComponent.h"
#include "ShooterShellCasing.h"
#include "ShooterImpactFX.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "UObject/ConstructorHelpers.h"
#include "StrikeForce.h"

AShooterWeapon::AShooterWeapon()
{
	// weapons are driven by input and timers. They only tick while the reload animation of the weapon mesh plays, to keep
	// it on the reload progress, which the arms follow too
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	// Lot 22: the bolt at the end of the reload of an empty weapon (soft: loaded when it is first played)
	EmptyReloadBoltSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Weapons/SCUE_Rifle_Bolt.SCUE_Rifle_Bolt")));

	// create the root
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// create the first person mesh
	FirstPersonMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("First Person Mesh"));
	FirstPersonMesh->SetupAttachment(RootComponent);

	FirstPersonMesh->SetCollisionProfileName(FName("NoCollision"));
	FirstPersonMesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);

	// Lot 20: lit by the fill light of the holder's arms too (lighting channel 1)
	FirstPersonMesh->SetLightingChannels(true, true, false);
	FirstPersonMesh->bOnlyOwnerSee = true;

	// Lot 21: the decals of the ground (stains, dirt) were projected on the top of a weapon carried over them
	FirstPersonMesh->bReceivesDecals = false;

	// create the third person mesh
	ThirdPersonMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Third Person Mesh"));
	ThirdPersonMesh->SetupAttachment(RootComponent);

	ThirdPersonMesh->SetCollisionProfileName(FName("NoCollision"));
	ThirdPersonMesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::WorldSpaceRepresentation);
	ThirdPersonMesh->bOwnerNoSee = true;
	ThirdPersonMesh->bReceivesDecals = false;

	// muzzle flash, attached to the visible muzzle on the first shot
	MuzzleFlash = CreateDefaultSubobject<UShooterMuzzleFlashComponent>(TEXT("Muzzle Flash"));
	MuzzleFlash->SetupAttachment(RootComponent);

	ShellCasingClass = AShooterShellCasing::StaticClass();

	// default shot sound from the template content. Each weapon Blueprint can use its own
	static ConstructorHelpers::FObjectFinder<USoundBase> DefaultFireSound(TEXT("/Game/Weapons/GrenadeLauncher/Audio/FirstPersonTemplateWeaponFire02.FirstPersonTemplateWeaponFire02"));

	if (DefaultFireSound.Succeeded())
	{
		FireSound = DefaultFireSound.Object;
	}

	// shared handling sounds and attenuations (Content/Weapons/Shared/Audio). Each weapon Blueprint can override them
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> GunshotAttenuation(TEXT("/Game/Weapons/Shared/Audio/ATT_SF_Gunshot.ATT_SF_Gunshot"));
	static ConstructorHelpers::FObjectFinder<USoundAttenuation> FoleyAttenuation(TEXT("/Game/Weapons/Shared/Audio/ATT_SF_Foley.ATT_SF_Foley"));
	static ConstructorHelpers::FObjectFinder<USoundBase> DryFireSound(TEXT("/Game/Weapons/Shared/Audio/SW_Weapon_DryFire.SW_Weapon_DryFire"));
	static ConstructorHelpers::FObjectFinder<USoundBase> DefaultEquipSound(TEXT("/Game/Weapons/Shared/Audio/SW_Weapon_Equip.SW_Weapon_Equip"));
	static ConstructorHelpers::FObjectFinder<USoundBase> MagOutSound(TEXT("/Game/Weapons/Shared/Audio/SW_Weapon_MagOut.SW_Weapon_MagOut"));
	static ConstructorHelpers::FObjectFinder<USoundBase> MagInSound(TEXT("/Game/Weapons/Shared/Audio/SW_Weapon_MagIn.SW_Weapon_MagIn"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BoltSound(TEXT("/Game/Weapons/Shared/Audio/SW_Weapon_BoltRelease.SW_Weapon_BoltRelease"));

	FireSoundAttenuation = GunshotAttenuation.Object;
	FoleySoundAttenuation = FoleyAttenuation.Object;

	// Lot 20: tails of the shots, made by Tools/AssetSetup/setup_lot20_gunfeel.py. Loaded on the first shot
	TailSoundOutdoor = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Weapons/SCUE_Tail_Outdoor.SCUE_Tail_Outdoor")));
	TailSoundIndoor = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Weapons/SCUE_Tail_Indoor.SCUE_Tail_Indoor")));
	EmptySound = DryFireSound.Object;
	EquipSound = DefaultEquipSound.Object;

	// magazine out, magazine in, bolt release: timed on the left hand of the assault rifle reload animation (MM_Rifle_Reload)
	ReloadSounds.Add({ 0.17f, MagOutSound.Object, 0.9f });
	ReloadSounds.Add({ 0.60f, MagInSound.Object, 1.0f });
	ReloadSounds.Add({ 0.72f, BoltSound.Object, 1.0f });
}

void AShooterWeapon::BeginPlay()
{
	Super::BeginPlay();

	// cast the weapon owner
	WeaponOwner = Cast<IShooterWeaponHolder>(GetOwner());
	PawnOwner = Cast<APawn>(GetOwner());

	// Lot 20: the tails of the shots are ready before the first one
	LoadedTailOutdoor = TailSoundOutdoor.LoadSynchronous();
	LoadedTailIndoor = TailSoundIndoor.LoadSynchronous();

	// the reload animation of the first person mesh is placed by this actor's tick: the mesh poses after it
	FirstPersonMesh->PrimaryComponentTick.AddPrerequisite(this, PrimaryActorTick);

	// static parts of the weapon (magazine, sights) on both meshes
	CreateAttachedParts();

	// Lot 22: a weapon remodelled as parts: its own meshes draw nothing, and keep posing for the parts they carry
	if (bHideWeaponMesh)
	{
		if (UMaterialInterface* Hidden = GetHiddenMeshMaterial())
		{
			for (USkeletalMeshComponent* WeaponMesh : TArray<USkeletalMeshComponent*>{ FirstPersonMesh, ThirdPersonMesh })
			{
				if (WeaponMesh)
				{
					for (int32 Slot = 0; Slot < WeaponMesh->GetNumMaterials(); ++Slot)
					{
						WeaponMesh->SetMaterial(Slot, Hidden);
					}

					WeaponMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
				}
			}
		}
	}

	// weapons only work when spawned by a weapon holder. If placed directly in a level or spawned
	// without a valid owner, stay inactive and report it instead of crashing
	if (!WeaponOwner)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' has no owner implementing IShooterWeaponHolder and will stay inactive. Weapons must be spawned by a weapon holder."), *GetNameSafe(this));
		return;
	}

	// subscribe to the owner's destroyed delegate
	GetOwner()->OnDestroyed.AddDynamic(this, &AShooterWeapon::OnOwnerDestroyed);

	// Lot 16: damage by hit zone and projectile speed, from the balance data asset
	ShotDamage = GetClassShotDamage(GetClass(), &ProjectileSpeed);

	// fill the first magazine and the reserve
	CurrentBullets = MagazineSize;
	ReserveAmmo = MagazineSize * ReserveMagazines;

	// attach the meshes to the owner
	WeaponOwner->AttachWeaponMeshes(this);
}

void AShooterWeapon::EndPlay(EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);

	// clear the timers
	FTimerManager& TimerManager = GetWorld()->GetTimerManager();
	TimerManager.ClearTimer(RefireTimer);
	TimerManager.ClearTimer(ReloadTimer);
	TimerManager.ClearTimer(EquipTimer);
	TimerManager.ClearTimer(CycleTimer);

	for (FTimerHandle& EventTimer : CycleEventTimers)
	{
		TimerManager.ClearTimer(EventTimer);
	}

	ClearReloadSounds();
}

void AShooterWeapon::OnOwnerDestroyed(AActor* DestroyedActor)
{
	// ensure this weapon is destroyed when the owner is destroyed
	Destroy();
}

void AShooterWeapon::ActivateWeapon()
{
	// unhide this weapon
	SetActorHiddenInGame(false);

	// notify the owner first: it sets the anim instances, which would stop a montage started before
	WeaponOwner->OnWeaponActivated(this);

	PlayFoleySound(EquipSound, 0.8f);

	bIsHolstering = false;
	EquipStartTime = GetWorld()->GetTimeSeconds();

	// bring the weapon up: it can't fire or reload until the equip time has passed
	if (EquipTime > 0.0f)
	{
		bIsEquipping = true;
		GetWorld()->GetTimerManager().SetTimer(EquipTimer, this, &AShooterWeapon::FinishEquip, EquipTime, false);

		if (EquipMontage)
		{
			WeaponOwner->PlayFiringMontage(EquipMontage);
		}

	} else {

		FinishEquip();
	}
}

void AShooterWeapon::DeactivateWeapon()
{
	// ensure we're no longer firing or reloading this weapon while deactivated. No ammo is lost
	StopFiring();
	CancelReload();

	GetWorld()->GetTimerManager().ClearTimer(EquipTimer);
	bIsEquipping = false;
	bIsHolstering = false;

	// a bolt cycle in progress starts again once the weapon is back up
	InterruptCycle();

	// hide the weapon
	SetActorHiddenInGame(true);
	UpdateWeaponMeshAnimation();

	// notify the owner
	WeaponOwner->OnWeaponDeactivated(this);
}

void AShooterWeapon::StartFiring()
{
	// raise the firing flag
	bIsFiring = true;

	// Lot 24: a shotgun loaded round by round fires as soon as it holds a round: the reload stops there (an empty one is
	// pumped first, the shot follows the pump)
	if (bIsReloading && bReloadRoundByRound && CurrentBullets > 0 && !bIsEquipping && !bIsHolstering)
	{
		CancelReload();
	}

	// a reload, an equip or a bolt cycle in progress will resume firing when done if the trigger is still held.
	// Being put away: no shot
	if (bIsReloading || bIsEquipping || bNeedsCycle || bIsHolstering)
	{
		return;
	}

	// check how much time has passed since we last shot
	// this may be under the refire rate if the weapon shoots slow enough and the player is spamming the trigger
	const float TimeSinceLastShot = static_cast<float>(GetWorld()->GetTimeSeconds() - TimeOfLastShot);

	if (TimeSinceLastShot > RefireRate)
	{
		// fire the weapon right away
		Fire();

	} else {

		// wait for the remaining refire cooldown.
		// Clamp to a tiny positive delay: SetTimer with a rate <= 0 clears the timer instead of firing.
		const float RemainingCooldown = FMath::Max(RefireRate - TimeSinceLastShot, UE_KINDA_SMALL_NUMBER);

		if (bFullAuto)
		{
			// full auto: schedule the next shot
			GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::Fire, RemainingCooldown, false);

		} else {

			// semi auto: notify the owner when it can fire again. NPCs use this to keep shooting,
			// the player character ignores it and has to press the trigger again
			GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::FireCooldownExpired, RemainingCooldown, false);
		}

	}
}

void AShooterWeapon::StopFiring()
{
	// lower the firing flag
	bIsFiring = false;

	// clear the refire timer
	GetWorld()->GetTimerManager().ClearTimer(RefireTimer);
}

bool AShooterWeapon::CanFire() const
{
	return WeaponOwner && WeaponOwner->CanUseWeapon() && !bIsReloading && !bIsEquipping && !bNeedsCycle && !bIsHolstering;
}

void AShooterWeapon::Fire()
{
	// ensure the player still wants to fire. They may have let go of the trigger
	if (!bIsFiring || !CanFire())
	{
		return;
	}

	// empty magazine: reload if allowed and possible, otherwise just click
	if (CurrentBullets <= 0)
	{
		const bool bReloadStarted = bAutoReloadWhenEmpty && StartReload();

		if (!bReloadStarted)
		{
			PlayDryFire();
		}

		return;
	}

	// fire a projectile at the target. Uses the spread from before this shot
	FireProjectile(WeaponOwner->GetWeaponTargetLocation());

	// each shot opens up the spread. Recovery restarts from this shot
	ShotSpreadAtLastShot = FMath::Min(GetShotSpread() + SpreadPerShot, MaxSpread);

	// update the time of our last shot
	TimeOfLastShot = GetWorld()->GetTimeSeconds();

	// the weapon mesh plays its shot from now
	UpdateWeaponMeshAnimation();

	// bolt action: the next round has to be chambered. The cycle starts once the recoil has settled
	if (bManualCycle)
	{
		bNeedsCycle = true;
		GetWorld()->GetTimerManager().SetTimer(CycleTimer, this, &AShooterWeapon::StartCycle, FMath::Max(CycleDelay, UE_KINDA_SMALL_NUMBER), false);
	}

	// make noise so the AI perception system can hear us
	if (PawnOwner)
	{
		MakeNoise(ShotLoudness, PawnOwner, PawnOwner->GetActorLocation(), ShotNoiseRange, ShotNoiseTag);
	}

	// magazine just emptied: reload right away. The reload resumes firing if the trigger is still held
	if (CurrentBullets <= 0 && bAutoReloadWhenEmpty && StartReload())
	{
		return;
	}

	// are we full auto?
	if (bFullAuto)
	{
		// schedule the next shot
		GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::Fire, RefireRate, false);
	} else {

		// for semi-auto weapons, schedule the cooldown notification
		GetWorld()->GetTimerManager().SetTimer(RefireTimer, this, &AShooterWeapon::FireCooldownExpired, RefireRate, false);

	}
}

void AShooterWeapon::FireCooldownExpired()
{
	// notify the owner
	WeaponOwner->OnSemiWeaponRefire();
}

void AShooterWeapon::FireProjectile(const FVector& TargetLocation)
{
	// get the projectile transform
	FTransform ProjectileTransform = CalculateProjectileSpawnTransform(TargetLocation);

	// spawn the projectile
	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnParams.TransformScaleMethod = ESpawnActorScaleMethod::OverrideRootScale;
	SpawnParams.Owner = GetOwner();
	SpawnParams.Instigator = PawnOwner;

	// Lot 16: bullets come from a pool (no spawn per shot for the automatic weapons of a full lobby); explosive ones are spawned
	const AShooterProjectile* ProjectileDefaults = ProjectileClass ? ProjectileClass->GetDefaultObject<AShooterProjectile>() : nullptr;

	// Lot 24: the pellets of a shotgun, each in its own direction inside a cone around the shot, each with the damage of
	// the shot. One projectile for the other weapons
	const int32 Pellets = FMath::Max(PelletCount, 1);
	const FVector ShotDirection = ProjectileTransform.GetRotation().GetForwardVector();
	TArray<AShooterProjectile*> ShotProjectiles;

	for (int32 Pellet = 0; Pellet < Pellets; ++Pellet)
	{
		FTransform PelletTransform = ProjectileTransform;

		if (Pellets > 1 && PelletSpread > 0.0f)
		{
			PelletTransform.SetRotation(FMath::VRandCone(ShotDirection, FMath::DegreesToRadians(PelletSpread)).ToOrientationQuat());
		}

		AShooterProjectile* Projectile = nullptr;

		if (ProjectileDefaults && ProjectileDefaults->CanBePooled())
		{
			Projectile = UShooterProjectilePool::AcquireProjectile(GetWorld(), ProjectileClass, PelletTransform, GetOwner(), PawnOwner);
		}
		else if (ProjectileClass)
		{
			Projectile = GetWorld()->SpawnActor<AShooterProjectile>(ProjectileClass, PelletTransform, SpawnParams);
		}

		if (Projectile)
		{
			// the weapon decides the damage, the range and the speed of its shots
			Projectile->InitializeShot(ShotDamage, MaxRange, ProjectileSpeed);
			ShotProjectiles.Add(Projectile);
		}
	}

	LastShotProjectileCount = ShotProjectiles.Num();
	LastShotStart = ProjectileTransform.GetLocation();

	// the pellets of one shot go through each other
	if (ShotProjectiles.Num() > 1)
	{
		for (AShooterProjectile* Pellet : ShotProjectiles)
		{
			Pellet->IgnoreSiblings(ShotProjectiles);
		}
	}

	// Lot 22: a shot of the player or of a fighter within 20 m of it is a loud moment for the mix (the announcer speaks
	// louder for a moment)
	if (const APawn* Listener = UGameplayStatics::GetPlayerPawn(this, 0))
	{
		if (Listener == PawnOwner || FVector::DistSquared(Listener->GetActorLocation(), GetActorLocation()) < FMath::Square(2000.0f))
		{
			UStrikeForceAudioSubsystem::NotifyLoudMoment(this);
		}
	}

	// the shot, for the first person animations (arms and weapon mesh)
	++ShotCount;
	bLastShotAimed = bIsAiming;

	// play the firing montage. The sound, the flash and the kicks below happen on the same frame
	WeaponOwner->PlayFiringMontage(FiringMontage);

	// play the shot sound at the muzzle, slightly different each time. The holder hears the close version, the others
	// the spatialized one: one sound per shot
	const bool bFirstPersonShot = FireSoundFirstPerson && IsFirstPersonView();

	if (USoundBase* ShotSound = bFirstPersonShot ? FireSoundFirstPerson.Get() : FireSound.Get())
	{
		const float Pitch = FMath::FRandRange(FireSoundPitchRange.X, FMath::Max(FireSoundPitchRange.X, FireSoundPitchRange.Y));
		UGameplayStatics::PlaySoundAtLocation(this, ShotSound, ProjectileTransform.GetLocation(), FireSoundVolume, Pitch, 0.0f, bFirstPersonShot ? nullptr : FireSoundAttenuation.Get());
	}

	PlayShotTail(ProjectileTransform.GetLocation());

	// Lot 22: the shot, for the replay of the last seconds (seen from outside: from the muzzle of the third person mesh)
	if (UShooterReplaySubsystem* Replay = UShooterReplaySubsystem::Get(this))
	{
		const FVector ReplayStart = ThirdPersonMesh && ThirdPersonMesh->DoesSocketExist(MuzzleSocketName) ? ThirdPersonMesh->GetSocketLocation(MuzzleSocketName) : ProjectileTransform.GetLocation();
		Replay->NotifyShot(this, PawnOwner, ReplayStart, ProjectileTransform.GetRotation().GetForwardVector(), ProjectileSpeed, FireSound, FireSoundAttenuation, FireSoundVolume);
	}

	PlayShotEffects();

	// kick the owner's view, then its weapon
	ApplyRecoil();
	WeaponOwner->OnWeaponFired(this);

	// consume bullets
	--CurrentBullets;

	// update the weapon HUD
	WeaponOwner->UpdateWeaponHUD(CurrentBullets, MagazineSize);
}

FTransform AShooterWeapon::CalculateProjectileSpawnTransform(const FVector& TargetLocation) const
{
	// find the muzzle location
	const FVector MuzzleLoc = FirstPersonMesh->GetSocketLocation(MuzzleSocketName);

	// calculate the spawn location ahead of the muzzle
	const FVector SpawnLoc = MuzzleLoc + ((TargetLocation - MuzzleLoc).GetSafeNormal() * MuzzleOffset);

	// aim at the target, then deviate randomly inside the spread cone
	const FVector AimDir = (TargetLocation - SpawnLoc).GetSafeNormal();
	const float SpreadRadians = FMath::DegreesToRadians(GetCurrentSpread());
	const FVector ShotDir = (SpreadRadians > 0.0f) ? FMath::VRandCone(AimDir, SpreadRadians) : AimDir;

	// return the built transform
	return FTransform(ShotDir.Rotation(), SpawnLoc, FVector::OneVector);
}

void AShooterWeapon::ApplyRecoil()
{
	const float Multiplier = bIsAiming ? AimingRecoilMultiplier : 1.0f;

	// slightly random upward kick, so the pattern stays predictable and controllable
	const float Pitch = RecoilVertical * FMath::FRandRange(0.9f, 1.1f) * Multiplier;

	// sideways kick picked left or right, pushed towards the bias side
	const float Side = FMath::Clamp(FMath::FRandRange(-1.0f, 1.0f) + RecoilHorizontalBias, -1.0f, 1.0f);
	const float Yaw = RecoilHorizontal * Side * Multiplier;

	WeaponOwner->AddWeaponRecoil(Pitch, Yaw);
}

bool AShooterWeapon::StartReload()
{
	// already busy (reloading, coming up, bolt to cycle, being put away), or the owner can't act
	if (bIsReloading || bIsEquipping || bNeedsCycle || bIsHolstering || !WeaponOwner || !WeaponOwner->CanUseWeapon())
	{
		return false;
	}

	// nothing to reload
	if (CurrentBullets >= MagazineSize || (!bInfiniteReserveAmmo && ReserveAmmo <= 0))
	{
		return false;
	}

	bIsReloading = true;
	ReloadStartTime = GetWorld()->GetTimeSeconds();

	// Lot 22: with rounds left the magazine is changed and nothing else (tactical reload, shorter); an empty weapon takes
	// the whole reload and ends with its bolt sent home
	bEmptyReload = CurrentBullets <= 0;
	ActiveReloadTime = ReloadTime * (bEmptyReload ? 1.0f : TacticalReloadScale);

	// Lot 24: the rounds go in one by one, each when the left hand pushes it in (85 % of its fetch)
	if (bReloadRoundByRound)
	{
		RoundsLoaded = 0;
		RoundsToLoad = bInfiniteReserveAmmo ? MagazineSize - CurrentBullets : FMath::Min(MagazineSize - CurrentBullets, ReserveAmmo);
		ActiveReloadTime = RoundReloadStart + RoundsToLoad * RoundReloadTime + RoundReloadEnd;

		FTimerManager& Timers = GetWorld()->GetTimerManager();
		Timers.ClearTimer(RefireTimer);
		Timers.SetTimer(RoundTimer, this, &AShooterWeapon::LoadOneRound, RoundReloadTime, true, RoundReloadStart + RoundReloadTime * 0.85f);

		// the round in the left hand, shown while the hand brings it (placed at each tick, UpdateMovingParts)
		if (RoundInHandMesh)
		{
			RoundInHandMesh->SetVisibility(false);
		}

		PlayFoleySound(ReloadSound);
		bPartsMoving = true;
		SetActorTickEnabled(true);
		return true;
	}

	// stop the refire loop. bIsFiring is kept so firing resumes after the reload if the trigger is still held
	GetWorld()->GetTimerManager().ClearTimer(RefireTimer);
	GetWorld()->GetTimerManager().SetTimer(ReloadTimer, this, &AShooterWeapon::FinishReload, ActiveReloadTime, false);

	if (ReloadMontage)
	{
		WeaponOwner->PlayFiringMontage(ReloadMontage);

	} else if (ReloadAnimation) {

		// the animation lasts exactly the reload time, so the magazine goes in when the ammo does
		const float PlayRate = (bFitReloadAnimationToReloadTime && ActiveReloadTime > 0.0f) ? ReloadAnimation->GetPlayLength() / ActiveReloadTime : 1.0f;
		WeaponOwner->PlayWeaponAnimation(ReloadAnimation, WeaponAnimationSlot, PlayRate);
	}

	UpdateWeaponMeshAnimation();

	PlayFoleySound(ReloadSound);

	// magazine out, magazine in, bolt... at their moment of the reload
	ClearReloadSounds();

	bool bHasBoltSound = false;

	for (int32 SoundIndex = 0; SoundIndex < ReloadSounds.Num(); ++SoundIndex)
	{
		// Lot 22: the sounds of the bolt belong to the reload of an empty weapon
		if (ReloadSounds[SoundIndex].TimeRatio >= BoltSoundsFrom && ReloadSounds.Num() > 1)
		{
			bHasBoltSound = true;

			if (!bEmptyReload)
			{
				continue;
			}
		}

		const float Delay = ReloadSounds[SoundIndex].TimeRatio * ActiveReloadTime;

		if (Delay <= 0.0f)
		{
			PlayReloadSound(SoundIndex);
			continue;
		}

		FTimerHandle& SoundTimer = ReloadSoundTimers.AddDefaulted_GetRef();
		GetWorld()->GetTimerManager().SetTimer(SoundTimer, FTimerDelegate::CreateUObject(this, &AShooterWeapon::PlayReloadSound, SoundIndex), Delay, false);
	}

	// Lot 23: the magazine leaves the weapon with the left hand and comes back with it
	if (!MagazineParts.IsEmpty() && IsFirstPersonView())
	{
		FTimerHandle& OutTimer = ReloadSoundTimers.AddDefaulted_GetRef();
		// Lot 24, cycle 28: the third person clip holds the bottom of the magazine from 14 to 16.5 % of the reload of the
		// rifle and the hand has left it, 17 cm further, at the sound (19 %): taken there, the magazine floated a hand's
		// width from the hand. The hand is now watched from 10 % before the sound and the magazine taken as it leaves it
		MagazineNearest = 1.0e6f;
		bMagazineWentAway = false;
		GetWorld()->GetTimerManager().ClearTimer(MagazineTakeTimer);
		const float TakeLead = UsesSoundMomentsOnly() ? 0.0f : 0.1f;
		GetWorld()->GetTimerManager().SetTimer(OutTimer, this, UsesSoundMomentsOnly() ? &AShooterWeapon::TakeMagazine : &AShooterWeapon::WatchMagazineTake,
			FMath::Max((ReloadMomentOf(TEXT("MagOut"), 0.2f) - TakeLead) * ActiveReloadTime, 0.01f), false);
		// from the moment of the sound of the magazine going in, it goes back in the weapon as soon as the hand brings it
		// near its place (the sound came before the hand: the magazine snapped in while the hand was still under the
		// view), at the latest at the end of the reload
		FTimerHandle& InTimer = ReloadSoundTimers.AddDefaulted_GetRef();
		GetWorld()->GetTimerManager().SetTimer(InTimer, this, &AShooterWeapon::WatchMagazineReturn, FMath::Max(ReloadMomentOf(TEXT("MagIn"), 0.6f) * ActiveReloadTime, 0.02f), false);
	}

	// Lot 22: a weapon whose reload sounds have no bolt gets one at the end of the reload of its empty magazine
	if (bEmptyReload && !bHasBoltSound && ReloadSounds.Num() > 1 && !EmptyReloadBoltSound.IsNull())
	{
		FTimerHandle& BoltTimer = ReloadSoundTimers.AddDefaulted_GetRef();
		GetWorld()->GetTimerManager().SetTimer(BoltTimer, this, &AShooterWeapon::PlayEmptyReloadBolt, 0.88f * ActiveReloadTime, false);
	}

	// Lot 24: the parts moved by the reload (the feed cover of the machine gun)
	if (!MovingParts.IsEmpty())
	{
		bPartsMoving = true;
		SetActorTickEnabled(true);
	}

	return true;
}

void AShooterWeapon::LoadOneRound()
{
	if (!bIsReloading)
	{
		GetWorld()->GetTimerManager().ClearTimer(RoundTimer);
		return;
	}

	if (RoundsLoaded < RoundsToLoad && CurrentBullets < MagazineSize)
	{
		++CurrentBullets;
		++RoundsLoaded;

		if (!bInfiniteReserveAmmo)
		{
			ReserveAmmo = FMath::Max(ReserveAmmo - 1, 0);
		}

		PlayFoleySound(RoundInsertSound);

		if (WeaponOwner)
		{
			WeaponOwner->UpdateWeaponHUD(CurrentBullets, MagazineSize);
		}
	}

	// the last one: the hand goes back to the forend, then the reload is over
	if (RoundsLoaded >= RoundsToLoad || CurrentBullets >= MagazineSize)
	{
		GetWorld()->GetTimerManager().ClearTimer(RoundTimer);
		GetWorld()->GetTimerManager().SetTimer(ReloadTimer, this, &AShooterWeapon::FinishReload, FMath::Max(RoundReloadTime * 0.15f + RoundReloadEnd, 0.01f), false);
	}
}

void AShooterWeapon::EndRoundReload(bool bResumeFiring)
{
	GetWorld()->GetTimerManager().ClearTimer(RoundTimer);

	if (RoundInHandMesh)
	{
		RoundInHandMesh->SetVisibility(false);
	}

	if (WeaponOwner)
	{
		WeaponOwner->UpdateWeaponHUD(CurrentBullets, MagazineSize);
	}

	// loaded from empty: nothing in the chamber yet, the pump sends the first round home (no casing to throw)
	if (bEmptyReload && CurrentBullets > 0)
	{
		bEmptyReload = false;
		bNeedsCycle = true;
		bCycleWithoutCasing = true;
		StartCycle();
		return;
	}

	if (bResumeFiring)
	{
		ResumeFiring();
	}
}

void AShooterWeapon::PlayEmptyReloadBolt()
{
	if (bIsReloading)
	{
		PlayFoleySound(EmptyReloadBoltSound.LoadSynchronous());
	}
}

float AShooterWeapon::ReloadMomentOf(const TCHAR* Key, float Fallback) const
{
	for (const FShooterTimedSound& Timed : ReloadSounds)
	{
		if (Timed.Sound && Timed.Sound->GetName().Contains(Key))
		{
			return Timed.TimeRatio;
		}
	}

	return Fallback;
}

void AShooterWeapon::TakeMagazine()
{
	USceneComponent* Arms = FirstPersonMesh ? FirstPersonMesh->GetAttachParent() : nullptr;
	USkeletalMeshComponent* ArmsMesh = Cast<USkeletalMeshComponent>(Arms);

	if (!bIsReloading || !ArmsMesh || !ArmsMesh->DoesSocketExist(FName("hand_l")))
	{
		return;
	}

	// the hand closes on the magazine where it is: it keeps its place in the hand from there
	for (UStaticMeshComponent* Magazine : MagazineParts)
	{
		if (Magazine)
		{
			Magazine->AttachToComponent(ArmsMesh, FAttachmentTransformRules::KeepWorldTransform, FName("hand_l"));
		}
	}

	bMagazineInHand = true;
	GetWorld()->GetTimerManager().ClearTimer(MagazineTakeTimer);

	// Lot 24, cycle 28: the clip brings the magazine back to the weapon before the sound of it going in (45 % of the
	// reload of the rifle, the sound at 60 %): watched from now on, it goes back in once it has been away and comes near
	if (!UsesSoundMomentsOnly())
	{
		WatchMagazineReturn();
	}
}

bool AShooterWeapon::UsesSoundMomentsOnly()
{
	static const bool bSoundsOnly = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_MAG_TAKE")) == TEXT("0");
	return bSoundsOnly;
}

void AShooterWeapon::WatchMagazineTake()
{
	const USkeletalMeshComponent* ArmsMesh = FirstPersonMesh ? Cast<USkeletalMeshComponent>(FirstPersonMesh->GetAttachParent()) : nullptr;

	if (!bIsReloading || bMagazineInHand || !ArmsMesh || MagazineParts.IsEmpty())
	{
		GetWorld()->GetTimerManager().ClearTimer(MagazineTakeTimer);
		return;
	}

	// the hand comes to the magazine, holds it, then leaves with it: taken as soon as it goes 1.5 cm further than the
	// nearest it came, at the sound of the magazine going out at the latest
	const float Distance = static_cast<float>(FVector::Dist(ArmsMesh->GetSocketLocation(FName("hand_l")), GetMagazineLocation()));
	MagazineNearest = FMath::Min(MagazineNearest, Distance);

	if (Distance > MagazineNearest + 1.5f || GetReloadProgress() >= ReloadMomentOf(TEXT("MagOut"), 0.2f))
	{
		TakeMagazine();
		return;
	}

	if (!GetWorld()->GetTimerManager().IsTimerActive(MagazineTakeTimer))
	{
		GetWorld()->GetTimerManager().SetTimer(MagazineTakeTimer, this, &AShooterWeapon::WatchMagazineTake, 0.016f, true);
	}
}

bool AShooterWeapon::IsMagazineTrip() const
{
	if (!bIsReloading)
	{
		return false;
	}

	if (!MagazineParts.IsEmpty())
	{
		return bMagazineInHand;
	}

	const float Progress = GetReloadProgress();
	return Progress >= ReloadMomentOf(TEXT("MagOut"), 0.2f) && Progress < ReloadMomentOf(TEXT("MagIn"), 0.6f);
}

void AShooterWeapon::WatchMagazineReturn()
{
	if (!bMagazineInHand || !bIsReloading)
	{
		GetWorld()->GetTimerManager().ClearTimer(MagazineWatchTimer);
		return;
	}

	// Lot 24, cycle 28: from the moment it is taken, once it has been twice that far away (before, from the sound of the
	// magazine going in only)
	const float FromRest = static_cast<float>(FVector::Dist(GetMagazineLocation(), GetMagazineRestLocation()));
	bMagazineWentAway = bMagazineWentAway || FromRest > 2.0f * MagazineReturnDistance;
	const bool bSoundCame = GetReloadProgress() >= ReloadMomentOf(TEXT("MagIn"), 0.6f);

	if (FromRest < MagazineReturnDistance && (bMagazineWentAway || bSoundCame))
	{
		ReturnMagazine();
		return;
	}

	if (!GetWorld()->GetTimerManager().IsTimerActive(MagazineWatchTimer))
	{
		GetWorld()->GetTimerManager().SetTimer(MagazineWatchTimer, this, &AShooterWeapon::WatchMagazineReturn, 0.016f, true);
	}
}

void AShooterWeapon::ReturnMagazine()
{
	GetWorld()->GetTimerManager().ClearTimer(MagazineWatchTimer);

	if (!bMagazineInHand)
	{
		return;
	}

	for (int32 Index = 0; Index < MagazineParts.Num(); ++Index)
	{
		if (UStaticMeshComponent* Magazine = MagazineParts[Index])
		{
			Magazine->AttachToComponent(FirstPersonMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, MagazineSockets[Index]);
			Magazine->SetRelativeTransform(MagazineRest[Index]);
		}
	}

	bMagazineInHand = false;
}

FVector AShooterWeapon::GetMagazineLocation() const
{
	return (!MagazineParts.IsEmpty() && MagazineParts[0]) ? MagazineParts[0]->GetComponentLocation() : FVector::ZeroVector;
}

FVector AShooterWeapon::GetMagazineRestLocation() const
{
	if (MagazineParts.IsEmpty() || !FirstPersonMesh)
	{
		return FVector::ZeroVector;
	}

	return (MagazineRest[0] * FirstPersonMesh->GetSocketTransform(MagazineSockets[0])).GetLocation();
}

void AShooterWeapon::FinishReload()
{
	bIsReloading = false;
	ReturnMagazine();
	UpdateWeaponMeshAnimation();

	// Lot 24: the rounds are already in, one by one
	if (bReloadRoundByRound)
	{
		EndRoundReload(true);
		return;
	}

	// move the ammo from the reserve to the magazine. Ammo only moves here, so a cancelled reload loses nothing
	const int32 MissingBullets = MagazineSize - CurrentBullets;
	const int32 LoadedBullets = bInfiniteReserveAmmo ? MissingBullets : FMath::Min(MissingBullets, ReserveAmmo);

	CurrentBullets += LoadedBullets;

	if (!bInfiniteReserveAmmo)
	{
		ReserveAmmo -= LoadedBullets;
	}

	WeaponOwner->UpdateWeaponHUD(CurrentBullets, MagazineSize);

	ResumeFiring();
}

void AShooterWeapon::CancelReload()
{
	if (!bIsReloading)
	{
		return;
	}

	GetWorld()->GetTimerManager().ClearTimer(ReloadTimer);
	bIsReloading = false;

	// stop the hands, the magazine and the sounds of the interrupted reload
	ClearReloadSounds();
	ReturnMagazine();
	StopInterruptibleSounds();
	UpdateWeaponMeshAnimation();

	if (ReloadAnimation && !ReloadMontage && WeaponOwner)
	{
		WeaponOwner->StopWeaponAnimation(WeaponAnimationSlot);
	}

	// Lot 24: the rounds loaded so far stay in
	if (bReloadRoundByRound)
	{
		EndRoundReload(false);
	}
}

void AShooterWeapon::UpdateWeaponMeshAnimation()
{
	if (!FirstPersonMesh)
	{
		return;
	}

	// only the player's own weapon shows it: the first person mesh is seen by its owner only
	UAnimSequenceBase* Animation = nullptr;
	float Position = 0.0f;

	if (IsFirstPersonView() && !IsHidden())
	{
		if (bIsReloading && ReloadWeaponAnimation)
		{
			// at the reload progress, like the arms: the magazine stays in the left hand
			Animation = ReloadWeaponAnimation;
			Position = GetReloadProgress() * Animation->GetPlayLength();
		}
		else if (bIsCycling && CycleWeaponAnimation)
		{
			Animation = CycleWeaponAnimation;
			Position = GetCycleProgress() * Animation->GetPlayLength();
		}
		else if (FireWeaponAnimation && ShotCount > 0 && GetTimeSinceLastShot() < FireWeaponAnimation->GetPlayLength())
		{
			Animation = FireWeaponAnimation;
			Position = GetTimeSinceLastShot();
		}
	}

	if (Animation)
	{
		const UAnimSingleNodeInstance* SingleNode = FirstPersonMesh->GetSingleNodeInstance();

		if (FirstPersonMesh->GetAnimationMode() != EAnimationMode::AnimationSingleNode || !SingleNode || SingleNode->GetAnimationAsset() != Animation)
		{
			FirstPersonMesh->PlayAnimation(Animation, false);
			FirstPersonMesh->SetPlayRate(0.0f);
		}

		// placed by this actor's tick, before the mesh poses. No notifies: the weapon plays its sounds itself
		FirstPersonMesh->SetPosition(Position, false);
		bWeaponMeshAnimating = true;
		SetActorTickEnabled(true);
	}
	else if (bWeaponMeshAnimating)
	{
		bWeaponMeshAnimating = false;
		// Lot 24: the moving parts may still need the tick
		SetActorTickEnabled(bPartsMoving);

		if (FirstPersonMesh->GetAnimationMode() == EAnimationMode::AnimationSingleNode)
		{
			// back to the default mode of the weapon mesh: no animation, the reference pose (magazine in, slide forward)
			FirstPersonMesh->Stop();
			FirstPersonMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		}
	}
}

void AShooterWeapon::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// the weapon ticks before its meshes: the pose of this frame uses this position
	UpdateWeaponMeshAnimation();

	// Lot 24: the pump, the feed cover, the round in the left hand
	UpdateMovingParts();
}

float AShooterWeapon::GetPartMotionAlpha(const FShooterWeaponPart& Part) const
{
	switch (Part.Motion)
	{
	case EShooterPartMotion::Cycle:
		return bIsCycling ? Part.GetMotionAlpha(GetCycleProgress()) : 0.0f;
	case EShooterPartMotion::Reload:
		return (bIsReloading && !bReloadRoundByRound) ? Part.GetMotionAlpha(GetReloadProgress()) : 0.0f;
	default:
		return 0.0f;
	}
}

void AShooterWeapon::UpdateMovingParts()
{
	bool bAnyMoved = false;

	for (int32 Index = 0; Index < MovingParts.Num(); ++Index)
	{
		UStaticMeshComponent* PartComponent = MovingParts[Index];

		if (!PartComponent || !MovingPartIndices.IsValidIndex(Index) || !AttachedParts.IsValidIndex(MovingPartIndices[Index]))
		{
			continue;
		}

		// the motion in the space of the part, then its place on the weapon
		const FShooterWeaponPart& Part = AttachedParts[MovingPartIndices[Index]];
		const float Alpha = GetPartMotionAlpha(Part);
		bAnyMoved |= Alpha > 0.0f;
		PartComponent->SetRelativeTransform(FTransform(Part.MotionRotation * Alpha, Part.MotionTranslation * Alpha) * Part.Offset);
	}

	// the round in the left hand: seen while the hand brings it, over the hand and along the tube (in the space of the
	// weapon: the axes of the bone of the hand are not those of a hand holding a shell)
	if (RoundInHandMesh)
	{
		USkeletalMeshComponent* ArmsMesh = FirstPersonMesh ? Cast<USkeletalMeshComponent>(FirstPersonMesh->GetAttachParent()) : nullptr;
		const bool bShown = IsRoundInHand() && IsFirstPersonView() && ArmsMesh && ArmsMesh->DoesSocketExist(FName("hand_l"));

		if (bShown)
		{
			const FQuat WeaponRotation = FirstPersonMesh->GetComponentQuat();
			const FVector Hand = ArmsMesh->GetSocketLocation(FName("hand_l"));
			RoundInHandMesh->SetWorldLocationAndRotation(Hand + WeaponRotation.RotateVector(RoundInHand.GetLocation()), WeaponRotation * RoundInHand.GetRotation());
		}

		if (RoundInHandMesh->IsVisible() != bShown)
		{
			RoundInHandMesh->SetVisibility(bShown);
		}
	}

	// the tick goes on while a cycle or a reload moves something
	bPartsMoving = bAnyMoved || bIsCycling || (bIsReloading && (bReloadRoundByRound || !MovingParts.IsEmpty()));

	if (!bPartsMoving && !bWeaponMeshAnimating)
	{
		SetActorTickEnabled(false);
	}
}

FVector AShooterWeapon::GetSupportHandOffset() const
{
	FVector Offset = SupportHandOffset;

	// the hand on the pump goes back and forth with it
	for (const int32 PartIndex : MovingPartIndices)
	{
		if (AttachedParts.IsValidIndex(PartIndex) && AttachedParts[PartIndex].bCarriesSupportHand)
		{
			const FShooterWeaponPart& Part = AttachedParts[PartIndex];
			Offset += Part.Offset.TransformVectorNoScale(Part.MotionTranslation) * GetPartMotionAlpha(Part);
			break;
		}
	}

	if (bIsReloading && bReloadRoundByRound)
	{
		Offset += GetRoundReloadHandOffset();
	}

	return Offset;
}

FVector AShooterWeapon::GetRoundReloadHandOffset() const
{
	const UWorld* World = GetWorld();

	if (!World || !bIsReloading || !bReloadRoundByRound)
	{
		return FVector::ZeroVector;
	}

	const float Time = static_cast<float>(World->GetTimeSeconds() - ReloadStartTime);
	const float RoundsEnd = RoundReloadStart + RoundsLoaded * RoundReloadTime + (RoundsLoaded < RoundsToLoad ? RoundReloadTime : 0.0f);
	auto Ease = [](float Alpha) { return FMath::SmoothStep(0.0f, 1.0f, Alpha); };

	// from the forend to the loading port, and back at the end
	if (Time < RoundReloadStart)
	{
		return RoundPortHand * Ease(Time / FMath::Max(RoundReloadStart, 0.01f));
	}

	if (RoundsLoaded >= RoundsToLoad && Time >= RoundReloadStart + RoundsToLoad * RoundReloadTime)
	{
		const float Back = (Time - (RoundReloadStart + RoundsToLoad * RoundReloadTime)) / FMath::Max(RoundReloadEnd, 0.01f);
		return RoundPortHand * (1.0f - Ease(Back));
	}

	// each round: down to the pouch, a moment there, up with the round, pushed in, back to the port
	const float Phase = FMath::Fmod(FMath::Min(Time, RoundsEnd) - RoundReloadStart, RoundReloadTime) / RoundReloadTime;
	const FVector Pushed = RoundPortHand + RoundPushHand;

	if (Phase < 0.3f)
	{
		return FMath::Lerp(RoundPortHand, RoundPouchHand, Ease(Phase / 0.3f));
	}
	if (Phase < 0.42f)
	{
		return RoundPouchHand;
	}
	if (Phase < 0.75f)
	{
		return FMath::Lerp(RoundPouchHand, RoundPortHand, Ease((Phase - 0.42f) / 0.33f));
	}
	if (Phase < 0.88f)
	{
		return FMath::Lerp(RoundPortHand, Pushed, Ease((Phase - 0.75f) / 0.13f));
	}

	return FMath::Lerp(Pushed, RoundPortHand, Ease((Phase - 0.88f) / 0.12f));
}

bool AShooterWeapon::IsRoundInHand() const
{
	const UWorld* World = GetWorld();

	if (!World || !bIsReloading || !bReloadRoundByRound || RoundsLoaded >= RoundsToLoad)
	{
		return false;
	}

	const float Time = static_cast<float>(World->GetTimeSeconds() - ReloadStartTime) - RoundReloadStart;

	if (Time < 0.0f)
	{
		return false;
	}

	const float Phase = FMath::Fmod(Time, RoundReloadTime) / RoundReloadTime;
	return Phase >= 0.36f && Phase < 0.86f;
}

bool AShooterWeapon::IsRoundReloadEnding() const
{
	const UWorld* World = GetWorld();

	if (!World || !bIsReloading || !bReloadRoundByRound)
	{
		return false;
	}

	// the same moment the hand starts back to the forend (GetRoundReloadHandOffset)
	const float Time = static_cast<float>(World->GetTimeSeconds() - ReloadStartTime);
	return RoundsLoaded >= RoundsToLoad && Time >= RoundReloadStart + RoundsToLoad * RoundReloadTime;
}

float AShooterWeapon::GetArmsReloadProgress() const
{
	const float Progress = GetReloadProgress();
	const float From = ReloadAnimationWindow.X;
	const float To = ReloadAnimationWindow.Y;
	return (To > From) ? FMath::Clamp((Progress - From) / (To - From), 0.0f, 1.0f) : Progress;
}

float AShooterWeapon::GetMovingPartAlpha() const
{
	return (!MovingPartIndices.IsEmpty() && AttachedParts.IsValidIndex(MovingPartIndices[0])) ? GetPartMotionAlpha(AttachedParts[MovingPartIndices[0]]) : 0.0f;
}

TArray<FVector> AShooterWeapon::GetMovingPartPlaces() const
{
	TArray<FVector> Places;

	for (int32 Index = 0; Index < MovingParts.Num(); ++Index)
	{
		if (MovingParts[Index] && FirstPersonMesh && MovingParts[Index]->GetAttachParent() == FirstPersonMesh)
		{
			Places.Add(FirstPersonMesh->GetComponentTransform().InverseTransformPosition(MovingParts[Index]->GetComponentLocation()));
		}
	}

	return Places;
}

TArray<float> AShooterWeapon::GetMovingPartAlphas() const
{
	TArray<float> Alphas;

	for (int32 Index = 0; Index < MovingParts.Num(); ++Index)
	{
		if (MovingParts[Index] && FirstPersonMesh && MovingParts[Index]->GetAttachParent() == FirstPersonMesh && AttachedParts.IsValidIndex(MovingPartIndices[Index]))
		{
			Alphas.Add(GetPartMotionAlpha(AttachedParts[MovingPartIndices[Index]]));
		}
	}

	return Alphas;
}

FVector AShooterWeapon::GetMovingPartLocation() const
{
	return (!MovingParts.IsEmpty() && MovingParts[0]) ? MovingParts[0]->GetComponentLocation() : FVector::ZeroVector;
}

void AShooterWeapon::PlayReloadSound(int32 SoundIndex)
{
	if (ReloadSounds.IsValidIndex(SoundIndex))
	{
		PlayTimedSound(ReloadSounds[SoundIndex]);
	}
}

void AShooterWeapon::ClearReloadSounds()
{
	if (UWorld* World = GetWorld())
	{
		for (FTimerHandle& SoundTimer : ReloadSoundTimers)
		{
			World->GetTimerManager().ClearTimer(SoundTimer);
		}
	}

	ReloadSoundTimers.Reset();
}

void AShooterWeapon::PlayFoleySound(USoundBase* Sound, float Volume) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, GetActorLocation(), Volume, FMath::FRandRange(0.97f, 1.03f), 0.0f, FoleySoundAttenuation);
	}
}

void AShooterWeapon::PlayDryFire()
{
	PlayFoleySound(EmptySound);

	if (DryFireAnimation && WeaponOwner)
	{
		WeaponOwner->PlayWeaponAnimation(DryFireAnimation, WeaponAnimationSlot, 1.0f);
	}
}

void AShooterWeapon::ApplyAttachments(bool bGrip, bool bSuppressor, bool bSight)
{
	// each attachment is mounted once: the values are those of the Blueprint of the weapon, changed for this weapon only.
	// Lot 24: the grip does not go on a weapon whose left hand works a pump
	if (bGrip && !bHasGrip && bAcceptsGrip)
	{
		bHasGrip = true;
		RecoilVertical *= 0.78f;
		RecoilHorizontal *= 0.78f;
		FeelSettings.KickPitch *= 0.82f;
		FeelSettings.KickBack *= 0.9f;

		// Lot 22: the grip itself, under the handguard
		if (!GripMesh && FirstPersonMesh && bHasAttachmentMounts)
		{
			GripMesh = AddAttachmentMesh(FirstPersonMesh, TEXT("/Game/Weapons/Shared/Attachments/SM_SF_Att_Grip.SM_SF_Att_Grip"), NAME_None, GripMount, true);
		}
	}

	if (bSuppressor && !bHasSuppressor)
	{
		bHasSuppressor = true;
		FireSoundVolume *= 0.42f;
		TailVolume *= 0.35f;
		TailVolumeOthers *= 0.35f;
		ShotLoudness *= 0.35f;
		ShotNoiseRange *= 0.4f;
		MaxRange *= 0.85f;

		if (MuzzleFlash)
		{
			MuzzleFlash->ScaleFlash(0.4f, 0.0f);
		}

		// the suppressor itself, on the muzzle and along the barrel (the muzzle socket looks along it)
		if (!SuppressorMesh && FirstPersonMesh)
		{
			SuppressorMesh = AddAttachmentMesh(FirstPersonMesh, TEXT("/Game/Weapons/Shared/Attachments/SM_SF_Att_Suppressor.SM_SF_Att_Suppressor"), MuzzleSocketName, SuppressorMount, true);
		}
	}

	if (bSight && !bHasSight && !HasOwnSight())
	{
		bHasSight = true;
		AimingSpreadMultiplier *= 0.6f;
		FeelSettings.AimTransitionTime = (FeelSettings.AimTransitionTime > 0.0f ? FeelSettings.AimTransitionTime : 0.22f) * 0.82f;

		// 0 keeps the aim field of view of the character (65 degrees): the sight narrows it
		AimFieldOfView = (AimFieldOfView > 0.0f ? AimFieldOfView : 65.0f) * 0.86f;

		// Lot 22: the sight itself, on the top of the weapon, and the eye behind its window: the sight line of the weapon
		// becomes the axis of the sight, over the iron sights
		if (!SightMesh && FirstPersonMesh && bHasAttachmentMounts)
		{
			SightMesh = AddAttachmentMesh(FirstPersonMesh, TEXT("/Game/Weapons/Shared/Attachments/SM_SF_Att_RedDot.SM_SF_Att_RedDot"), NAME_None, SightMount, true);

			if (SightMesh)
			{
				// folding iron sights are put away: they would stand in the window of the sight
				for (UStaticMeshComponent* Folding : FoldingSightParts)
				{
					if (Folding)
					{
						Folding->SetVisibility(false);
					}
				}

				FeelSettings.bAlignSightsWhenAiming = true;
				FeelSettings.SightRear = SightMount.TransformPosition(FVector(1.5f, 0.0f, SightLensHeight));
				FeelSettings.SightFront = SightMount.TransformPosition(FVector(21.5f, 0.0f, SightLensHeight));
				FeelSettings.AimEyeDistance = FMath::Clamp(FeelSettings.AimEyeDistance, 14.0f, 22.0f);
			}
		}
	}
}

UStaticMeshComponent* AShooterWeapon::AddAttachmentMesh(USkeletalMeshComponent* Parent, const TCHAR* MeshPath, FName Socket, const FTransform& Place, bool bFirstPerson)
{
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath, nullptr, LOAD_NoWarn | LOAD_Quiet);

	if (!Mesh || !Parent)
	{
		return nullptr;
	}

	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetStaticMesh(Mesh);
	Part->SetCollisionProfileName(FName("NoCollision"));
	Part->SetCastShadow(false);
	Part->bReceivesDecals = false;

	if (bFirstPerson)
	{
		Part->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
		Part->SetOnlyOwnerSee(true);
		Part->SetLightingChannels(true, true, false);
	}

	// a place given in the space of the mesh goes on its first bone, so that the part follows the weapon when its
	// animations move it (the reload of the rifle swings the whole weapon by that bone)
	FName AttachName = Socket;
	FTransform Relative = Place;

	if (Socket.IsNone() && Parent->GetNumBones() > 0)
	{
		AttachName = Parent->GetBoneName(0);
		Relative = Place.GetRelativeTransform(Parent->GetSocketTransform(AttachName, RTS_Component));
	}

	Part->SetupAttachment(Parent, AttachName);
	Part->RegisterComponent();
	Part->AttachToComponent(Parent, FAttachmentTransformRules::SnapToTargetNotIncludingScale, AttachName);
	Part->SetRelativeTransform(Relative);
	return Part;
}

FString AShooterWeapon::DescribeAttachmentMeshes() const
{
	FString Out;
	Out += GripMesh ? TEXT("grip ") : TEXT("");
	Out += SuppressorMesh ? TEXT("suppressor ") : TEXT("");
	Out += SightMesh ? TEXT("sight ") : TEXT("");
	return Out.TrimEnd();
}

FString AShooterWeapon::DescribeHandling() const
{
	return FString::Printf(TEXT("grip=%d suppressor=%d sight=%d recoil_v=%.3f recoil_h=%.3f fire_volume=%.3f loudness=%.3f noise_range=%.0f max_range=%.0f aim_spread=%.3f aim_fov=%.1f aim_time=%.3f"),
		bHasGrip ? 1 : 0, bHasSuppressor ? 1 : 0, bHasSight ? 1 : 0, RecoilVertical, RecoilHorizontal, FireSoundVolume, ShotLoudness, ShotNoiseRange, MaxRange, AimingSpreadMultiplier,
		AimFieldOfView, FeelSettings.AimTransitionTime);
}

bool AShooterWeapon::IsFirstPersonView() const
{
	return PawnOwner && PawnOwner->IsLocallyControlled() && PawnOwner->IsPlayerControlled();
}

void AShooterWeapon::PlayShotEffects()
{
	// the viewer sees the first person mesh if this is the local player's weapon, the third person one otherwise.
	// Decided on the first shot: a respawned pawn begins play before being possessed
	const bool bFirstPerson = IsFirstPersonView();
	USkeletalMeshComponent* VisibleMesh = bFirstPerson ? FirstPersonMesh : ThirdPersonMesh;

	if (MuzzleFlash)
	{
		if (!MuzzleFlash->IsAttachedToMuzzle())
		{
			MuzzleFlash->AttachToMuzzle(VisibleMesh, MuzzleSocketName, bFirstPerson);
		}

		MuzzleFlash->Flash();
	}

	if (bFirstPerson)
	{
		SpawnMuzzleSmoke();
	}

	// spent casing out of the ejection port. A bolt action ejects it during the cycle
	if (!bManualCycle)
	{
		EjectShell();
	}
}

bool AShooterWeapon::IsShooterUnderRoof() const
{
	if (!PawnOwner || !GetWorld())
	{
		return false;
	}

	// one line from the eyes straight up: a roof, a floor above or a walkway
	const FVector Eyes = PawnOwner->GetPawnViewLocation();

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterShotRoof), false, PawnOwner);
	Params.AddIgnoredActor(this);

	FHitResult Hit;
	return GetWorld()->LineTraceSingleByChannel(Hit, Eyes, Eyes + FVector(0.0f, 0.0f, IndoorCeilingHeight), ECC_Visibility, Params);
}

void AShooterWeapon::PlayShotTail(const FVector& Location)
{
	bLastShotIndoors = IsShooterUnderRoof();

	const bool bOwnShot = IsFirstPersonView();
	const float Volume = bOwnShot ? TailVolume : TailVolumeOthers;

	if (Volume <= 0.0f)
	{
		return;
	}

	USoundBase* Tail = bLastShotIndoors ? LoadedTailIndoor.Get() : LoadedTailOutdoor.Get();

	if (!Tail)
	{
		return;
	}

	// the tail of the previous shot gives way: in a burst only the last one rings out
	if (UAudioComponent* Previous = TailComponent.Get())
	{
		Previous->FadeOut(0.08f, 0.0f);
	}

	const float Pitch = FMath::FRandRange(0.97f, 1.03f);

	// the holder hears it all around; the others hear it from the muzzle, fading with the distance set on the sound itself
	TailComponent = bOwnShot
		? UGameplayStatics::SpawnSound2D(this, Tail, Volume, Pitch)
		: UGameplayStatics::SpawnSoundAtLocation(this, Tail, Location, FRotator::ZeroRotator, Volume, Pitch);
}

void AShooterWeapon::SpawnMuzzleSmoke()
{
	if (MuzzleSmokeColor.A <= 0.0f || MuzzleSmokeSize <= 0.0f || !FirstPersonMesh || IsHidden() || !GetWorld())
	{
		return;
	}

	// a little ahead of the muzzle, facing the camera, drawn with the first person weapon
	const FTransform Muzzle = FirstPersonMesh->GetSocketTransform(MuzzleSocketName);
	const FVector Location = Muzzle.GetLocation() + Muzzle.GetUnitAxis(EAxis::X) * (MuzzleSmokeSize * 1.5f);
	FVector ToCamera = -Muzzle.GetUnitAxis(EAxis::X);

	if (const APlayerCameraManager* CameraManager = UGameplayStatics::GetPlayerCameraManager(this, 0))
	{
		ToCamera = (CameraManager->GetCameraLocation() - Location).GetSafeNormal(UE_SMALL_NUMBER, ToCamera);
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnParams.Owner = GetOwner();

	if (AShooterImpactFX* Smoke = GetWorld()->SpawnActor<AShooterImpactFX>(AShooterImpactFX::StaticClass(), Location, FRotationMatrix::MakeFromZ(ToCamera).Rotator(), SpawnParams))
	{
		Smoke->SetFirstPerson();
		Smoke->StartPuff(MuzzleSmokeColor, MuzzleSmokeSize, 3.0f, 0.5f);

		// Lot 23: the wisp leaves the muzzle forward, slows at once, and rises
		if (IsValid(Smoke))
		{
			Smoke->SetMotion(Muzzle.GetUnitAxis(EAxis::X) * 120.0f, 8.0f, FVector(0.0, 0.0, 22.0));
		}
	}
}

UMaterialInterface* AShooterWeapon::GetHiddenMeshMaterial()
{
	return LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/Shared/Materials/M_SF_Hidden.M_SF_Hidden"), nullptr, LOAD_NoWarn | LOAD_Quiet);
}

void AShooterWeapon::CreateAttachedParts()
{
	for (int32 PartIndex = 0; PartIndex < AttachedParts.Num(); ++PartIndex)
	{
		const FShooterWeaponPart& Part = AttachedParts[PartIndex];

		if (!Part.Mesh)
		{
			continue;
		}

		// one part per mesh: the first person one seen by the holder only, the third person one by everyone else
		for (USkeletalMeshComponent* WeaponMesh : TArray<USkeletalMeshComponent*>{ FirstPersonMesh, ThirdPersonMesh })
		{
			if (!WeaponMesh)
			{
				continue;
			}

			const bool bFirstPerson = WeaponMesh == FirstPersonMesh;
			UStaticMeshComponent* PartComponent = NewObject<UStaticMeshComponent>(this);
			PartComponent->SetStaticMesh(Part.Mesh);
			PartComponent->SetCollisionProfileName(FName("NoCollision"));
			PartComponent->SetFirstPersonPrimitiveType(bFirstPerson ? EFirstPersonPrimitiveType::FirstPerson : EFirstPersonPrimitiveType::WorldSpaceRepresentation);
			PartComponent->SetOnlyOwnerSee(WeaponMesh->bOnlyOwnerSee);
			PartComponent->SetOwnerNoSee(WeaponMesh->bOwnerNoSee);
			PartComponent->SetCastShadow(WeaponMesh->CastShadow);
			PartComponent->SetLightingChannels(true, bFirstPerson, false);
			PartComponent->bReceivesDecals = false;
			PartComponent->SetupAttachment(WeaponMesh, Part.Socket);
			PartComponent->SetRelativeTransform(Part.Offset);
			PartComponent->RegisterComponent();

			if (Part.bHideWithSight && bFirstPerson)
			{
				FoldingSightParts.Add(PartComponent);
			}

			if (Part.bMagazine && bFirstPerson)
			{
				MagazineParts.Add(PartComponent);
				MagazineRest.Add(Part.Offset);
				MagazineSockets.Add(Part.Socket);
			}

			// Lot 24: the pump and the feed cover move on both meshes (the first person one first)
			if (Part.Motion != EShooterPartMotion::None)
			{
				MovingParts.Add(PartComponent);
				MovingPartIndices.Add(PartIndex);
			}
		}
	}

	// Lot 24: the round the left hand brings during a round by round reload (first person only, on the arms at the reload)
	if (bReloadRoundByRound && RoundMesh && FirstPersonMesh)
	{
		RoundInHandMesh = NewObject<UStaticMeshComponent>(this);
		RoundInHandMesh->SetStaticMesh(RoundMesh);
		RoundInHandMesh->SetCollisionProfileName(FName("NoCollision"));
		RoundInHandMesh->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::FirstPerson);
		RoundInHandMesh->SetOnlyOwnerSee(true);
		RoundInHandMesh->SetCastShadow(false);
		RoundInHandMesh->SetLightingChannels(true, true, false);
		RoundInHandMesh->bReceivesDecals = false;
		RoundInHandMesh->SetupAttachment(FirstPersonMesh);
		RoundInHandMesh->SetVisibility(false);
		RoundInHandMesh->RegisterComponent();
	}
}

void AShooterWeapon::EjectShell()
{
	const bool bFirstPerson = IsFirstPersonView();
	USkeletalMeshComponent* VisibleMesh = bFirstPerson ? FirstPersonMesh : ThirdPersonMesh;

	if (ShellCasingClass && (bFirstPerson || bEjectShellsForBots) && VisibleMesh && !IsHidden())
	{
		const FTransform Muzzle = VisibleMesh->GetSocketTransform(MuzzleSocketName);
		const FVector EjectLocation = VisibleMesh->DoesSocketExist(ShellEjectSocketName) ? VisibleMesh->GetSocketLocation(ShellEjectSocketName) : Muzzle.TransformPosition(ShellEjectOffset);
		const FVector OwnerVelocity = PawnOwner ? PawnOwner->GetVelocity() : FVector::ZeroVector;
		FVector LocalEjectVelocity = ShellEjectVelocity * FMath::FRandRange(0.85f, 1.15f);

		// Lot 24: aimed down the sights, the port is just under the eye: a casing thrown up crossed the sight picture (the
		// shell of the shotgun passed as an orange blob of 200 px in the films of the demo). It leaves to the right and down
		if (bFirstPerson && bIsAiming)
		{
			LocalEjectVelocity.Y *= 1.3f;
			LocalEjectVelocity.Z = -FMath::Abs(LocalEjectVelocity.Z) - 40.0f;
		}

		const FVector EjectVelocity = Muzzle.TransformVectorNoScale(LocalEjectVelocity) + OwnerVelocity;

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		SpawnParams.Owner = GetOwner();

		if (AShooterShellCasing* Casing = GetWorld()->SpawnActor<AShooterShellCasing>(ShellCasingClass, EjectLocation, Muzzle.Rotator(), SpawnParams))
		{
			if (ShellCasingMesh)
			{
				Casing->SetCasingMesh(ShellCasingMesh, ShellCasingDiameter);
			}

			Casing->Launch(EjectVelocity, bFirstPerson, ShellLifeTime);
		}
	}
}

void AShooterWeapon::FinishEquip()
{
	bIsEquipping = false;

	// bolt action put away before its cycle: the round is chambered first
	if (bNeedsCycle)
	{
		StartCycle();
		return;
	}

	// switched to an empty weapon: reload it right away
	if (CurrentBullets <= 0 && bAutoReloadWhenEmpty && StartReload())
	{
		return;
	}

	ResumeFiring();
}

void AShooterWeapon::ResumeFiring()
{
	if (!bIsFiring || !CanFire())
	{
		return;
	}

	if (bFullAuto)
	{
		Fire();

	} else {

		// semi auto: same path as the end of a refire cooldown
		WeaponOwner->OnSemiWeaponRefire();
	}
}

void AShooterWeapon::RefillAmmo()
{
	ReserveAmmo = MagazineSize * ReserveMagazines;
}

bool AShooterWeapon::TakeDroppedAmmo(bool bSound)
{
	const int32 FullReserve = MagazineSize * ReserveMagazines;

	if (bInfiniteReserveAmmo || ReserveAmmo >= FullReserve)
	{
		return false;
	}

	ReserveAmmo = FullReserve;

	if (bSound)
	{
		PlayFoleySound(EquipSound.Get(), 0.7f);
	}

	return true;
}

void AShooterWeapon::SetAiming(bool bNewAiming)
{
	// scope brought to the eye or lowered. Not on a weapon put away, nor for the bots
	if (bNewAiming != bIsAiming && !IsHidden() && IsFirstPersonView())
	{
		PlayFoleySound(bNewAiming ? AimStartSound.Get() : AimStopSound.Get());
	}

	bIsAiming = bNewAiming;
}

void AShooterWeapon::StartHolster()
{
	if (bIsHolstering)
	{
		return;
	}

	// nothing else happens while the weapon goes down. No ammo is lost: a reload only moves it when complete
	StopFiring();
	CancelReload();
	InterruptCycle();

	GetWorld()->GetTimerManager().ClearTimer(EquipTimer);
	bIsEquipping = false;

	bIsHolstering = true;
	HolsterStartTime = GetWorld()->GetTimeSeconds();

	PlayFoleySound(HolsterSound, 0.8f);
}

bool AShooterWeapon::ChangeAimZoom(int32 Direction)
{
	if (AimZoomFieldsOfView.Num() < 2 || Direction == 0)
	{
		return false;
	}

	// no wrapping: the wheel stops at the widest and at the narrowest zoom
	const int32 NewLevel = FMath::Clamp(AimZoomLevel + (Direction > 0 ? 1 : -1), 0, AimZoomFieldsOfView.Num() - 1);

	if (NewLevel == AimZoomLevel)
	{
		return false;
	}

	AimZoomLevel = NewLevel;
	return true;
}

float AShooterWeapon::GetAimFieldOfView() const
{
	// the eye leaves the scope to work the bolt or change the magazine
	if (AimFieldOfViewWhileBusy > 0.0f && (bIsReloading || bIsCycling))
	{
		return AimFieldOfViewWhileBusy;
	}

	if (AimZoomFieldsOfView.IsValidIndex(AimZoomLevel) && AimZoomFieldsOfView[AimZoomLevel] > 0.0f)
	{
		return AimZoomFieldsOfView[AimZoomLevel];
	}

	return AimFieldOfView;
}

void AShooterWeapon::StartCycle()
{
	// put away meanwhile: it starts again when the weapon is back up
	if (!bNeedsCycle || bIsCycling || IsHidden())
	{
		return;
	}

	bIsCycling = true;
	CycleStartTime = GetWorld()->GetTimeSeconds();

	FTimerManager& TimerManager = GetWorld()->GetTimerManager();
	TimerManager.SetTimer(CycleTimer, this, &AShooterWeapon::FinishCycle, CycleTime, false);

	// bolt sounds and the spent casing, at their moment of the cycle
	for (FTimerHandle& EventTimer : CycleEventTimers)
	{
		TimerManager.ClearTimer(EventTimer);
	}

	CycleEventTimers.Reset();

	for (int32 SoundIndex = 0; SoundIndex < CycleSounds.Num(); ++SoundIndex)
	{
		const float Delay = CycleSounds[SoundIndex].TimeRatio * CycleTime;

		if (Delay <= 0.0f)
		{
			PlayCycleSound(SoundIndex);
			continue;
		}

		TimerManager.SetTimer(CycleEventTimers.AddDefaulted_GetRef(), FTimerDelegate::CreateUObject(this, &AShooterWeapon::PlayCycleSound, SoundIndex), Delay, false);
	}

	// Lot 24: the pump that chambers the first round of a loaded empty shotgun throws nothing out
	if (!bCycleWithoutCasing)
	{
		TimerManager.SetTimer(CycleEventTimers.AddDefaulted_GetRef(), this, &AShooterWeapon::EjectShell, FMath::Max(CycleShellEjectRatio * CycleTime, UE_KINDA_SMALL_NUMBER), false);
	}

	UpdateWeaponMeshAnimation();

	// Lot 24: the parts moved by the cycle (the pump)
	if (!MovingParts.IsEmpty())
	{
		bPartsMoving = true;
		SetActorTickEnabled(true);
	}
}

void AShooterWeapon::PlayCycleSound(int32 SoundIndex)
{
	if (CycleSounds.IsValidIndex(SoundIndex))
	{
		PlayTimedSound(CycleSounds[SoundIndex]);
	}
}

void AShooterWeapon::FinishCycle()
{
	bIsCycling = false;
	bNeedsCycle = false;
	bCycleWithoutCasing = false;
	UpdateWeaponMeshAnimation();

	// last round fired: the reload follows
	if (CurrentBullets <= 0 && bAutoReloadWhenEmpty && StartReload())
	{
		return;
	}

	ResumeFiring();
}

void AShooterWeapon::InterruptCycle()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(CycleTimer);

		for (FTimerHandle& EventTimer : CycleEventTimers)
		{
			World->GetTimerManager().ClearTimer(EventTimer);
		}
	}

	CycleEventTimers.Reset();

	// bNeedsCycle stays: the whole cycle plays again once the weapon is back up
	if (bIsCycling)
	{
		bIsCycling = false;
		StopInterruptibleSounds();
	}

	UpdateWeaponMeshAnimation();
}

void AShooterWeapon::PlayTimedSound(const FShooterTimedSound& TimedSound)
{
	if (!TimedSound.Sound)
	{
		return;
	}

	if (!TimedSound.bStopWhenInterrupted)
	{
		PlayFoleySound(TimedSound.Sound, TimedSound.Volume);
		return;
	}

	// kept, so an interrupted action cuts it
	InterruptibleSounds.RemoveAll([](const TWeakObjectPtr<UAudioComponent>& Sound) { return !Sound.IsValid() || !Sound->IsPlaying(); });

	if (UAudioComponent* Audio = UGameplayStatics::SpawnSoundAttached(TimedSound.Sound, GetRootComponent(), NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, TimedSound.Volume, FMath::FRandRange(0.97f, 1.03f), 0.0f, FoleySoundAttenuation))
	{
		InterruptibleSounds.Add(Audio);
	}
}

void AShooterWeapon::StopInterruptibleSounds()
{
	for (const TWeakObjectPtr<UAudioComponent>& Sound : InterruptibleSounds)
	{
		if (Sound.IsValid())
		{
			Sound->FadeOut(0.08f, 0.0f);
		}
	}

	InterruptibleSounds.Reset();
}

float AShooterWeapon::GetHolsterProgress() const
{
	if (!bIsHolstering || HolsterTime <= 0.0f)
	{
		return 0.0f;
	}

	return FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - HolsterStartTime) / HolsterTime, 0.0f, 1.0f);
}

float AShooterWeapon::GetEquipProgress() const
{
	if (!bIsEquipping || EquipTime <= 0.0f)
	{
		return 1.0f;
	}

	return FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - EquipStartTime) / EquipTime, 0.0f, 1.0f);
}

float AShooterWeapon::GetCycleProgress() const
{
	if (!bIsCycling || CycleTime <= 0.0f)
	{
		return 0.0f;
	}

	return FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - CycleStartTime) / CycleTime, 0.0f, 1.0f);
}

float AShooterWeapon::GetTimeSinceLastShot() const
{
	return static_cast<float>(GetWorld()->GetTimeSeconds() - TimeOfLastShot);
}

float AShooterWeapon::GetShotSpread() const
{
	// the spread added by the shots goes back down after a short delay
	const float TimeSinceRecoveryStart = static_cast<float>(GetWorld()->GetTimeSeconds() - TimeOfLastShot) - SpreadRecoveryDelay;

	if (TimeSinceRecoveryStart <= 0.0f)
	{
		return ShotSpreadAtLastShot;
	}

	return FMath::Max(0.0f, ShotSpreadAtLastShot - SpreadRecoveryRate * TimeSinceRecoveryStart);
}

float AShooterWeapon::GetCurrentSpread() const
{
	float Multiplier = 1.0f;

	if (PawnOwner)
	{
		const ACharacter* CharacterOwner = Cast<ACharacter>(PawnOwner);
		const UCharacterMovementComponent* Movement = CharacterOwner ? CharacterOwner->GetCharacterMovement() : nullptr;

		if (Movement && Movement->IsFalling())
		{
			// jumping or falling
			Multiplier = AirSpreadMultiplier;

		} else {

			// grows with the horizontal speed
			const float SpeedRatio = FMath::Clamp(static_cast<float>(PawnOwner->GetVelocity().Size2D()) / FullSpreadMovementSpeed, 0.0f, 1.0f);
			Multiplier = FMath::Lerp(1.0f, MovingSpreadMultiplier, SpeedRatio);
		}
	}

	if (bIsAiming)
	{
		Multiplier *= AimingSpreadMultiplier;
	}

	return FMath::Min((BaseSpread + GetShotSpread()) * Multiplier, MaxSpread);
}

float AShooterWeapon::GetReloadProgress() const
{
	if (!bIsReloading || ActiveReloadTime <= 0.0f)
	{
		return 0.0f;
	}

	return FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - ReloadStartTime) / ActiveReloadTime, 0.0f, 1.0f);
}

FText AShooterWeapon::GetWeaponName() const
{
	if (!WeaponName.IsEmpty())
	{
		return WeaponName;
	}

	// derive a name from the class: BP_ShooterWeapon_Rifle_C gives RIFLE
	FString ClassName = GetClass()->GetName();
	ClassName.RemoveFromEnd(TEXT("_C"));

	int32 SeparatorIndex = INDEX_NONE;

	if (ClassName.FindLastChar(TEXT('_'), SeparatorIndex))
	{
		ClassName.RightChopInline(SeparatorIndex + 1);
	}

	return FText::FromString(ClassName.ToUpper());
}

const TSubclassOf<UAnimInstance>& AShooterWeapon::GetFirstPersonAnimInstanceClass() const
{
	return FirstPersonAnimInstanceClass;
}

const TSubclassOf<UAnimInstance>& AShooterWeapon::GetThirdPersonAnimInstanceClass() const
{
	return ThirdPersonAnimInstanceClass;
}

float AShooterWeapon::GetRoundsPerMinute() const
{
	const float Interval = bManualCycle ? FMath::Max(RefireRate, CycleDelay + CycleTime) : RefireRate;
	return Interval > KINDA_SMALL_NUMBER ? 60.0f / Interval : 0.0f;
}

FShooterShotDamage AShooterWeapon::GetClassShotDamage(const UClass* WeaponClass, float* OutProjectileSpeed)
{
	FShooterShotDamage Result;
	float Speed = 0.0f;

	if (const FShooterWeaponBalance* Balance = UShooterBalanceData::Get()->FindWeapon(WeaponClass))
	{
		Result = Balance->Damage;
		Speed = Balance->ProjectileSpeed;
	}
	else if (const AShooterWeapon* Defaults = WeaponClass ? WeaponClass->GetDefaultObject<AShooterWeapon>() : nullptr)
	{
		Result.Body = Defaults->Damage;
		Result.Head = Defaults->Damage * 1.6f;
		Result.Limb = Defaults->Damage * 0.85f;
	}

	if (OutProjectileSpeed)
	{
		*OutProjectileSpeed = Speed;
	}

	return Result;
}
