// Copyright Epic Games, Inc. All Rights Reserved.


#include "Variant_Shooter/AI/ShooterNPC.h"
#include "ShooterWeapon.h"
#include "ShooterWeaponDrop.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Kismet/KismetMathLibrary.h"
#include "Engine/World.h"
#include "ShooterGameMode.h"
#include "ShooterGameState.h"
#include "ShooterAIController.h"
#include "ShooterSquadSubsystem.h"
#include "ShooterPlayerController.h"
#include "ShooterCharacter.h"
#include "StrikeForceFootstepComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "TimerManager.h"
#include "StrikeForce.h"
#include "ShooterBalanceData.h"
#include "Engine/DamageEvents.h"
#include "GameFramework/Character.h"
#include "ShooterOperatorComponent.h"
#include "ShooterHitReactionComponent.h"
#include "Animation/AnimInstance.h"

AShooterNPC::AShooterNPC(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	OperatorComponent = CreateDefaultSubobject<UShooterOperatorComponent>(TEXT("Operator"));
	HitReactionComponent = CreateDefaultSubobject<UShooterHitReactionComponent>(TEXT("HitReaction"));

	// Lot 17: a bot crouches behind a low cover between two bursts
	GetCharacterMovement()->GetNavAgentPropertiesRef().bCanCrouch = true;
	GetCharacterMovement()->SetCrouchedHalfHeight(60.0f);
	GetCharacterMovement()->MaxWalkSpeedCrouched = 200.0f;

	// Lot 20: a bot is as wide as the navigation thinks it is. The capsule of the base character is 55 cm in radius (it keeps
	// the first person camera off the walls), the navigation is cut 35 cm from the obstacles: where a path ran along the
	// foot of a rock or around a corner, the bot was held against it and walked in place (two places of R4, both sides,
	// seen in every match). The body of a bot is hit on its physics bodies, not on this capsule
	GetCapsuleComponent()->InitCapsuleSize(40.0f, 96.0f);
}

bool AShooterNPC::IsSpawnProtected() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() < SpawnProtectionEnd;
}

void AShooterNPC::SetCoverCrouch(bool bCrouch)
{
	if (bIsDead)
	{
		return;
	}

	if (bCrouch && !bIsCrouched)
	{
		Crouch();
	}
	else if (!bCrouch && bIsCrouched)
	{
		UnCrouch();
	}
}

