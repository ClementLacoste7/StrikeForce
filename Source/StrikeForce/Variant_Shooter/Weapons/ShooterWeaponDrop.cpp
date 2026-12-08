// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterWeaponDrop.h"
#include "ShooterWeapon.h"
#include "ShooterCharacter.h"
#include "Components/SceneComponent.h"
#include "Components/SphereComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"

AShooterWeaponDrop::AShooterWeaponDrop()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// the weapon: drawn only, no collision, and nothing of it for the navigation
	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetCollisionProfileName(FName("NoCollision"));
	Mesh->SetCanEverAffectNavigation(false);
	Mesh->bReceivesDecals = false;

	// the ground a player walks over: about a metre around the weapon. It ignores the traces of the shots and of the views
	PickupSphere = CreateDefaultSubobject<USphereComponent>(TEXT("Pickup Sphere"));
	PickupSphere->SetupAttachment(RootComponent);
	PickupSphere->InitSphereRadius(80.0f);
	PickupSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	PickupSphere->SetCollisionObjectType(ECC_WorldDynamic);
	PickupSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	PickupSphere->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	PickupSphere->SetGenerateOverlapEvents(true);
	PickupSphere->SetCanEverAffectNavigation(false);
}

void AShooterWeaponDrop::BeginPlay()
{
	Super::BeginPlay();

	SetLifeSpan(LifeTime);
}

AShooterWeaponDrop* AShooterWeaponDrop::DropFrom(AShooterWeapon* Weapon, const FVector& Push)
{
	if (!IsValid(Weapon) || !Weapon->GetThirdPersonMesh() || !Weapon->GetThirdPersonMesh()->GetSkeletalMeshAsset() || !Weapon->GetWorld())
	{
		return nullptr;
	}

	UWorld* World = Weapon->GetWorld();

	// the oldest drops go first
	TArray<AShooterWeaponDrop*> Existing;

	for (TActorIterator<AShooterWeaponDrop> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			Existing.Add(*It);
		}
	}

	if (Existing.Num() >= MaxDrops)
	{
		Existing.Sort([](const AShooterWeaponDrop& A, const AShooterWeaponDrop& B) { return A.GetGameTimeSinceCreation() < B.GetGameTimeSinceCreation(); });

		for (int32 Index = MaxDrops - 1; Index < Existing.Num(); ++Index)
		{
			Existing[Index]->Destroy();
		}
	}

	const USkeletalMeshComponent* Source = Weapon->GetThirdPersonMesh();
	const FTransform Start(Source->GetComponentQuat(), Source->GetComponentLocation());
	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = Weapon->GetOwner();
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AShooterWeaponDrop* Drop = World->SpawnActor<AShooterWeaponDrop>(AShooterWeaponDrop::StaticClass(), Start, SpawnParams);

	if (!Drop)
	{
		return nullptr;
	}

	// the drop takes the place of the weapon, which is no longer drawn
	Drop->CopyLook(Weapon);
	Weapon->SetActorHiddenInGame(true);

	const FBox Box = Drop->GetLocalBox();
	Drop->BoxCenter = Box.GetCenter();
	Drop->BoxExtent = Box.GetExtent();
	Drop->ThinAxis = 0;

	for (int32 Axis = 1; Axis < 3; ++Axis)
	{
		if (Drop->BoxExtent[Axis] < Drop->BoxExtent[Drop->ThinAxis])
		{
			Drop->ThinAxis = Axis;
		}
	}

	Drop->PickupSphere->SetRelativeLocation(Drop->BoxCenter);
	Drop->StartRotation = Start.GetRotation();
	Drop->FindRestRotation();
	Drop->Center = Start.TransformPosition(Drop->BoxCenter);
	Drop->Velocity = Push + FVector(0.0f, 0.0f, 120.0f);

	// the time of the fall to the ground below, for the turn of the weapon on its way down
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterWeaponDrop), false, Drop);
	Params.AddIgnoredActor(Weapon->GetOwner());
	FHitResult Ground;

	if (World->LineTraceSingleByChannel(Ground, Drop->Center, Drop->Center - FVector(0.0f, 0.0f, 600.0f), ECC_Visibility, Params))
	{
		const float Height = FMath::Max(static_cast<float>(Drop->Center.Z - Ground.ImpactPoint.Z - Drop->BoxExtent[Drop->ThinAxis]), 5.0f);
		const float Up = static_cast<float>(Drop->Velocity.Z);
		Drop->ExpectedFall = (Up + FMath::Sqrt(Up * Up + 2.0f * 980.0f * Height)) / 980.0f;
	}

	return Drop;
}

