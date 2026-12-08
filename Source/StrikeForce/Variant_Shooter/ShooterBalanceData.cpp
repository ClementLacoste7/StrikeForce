// Copyright Epic Games, Inc. All Rights Reserved.

#include "ShooterBalanceData.h"
#include "ShooterWeapon.h"
#include "UObject/UObjectGlobals.h"

#define LOCTEXT_NAMESPACE "ShooterBalanceData"

const TCHAR* UShooterBalanceData::AssetPath = TEXT("/Game/Variant_Shooter/Data/DA_SF_Balance.DA_SF_Balance");

namespace ShooterBalanceDefaults
{
	FString WeaponPath(const TCHAR* Name)
	{
		return FString::Printf(TEXT("/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_%s.BP_ShooterWeapon_%s_C"), Name, Name);
	}

	FShooterWeaponBalance MakeWeapon(const TCHAR* Name, float Body, float Head, float Limb, float FalloffStart, float FalloffEnd, float MinScale, float Speed, const FText& Range)
	{
		FShooterWeaponBalance Balance;
		Balance.Weapon = TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(WeaponPath(Name)));
		Balance.Damage.Body = Body;
		Balance.Damage.Head = Head;
		Balance.Damage.Limb = Limb;
		Balance.Damage.FalloffStart = FalloffStart;
		Balance.Damage.FalloffEnd = FalloffEnd;
		Balance.Damage.MinDamageScale = MinScale;
		Balance.ProjectileSpeed = Speed;
		Balance.RangeLabel = Range;
		return Balance;
	}

	FShooterClassInfo MakeClass(FName Id, const FText& Name, const FText& Description, const TCHAR* Primary, float BotWeight)
	{
		FShooterClassInfo Info;
		Info.Id = Id;
		Info.DisplayName = Name;
		Info.Description = Description;
		Info.PrimaryWeapon = TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(WeaponPath(Primary)));
		Info.SecondaryWeapon = TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(WeaponPath(TEXT("Pistol"))));
		Info.BotWeight = BotWeight;
		return Info;
	}

	/** Lot 17: perception and tactics of a difficulty */
	void SetTactics(FShooterBotDifficultyParams& P, float SpotRate, float SpotHalfDistance, float Memory, float HearingError, float Decision,
		float Flank, float Reposition, float Support, float PreAim, float Crouch, float Exposure)
	{
		P.SpotRate = SpotRate;
		P.SpotHalfDistance = SpotHalfDistance;
		P.MemoryDuration = Memory;
		P.HearingError = HearingError;
		P.DecisionInterval = Decision;
		P.FlankChance = Flank;
		P.RepositionAfter = Reposition;
		P.SupportChance = Support;
		P.PreAimChance = PreAim;
		P.CrouchChance = Crouch;
		P.ExposureAvoidance = Exposure;
	}

	/** Lot 18: behaviors of a difficulty */
	void SetBehaviors(FShooterBotDifficultyParams& P, float Strafe, float Push, float SuppressedCover, float Predict, float Lanes, float Trade)
	{
		P.StrafeChance = Strafe;
		P.PushChance = Push;
		P.SuppressedCoverChance = SuppressedCover;
		P.PredictLostTarget = Predict;
		P.LaneDiscipline = Lanes;
		P.TradeChance = Trade;
	}

	FShooterBotDifficultyParams MakeDifficulty(float Reaction, float MovingPenalty, float ExtraShotDelay, float InitialError, float SettledError, float SettleTime,
		float HeadChance, float Burst, float Pause, float Sight, float TurnChance, float CoverChance, float CoverHealth, float IdleTimeout)
	{
		FShooterBotDifficultyParams P;
		P.ReactionTime = Reaction;
		P.MovingTargetPenalty = MovingPenalty;
		P.ExtraShotDelay = ExtraShotDelay;
		P.InitialAimError = InitialError;
		P.SettledAimError = SettledError;
		P.AimSettleTime = SettleTime;
		P.HeadAimChance = HeadChance;
		P.BurstDuration = Burst;
		P.BurstPause = Pause;
		P.SightHalfAngle = Sight;
		P.TurnToDamageChance = TurnChance;
		P.CoverChance = CoverChance;
		P.CoverHealthThreshold = CoverHealth;
		P.IdleTimeout = IdleTimeout;
		return P;
	}
}