void AShooterNPC::BeginPlay()
{
	Super::BeginPlay();

	// Lot 16: the same health for every combatant (balance data asset)
	MaxHP = UShooterBalanceData::Get()->CombatantMaxHP;
	CurrentHP = MaxHP;

	// outfit of this bot, before anything can see it. Lot 17: an operator skin (team armbands), else the Lot 12 looks
	const AShooterGameMode* ShooterGameMode = GetWorld()->GetAuthGameMode<AShooterGameMode>();
	const int32 MarkerTeam = (ShooterGameMode && ShooterGameMode->IsTeamMatch()) ? static_cast<int32>(TeamByte) : 1;
	if (OperatorSkinId.IsNone() || !OperatorComponent || !OperatorComponent->ApplySkin(OperatorSkinId, MarkerTeam, false))
	{
		ApplyAppearance();
	}

	// Lot 17: crouch and traversal layer of the third person body (ALS animations)
	if (UClass* TraversalLayer = LoadClass<UAnimInstance>(nullptr, TEXT("/Game/Characters/Traversal/ABP_SF_TP_Traversal.ABP_SF_TP_Traversal_C"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		GetMesh()->SetOverridePostProcessAnimBP(TraversalLayer);
	}

	// Lot 17: a short protection at spawn, against shots on the spawn point (ends as soon as the bot shoots)
	SpawnProtectionEnd = GetWorld()->GetTimeSeconds() + UShooterBalanceData::Get()->SpawnProtection;

	// Lot 13: a participant of the match, for the scoreboard (a respawned bot takes the entry of the bot it replaces)
	if (AShooterGameState* ShooterGameState = GetWorld()->GetGameState<AShooterGameState>())
	{
		ShooterGameState->RegisterParticipant(this, TeamByte, false);
	}

	// Lot 21: the steps of an enemy are louder for the player than those of an ally (deathmatch: every bot is an enemy)
	if (UStrikeForceFootstepComponent* Footsteps = FindComponentByClass<UStrikeForceFootstepComponent>())
	{
		const AShooterPlayerController* LocalPlayer = Cast<AShooterPlayerController>(GetWorld()->GetFirstPlayerController());
		const bool bAlly = LocalPlayer && ShooterGameMode && ShooterGameMode->IsTeamMatch() && LocalPlayer->GetPlayerTeamByte() == TeamByte;
		Footsteps->SetListenerVolume(bAlly ? AllyStepsVolume : EnemyStepsVolume);
	}

	// spawn the weapon
	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = this;
	SpawnParams.Instigator = this;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	Weapon = GetWorld()->SpawnActor<AShooterWeapon>(WeaponClass, GetActorTransform(), SpawnParams);

	// report the misconfiguration. The NPC keeps its AI behavior but won't be able to shoot
	if (!IsValid(Weapon))
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not spawn its weapon. WeaponClass must be set to a valid, non-abstract weapon class."), *GetNameSafe(this));
		return;
	}

	// bots respect the magazine size and reload times, but never run out of spare ammo
	Weapon->SetInfiniteReserveAmmo(true);

	// Lot 24: a heavy weapon slows the bot as it slows the player
	GetCharacterMovement()->MaxWalkSpeed *= Weapon->GetMovementSpeedScale();
}

void AShooterNPC::ApplyAppearance()
{
	if (AppearanceVariants.IsEmpty())
	{
		return;
	}

	// the bots of a match take the looks in turn (a respawned bot takes the next one): a squad never shows a single
	// outfit. Shared by all the NPC classes, only cosmetic, so a plain counter is enough
	static int32 NextAppearance = 0;
	AppearanceIndex = NextAppearance++ % AppearanceVariants.Num();

	const FShooterNPCAppearance& Look = AppearanceVariants[AppearanceIndex];
	USkeletalMeshComponent* BodyMesh = GetMesh();
	for (int32 Slot = 0; Slot < Look.Materials.Num() && Slot < BodyMesh->GetNumMaterials(); ++Slot)
	{
		if (Look.Materials[Slot])
		{
			BodyMesh->SetMaterial(Slot, Look.Materials[Slot]);
		}
	}
}

void AShooterNPC::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	Super::EndPlay(EndPlayReason);

	// clear the death timer
	GetWorld()->GetTimerManager().ClearTimer(DeathTimer);
}

float AShooterNPC::TakeDamage(float Damage, struct FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
	// ignore if already dead
	if (bIsDead)
	{
		return 0.0f;
	}

	// Lot 14: no damage between team mates (team deathmatch with ally bots)
	if (ShooterTeams::AreTeammates(EventInstigator ? EventInstigator->GetPawn() : nullptr, this))
	{
		return 0.0f;
	}

	// Lot 17: spawn protection
	if (IsSpawnProtected())
	{
		return 0.0f;
	}

	// Lot 22: the match is over, its last instant plays slowed under the result: nobody is hurt in it anymore
	if (const AGameStateBase* EndState = GetWorld()->GetGameState(); EndState && EndState->HasMatchEnded())
	{
		return 0.0f;
	}

	// Reduce HP
	CurrentHP -= Damage;
	LastDamageTime = GetWorld()->GetTimeSeconds();

	// Lot 21: a player who hurt the bot shortly before a team mate eliminates it gets an assist
	if (EventInstigator && EventInstigator->IsPlayerController())
	{
		LastPlayerDamager = EventInstigator;
		LastPlayerDamageTime = GetWorld()->GetTimeSeconds();
	}

	// Lot 18: short body reaction (third person layer), never a stop of the movement
	if (HitReactionComponent)
	{
		HitReactionComponent->RegisterHit(Damage, DamageEvent, DamageCauser);
	}

	// Lot 16: zone of the hit (bullets: the bone of the physics asset)
	const bool bHeadshot = DamageEvent.IsOfType(FPointDamageEvent::ClassID)
		&& UShooterBalanceData::GetHitZone(static_cast<const FPointDamageEvent&>(DamageEvent).HitInfo.BoneName) == EShooterHitZone::Head;

	// Have we depleted HP?
	if (CurrentHP <= 0.0f)
	{
		// Lot 13: who eliminated whom, for the scoreboard and the kill feed
		if (AShooterGameMode* GM = Cast<AShooterGameMode>(GetWorld()->GetAuthGameMode()))
		{
			GM->NotifyElimination(this, EventInstigator, bHeadshot);
		}

		Die();
	}
	else if (AShooterAIController* AIController = Cast<AShooterAIController>(GetController()))
	{
		// Lot 16: a bot feels where the shot came from (like a player hit from behind), never who it is through walls
		APawn* Attacker = nullptr;
		if (EventInstigator)
		{
			Attacker = EventInstigator->GetPawn();
		}
		else if (DamageCauser)
		{
			Attacker = DamageCauser->GetInstigator();
		}
		AIController->OnDamagedBy(Attacker, DamageCauser ? DamageCauser->GetActorLocation() : GetActorLocation());
	}

	return Damage;
}

