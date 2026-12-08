// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Chaos/ChaosEngineInterface.h"
#include "ShooterWeaponTypes.h"
#include "ShooterMatchTypes.h"
#include "ShooterProjectile.generated.h"

class USphereComponent;
class UProjectileMovementComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;
class ACharacter;
class UPrimitiveComponent;
class USoundAttenuation;

/**
 *  Projectile of the Strike Force weapons.
 *
 *  Lot 16, bullets (non explosive projectiles):
 *  - a visible bullet (the 9 mm FBX model, /Game/Weapons/Shared/Projectile) and an optional light tracer;
 *  - the collision sphere only stops on the world (walls, props), swept every move so a fast bullet never goes through a mesh;
 *  - characters are hit on their physics asset bodies (head, torso, limbs), not on their capsule: every frame the segment
 *    travelled by the bullet is traced against the skeletal meshes of the characters near it. The bone gives the hit zone,
 *    the weapon gives the damage of that zone;
 *  - damage is only applied with authority (server, or standalone game): a client copy would only show the bullet and its
 *    impacts. The weapon spawns the projectile on the authority; the projectile never invents damage on its own;
 *  - bullets come from a pool (UShooterProjectilePool) and go back to it after an impact or at the end of their range.
 *  Explosive projectiles (grenades) keep their original behavior: spawned, destroyed, radial damage
 */
UCLASS(abstract)
class STRIKEFORCE_API AShooterProjectile : public AActor
{
	GENERATED_BODY()

	/** Provides collision detection for the projectile */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	USphereComponent* CollisionComponent;

	/** Handles movement for the projectile */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UProjectileMovementComponent* ProjectileMovement;

	/** Lot 16: the visible bullet */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UStaticMeshComponent* BulletMesh;

	/** Lot 16: light streak behind the bullet */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UStaticMeshComponent* TracerMesh;

protected:

	/** Loudness of the AI perception noise done by this projectile on hit */
	UPROPERTY(EditAnywhere, Category="Projectile|Noise", meta = (ClampMin = 0, ClampMax = 100))
	float NoiseLoudness = 3.0f;

	/** Range of the AI perception noise done by this projectile on hit */
	UPROPERTY(EditAnywhere, Category="Projectile|Noise", meta = (ClampMin = 0, ClampMax = 100000, Units = "cm"))
	float NoiseRange = 3000.0f;

	/** Tag of the AI perception noise done by this projectile on hit */
	UPROPERTY(EditAnywhere, Category="Noise")
	FName NoiseTag = FName("Projectile");

	/** Physics force to apply on hit */
	UPROPERTY(EditAnywhere, Category="Projectile|Hit", meta = (ClampMin = 0, ClampMax = 50000))
	float PhysicsForce = 100.0f;

	/** Damage to apply on hit (explosion, or a bullet fired without a weapon) */
	UPROPERTY(EditAnywhere, Category="Projectile|Hit", meta = (ClampMin = 0, ClampMax = 100))
	float HitDamage = 25.0f;

	/** Type of damage to apply. Can be used to represent specific types of damage such as fire, explosion, etc. */
	UPROPERTY(EditAnywhere, Category="Projectile|Hit")
	TSubclassOf<UDamageType> HitDamageType;

	/** If true, the projectile can damage the character that shot it */
	UPROPERTY(EditAnywhere, Category="Projectile|Hit")
	bool bDamageOwner = false;

	/** If true, the projectile will explode and apply radial damage to all actors in range */
	UPROPERTY(EditAnywhere, Category="Projectile|Explosion")
	bool bExplodeOnHit = false;

	/** Max distance for actors to be affected by explosion damage */
	UPROPERTY(EditAnywhere, Category="Projectile|Explosion", meta = (ClampMin = 0, ClampMax = 5000, Units = "cm"))
	float ExplosionRadius = 500.0f;

	/** If true, this projectile has already hit another surface */
	bool bHit = false;

	/** How long to wait after a hit before destroying this projectile (explosive projectiles) */
	UPROPERTY(EditAnywhere, Category="Projectile|Destruction", meta = (ClampMin = 0, ClampMax = 10, Units = "s"))
	float DeferredDestructionTime = 5.0f;

	/** Timer to handle deferred destruction of this projectile */
	FTimerHandle DestructionTimer;

	//~ Lot 16: bullets

	/** Model of the bullet */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet")
	TSoftObjectPtr<UStaticMesh> BulletMeshAsset;

	/** Scale of the bullet model: a little bigger than life so it reads on screen, never a giant object */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet")
	FVector BulletMeshScale = FVector(1.0f);

	/** Rotation of the bullet model so its tip points along the flight (+X) */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet")
	FRotator BulletMeshRotation = FRotator::ZeroRotator;

	/** Material of the light streak. Empty: no tracer */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet")
	TSoftObjectPtr<UMaterialInterface> TracerMaterial;

	/** Longest length and thickness of the light streak behind the bullet */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet", meta = (Units = "cm"))
	float TracerLength = 600.0f;

	UPROPERTY(EditAnywhere, Category="Projectile|Bullet", meta = (Units = "cm"))
	float TracerWidth = 1.5f;

	/**
	 *  Lot 20: the streak covers the distance the bullet flies during this time (about a frame), up to Tracer Length: a fast
	 *  bullet draws a long line, a slow one a short dash. 0: always Tracer Length
	 */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet", meta = (ClampMin = 0, ClampMax = 0.1, Units = "s"))
	float TracerTime = 0.011f;

	/** Lot 20: the streak only appears this far from the muzzle and grows from there: never across the shooter's weapon */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet", meta = (ClampMin = 0, Units = "cm"))
	float TracerStartDistance = 150.0f;