UShooterBalanceData::UShooterBalanceData()
{
	using namespace ShooterBalanceDefaults;

	// damage by zone: body / head / limbs, full damage up to FalloffStart, MinScale at FalloffEnd. 100 HP for everyone:
	// rifle 4 body shots (3 to the head), SMG 6 up close, pistol 4, SR96 2 to the body and 1 to the head
	Weapons.Add(MakeWeapon(TEXT("Rifle"), 26.0f, 42.0f, 22.0f, 3500.0f, 7000.0f, 0.8f, 30000.0f, LOCTEXT("RangeMid", "MOYENNE")));
	Weapons.Add(MakeWeapon(TEXT("SMG"), 18.0f, 27.0f, 15.0f, 1500.0f, 3500.0f, 0.7f, 22000.0f, LOCTEXT("RangeClose", "COURTE")));
	Weapons.Add(MakeWeapon(TEXT("Pistol"), 30.0f, 48.0f, 25.0f, 1500.0f, 4000.0f, 0.7f, 18000.0f, LOCTEXT("RangePistol", "COURTE")));
	Weapons.Add(MakeWeapon(TEXT("SR96"), 55.0f, 110.0f, 50.0f, 0.0f, 0.0f, 1.0f, 60000.0f, LOCTEXT("RangeLong", "LONGUE")));

	// Lot 25: the AK47 and the AKS of Lot 17 are out of the roster, their models and sounds are of unknown origin
	// (Docs/LICENSES_AUDIT.md, category 4)

	// Lot 24. PA-12 (12 gauge, 8 pellets): each pellet 18 to the body, six of them in is one kill, the damage falls to 30 %
	// from 9 to 25 m (15 and 7 to 20 m first: in bot matches on Varnovo, 102 shots and not one kill). MLR-46 (5.56 belt):
	// the rifle's damage, a little more reach, slower to bring around
	Weapons.Add(MakeWeapon(TEXT("Shotgun"), 18.0f, 26.0f, 14.0f, 900.0f, 2500.0f, 0.3f, 16000.0f, LOCTEXT("RangeVeryClose", "TRÈS COURTE")));
	Weapons.Add(MakeWeapon(TEXT("LMG"), 25.0f, 40.0f, 21.0f, 4000.0f, 7500.0f, 0.8f, 30000.0f, LOCTEXT("RangeMidLong", "MOYENNE À LONGUE")));

	Classes.Add(MakeClass(FName("Assault"), LOCTEXT("ClassAssault", "ASSAUT"), LOCTEXT("ClassAssaultDesc", "Polyvalent : fusil automatique précis à moyenne distance."), TEXT("Rifle"), 0.5f));
	Classes.Add(MakeClass(FName("Scout"), LOCTEXT("ClassScout", "ÉCLAIREUR"), LOCTEXT("ClassScoutDesc", "Mobile : SMG à cadence élevée pour le combat rapproché."), TEXT("SMG"), 0.35f));
	Classes.Add(MakeClass(FName("Sniper"), LOCTEXT("ClassSniper", "SNIPER"), LOCTEXT("ClassSniperDesc", "Longue portée : SR96 à verrou, deux tirs au corps ou un à la tête."), TEXT("SR96"), 0.15f));

	// Lot 17: the weapons each class may choose (one primary at a time, the pistol always)
	Classes[0].PrimaryOptions = { Classes[0].PrimaryWeapon, TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(WeaponPath(TEXT("LMG")))) };
	Classes[1].PrimaryOptions = { Classes[1].PrimaryWeapon, TSoftClassPtr<AShooterWeapon>(FSoftObjectPath(WeaponPath(TEXT("Shotgun")))) };
	Classes[2].PrimaryOptions = { Classes[2].PrimaryWeapon };

	//                          reaction moving delay  init  settled settle head  burst pause sight turn  cover coverHP idle
	EasyBots   = MakeDifficulty(0.60f,   4.0f,  0.25f, 9.0f, 3.2f,   1.4f,  0.0f,  0.9f, 0.6f, 55.0f, 0.25f, 0.15f, 0.3f,  4.0f);
	// Lot 22: Normal slower to shoot and to settle (0.35 s, 7 and 2 degrees in 0.9 s before): with bots that now tell each
	// other where the enemy is, the player lived 20 s on average against it, under the 25 s aimed at, and half of his
	// deaths came within two seconds of the first shot. It stays above Easy on every value
	NormalBots = MakeDifficulty(0.45f,   2.0f,  0.10f, 8.5f, 2.7f,   1.15f, 0.04f, 0.6f, 0.4f, 65.0f, 0.6f,  0.45f, 0.45f, 2.5f);
	HardBots   = MakeDifficulty(0.20f,   0.9f,  0.0f,  5.0f, 1.1f,   0.5f,  0.12f, 0.45f, 0.25f, 75.0f, 0.95f, 0.8f, 0.6f,  1.5f);
	// Lot 17: Hard is stronger than in Lot 16 (better positions and flanks, steadier aim), Elite the top level. Reaction times
	// stay human (0.18 s for Elite), aim never perfect (an error that settles, never zero), no sight through walls
	HardBots   = MakeDifficulty(0.24f,   0.8f,  0.0f,  4.5f, 0.9f,   0.45f, 0.14f, 0.5f,  0.22f, 75.0f, 0.95f, 0.8f, 0.55f, 1.5f);
	EliteBots  = MakeDifficulty(0.18f,   0.55f, 0.0f,  3.8f, 0.65f,  0.35f, 0.2f,  0.45f, 0.18f, 80.0f, 1.0f,  0.9f, 0.6f,  1.2f);

	//               spot  half    memory hearing decision flank reposition support preaim crouch exposure
	SetTactics(EasyBots,   1.6f, 1800.0f, 4.0f, 450.0f, 1.2f,   0.0f,  0.0f,  0.1f,  0.0f,  0.0f,  0.0f);
	SetTactics(NormalBots, 2.4f, 2400.0f, 6.0f, 300.0f, 0.9f,   0.15f, 5.0f,  0.35f, 0.25f, 0.2f,  0.3f);
	SetTactics(HardBots,   3.4f, 3000.0f, 8.0f, 220.0f, 0.6f,   0.35f, 3.5f,  0.6f,  0.6f,  0.5f,  0.6f);
	SetTactics(EliteBots,  4.2f, 3600.0f, 10.0f, 150.0f, 0.45f, 0.55f, 2.6f,  0.85f, 0.85f, 0.7f,  0.85f);

	// Lot 18: behaviors. Easy stays simple (no strafe, rare push, no trade); Elite side-steps, pushes the enemies it hurt
	// or hears reloading, answers the death of an ally and spreads over the lanes. The aim and the reaction times above
	// are unchanged: the difference is in the decisions
	//                          strafe push  cover-under-fire predict lanes trade
	SetBehaviors(EasyBots,      0.0f,  0.05f, 0.05f,          0.0f,   0.2f,  0.0f);
	SetBehaviors(NormalBots,    0.15f, 0.2f,  0.25f,          0.3f,   0.5f,  0.25f);
	SetBehaviors(HardBots,      0.4f,  0.45f, 0.5f,           0.7f,   0.7f,  0.55f);
	SetBehaviors(EliteBots,     0.65f, 0.75f, 0.65f,          1.0f,   0.85f, 0.85f);

	// Lot 22: how many bots bring their full aim on the player at the same time, and how wide the others shoot
	EasyBots.PlayerFocusHolders = 1;
	EasyBots.UnfocusedAimScale = 2.6f;
	NormalBots.PlayerFocusHolders = 1;
	NormalBots.UnfocusedAimScale = 2.4f;
	HardBots.PlayerFocusHolders = 2;
	HardBots.UnfocusedAimScale = 2.0f;
	EliteBots.PlayerFocusHolders = 3;
	EliteBots.UnfocusedAimScale = 1.6f;

	// Lot 23: the bots take a moment longer to react to the player and to settle their aim on him. With the profiles of
	// players of Lot 23 (a human of average level reacts in 0.35 to 0.55 s), every level of player lived 19 to 23 s on R4
	// in team deathmatch, under the 25 s aimed at, and most deaths came in a fight the player was in
	EasyBots.PlayerReactionScale = 1.5f;
	EasyBots.PlayerSettleScale = 1.9f;
	NormalBots.PlayerReactionScale = 1.45f;
	NormalBots.PlayerSettleScale = 1.8f;
	HardBots.PlayerReactionScale = 1.15f;
	HardBots.PlayerSettleScale = 1.25f;
}