void AShooterNPC::AttachWeaponMeshes(AShooterWeapon* WeaponToAttach)
{
	const FAttachmentTransformRules AttachmentRule(EAttachmentRule::SnapToTarget, false);

	// attach the weapon actor
	WeaponToAttach->AttachToActor(this, AttachmentRule);

	// attach the weapon meshes. Lot 22: the weapon seen by the others sits in the hand as on the player (its own socket
	// and offset, AShooterCharacter::AttachWeaponMeshes): the bots carried the weapons of Lot 11 on the socket of the
	// first weapons, without their offset
	const FName ThirdPersonSocket = WeaponToAttach->GetThirdPersonAttachSocket().IsNone() ? ThirdPersonWeaponSocket : WeaponToAttach->GetThirdPersonAttachSocket();
	WeaponToAttach->GetFirstPersonMesh()->AttachToComponent(GetFirstPersonMesh(), AttachmentRule, FirstPersonWeaponSocket);
	WeaponToAttach->GetThirdPersonMesh()->AttachToComponent(GetMesh(), AttachmentRule, ThirdPersonSocket);
	WeaponToAttach->GetThirdPersonMesh()->SetRelativeTransform(WeaponToAttach->GetThirdPersonAttachOffset());
}

void AShooterNPC::PlayFiringMontage(UAnimMontage* Montage)
{
	// unused
}

void AShooterNPC::AddWeaponRecoil(float PitchDegrees, float YawDegrees)
{
	// unused: NPC accuracy comes from the weapon spread and the aim variance
}

void AShooterNPC::UpdateWeaponHUD(int32 CurrentAmmo, int32 MagazineSize)
{
	// unused
}

FVector AShooterNPC::GetWeaponTargetLocation()
{
	// start aiming from the camera location
	const FVector AimSource = GetFirstPersonCameraComponent()->GetComponentLocation();

	FVector AimDir, AimTarget = FVector::ZeroVector;

	// do we have an aim target?
	if (CurrentAimTarget)
	{
		++ShotsFired;

		// Lot 16: aim like a player: the chest (sometimes the head once settled), from the bones of the target's body
		const double Now = GetWorld()->GetTimeSeconds();
		if (AimSettledTarget.Get() != CurrentAimTarget)
		{
			AimSettledTarget = CurrentAimTarget;
			AimAcquireTime = Now;
		}

		const ACharacter* TargetCharacter = Cast<ACharacter>(CurrentAimTarget);
		const USkeletalMeshComponent* TargetBody = TargetCharacter ? TargetCharacter->GetMesh() : nullptr;
		const bool bSettled = Now - AimAcquireTime > Difficulty.AimSettleTime * 1.5;
		const bool bAimHead = bSettled && FMath::FRand() < Difficulty.HeadAimChance;
		const bool bTestShot = !TestAimBone.IsNone();
		const FName AimBone = bTestShot ? TestAimBone : (bAimHead ? FName("head") : FName("spine_04"));

		if (TargetBody && TargetBody->DoesSocketExist(AimBone))
		{
			AimTarget = TargetBody->GetSocketLocation(AimBone);
		}
		else
		{
			AimTarget = CurrentAimTarget->GetActorLocation() + FVector(0.0f, 0.0f, bAimHead ? 65.0f : 35.0f);
		}

		AimTarget.Z += Difficulty.AimHeightOffset;

		// get the aim direction
		AimDir = (AimTarget - AimSource).GetSafeNormal();

		// the error of the moment (settling on the target), wider against a target crossing the view (tracking)
		const FVector LateralVelocity = FVector::VectorPlaneProject(CurrentAimTarget->GetVelocity(), AimDir);
		const float Tracking = FMath::Clamp(LateralVelocity.Size() / 600.0f, 0.0f, 1.0f);
		float AimCone = bTestShot ? 0.0f : GetCurrentAimError() + Difficulty.MovingTargetPenalty * Tracking;

		// Lot 22: a few bots at a time bring their full aim on the player, the others shoot wide (UShooterSquadSubsystem)
		if (!bTestShot && CurrentAimTarget->IsA<AShooterCharacter>())
		{
			UShooterSquadSubsystem* FocusSquad = UShooterSquadSubsystem::Get(this);

			if (FocusSquad && !FocusSquad->HoldsPlayerFocus(this, Difficulty.PlayerFocusHolders))
			{
				AimCone = AimCone * Difficulty.UnfocusedAimScale + 0.8f;
			}
		}
		TestAimBone = NAME_None;

		// apply randomness in a cone
		AimDir = UKismetMathLibrary::RandomUnitVectorInConeInDegrees(AimDir, AimCone);


	} else {

		// no aim target, so just use the camera facing
		AimDir = UKismetMathLibrary::RandomUnitVectorInConeInDegrees(GetFirstPersonCameraComponent()->GetForwardVector(), AimVarianceHalfAngle);

	}

	// calculate the unobstructed aim target location
	AimTarget = AimSource + (AimDir * AimRange);

	// run a visibility trace to see if there's obstructions
	FHitResult OutHit;

	FCollisionQueryParams QueryParams;
	QueryParams.AddIgnoredActor(this);

	GetWorld()->LineTraceSingleByChannel(OutHit, AimSource, AimTarget, ECC_Visibility, QueryParams);

	// return either the impact point or the trace end
	return OutHit.bBlockingHit ? OutHit.ImpactPoint : OutHit.TraceEnd;
}