void AShooterWeaponDrop::CopyLook(const AShooterWeapon* Weapon)
{
	const USkeletalMeshComponent* Source = Weapon->GetThirdPersonMesh();
	Mesh->SetSkeletalMeshAsset(Source->GetSkeletalMeshAsset());
	Mesh->SetRelativeScale3D(Source->GetComponentScale());

	for (int32 Slot = 0; Slot < Source->GetNumMaterials(); ++Slot)
	{
		Mesh->SetMaterial(Slot, Source->GetMaterial(Slot));
	}

	// the reference pose, once: nothing animates a weapon on the ground
	Mesh->RefreshBoneTransforms();
	Mesh->SetComponentTickEnabled(false);

	// the parts on the weapon (magazine, sights, the pieces of a remodelled weapon), on the same sockets
	TArray<USceneComponent*> SourceParts;
	Source->GetChildrenComponents(false, SourceParts);

	for (const USceneComponent* Child : SourceParts)
	{
		const UStaticMeshComponent* Part = Cast<UStaticMeshComponent>(Child);

		if (!Part || !Part->GetStaticMesh() || !Part->IsVisible())
		{
			continue;
		}

		UStaticMeshComponent* Copy = NewObject<UStaticMeshComponent>(this);
		Copy->SetStaticMesh(Part->GetStaticMesh());

		for (int32 Slot = 0; Slot < Part->GetNumMaterials(); ++Slot)
		{
			Copy->SetMaterial(Slot, Part->GetMaterial(Slot));
		}

		Copy->SetCollisionProfileName(FName("NoCollision"));
		Copy->SetCanEverAffectNavigation(false);
		Copy->bReceivesDecals = false;
		Copy->SetupAttachment(Mesh, Part->GetAttachSocketName());
		Copy->SetRelativeTransform(Part->GetRelativeTransform());
		Copy->RegisterComponent();
	}
}

FBox AShooterWeaponDrop::GetLocalBox() const
{
	FBox Box(ForceInit);
	const FTransform ActorTransform = GetActorTransform();
	const UMaterialInterface* Hidden = AShooterWeapon::GetHiddenMeshMaterial();
	TInlineComponentArray<UPrimitiveComponent*> Primitives(this);

	for (const UPrimitiveComponent* Primitive : Primitives)
	{
		// the sphere is not drawn, nor the mesh of a weapon remodelled as parts
		if (Primitive == PickupSphere || (Primitive == Mesh && Hidden && Mesh->GetNumMaterials() > 0 && Mesh->GetMaterial(0) == Hidden))
		{
			continue;
		}

		Box += Primitive->CalcBounds(Primitive->GetComponentTransform().GetRelativeTransform(ActorTransform)).GetBox();
	}

	return Box.IsValid ? Box : FBox(FVector(-35.0f, -4.0f, -10.0f), FVector(35.0f, 4.0f, 10.0f));
}

void AShooterWeaponDrop::FindRestRotation()
{
	const FVector Axes[3] = { StartRotation.GetAxisX(), StartRotation.GetAxisY(), StartRotation.GetAxisZ() };

	// the longest side of the box along the ground, the way it pointed in the hands; the thinnest side up or down,
	// whichever is nearer
	int32 LongAxis = ThinAxis == 0 ? 1 : 0;

	for (int32 Axis = 0; Axis < 3; ++Axis)
	{
		if (Axis != ThinAxis && BoxExtent[Axis] > BoxExtent[LongAxis])
		{
			LongAxis = Axis;
		}
	}

	FVector Along = Axes[LongAxis].GetSafeNormal2D();

	if (Along.IsNearlyZero())
	{
		Along = FVector::ForwardVector;
	}

	FVector Rows[3];
	Rows[ThinAxis] = Axes[ThinAxis].Z >= 0.0 ? FVector::UpVector : -FVector::UpVector;
	Rows[LongAxis] = Along;
	const int32 Third = 3 - ThinAxis - LongAxis;
	Rows[Third] = FVector::CrossProduct(Rows[(Third + 1) % 3], Rows[(Third + 2) % 3]);

	FMatrix Rest = FMatrix::Identity;
	Rest.SetAxes(&Rows[0], &Rows[1], &Rows[2]);
	RestRotation = Rest.ToQuat();
}