	/** Radius of the world collision sweep of a bullet */
	UPROPERTY(EditAnywhere, Category="Projectile|Bullet", meta = (ClampMin = 0.5, Units = "cm"))
	float BulletCollisionRadius = 2.0f;

	/** Damage of the shot by zone, from the weapon */
	FShooterShotDamage ShotDamage;

	/** Where the shot started (damage falloff) and where the bullet was at the last character test */
	FVector ShotOrigin = FVector::ZeroVector;
	FVector LastTestLocation = FVector::ZeroVector;

	/** True for a bullet managed by the pool */
	bool bPooled = false;

	/** True while the bullet flies (between its activation and its impact or the end of its range) */
	bool bInFlight = false;

	/** Lot 20: true when the bullet has a streak material; length of the streak at full size for the speed of this shot */
	bool bHasTracer = false;
	float TracerFullLength = 0.0f;

	FTimerHandle RangeTimer;

	//~ Impact effects of non explosive projectiles

	/** If true, the projectile leaves impact effects where it hits */
	UPROPERTY(EditAnywhere, Category="Projectile|Impact")
	bool bSpawnImpactEffects = true;

	/** Impact on surfaces without a physical material, or with a surface type missing from SurfaceImpacts */
	UPROPERTY(EditAnywhere, Category="Projectile|Impact")
	FShooterImpactEffect DefaultImpact;

	/** Impacts per surface type of the physical material that was hit (Project Settings > Physics > Physical Surface) */
	UPROPERTY(EditAnywhere, Category="Projectile|Impact")
	TMap<TEnumAsByte<EPhysicalSurface>, FShooterImpactEffect> SurfaceImpacts;

	/** Impact on characters: no decal */
	UPROPERTY(EditAnywhere, Category="Projectile|Impact")
	FShooterImpactEffect CharacterImpact;

	/** Lot 18: impact on the head of a character: a sharper sound, a slightly larger mist (still discreet) */
	UPROPERTY(EditAnywhere, Category="Projectile|Impact")
	FShooterImpactEffect HeadImpact;

	/** Distance attenuation of the impact sounds */
	UPROPERTY(EditAnywhere, Category="Projectile|Impact")
	TObjectPtr<USoundAttenuation> ImpactSoundAttenuation;

public:

	/** Constructor */
	AShooterProjectile();

	/**
	 *  Called by the weapon right after spawning (or taking from the pool) the projectile.
	 *  Bullets: damage by zone, range, speed (0 keeps the Blueprint speed). Explosive projectiles keep their own damage
	 */
	void InitializeShot(const FShooterShotDamage& InDamage, float InMaxRange, float InSpeed);

	/** Lot 16: bullets are pooled, explosive projectiles are not */
	bool CanBePooled() const { return !bExplodeOnHit; }

	/** Lot 16, pool: puts a pooled bullet back in play at a new place for a new shooter */
	void ActivateFromPool(const FTransform& Transform, AActor* InOwner, APawn* InInstigator);

	/** Lot 24: the other pellets of the same shot are ignored: born at the same place, they stopped each other at once
	 *  (a projectile blocks the others) and a shot of the shotgun hit nothing */
	void IgnoreSiblings(const TArray<AShooterProjectile*>& Siblings);

	/** Lot 16, pool: marks a bullet spawned by the pool */
	void SetPooled() { bPooled = true; }

	/** Lot 16: true while this bullet flies */
	UFUNCTION(BlueprintPure, Category="Projectile")
	bool IsInFlight() const { return bInFlight; }

protected:

	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Gameplay cleanup */
	virtual void EndPlay(EEndPlayReason::Type EndPlayReason) override;

	/** Lot 16: bullets test the characters along their path */
	virtual void Tick(float DeltaSeconds) override;

	/** Handles collision */
	virtual void NotifyHit(class UPrimitiveComponent* MyComp, AActor* Other, UPrimitiveComponent* OtherComp, bool bSelfMoved, FVector HitLocation, FVector HitNormal, FVector NormalImpulse, const FHitResult& Hit) override;

protected:

	/** Looks up actors within the explosion radius and damages them */
	void ExplosionCheck(const FVector& ExplosionCenter);

	/** Processes a projectile hit for the given actor (explosions) */
	void ProcessHit(AActor* HitActor, UPrimitiveComponent* HitComp, const FVector& HitLocation, const FVector& HitDirection);

	/** Lot 16: finds the first body of a character on the segment, true if one was hit */
	bool TraceCharacters(const FVector& From, const FVector& To, FHitResult& OutHit) const;

	/** Lot 16: damage of a bullet on a body (authority only), hit marker, impact */
	void ProcessCharacterHit(const FHitResult& Hit);

	/** Lot 16: the bullet never stops on its shooter nor on the weapons attached to it */
	void IgnoreShooter(AActor* Shooter);

	/** Lot 16: sets up the bullet components (model, tracer, collision for the world only) */
	void SetupBullet();

	/** Lot 20: sizes the streak from the distance flown since the muzzle */
	void UpdateTracer();

	/** Lot 16: the bullet flew its whole range */
	void OnRangeExpired();

	/** Lot 16: end of the flight: back to the pool, or destroyed */
	void FinishBullet();

	/** Spawns the impact effects of the surface that was hit */
	void SpawnImpactEffects(const FHitResult& Hit, const AActor* HitActor);

	/** Passes control to Blueprint to implement any effects on hit. */
	UFUNCTION(BlueprintImplementableEvent, Category="Projectile", meta = (DisplayName = "On Projectile Hit"))
	void BP_OnProjectileHit(const FHitResult& Hit);

	/** Called from the destruction timer to destroy this projectile */
	void OnDeferredDestruction();

};