void AShooterNPC::AddWeaponClass(const TSubclassOf<AShooterWeapon>& InWeaponClass)
{
	// unused
}

void AShooterNPC::OnWeaponActivated(AShooterWeapon* InWeapon)
{
	// unused
}

void AShooterNPC::OnWeaponDeactivated(AShooterWeapon* InWeapon)
{
	// unused
}

void AShooterNPC::OnSemiWeaponRefire()
{
	// are we still shooting?
	if (bIsShooting)
	{
		// Lot 14: an easier bot waits a little between two shots
		if (Difficulty.ExtraShotDelay > 0.0f)
		{
			GetWorld()->GetTimerManager().SetTimer(ShotDelayTimer, this, &AShooterNPC::PullTrigger, Difficulty.ExtraShotDelay, false);
			return;
		}

		// fire the weapon
		Weapon->StartFiring();
	}
}

void AShooterNPC::Die()
{
	// ignore if already dead
	if (bIsDead)
	{
		return;
	}

	// raise the dead flag
	bIsDead = true;

	// increment the team score and ask for a replacement bot of the same class
	if (AShooterGameMode* GM = Cast<AShooterGameMode>(GetWorld()->GetAuthGameMode()))
	{
		GM->IncrementTeamScore(TeamByte);
		GM->ScheduleBotRespawn(GetClass(), TeamByte);
	}

	// Lot 14: no bot keeps shooting at this body
	GetWorld()->GetTimerManager().ClearTimer(ReactionTimer);
	GetWorld()->GetTimerManager().ClearTimer(ShotDelayTimer);
	AShooterAIController::ForgetEliminatedActor(this);

	// disable capsule collision
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// stop movement
	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->StopActiveMovement();

	// Lot 22: where the shot that ended it pushed the body (the newest hit recorded, a few hundredths of a second ago),
	// and how hard: a bullet pushes the bone it hit, a blast throws the whole body
	const double Now = GetWorld()->GetTimeSeconds();
	FName PushBone(TEXT("spine_03"));
	bool bBlast = false;
	DeathTime = Now;
	DeathSeed = FMath::RandRange(0, 2);
	DeathPush = -GetActorForwardVector();

	if (HitReactionComponent && HitReactionComponent->GetHitCount() > 0)
	{
		const FShooterHitReaction& Last = HitReactionComponent->GetHit(0);

		if (Now - Last.Time < 0.25)
		{
			DeathPush = Last.Direction.GetSafeNormal(UE_SMALL_NUMBER, DeathPush);
			bBlast = Last.bBlast;

			if (!bBlast && GetMesh()->GetBoneIndex(Last.Bone) != INDEX_NONE)
			{
				PushBone = Last.Bone;
			}
		}
	}

	// Lot 24, cycle 29: the weapon falls from the hands, pushed as the body is, and lies on the ground with its ammo for
	// whoever walks over it (a player whose primary weapon ran dry fought on with the sidearm for 20 s in the Dockside
	// film, and the weapon stayed glued to the hand of the body). SF_WEAPON_DROP=0: kept in the hand, as before
	static const bool bWeaponDropOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_WEAPON_DROP")) == TEXT("0");

	if (!bWeaponDropOff && IsValid(Weapon))
	{
		Weapon->StopFiring();
		AShooterWeaponDrop::DropFrom(Weapon, FVector(DeathPush.X, DeathPush.Y, 0.0) * (bBlast ? 350.0 : 110.0));
	}

	// enable ragdoll physics on the third person mesh. Lot 22: the animation layer draws the start of a fall chosen by
	// the side the shot came from, and the physics take the pose over in a third of a second (Tick)
	GetMesh()->SetCollisionProfileName(RagdollCollisionProfile);
	GetMesh()->SetSimulatePhysics(true);
	RagdollBlend = RagdollBlendTime > 0.0f ? RagdollStartBlend : 1.0f;
	GetMesh()->SetPhysicsBlendWeight(RagdollBlend);

	if (bBlast)
	{
		DeathImpulse = BlastImpulse;
		const FVector Throw = (FVector(DeathPush.X, DeathPush.Y, 0.0).GetSafeNormal() + FVector(0.0, 0.0, 0.7)).GetSafeNormal();
		GetMesh()->AddImpulse(Throw * DeathImpulse, FName(TEXT("pelvis")), false);
	}
	else
	{
		DeathImpulse = BulletImpulse;
		GetMesh()->AddImpulseAtLocation(DeathPush * DeathImpulse, GetMesh()->GetBoneLocation(PushBone), PushBone);
	}

	// schedule actor destruction
	GetWorld()->GetTimerManager().SetTimer(DeathTimer, this, &AShooterNPC::DeferredDestruction, DeferredDestructionTime, false);

	// notify listeners (e.g. the AI Controller) that this NPC is dead.
	// Done last so listeners see a fully dead NPC. The AI Controller will stop its StateTree,
	// unpossess and destroy itself in response, so no code that relies on the controller may follow this call.
	OnPawnDeath.Broadcast();
}