const UShooterBalanceData* UShooterBalanceData::Get()
{
	static TWeakObjectPtr<const UShooterBalanceData> Cached;

	if (const UShooterBalanceData* Asset = Cached.Get())
	{
		return Asset;
	}

	if (const UShooterBalanceData* Asset = LoadObject<UShooterBalanceData>(nullptr, AssetPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Cached = Asset;
		return Asset;
	}

	// no asset: the defaults of the lot
	return GetDefault<UShooterBalanceData>();
}

const FShooterWeaponBalance* UShooterBalanceData::FindWeapon(const UClass* WeaponClass) const
{
	if (!WeaponClass)
	{
		return nullptr;
	}

	// the most derived entry wins: a child Blueprint can have its own line
	const FShooterWeaponBalance* Best = nullptr;
	int32 BestDepth = -1;

	for (const FShooterWeaponBalance& Entry : Weapons)
	{
		const UClass* EntryClass = Entry.Weapon.LoadSynchronous();

		if (EntryClass && WeaponClass->IsChildOf(EntryClass))
		{
			int32 Depth = 0;
			for (const UClass* It = EntryClass; It; It = It->GetSuperClass())
			{
				++Depth;
			}

			if (Depth > BestDepth)
			{
				Best = &Entry;
				BestDepth = Depth;
			}
		}
	}

	return Best;
}

TArray<TSoftClassPtr<AShooterWeapon>> UShooterBalanceData::GetPrimaryOptions(const FShooterClassInfo& Info)
{
	TArray<TSoftClassPtr<AShooterWeapon>> Options;

	for (const TSoftClassPtr<AShooterWeapon>& Option : Info.PrimaryOptions)
	{
		if (!Option.IsNull())
		{
			Options.AddUnique(Option);
		}
	}

	if (Options.IsEmpty() && !Info.PrimaryWeapon.IsNull())
	{
		Options.Add(Info.PrimaryWeapon);
	}

	return Options;
}

const FShooterClassInfo* UShooterBalanceData::FindClass(FName ClassId) const
{
	return Classes.FindByPredicate([ClassId](const FShooterClassInfo& Info) { return Info.Id == ClassId; });
}

const FShooterBotDifficultyParams& UShooterBalanceData::GetDifficulty(EShooterBotDifficulty Difficulty) const
{
	switch (Difficulty)
	{
	case EShooterBotDifficulty::Easy: return EasyBots;
	case EShooterBotDifficulty::Hard: return HardBots;
	case EShooterBotDifficulty::Elite: return EliteBots;
	default: return NormalBots;
	}
}

EShooterHitZone UShooterBalanceData::GetHitZone(FName BoneName)
{
	const FString Bone = BoneName.ToString().ToLower();

	if (Bone.Contains(TEXT("head")))
	{
		return EShooterHitZone::Head;
	}

	static const TCHAR* LimbParts[] = { TEXT("upperarm"), TEXT("lowerarm"), TEXT("hand"), TEXT("thigh"), TEXT("calf"), TEXT("foot"), TEXT("ball"),
		TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky"), TEXT("thumb") };

	for (const TCHAR* Part : LimbParts)
	{
		if (Bone.Contains(Part))
		{
			return EShooterHitZone::Limb;
		}
	}

	// pelvis, spine, neck, clavicles: the body
	return EShooterHitZone::Body;
}

#undef LOCTEXT_NAMESPACE