FVector AShooterWeaponDrop::ActorLocationFor(const FVector& InCenter, const FQuat& Rotation) const
{
	return InCenter - Rotation.RotateVector(BoxCenter);
}

void AShooterWeaponDrop::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (bLanded)
	{
		GiveAmmo();
		return;
	}

	// steps of a 30th of a second at most, so that a long frame (a hitch, a screenshot of a probe) neither slows the fall
	// down nor sends it through the ground. Past half a second the rest is dropped
	float Remaining = FMath::Min(DeltaSeconds, 0.5f);

	while (Remaining > 0.0f)
	{
		const float Step = FMath::Min(Remaining, 1.0f / 30.0f);
		Remaining -= Step;

		if (!Advance(Step))
		{
			return;
		}
	}
}

bool AShooterWeaponDrop::Advance(float Step)
{
	// the last instant: from where it touched the ground to the pose it lies in
	if (bSettling)
	{
		SettleTime += Step;
		const float Alpha = FMath::Clamp(SettleTime / 0.14f, 0.0f, 1.0f);
		const float Ease = 1.0f - FMath::Square(1.0f - Alpha);
		const FQuat Rotation = FQuat::Slerp(LandRotation, RestRotation, Ease);
		SetActorLocationAndRotation(ActorLocationFor(FMath::Lerp(LandCenter, RestCenter, Ease), Rotation), Rotation);

		if (Alpha >= 1.0f)
		{
			Center = RestCenter;
			bLanded = true;
			SetActorTickInterval(0.25f);
			return false;
		}

		return true;
	}

	// the fall: nothing below for 3 s, it went out of the world
	FallTime += Step;

	if (FallTime > 3.0f)
	{
		Destroy();
		return false;
	}

	Velocity.Z -= 980.0f * Step;
	FVector Next = Center + Velocity * Step;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterWeaponDrop), false, this);
	Params.AddIgnoredActor(GetOwner());
	FHitResult Hit;

	// a wall on the way: it stops going sideways
	if (GetWorld()->LineTraceSingleByChannel(Hit, Center, FVector(Next.X, Next.Y, Center.Z), ECC_Visibility, Params))
	{
		Next.X = Center.X;
		Next.Y = Center.Y;
		Velocity.X = Velocity.Y = 0.0f;
	}

	// the ground: the thin side of the box reaches it
	const float Half = static_cast<float>(BoxExtent[ThinAxis]);

	if (GetWorld()->LineTraceSingleByChannel(Hit, FVector(Next.X, Next.Y, Center.Z), Next - FVector(0.0f, 0.0f, Half), ECC_Visibility, Params)
		&& Hit.ImpactNormal.Z > 0.5f)
	{
		bSettling = true;
		LandRotation = GetActorQuat();
		LandCenter = FVector(Next.X, Next.Y, FMath::Max(Next.Z, Hit.ImpactPoint.Z + Half));
		RestCenter = FVector(Next.X, Next.Y, Hit.ImpactPoint.Z + Half + 0.5f);
		Center = LandCenter;
		SetActorLocationAndRotation(ActorLocationFor(LandCenter, LandRotation), LandRotation);
		return true;
	}

	// on its way down it turns toward the pose it will lie in
	Center = Next;
	const float Progress = FMath::Clamp(FallTime / FMath::Max(ExpectedFall, 0.1f), 0.0f, 1.0f);
	const FQuat Rotation = FQuat::Slerp(StartRotation, RestRotation, 0.85f * Progress * Progress);
	SetActorLocationAndRotation(ActorLocationFor(Center, Rotation), Rotation);
	return true;
}

void AShooterWeaponDrop::GiveAmmo()
{
	TArray<AActor*> Overlapping;
	PickupSphere->GetOverlappingActors(Overlapping, AShooterCharacter::StaticClass());

	for (AActor* Actor : Overlapping)
	{
		AShooterCharacter* Character = Cast<AShooterCharacter>(Actor);

		if (Character && !Character->IsDead() && Character->TakeDroppedAmmo())
		{
			Destroy();
			return;
		}
	}
}