void AShooterNPC::DeferredDestruction()
{
	Destroy();
}

float AShooterNPC::GetDeathAge() const
{
	return (bIsDead && DeathTime >= 0.0 && GetWorld()) ? static_cast<float>(GetWorld()->GetTimeSeconds() - DeathTime) : -1.0f;
}

void AShooterNPC::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Lot 22: the physics take the body over from the animation of its fall
	if (bIsDead && RagdollBlend < 1.0f)
	{
		RagdollBlend = RagdollBlendTime > 0.0f ? FMath::Clamp(RagdollStartBlend + (1.0f - RagdollStartBlend) * GetDeathAge() / RagdollBlendTime, 0.0f, 1.0f) : 1.0f;
		GetMesh()->SetPhysicsBlendWeight(RagdollBlend);
	}

	// Lot 22: out of the fire for a few seconds, the health comes back, as for the player
	if (!bIsDead && CurrentHP > 0.0f && CurrentHP < MaxHP)
	{
		const UShooterBalanceData* Balance = UShooterBalanceData::Get();

		if (Balance->RegenRate > 0.0f && GetWorld()->GetTimeSeconds() - LastDamageTime > Balance->RegenDelay)
		{
			CurrentHP = FMath::Min(MaxHP, CurrentHP + Balance->RegenRate * DeltaSeconds);
		}
	}
}

float AShooterNPC::GetTimeSinceDamage() const
{
	return GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds() - LastDamageTime) : 1000.0f;
}

void AShooterNPC::SuppressFire(float Seconds)
{
	if (bIsDead || !IsValid(Weapon) || Seconds <= 0.0f)
	{
		return;
	}

	// no target: the shots go where the bot looks, with the spread of an unaimed burst
	SpawnProtectionEnd = 0.0;
	SetCoverCrouch(false);
	CurrentAimTarget = nullptr;
	bIsShooting = true;
	PullTrigger();
	GetWorld()->GetTimerManager().SetTimer(SuppressTimer, this, &AShooterNPC::StopShooting, Seconds, false);
}

void AShooterNPC::StartShooting(AActor* ActorToShoot)
{
	// Lot 14: a new target, or a target seen again after a while, is only shot after the reaction time of the difficulty
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bNewTarget = ReactedTarget.Get() != ActorToShoot || Now - LastShootingTime > 3.0;

	// Lot 17: shooting ends the spawn protection
	SpawnProtectionEnd = 0.0;

	// a bot stands up to shoot over its cover
	SetCoverCrouch(false);

	// save the aim target
	CurrentAimTarget = ActorToShoot;
	ReactedTarget = ActorToShoot;
	LastShootingTime = Now;

	// raise the flag
	bIsShooting = true;

	if (bNewTarget && Difficulty.ReactionTime > 0.0f)
	{
		// Lot 22: the team that trails reacts a little faster, the team that leads a little slower (UShooterSquadSubsystem)
		const UShooterSquadSubsystem* ReflexSquad = UShooterSquadSubsystem::Get(this);
		float Reaction = Difficulty.ReactionTime * (ReflexSquad ? ReflexSquad->GetReflexScale(static_cast<int32>(TeamByte)) : 1.0f);

		// Lot 23: a moment longer to react to the player than to another bot (difficulty)
		if (ActorToShoot && ActorToShoot->IsA<AShooterCharacter>())
		{
			Reaction *= Difficulty.PlayerReactionScale;
		}
		GetWorld()->GetTimerManager().SetTimer(ReactionTimer, this, &AShooterNPC::PullTrigger, FMath::Max(Reaction, 0.05f), false);
		return;
	}

	// signal the weapon
	PullTrigger();
}

void AShooterNPC::PullTrigger()
{
	if (bIsShooting && !bIsDead && IsValid(Weapon))
	{
		Weapon->StartFiring();

		// Lot 16: full auto in bursts, the pause brings the spread back (difficulty)
		if (Weapon->IsFullAuto() && Difficulty.BurstDuration > 0.0f)
		{
			GetWorld()->GetTimerManager().SetTimer(BurstTimer, this, &AShooterNPC::EndBurst, Difficulty.BurstDuration * FMath::FRandRange(0.8f, 1.2f), false);
		}
	}
}

void AShooterNPC::EndBurst()
{
	if (!IsValid(Weapon) || bIsDead)
	{
		return;
	}

	Weapon->StopFiring();

	if (bIsShooting)
	{
		GetWorld()->GetTimerManager().SetTimer(BurstTimer, this, &AShooterNPC::StartBurst, FMath::Max(Difficulty.BurstPause * FMath::FRandRange(0.8f, 1.2f), 0.05f), false);
	}
}

void AShooterNPC::StartBurst()
{
	PullTrigger();
}

float AShooterNPC::GetCurrentAimError() const
{
	const double Elapsed = GetWorld() ? GetWorld()->GetTimeSeconds() - AimAcquireTime : 1000.0;
	// Lot 23: the aim settles slower on the player than on a bot (difficulty)
	const bool bOnPlayer = CurrentAimTarget.Get() && CurrentAimTarget->IsA<AShooterCharacter>();
	const float Settle = FMath::Max(Difficulty.AimSettleTime * (bOnPlayer ? Difficulty.PlayerSettleScale : 1.0f), 0.05f);
	const float Error = Difficulty.SettledAimError + (Difficulty.InitialAimError - Difficulty.SettledAimError) * FMath::Exp(-static_cast<float>(Elapsed) / Settle);
	// Lot 22: the team that trails aims a little better, the team that leads a little worse (UShooterSquadSubsystem)
	const UShooterSquadSubsystem* Squad = UShooterSquadSubsystem::Get(this);
	return Error * Difficulty.AimVarianceScale * (Squad ? Squad->GetAimErrorScale(static_cast<int32>(TeamByte)) : 1.0f);
}

void AShooterNPC::StopShooting()
{
	// lower the flag
	bIsShooting = false;
	LastShootingTime = GetWorld()->GetTimeSeconds();
	GetWorld()->GetTimerManager().ClearTimer(ReactionTimer);
	GetWorld()->GetTimerManager().ClearTimer(ShotDelayTimer);
	GetWorld()->GetTimerManager().ClearTimer(BurstTimer);

	// signal the weapon
	if (IsValid(Weapon))
	{
		Weapon->StopFiring();
	}
}

bool AShooterNPC::TestReload()
{
	return IsValid(Weapon) && !bIsDead && Weapon->StartReload();
}

void AShooterNPC::TestFireAtBone(AActor* Target, FName Bone)
{
	if (!IsValid(Weapon) || !Target || bIsDead)
	{
		return;
	}

	CurrentAimTarget = Target;
	TestAimBone = Bone;
	Weapon->StartFiring();
	Weapon->StopFiring();
}
