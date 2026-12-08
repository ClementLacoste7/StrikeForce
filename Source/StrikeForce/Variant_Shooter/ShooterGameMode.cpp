// Copyright Epic Games, Inc. All Rights Reserved.


#include "Variant_Shooter/ShooterGameMode.h"
#include "ShooterProgression.h"
#include "ShooterGameState.h"
#include "ShooterNPC.h"
#include "ShooterCharacter.h"
#include "ShooterPlayerController.h"
#include "StrikeForceGameInstance.h"
#include "ShooterBalanceData.h"
#include "ShooterWeapon.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/PlayerController.h"
#include "ShooterOperatorData.h"
#include "ShooterAIController.h"
#include "ShooterSquadSubsystem.h"
#include "NavigationSystem.h"
#include "NavigationPath.h"
#include "Engine/TargetPoint.h"
#include "Components/CapsuleComponent.h"
#include "Misc/CommandLine.h"
#include "TimerManager.h"
#include "ShooterWeapon.h"
#include "ShooterFlag.h"
#include "Audio/StrikeForceAnnouncer.h"
#include "ShooterMatchEndUI.h"
#include "ShooterWeather.h"
#include "StrikeForce.h"

AShooterGameMode::AShooterGameMode()
{
	// match data lives in the shooter game state
	GameStateClass = AShooterGameState::StaticClass();

	// Lot 14: difficulties. Normal keeps the bots exactly as designed in their Blueprint. Easy and Hard only change how they
	// aim and react: never their health nor their damage
	EasyBots.AimVarianceScale = 1.7f;
	EasyBots.ReactionTime = 0.7f;
	EasyBots.MovingTargetPenalty = 6.0f;
	EasyBots.ExtraShotDelay = 0.3f;
	EasyBots.AimHeightOffset = -10.0f;

	HardBots.AimVarianceScale = 0.55f;
	HardBots.ReactionTime = 0.0f;
	HardBots.MovingTargetPenalty = 0.0f;
	HardBots.ExtraShotDelay = 0.0f;
	HardBots.AimHeightOffset = 25.0f;
}

bool AShooterGameMode::IsQuickMatchAllowed(const FString& Options)
{
	return FParse::Param(FCommandLine::Get(), TEXT("SFQuickMatch")) || UGameplayStatics::HasOption(Options, TEXT("QuickMatch"));
}

const FShooterBotDifficultyParams& AShooterGameMode::GetBotDifficultyParams() const
{
	// Lot 16: the three difficulties live in the balance data asset (DA_SF_Balance). EasyBots, NormalBots and HardBots of the
	// game mode are kept for older Blueprints but no longer used
	return UShooterBalanceData::Get()->GetDifficulty(MatchSettings.Difficulty);
}

void AShooterGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);

	UStrikeForceGameInstance* GameInstance = Cast<UStrikeForceGameInstance>(GetGameInstance());

	// the previous rules of the Blueprint, for a level played without the Strike Force game instance
	MatchSettings = FShooterMatchSettings();
	MatchSettings.ScoreLimit = TargetScore;
	MatchSettings.TimeLimitMinutes = FMath::Max(1, FMath::RoundToInt(MatchDuration / 60.0f));

	if (GameInstance)
	{
		if (GameInstance->IsMatchRequested())
		{
			// a match launched from the setup screen, or its replay
			MatchSettings = GameInstance->GetMatchSettings();
		}
		else if (IsQuickMatchAllowed(Options))
		{
			// automated tests: the settings of the game instance, changed by the options of the URL
			MatchSettings = GameInstance->GetMatchSettings();

			// the map is the level being played (its name on the scoreboard, its bot limit)
			const FString LevelPackage = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
			for (const FShooterMapInfo& Map : GameInstance->GetMaps())
			{
				if (Map.Level.ToSoftObjectPath().GetLongPackageName() == LevelPackage)
				{
					MatchSettings.MapId = Map.Id;
				}
			}

			// Lot 16: class of the player (Assault, Scout, Sniper)
			const FString PlayerClass = UGameplayStatics::ParseOption(Options, TEXT("Class"));
			if (!PlayerClass.IsEmpty())
			{
				GameInstance->SetSelectedClass(FName(*PlayerClass));
			}

			// Lot 24, demo films: the level of the player (?AutoLevel=8 unlocks every weapon) and the primary weapon of its
			// class (?Primary=2: the third one, the shotgun of the Scout or the machine gun of the Assault)
			const FString AutoLevel = UGameplayStatics::ParseOption(Options, TEXT("AutoLevel"));
			if (!AutoLevel.IsEmpty())
			{
				if (UShooterProgression* Progression = GameInstance->GetSubsystem<UShooterProgression>())
				{
					Progression->TestSetTotalXP(UShooterProgression::GetXPForLevel(FCString::Atoi(*AutoLevel)));
				}
			}

			const FString Primary = UGameplayStatics::ParseOption(Options, TEXT("Primary"));
			if (!Primary.IsEmpty())
			{
				GameInstance->SetSelectedPrimaryIndex(GameInstance->GetSelectedClassId(), FCString::Atoi(*Primary));
			}

			const FString Mode = UGameplayStatics::ParseOption(Options, TEXT("Mode"));
			if (Mode == TEXT("DM"))
			{
				MatchSettings.Mode = EShooterMatchMode::Deathmatch;
			}
			else if (Mode == TEXT("TDM"))
			{
				MatchSettings.Mode = EShooterMatchMode::TeamDeathmatch;
			}
			else if (Mode == TEXT("DOM"))
			{
				MatchSettings.Mode = EShooterMatchMode::Domination;
			}

			const FString Difficulty = UGameplayStatics::ParseOption(Options, TEXT("Difficulty"));
			if (Difficulty == TEXT("Easy"))
			{
				MatchSettings.Difficulty = EShooterBotDifficulty::Easy;
			}
			else if (Difficulty == TEXT("Elite"))
			{
				MatchSettings.Difficulty = EShooterBotDifficulty::Elite;
			}
			else if (Difficulty == TEXT("Hard"))
			{
				MatchSettings.Difficulty = EShooterBotDifficulty::Hard;
			}

			MatchSettings.BotCount = UGameplayStatics::GetIntOption(Options, TEXT("Bots"), MatchSettings.BotCount);

			const int32 Score = UGameplayStatics::GetIntOption(Options, TEXT("Score"), MatchSettings.bUseScoreLimit ? MatchSettings.ScoreLimit : 0);
			MatchSettings.bUseScoreLimit = Score > 0;
			MatchSettings.ScoreLimit = Score > 0 ? Score : MatchSettings.ScoreLimit;

			const int32 Minutes = UGameplayStatics::GetIntOption(Options, TEXT("Time"), MatchSettings.bUseTimeLimit ? MatchSettings.TimeLimitMinutes : 0);
			MatchSettings.bUseTimeLimit = Minutes > 0;
			MatchSettings.TimeLimitMinutes = Minutes > 0 ? Minutes : MatchSettings.TimeLimitMinutes;

			MatchSettings = GameInstance->SanitizeSettings(MatchSettings);
			bNoAllyBots = UGameplayStatics::HasOption(Options, TEXT("NoAllies"));

			// a replay of a quick match keeps its settings
			GameInstance->SetMatchSettings(MatchSettings);
		}
		else
		{
			// Play in the editor on a match level, or a level opened by hand: the game starts on the main menu
			bRedirectToMenu = true;
			UE_LOG(LogStrikeForce, Log, TEXT("'%s': no match launched from the menu, going to the main menu."), *MapName);
		}
	}

	// Lot 22: the automatic player, asked by the URL
	if (GameInstance && UGameplayStatics::HasOption(Options, TEXT("AutoPlay")))
	{
		GameInstance->bAutoPlay = true;
		GameInstance->AutoPlayTag = UGameplayStatics::ParseOption(Options, TEXT("AutoTag"));
		GameInstance->bAutoPlayQuit = UGameplayStatics::HasOption(Options, TEXT("AutoQuit"));
		GameInstance->bAutoPlayIdle = UGameplayStatics::HasOption(Options, TEXT("AutoIdle"));

		const FString Shots = UGameplayStatics::ParseOption(Options, TEXT("AutoShots"));
		GameInstance->AutoPlayShotInterval = Shots.IsEmpty() ? 2.0f : FCString::Atof(*Shots);

		const FString Skill = UGameplayStatics::ParseOption(Options, TEXT("AutoSkill"));
		GameInstance->AutoPlaySkill = Skill.IsEmpty() ? 0.5f : FCString::Atof(*Skill);
		GameInstance->AutoPlayProfile = UGameplayStatics::ParseOption(Options, TEXT("AutoProfile"));

		const FString Loop = UGameplayStatics::ParseOption(Options, TEXT("AutoLoop"));
		GameInstance->AutoPlayLoopMinutes = Loop.IsEmpty() ? 0.0f : FCString::Atof(*Loop);
		GameInstance->AutoPlayLoopStart = FPlatformTime::Seconds();
		GameInstance->AutoPlayMatchIndex = 0;
		GameInstance->bAutoPlayRotate = UGameplayStatics::HasOption(Options, TEXT("AutoRotate"));
		// Lot 24: the sound of the match recorded to a file (the demo videos are filmed outside the game)
		GameInstance->bAutoPlayAudio = UGameplayStatics::HasOption(Options, TEXT("AutoAudio"));
		// Lot 24: no interface on the screen (the stills of the demo)
		GameInstance->bAutoPlayNoHUD = UGameplayStatics::HasOption(Options, TEXT("AutoNoHUD"));
		// Lot 24: the screenshots as JPEG (the films of the demo: a frame at every frame, 4 GB a match instead of 30 in PNG)
		GameInstance->bAutoPlayJpeg = UGameplayStatics::HasOption(Options, TEXT("AutoJpg"));
		// Lot 24: the tour of the review cameras of the level (the stills of the demo)
		const FString Tour = UGameplayStatics::ParseOption(Options, TEXT("AutoTour"));
		GameInstance->AutoPlayTourHold = Tour.IsEmpty() ? 0.0f : FMath::Max(FCString::Atof(*Tour), 0.5f);
		// Lot 24: memory reports during an endurance
		const FString MemReport = UGameplayStatics::ParseOption(Options, TEXT("AutoMemReport"));
		GameInstance->AutoPlayMemReportEvery = MemReport.IsEmpty() ? 0 : FCString::Atoi(*MemReport);
	}

	// the rules of this match. 0: no limit
	TargetScore = MatchSettings.bUseScoreLimit ? MatchSettings.ScoreLimit : 0;
	MatchDuration = MatchSettings.bUseTimeLimit ? MatchSettings.TimeLimitMinutes * 60.0f : 0.0f;
}

void AShooterGameMode::PreloadBotAssets()
{
	PreloadedBotAssets.Reset();
	const double Start = FPlatformTime::Seconds();

	if (const UShooterBalanceData* Balance = UShooterBalanceData::Get())
	{
		for (const FShooterClassInfo& Info : Balance->Classes)
		{
			TArray<TSoftClassPtr<AShooterWeapon>> Weapons = UShooterBalanceData::GetPrimaryOptions(Info);
			Weapons.Add(Info.PrimaryWeapon);
			Weapons.Add(Info.SecondaryWeapon);

			for (const TSoftClassPtr<AShooterWeapon>& Weapon : Weapons)
			{
				if (UClass* Loaded = Weapon.IsNull() ? nullptr : Weapon.LoadSynchronous())
				{
					PreloadedBotAssets.AddUnique(Loaded);
				}
			}
		}
	}

	if (const UShooterOperatorData* Operators = UShooterOperatorData::Get())
	{
		for (const FShooterOperatorSkin& Skin : Operators->Skins)
		{
			if (USkeletalMesh* Body = Skin.Body.IsNull() ? nullptr : Skin.Body.LoadSynchronous())
			{
				PreloadedBotAssets.AddUnique(Body);
			}

			if (UClass* Anim = Skin.RetargetAnimClass.IsNull() ? nullptr : Skin.RetargetAnimClass.LoadSynchronous())
			{
				PreloadedBotAssets.AddUnique(Anim);
			}

			for (const FShooterOperatorMaterial& Entry : Skin.Materials)
			{
				if (UMaterialInterface* Material = Entry.Material.IsNull() ? nullptr : Entry.Material.LoadSynchronous())
				{
					PreloadedBotAssets.AddUnique(Material);
				}
			}
		}

		for (const TSoftObjectPtr<UMaterialInterface>& Material : { Operators->TeamMarkerMaterial, Operators->HiddenSlotMaterial })
		{
			if (UMaterialInterface* Loaded = Material.IsNull() ? nullptr : Material.LoadSynchronous())
			{
				PreloadedBotAssets.AddUnique(Loaded);
			}
		}
	}

	// the streaks, which the bots call too: the aircraft and its bombs, the drone, their sounds (loaded at their first use,
	// then let go between two of them)
	static const TCHAR* StreakAssets[] = {
		TEXT("/Game/Weapons/Shared/Streaks/SM_SF_StrikeAircraft.SM_SF_StrikeAircraft"), TEXT("/Game/Weapons/Shared/Streaks/SM_SF_Bomb.SM_SF_Bomb"),
		TEXT("/Game/Weapons/Shared/Streaks/M_SF_Aircraft_Dark.M_SF_Aircraft_Dark"), TEXT("/Game/Weapons/Shared/Streaks/SM_SF_Drone.SM_SF_Drone"),
		TEXT("/Game/Audio/Streaks/SW_SF_Airstrike_Approach.SW_SF_Airstrike_Approach"), TEXT("/Game/Audio/Streaks/SW_SF_Explosion.SW_SF_Explosion"),
		TEXT("/Game/Audio/Streaks/SW_SF_Debris_Fall.SW_SF_Debris_Fall"), TEXT("/Game/Audio/Streaks/SW_SF_Bomb_Whistle.SW_SF_Bomb_Whistle"),
		TEXT("/Game/Audio/Streaks/SW_SF_Drone_Loop.SW_SF_Drone_Loop"), TEXT("/Game/Audio/Weapons/SCUE_Rifle_Fire_3P.SCUE_Rifle_Fire_3P"),
		TEXT("/Game/Weapons/Shared/Audio/ATT_SF_Gunshot.ATT_SF_Gunshot") };

	for (const TCHAR* Path : StreakAssets)
	{
		if (UObject* Loaded = StaticLoadObject(UObject::StaticClass(), nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			PreloadedBotAssets.AddUnique(Loaded);
		}
	}

	UE_LOG(LogStrikeForce, Log, TEXT("Bot assets preloaded: %d in %.0f ms."), PreloadedBotAssets.Num(), (FPlatformTime::Seconds() - Start) * 1000.0);
}

void AShooterGameMode::StartPlay()
{
	// Lot 23: the wind of the map for its materials (water, flags, grass), also on the maps without a weather actor
	AShooterWeather::PushWorldWind(this);

	// Lot 24: no loading in the middle of the match when a bot respawns
	PreloadBotAssets();

	// the match spawns its own bots: the ones placed in the level only give their class. They haven't begun play yet
	TArray<AShooterNPC*> PlacedBots;

	for (TActorIterator<AShooterNPC> It(GetWorld()); It; ++It)
	{
		PlacedBots.Add(*It);
	}

	for (AShooterNPC* PlacedBot : PlacedBots)
	{
		if (!BotClass)
		{
			BotClass = PlacedBot->GetClass();
		}

		// a bot placed in the level already has its AI controller (Auto Possess AI): remove both
		if (AController* BotController = PlacedBot->GetController())
		{
			BotController->Destroy();
		}

		PlacedBot->Destroy();
	}

	if (!BotClass)
	{
		BotClass = LoadClass<AShooterNPC>(nullptr, TEXT("/Game/Variant_Shooter/Blueprints/AI/BP_ShooterNPC.BP_ShooterNPC_C"));
	}

	// Lot 17: the spawn points of the rotation, before the first spawns
	if (!bRedirectToMenu)
	{
		BuildDynamicSpawnPoints();
	}

	Super::StartPlay();

	if (bRedirectToMenu)
	{
		// next frame: the level must be fully started before another one is opened
		GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			if (UStrikeForceGameInstance* GameInstance = Cast<UStrikeForceGameInstance>(GetGameInstance()))
			{
				GameInstance->ReturnToMainMenu();
			}
		}));
	}
}

void AShooterGameMode::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);

	// the player only goes through this level on the way to the menu: nothing of it is shown
	if (bRedirectToMenu && NewPlayer && NewPlayer->PlayerCameraManager)
	{
		NewPlayer->PlayerCameraManager->SetManualCameraFade(1.0f, FLinearColor::Black, false);
	}
}

bool AShooterGameMode::ReadyToStartMatch_Implementation()
{
	return !bRedirectToMenu && Super::ReadyToStartMatch_Implementation();
}

void AShooterGameMode::HandleMatchHasStarted()
{
	// spawns the players and begins play on the actors
	Super::HandleMatchHasStarted();

	// reset the scores and start the countdown
	if (AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>())
	{
		ShooterGameState->InitMatch(MatchSettings.Mode, TargetScore, MatchDuration);

	} else {

		UE_LOG(LogStrikeForce, Error, TEXT("'%s' requires a game state derived from AShooterGameState. Scores and match result won't be tracked."), *GetNameSafe(this));
	}

	if (MatchDuration > 0.0f)
	{
		GetWorldTimerManager().SetTimer(MatchTimer, this, &AShooterGameMode::OnMatchTimeExpired, MatchDuration, false);
	}

	// Lot 21: the progression of the player opens the match: nothing earned yet
	if (UShooterProgression* Progression = UShooterProgression::Get(this))
	{
		Progression->BeginMatch();
	}

	SpawnMatchBots();

	// Lot 21: the flags of a Domination match
	LeadingTeam = INDEX_NONE;
	LastLeadLineTime = -1000.0;

	if (IsDomination())
	{
		SpawnFlags();
	}

	// Lot 21: the lines of the announcer are loaded now, not when they are first said
	UStrikeForceAnnouncer::Preload(this);

	// Lot 21: the announcer opens the match once the player stands in it, and warns of the last minute
	GetWorldTimerManager().SetTimer(MatchStartLineTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
	{
		UStrikeForceAnnouncer::Say(this, IsDomination() ? EStrikeForceAnnouncerLine::MatchStartDomination
			: (IsTeamMode() ? EStrikeForceAnnouncerLine::MatchStartTeam : EStrikeForceAnnouncerLine::MatchStartSolo));
	}), 1.5f, false);

	if (MatchDuration > 90.0f)
	{
		GetWorldTimerManager().SetTimer(LastMinuteTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			UStrikeForceAnnouncer::Say(this, EStrikeForceAnnouncerLine::LastMinute);
		}), MatchDuration - 60.0f, false);
	}

	UE_LOG(LogStrikeForce, Log, TEXT("Match started: mode %s, %d bots, difficulty %d, time limit %.0f s, score limit %d (0: none)."),
		IsDomination() ? TEXT("domination") : (IsTeamMode() ? TEXT("team deathmatch") : TEXT("deathmatch")), MatchSettings.BotCount,
		static_cast<int32>(MatchSettings.Difficulty), MatchDuration, TargetScore);
}

void AShooterGameMode::GetFlagLocations(TArray<FVector>& OutLocations) const
{
	OutLocations.Reset();

	// the points of the level, in the order of their names (A, B, C)
	TArray<const ATargetPoint*> Points;

	for (TActorIterator<ATargetPoint> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(FlagPointTag))
		{
			Points.Add(*It);
		}
	}

	Points.Sort([](const ATargetPoint& A, const ATargetPoint& B) { return A.GetName() < B.GetName(); });

	for (const ATargetPoint* Point : Points)
	{
		OutLocations.Add(Point->GetActorLocation());
	}

	if (!OutLocations.IsEmpty())
	{
		return;
	}

	// a level without flag points: three flags across the middle of the map, at equal distance from the two bases. The side
	// flags stand as far out as the roam points and the player starts of the level go, a little inside
	if (!bHasTeamBases)
	{
		return;
	}

	const FVector Middle = (TeamBases[0] + TeamBases[1]) * 0.5f;
	const FVector Axis = (TeamBases[1] - TeamBases[0]).GetSafeNormal2D();
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Axis);
	float Reach[2] = { 0.0f, 0.0f };

	auto Widen = [&](const FVector& Location)
	{
		const float Across = static_cast<float>(FVector::DotProduct(Location - Middle, Side));
		Reach[Across < 0.0f ? 0 : 1] = FMath::Max(Reach[Across < 0.0f ? 0 : 1], FMath::Abs(Across));
	};

	for (TActorIterator<ATargetPoint> It(GetWorld()); It; ++It)
	{
		Widen(It->GetActorLocation());
	}

	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
	{
		Widen(It->GetActorLocation());
	}

	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());

	for (const float Across : { Reach[1] * 0.62f, 0.0f, -Reach[0] * 0.62f })
	{
		FVector Location = Middle + Side * Across;
		FNavLocation OnNav;

		// on the navigation, where the fighters can stand: the nearest ground, else any reachable point around
		if (NavSystem && (NavSystem->ProjectPointToNavigation(Location, OnNav, FVector(500.0f, 500.0f, 600.0f))
			|| NavSystem->GetRandomReachablePointInRadius(Location, 1200.0f, OnNav)))
		{
			Location = OnNav.Location;
		}

		OutLocations.Add(Location);
	}
}

void AShooterGameMode::SpawnFlags()
{
	AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>();
	TArray<FVector> Locations;
	GetFlagLocations(Locations);

	if (!ShooterGameState || Locations.IsEmpty())
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s': no place for the flags of the Domination match."), *GetNameSafe(this));
		return;
	}

	for (int32 Index = 0; Index < Locations.Num(); ++Index)
	{
		// the foot of the pole on the ground under the point
		FVector Location = Locations[Index];
		FHitResult Hit;

		if (GetWorld()->LineTraceSingleByChannel(Hit, Location + FVector(0.0f, 0.0f, 150.0f), Location - FVector(0.0f, 0.0f, 400.0f), ECC_Visibility))
		{
			Location = Hit.ImpactPoint;
		}

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		SpawnParams.CustomPreSpawnInitalization = [Index](AActor* Actor)
		{
			if (AShooterFlag* Flag = Cast<AShooterFlag>(Actor))
			{
				Flag->SetFlagIndex(Index);
			}
		};

		if (AShooterFlag* Flag = GetWorld()->SpawnActor<AShooterFlag>(AShooterFlag::StaticClass(), FTransform(Location), SpawnParams))
		{
			ShooterGameState->RegisterFlag(Flag);
			UE_LOG(LogStrikeForce, Log, TEXT("Domination: flag %s at %s."), *Flag->GetLetter().ToString(), *Location.ToCompactString());
		}
	}

	GetWorldTimerManager().SetTimer(DominationTimer, this, &AShooterGameMode::OnDominationScoreTick, DominationScoreInterval, true);
}

void AShooterGameMode::OnDominationScoreTick()
{
	AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>();

	if (!IsMatchInProgress() || !ShooterGameState)
	{
		return;
	}

	int32 Scores[2] = { ShooterGameState->GetTeamScore(0), ShooterGameState->GetTeamScore(1) };

	for (const AShooterFlag* Flag : ShooterGameState->GetFlags())
	{
		if (Flag && (Flag->GetOwnerTeam() == 0 || Flag->GetOwnerTeam() == 1))
		{
			Scores[Flag->GetOwnerTeam()] = ShooterGameState->AddTeamPoint(static_cast<uint8>(Flag->GetOwnerTeam()));
		}
	}

	UpdateLead();

	// both teams may reach the limit on the same count: the higher score wins, equal scores are a draw (HandleMatchHasEnded)
	if (TargetScore > 0 && FMath::Max(Scores[0], Scores[1]) >= TargetScore)
	{
		EndMatch();
	}
}

void AShooterGameMode::UpdateLead()
{
	const AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>();
	const AShooterPlayerController* LocalPlayer = Cast<AShooterPlayerController>(GetWorld()->GetFirstPlayerController());

	if (!ShooterGameState || !LocalPlayer || !IsTeamMode())
	{
		return;
	}

	const int32 Score0 = ShooterGameState->GetTeamScore(0);
	const int32 Score1 = ShooterGameState->GetTeamScore(1);
	const int32 NewLeader = Score0 > Score1 ? 0 : (Score1 > Score0 ? 1 : INDEX_NONE);

	if (NewLeader == LeadingTeam || NewLeader == INDEX_NONE)
	{
		// equal scores say nothing: the lead is the last team that had it
		return;
	}

	const bool bFirstLead = LeadingTeam == INDEX_NONE;
	LeadingTeam = NewLeader;

	// the first point of the match is not a change of lead, and the voice does not follow every swing of a close match
	const double Now = GetWorld()->GetTimeSeconds();

	if (!bFirstLead && Now - LastLeadLineTime > 20.0)
	{
		LastLeadLineTime = Now;
		UStrikeForceAnnouncer::Say(this, NewLeader == static_cast<int32>(LocalPlayer->GetPlayerTeamByte()) ? EStrikeForceAnnouncerLine::LeadTaken : EStrikeForceAnnouncerLine::LeadLost);
	}
}

void AShooterGameMode::NotifyFlagCaptured(AShooterFlag* Flag, int32 PreviousOwner, const TArray<APawn*>& Capturers)
{
	AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>();

	if (!Flag || !ShooterGameState || !IsMatchInProgress())
	{
		return;
	}

	for (const APawn* Capturer : Capturers)
	{
		ShooterGameState->AddCapture(Capturer, CapturePoints);
	}

	UE_LOG(LogStrikeForce, Log, TEXT("Domination: flag %s taken by team %d (was %d), %d in the zone. Flags held: %d - %d."), *Flag->GetLetter().ToString(),
		Flag->GetOwnerTeam(), PreviousOwner, Capturers.Num(), ShooterGameState->GetFlagsHeld(0), ShooterGameState->GetFlagsHeld(1));

	// the bots heading for this flag choose again
	AShooterAIController::NotifyObjectiveChanged(GetWorld());

	// message, sound, voice and experience of the local player
	if (AShooterPlayerController* LocalPlayer = Cast<AShooterPlayerController>(GetWorld()->GetFirstPlayerController()))
	{
		LocalPlayer->HandleFlagCaptured(Flag, PreviousOwner, Capturers.Contains(LocalPlayer->GetPawn()));
	}
}

void AShooterGameMode::SpawnMatchBots()
{
	if (!BotClass)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' has no bot class: no bot in this match."), *GetNameSafe(this));
		return;
	}

	int32 AllyBots = 0;
	int32 EnemyBots = 0;
	MatchSettings.GetTeamSizes(AllyBots, EnemyBots);

	if (bNoAllyBots)
	{
		EnemyBots += AllyBots;
		AllyBots = 0;
	}

	// alternate the teams, so a failed spawn doesn't leave one team empty
	int32 SpawnedAllies = 0;
	int32 SpawnedEnemies = 0;

	for (int32 Index = 0; Index < AllyBots + EnemyBots; ++Index)
	{
		const bool bEnemy = (Index % 2 == 0) ? SpawnedEnemies < EnemyBots : SpawnedAllies >= AllyBots;

		// counted even if the spawn failed, so the teams keep their sizes
		(bEnemy ? SpawnedEnemies : SpawnedAllies)++;

		if (!SpawnBot(BotClass, bEnemy ? 1 : 0))
		{
			UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not spawn a bot of team %d."), *GetNameSafe(this), bEnemy ? 1 : 0);
		}
	}
}

AShooterNPC* AShooterGameMode::SpawnBot(TSubclassOf<AShooterNPC> InBotClass, uint8 Team)
{
	if (!InBotClass)
	{
		return nullptr;
	}

	TArray<APlayerStart*> PlayerStarts;
	GetSpawnCandidates(Team, PlayerStarts);

	if (PlayerStarts.IsEmpty())
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not spawn a bot: no player start found in the level."), *GetNameSafe(this));
		return nullptr;
	}

	// team and difficulty are set before the bot begins play (it registers in its team, its AI reads its aim settings)
	const FShooterBotDifficultyParams Difficulty = GetBotDifficultyParams();

	// Lot 16: each bot takes a class, like the player: its primary weapon (rifle, SMG or SR96 by the bot weights)
	TSubclassOf<AShooterWeapon> BotWeapon;
	FName BotClassId;

	if (const UStrikeForceGameInstance* GameInstance = Cast<UStrikeForceGameInstance>(GetGameInstance()))
	{
		FShooterClassInfo PickedClass;

		if (GameInstance->PickBotClass(PickedClass))
		{
			BotWeapon = PickedClass.PrimaryWeapon.LoadSynchronous();
			BotClassId = PickedClass.Id;
		}
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
	// Lot 17: an operator skin, different from the ones the other bots wear (team skins first in team deathmatch)
	TMap<FName, int32> SkinsInUse;
	for (TActorIterator<AShooterNPC> It(GetWorld()); It; ++It)
	{
		if (!It->IsDead() && !It->GetOperatorSkin().IsNone())
		{
			SkinsInUse.FindOrAdd(It->GetOperatorSkin())++;
		}
	}
	const FName BotSkin = UShooterOperatorData::Get()->PickBotSkin(IsTeamMode() ? static_cast<int32>(Team) : INDEX_NONE, SkinsInUse);

	SpawnParams.CustomPreSpawnInitalization = [Team, Difficulty, BotWeapon, BotClassId, BotSkin](AActor* Actor)
	{
		if (AShooterNPC* Bot = Cast<AShooterNPC>(Actor))
		{
			Bot->SetTeamByte(Team);
			Bot->SetDifficulty(Difficulty);
			Bot->SetOperatorSkin(BotSkin);

			if (BotWeapon)
			{
				Bot->SetWeaponClassOverride(BotWeapon, BotClassId);
			}
		}
	};

	for (APlayerStart* PlayerStart : PlayerStarts)
	{
		if (AShooterNPC* Bot = GetWorld()->SpawnActor<AShooterNPC>(InBotClass, PlayerStart->GetActorTransform(), SpawnParams))
		{
			RecordSpawn(PlayerStart, Bot, nullptr);
			return Bot;
		}
	}

	// every player start is blocked: spawn anyway so the match can go on
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	AShooterNPC* Forced = GetWorld()->SpawnActor<AShooterNPC>(InBotClass, PlayerStarts[0]->GetActorTransform(), SpawnParams);
	RecordSpawn(PlayerStarts[0], Forced, nullptr);
	return Forced;
}

void AShooterGameMode::HandleMatchHasEnded()
{
	Super::HandleMatchHasEnded();

	// stop the countdown and cancel the pending bot respawns
	GetWorldTimerManager().ClearTimer(MatchTimer);
	GetWorldTimerManager().ClearTimer(DominationTimer);
	GetWorldTimerManager().ClearTimer(LastMinuteTimer);
	GetWorldTimerManager().ClearTimer(MatchStartLineTimer);
	PendingBotRespawns.Empty();

	if (AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>())
	{
		if (IsTeamMode())
		{
			// the team with the highest score wins. Equal scores are a draw
			const int32 PlayerTeamScore = ShooterGameState->GetTeamScore(0);
			const int32 BotTeamScore = ShooterGameState->GetTeamScore(1);

			int32 WinningTeam = INDEX_NONE;

			if (PlayerTeamScore > BotTeamScore)
			{
				WinningTeam = 0;

			} else if (BotTeamScore > PlayerTeamScore) {

				WinningTeam = 1;
			}

			ShooterGameState->SetMatchResult(WinningTeam);

			UE_LOG(LogStrikeForce, Log, TEXT("Match ended. Winning team: %d (%d - %d)."), WinningTeam, PlayerTeamScore, BotTeamScore);
		}
		else
		{
			// deathmatch: the participant with the most eliminations wins. A shared first place is a draw
			const TArray<FShooterParticipant>& Participants = ShooterGameState->GetParticipants();
			const int32 TopKills = ShooterGameState->GetTopKills(false);

			int32 Winner = INDEX_NONE;
			int32 NumAtTop = 0;

			for (int32 Index = 0; Index < Participants.Num(); ++Index)
			{
				if (Participants[Index].Kills == TopKills)
				{
					Winner = Index;
					++NumAtTop;
				}
			}

			Winner = NumAtTop == 1 ? Winner : INDEX_NONE;
			ShooterGameState->SetMatchResult(INDEX_NONE, Winner);

			UE_LOG(LogStrikeForce, Log, TEXT("Deathmatch ended. Winner: %s with %d eliminations."),
				Participants.IsValidIndex(Winner) ? *Participants[Winner].DisplayName.ToString() : TEXT("none (draw)"), TopKills);
		}
	}

	// Lot 21: the progression of the player closes the match: result, experience, levels, unlocks. Before the result screen,
	// which shows it
	if (UShooterProgression* Progression = UShooterProgression::Get(this))
	{
		const AShooterGameState* ResultState = GetGameState<AShooterGameState>();
		const AShooterPlayerController* LocalPlayer = Cast<AShooterPlayerController>(GetWorld()->GetFirstPlayerController());
		bool bWon = false;

		if (ResultState && LocalPlayer)
		{
			bWon = IsTeamMode() ? ResultState->GetWinningTeam() == static_cast<int32>(LocalPlayer->GetPlayerTeamByte())
				: (ResultState->GetWinningParticipant() != INDEX_NONE && ResultState->GetWinningParticipant() == ResultState->GetLocalParticipantIndex());
		}

		Progression->EndMatch(bWon);

		// Lot 21: the last word of the announcer, over everything else
		const bool bDraw = ResultState && (IsTeamMode() ? ResultState->GetWinningTeam() == INDEX_NONE : ResultState->GetWinningParticipant() == INDEX_NONE);
		UStrikeForceAnnouncer::Say(this, bWon ? EStrikeForceAnnouncerLine::Victory : (bDraw ? EStrikeForceAnnouncerLine::Draw : EStrikeForceAnnouncerLine::Defeat), true);
	}

	// freeze the gameplay and show the result. Single player only: in multiplayer this will become a per player input lock
	for (FConstPlayerControllerIterator Iterator = GetWorld()->GetPlayerControllerIterator(); Iterator; ++Iterator)
	{
		APlayerController* PlayerController = Iterator->Get();

		if (PlayerController && PlayerController->GetPawn())
		{
			PlayerController->GetPawn()->DisableInput(PlayerController);
		}

		if (AShooterPlayerController* ShooterPC = Cast<AShooterPlayerController>(PlayerController))
		{
			ShooterPC->OnMatchEnded();
		}
	}

	// Lot 22: the last instant plays slowed under the result title, then the game stops under the board. The timer counts
	// in game time, which runs at the speed of the slow motion
	UGameplayStatics::SetGlobalTimeDilation(this, FinaleTimeDilation);

	GetWorldTimerManager().SetTimer(FinaleTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
	{
		UGameplayStatics::SetGlobalTimeDilation(this, 1.0f);
		UGameplayStatics::SetGamePaused(this, true);
	}), UShooterMatchEndUI::FinaleSeconds * FinaleTimeDilation, false);
}

void AShooterGameMode::OnMatchTimeExpired()
{
	EndMatch();
}

void AShooterGameMode::NotifyElimination(APawn* Victim, AController* KillerController, bool bHeadshot)
{
	// Lot 17: a dangerous sector for the spawns for a while
	if (Victim && GetWorld())
	{
		const FVector Where = Victim->GetActorLocation();
		RecentDeaths.Add(FVector4(Where.X, Where.Y, Where.Z, GetWorld()->GetTimeSeconds()));
		RecentDeaths.RemoveAll([Now = GetWorld()->GetTimeSeconds()](const FVector4& Death) { return Now - Death.W > 30.0; });

		// Lot 18: the allies of the victim nearby heard it: they may go after the shooter
		AShooterAIController::NotifyTeammateDown(Victim, KillerController ? KillerController->GetPawn() : nullptr);
	}

	// eliminations only count while the match is running, like the score
	if (!IsMatchInProgress())
	{
		return;
	}

	AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>();

	if (!ShooterGameState || !Victim)
	{
		return;
	}

	APawn* Killer = KillerController ? KillerController->GetPawn() : nullptr;

	// weapon of the killer: the one it holds
	const AShooterWeapon* Weapon = nullptr;

	if (const AShooterCharacter* KillerCharacter = Cast<AShooterCharacter>(Killer))
	{
		Weapon = KillerCharacter->GetCurrentWeapon();
	}
	else if (const AShooterNPC* KillerNPC = Cast<AShooterNPC>(Killer))
	{
		Weapon = KillerNPC->GetWeapon();
	}

	FText WeaponName;
	FName WeaponKey;

	if (Weapon)
	{
		WeaponName = Weapon->GetWeaponName();

		// BP_ShooterWeapon_SMG_C -> SMG
		FString ClassName = Weapon->GetClass()->GetName();
		ClassName.RemoveFromStart(TEXT("BP_ShooterWeapon_"));
		ClassName.RemoveFromEnd(TEXT("_C"));
		WeaponKey = FName(*ClassName);
	}

	ShooterGameState->RecordElimination(Victim, Killer, WeaponName, WeaponKey, bHeadshot);

	// Lot 21: experience, streak and assist of the local player
	if (AShooterPlayerController* LocalPlayer = Cast<AShooterPlayerController>(GetWorld()->GetFirstPlayerController()))
	{
		LocalPlayer->HandleMatchElimination(Victim, KillerController, bHeadshot);
	}

	// deathmatch: the first to the score limit wins
	if (!IsTeamMode() && TargetScore > 0)
	{
		const int32 KillerIndex = ShooterGameState->FindParticipant(Killer);

		if (ShooterGameState->GetParticipants().IsValidIndex(KillerIndex) && ShooterGameState->GetParticipants()[KillerIndex].Kills >= TargetScore)
		{
			EndMatch();
		}
	}
}

void AShooterGameMode::IncrementTeamScore(uint8 VictimTeamByte)
{
	// deaths only count while the match is running. Deathmatch has no team score: NotifyElimination ranks the players.
	// Lot 21: in Domination the score comes from the flags held
	if (!IsMatchInProgress() || !IsTeamMode() || IsDomination())
	{
		return;
	}

	if (VictimTeamByte >= ShooterTeams::NumTeams)
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("'%s' ignored a death from unknown team %d."), *GetNameSafe(this), VictimTeamByte);
		return;
	}

	AShooterGameState* ShooterGameState = GetGameState<AShooterGameState>();

	if (!ShooterGameState)
	{
		return;
	}

	// the point goes to the opposing team. The match HUD reads it from the game state
	const uint8 ScoringTeam = ShooterTeams::GetOpposingTeam(VictimTeamByte);
	const int32 Score = ShooterGameState->AddTeamPoint(ScoringTeam);

	UpdateLead();

	// has the team reached the target score?
	if (TargetScore > 0 && Score >= TargetScore)
	{
		EndMatch();
	}
}

void AShooterGameMode::ScheduleBotRespawn(TSubclassOf<AShooterNPC> InBotClass, uint8 Team)
{
	// no respawns once the match is over
	if (!IsMatchInProgress() || !InBotClass)
	{
		return;
	}

	// queue the bot. Lot 22: the delay depends on the team in Domination (the team that trails comes back sooner), so
	// each timer carries the number of its respawn instead of taking the head of the queue
	FShooterPendingBot& Pending = PendingBotRespawns.AddDefaulted_GetRef();
	Pending.BotClass = InBotClass;
	Pending.Team = Team;
	Pending.Id = NextPendingBotId++;

	float Delay = BotRespawnDelay;

	if (const UShooterSquadSubsystem* Squads = GetWorld()->GetSubsystem<UShooterSquadSubsystem>())
	{
		Delay *= Squads->GetRespawnScale(Team);
	}

	// SetTimer with a rate <= 0 clears the timer instead of firing it
	FTimerHandle RespawnTimer;
	GetWorldTimerManager().SetTimer(RespawnTimer, FTimerDelegate::CreateUObject(this, &AShooterGameMode::RespawnPendingBot, Pending.Id),
		FMath::Max(Delay, UE_KINDA_SMALL_NUMBER), false);
}

void AShooterGameMode::RespawnPendingBot(int32 PendingId)
{
	const int32 Index = PendingBotRespawns.IndexOfByPredicate([PendingId](const FShooterPendingBot& Entry) { return Entry.Id == PendingId; });

	// the queue was emptied since (end of the match)
	if (Index == INDEX_NONE)
	{
		return;
	}

	const FShooterPendingBot Pending = PendingBotRespawns[Index];
	PendingBotRespawns.RemoveAt(Index);

	// no respawns once the match is over
	if (!IsMatchInProgress())
	{
		return;
	}

	// the spawned bot gets its AI Controller automatically (Auto Possess AI)
	if (!SpawnBot(Pending.BotClass, Pending.Team))
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not respawn a bot of class '%s'."), *GetNameSafe(this), *GetNameSafe(Pending.BotClass));
	}
}

APawn* AShooterGameMode::SpawnPawnAtPlayerStart(TSubclassOf<APawn> PawnClass, AController* ForController, int32 TeamOverride)
{
	if (!PawnClass)
	{
		return nullptr;
	}

	// gather the player starts of the pawn's team, safest first. Lot 18: the team and the identity of the controller (the
	// player's respawn went through here without them: no rotation of his points, never recorded as the player's)
	TArray<APlayerStart*> PlayerStarts;
	const int32 Team = (TeamOverride != INDEX_NONE) ? TeamOverride : GetPawnClassTeam(PawnClass);
	GetSpawnCandidates(Team, PlayerStarts, ForController);

	if (ForController && ForController->IsPlayerController() && PlayerStarts.Num() > 0)
	{
		FString Best;
		for (int32 Index = 0; Index < FMath::Min(3, PlayerStarts.Num()); ++Index)
		{
			const FShooterSpawnRecord* Scored = LastScores.Find(PlayerStarts[Index]);
			Best += FString::Printf(TEXT(" #%d %s (%.0f)"), Index, *PlayerStarts[Index]->GetActorLocation().ToCompactString(), Scored ? Scored->Score : 0.0f);
		}
		UE_LOG(LogStrikeForce, Log, TEXT("Player respawn (team %d), best points:%s"), Team, *Best);
	}

	if (PlayerStarts.IsEmpty())
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not spawn '%s': no player start found in the level."), *GetNameSafe(this), *GetNameSafe(PawnClass));
		return nullptr;
	}

	// try the player starts in order, skipping the blocked ones
	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;

	for (APlayerStart* PlayerStart : PlayerStarts)
	{
		if (APawn* SpawnedPawn = GetWorld()->SpawnActor<APawn>(PawnClass, PlayerStart->GetActorTransform(), SpawnParams))
		{
			RecordSpawn(PlayerStart, SpawnedPawn, ForController);

			// Lot 24: the player faces the open side nearest to the facing of the point (the possession takes the rotation
			// of the character for the view)
			if (ForController && ForController->IsPlayerController())
			{
				SpawnedPawn->SetActorRotation(FRotator(0.0f, SpawnFacingYaw(SpawnedPawn->GetActorLocation(), static_cast<float>(SpawnedPawn->GetActorRotation().Yaw), Team, SpawnedPawn), 0.0f));
			}

			return SpawnedPawn;
		}
	}

	// every player start is blocked: spawn anyway so the match can go on
	UE_LOG(LogStrikeForce, Warning, TEXT("'%s': every player start is blocked, forcing the spawn of '%s'."), *GetNameSafe(this), *GetNameSafe(PawnClass));

	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	return GetWorld()->SpawnActor<APawn>(PawnClass, PlayerStarts[0]->GetActorTransform(), SpawnParams);
}

float AShooterGameMode::OpenFacingYaw(const FVector& Location, float Yaw, const AActor* Ignore) const
{
	// Lot 24: the review matches of the cycle 6 began, and some lives too, on a T-wall a meter away: the points of the map
	// face the other side of the map whatever stands in front of them. The eyes of a standing character are about 60 cm
	// over the middle of its capsule
	const FVector Eye = Location + FVector(0.0, 0.0, 60.0);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterOpenFacing), false, Ignore);
	float BestYaw = Yaw;
	float BestFree = -1.0f;

	for (const float Offset : { 0.0f, -20.0f, 20.0f, -40.0f, 40.0f, -60.0f, 60.0f, -90.0f, 90.0f, -120.0f, 120.0f })
	{
		const float Candidate = Yaw + Offset;
		FHitResult Hit;
		const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + FRotator(0.0f, Candidate, 0.0f).Vector() * 800.0f, ECC_Visibility, Params);
		const float Free = bHit ? static_cast<float>(Hit.Distance) : 800.0f;

		if (Free >= 600.0f)
		{
			return FRotator::NormalizeAxis(Candidate);
		}

		if (Free > BestFree)
		{
			BestFree = Free;
			BestYaw = Candidate;
		}
	}

	return FRotator::NormalizeAxis(BestYaw);
}

float AShooterGameMode::SpawnFacingYaw(const FVector& Location, float Yaw, int32 Team, const AActor* Ignore) const
{
	// Lot 24, cycle 35: the spawns of Varnovo and Dockside lie behind a line of T-walls with exits and baffles. The open
	// side nearest to the facing of the point was often along that line, the way out the other way: the view turned half
	// round within the first second and swept the T-wall in front, over the whole picture for 0.3 to 0.4 s (film_towndom_p
	// 142.7 and 158.6 s, film_dock_p 54.6 and 167.1 s). The player now faces the way out: along the path of the navigation
	// to the base of the other team, the farthest point of it in sight within 9 m, as the automatic player looks ahead,
	// else its first point past 1.5 m. SF_SPAWN_PATHFACE=0: the open side, as before
	static const bool bPathFaceOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_SPAWN_PATHFACE")) == TEXT("0");
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSystem = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;

	if (!bPathFaceOff && NavSystem && IsTeamMode() && bHasTeamBases && (Team == 0 || Team == 1))
	{
		// Lot 24, cycle 35: in team deathmatch the spawns are spread over the map, and the way to the other base often went
		// one way while the fight was the other: the automatic player, who goes where an ally fights, turned 150 to 170 degrees
		// in the first half second (C35_sv_dock). The way then leads to the nearest enemy an ally is fighting, past 9 m and
		// within 70 m, where the sounds of the fight come from. SF_SPAWN_FIGHTFACE=0: to the other base in every team mode, and in
		// domination too
		static const bool bFightFaceOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_SPAWN_FIGHTFACE")) == TEXT("0");
		FVector Destination = TeamBases[1 - Team];

		if (!bFightFaceOff && !IsDomination())
		{
			float Nearest = 7000.0f;

			for (TActorIterator<AShooterAIController> It(World); It; ++It)
			{
				const AActor* Engaged = It->GetCurrentTarget();
				const APawn* Ally = It->GetPawn();

				if (Engaged && Ally && Ally != Ignore && ShooterTeams::GetActorTeam(Ally) == Team)
				{
					const float Distance = static_cast<float>(FVector::Dist2D(Engaged->GetActorLocation(), Location));

					if (Distance > 900.0f && Distance < Nearest)
					{
						Nearest = Distance;
						Destination = Engaged->GetActorLocation();
					}
				}
			}
		}

		// Lot 24, cycle 35: in domination, the way to the flag a player of the team goes to take, the nearest the team does not
		// hold or one of its own under threat (the score of the automatic player, ChooseGoal). Several ways lead out of the
		// bases of Varnovo, and the way to the other base often left by another one than the way to that flag: the film
		// film_towndom_r began four lives out of five facing a line of T-walls, then turned 60 to 90 degrees to the street
		if (!bFightFaceOff && IsDomination())
		{
			float BestScore = -1000.0f;

			for (TActorIterator<AShooterFlag> It(World); It; ++It)
			{
				const bool bOurs = It->GetOwnerTeam() == Team;
				const bool bThreatened = bOurs && (It->GetCapturingTeam() == 1 - Team || It->GetTeamCount(1 - Team) > 0);
				const float Score = (bOurs ? (bThreatened ? 3.4f : 0.0f) : 3.0f)
					- FMath::Min(static_cast<float>(FVector::Dist2D(It->GetActorLocation(), Location)), 9000.0f) / 3000.0f;

				if (Score > BestScore)
				{
					BestScore = Score;
					Destination = It->GetActorLocation();
				}
			}

			// Lot 24, cycle 38: the automatic player goes for a flag only above 0.8 (ChooseGoal): with every flag held by
			// the team and none threatened, or the others over 66 m away, it set off another way than the one the spawn
			// faced. The way then leads to the other base. SF_SPAWN_FLAGFLOOR=0: to the best flag whatever its score
			static const bool bFlagFloorOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_SPAWN_FLAGFLOOR")) == TEXT("0");
			if (!bFlagFloorOff && BestScore > -999.0f && BestScore <= 0.8f)
			{
				Destination = TeamBases[1 - Team];
			}

			// Lot 24, cycle 36: the first spawn of the match comes before the flags (HandleMatchHasStarted spawns the players,
			// then SpawnFlags): the way led to the other base, 63 degrees off the way to the nearest flag the automatic player
			// took (C35c_town_on at 0.1 s). With no flag yet, the places of the flags, all of them free
			if (BestScore < -999.0f)
			{
				TArray<FVector> FlagLocations;
				GetFlagLocations(FlagLocations);

				for (const FVector& FlagLocation : FlagLocations)
				{
					const float Score = 3.0f - FMath::Min(static_cast<float>(FVector::Dist2D(FlagLocation, Location)), 9000.0f) / 3000.0f;

					if (Score > BestScore)
					{
						BestScore = Score;
						Destination = FlagLocation;
					}
				}
			}
		}

		const UNavigationPath* Path = NavSystem->FindPathToLocationSynchronously(World, Location, Destination);

		if (Path && Path->IsValid() && Path->PathPoints.Num() >= 2)
		{
			const TArray<FVector>& Points = Path->PathPoints;
			const FVector Eye = Location + FVector(0.0, 0.0, 60.0);
			FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterSpawnPathFacing), false, Ignore);

			// the point at this length along the path
			auto PointAlong = [&Points](float Length)
			{
				FVector Previous = Points[0];
				FVector Point = Points.Last();
				float Left = Length;

				for (int32 Index = 1; Index < Points.Num(); ++Index)
				{
					const float Leg = static_cast<float>(FVector::Dist(Previous, Points[Index]));

					if (Leg >= Left)
					{
						Point = Previous + (Points[Index] - Previous) * (Left / FMath::Max(Leg, 1.0f));
						break;
					}

					Left -= Leg;
					Previous = Points[Index];
				}

				return Point;
			};

			// Lot 24, cycle 39: as the automatic player walking (UShooterAutoPlayComponent::UpdateMovement), between the far
			// points in sight and the near one, toward the point at 12 or 9 m when the line toward it is free over 5 m: the
			// baffles of the ways out of the bases of R4 hid the far points, and the spawn faced the first leg, a T-wall at
			// 2 m, before a turn of 100 degrees the other way. SF_AUTO_FARVIEW=0: as before
			static const bool bFarViewOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_FARVIEW")) == TEXT("0");

			for (const float Length : { 900.0f, 600.0f, 350.0f })
			{
				if (Length < 400.0f && !bFarViewOff)
				{
					for (const float Far : { 1200.0f, 900.0f })
					{
						const FVector FarPoint = PointAlong(Far);
						const FVector Toward = (FarPoint - Location).GetSafeNormal2D();

						if (FVector::Dist2D(FarPoint, Location) >= 600.0 && !Toward.IsNearlyZero()
							&& !World->LineTraceTestByChannel(Eye, Eye + Toward * 500.0f, ECC_Visibility, Params))
						{
							return FRotator::NormalizeAxis(static_cast<float>(Toward.Rotation().Yaw));
						}
					}
				}

				const FVector Point = PointAlong(Length);

				if (FVector::DistSquared2D(Point, Location) < FMath::Square(150.0f))
				{
					continue;
				}

				const FVector Wanted(Point.X, Point.Y, Eye.Z);

				if (!World->LineTraceTestByChannel(Eye, Wanted, ECC_Visibility, Params))
				{
					return FRotator::NormalizeAxis(static_cast<float>((Wanted - Eye).Rotation().Yaw));
				}
			}

			for (const FVector& Point : Points)
			{
				if (FVector::DistSquared2D(Point, Location) >= FMath::Square(150.0f))
				{
					return FRotator::NormalizeAxis(static_cast<float>((Point - Location).GetSafeNormal2D().Rotation().Yaw));
				}
			}
		}
	}

	return OpenFacingYaw(Location, Yaw, Ignore);
}

void AShooterGameMode::FinishRestartPlayer(AController* NewPlayer, const FRotator& StartRotation)
{
	FRotator Rotation = StartRotation;

	if (NewPlayer && NewPlayer->IsPlayerController() && NewPlayer->GetPawn())
	{
		Rotation.Yaw = SpawnFacingYaw(NewPlayer->GetPawn()->GetActorLocation(), static_cast<float>(StartRotation.Yaw), ShooterTeams::GetActorTeam(NewPlayer->GetPawn()), NewPlayer->GetPawn());
		NewPlayer->GetPawn()->SetActorRotation(FRotator(0.0f, Rotation.Yaw, 0.0f));
	}

	Super::FinishRestartPlayer(NewPlayer, Rotation);
}

APawn* AShooterGameMode::SpawnDefaultPawnAtTransform_Implementation(AController* NewPlayer, const FTransform& SpawnTransform)
{
	FActorSpawnParameters SpawnParams;
	SpawnParams.Instigator = GetInstigator();
	SpawnParams.ObjectFlags |= RF_Transient;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	UClass* PawnClass = GetDefaultPawnClassForController(NewPlayer);
	APawn* Spawned = PawnClass ? GetWorld()->SpawnActor<APawn>(PawnClass, SpawnTransform, SpawnParams) : nullptr;

	if (!Spawned)
	{
		UE_LOG(LogStrikeForce, Error, TEXT("'%s' could not spawn the first character of '%s' at %s."), *GetNameSafe(this), *GetNameSafe(NewPlayer), *SpawnTransform.GetLocation().ToCompactString());
	}

	return Spawned;
}

AActor* AShooterGameMode::ChoosePlayerStart_Implementation(AController* Player)
{
	// pick among the player starts of the team of the pawn this player will get
	TArray<APlayerStart*> PlayerStarts;
	GetSpawnCandidates(GetPawnClassTeam(GetDefaultPawnClassForController(Player)), PlayerStarts, Player);

	if (PlayerStarts.IsEmpty())
	{
		return Super::ChoosePlayerStart_Implementation(Player);
	}

	// Lot 17: the safest free point (the player's capsule must fit: the engine would otherwise move it)
	for (APlayerStart* Start : PlayerStarts)
	{
		const UCapsuleComponent* Capsule = Start->GetCapsuleComponent();
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterSpawnFree), false, Start);
		if (!Capsule || !GetWorld()->OverlapBlockingTestByChannel(Start->GetActorLocation(), FQuat::Identity, ECC_Pawn,
			FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), Capsule->GetScaledCapsuleHalfHeight()), Params))
		{
			RecordSpawn(Start, nullptr, Player);
			return Start;
		}
	}

	RecordSpawn(PlayerStarts[0], nullptr, Player);
	return PlayerStarts[0];
}

void AShooterGameMode::GetSpawnCandidates(int32 Team, TArray<APlayerStart*>& OutPlayerStarts, const AController* ForController) const
{
	OutPlayerStarts.Reset();

	UWorld* World = GetWorld();

	if (!World)
	{
		return;
	}

	// deathmatch: no team side, every player start, every living pawn is a threat
	if (!IsTeamMode())
	{
		Team = INDEX_NONE;
	}

	// gather the player starts reserved to this team, and all of them as a fallback for levels without team spawns
	TArray<APlayerStart*> AllPlayerStarts;
	const FName TeamTag = (Team != INDEX_NONE) ? GetTeamPlayerStartTag(static_cast<uint8>(Team)) : NAME_None;

	for (TActorIterator<APlayerStart> It(World); It; ++It)
	{
		AllPlayerStarts.Add(*It);

		if (TeamTag != NAME_None && It->PlayerStartTag == TeamTag)
		{
			OutPlayerStarts.Add(*It);
		}
	}

	if (OutPlayerStarts.IsEmpty())
	{
		OutPlayerStarts = MoveTemp(AllPlayerStarts);
	}

	// Lot 17: dynamic spawn system. Every candidate gets a safety score (enemies near or in sight, recent deaths, recent
	// use, allies, distance to the fight) and the safest come first. The generated points of the team's side join the
	// player starts of the team: when the base is camped, another place of the team's side is safer and is chosen
	if (!GeneratedSpawnPoints.IsEmpty())
	{
		LastScores.Reset();
		TArray<TPair<float, APlayerStart*>> Scored;

		for (APlayerStart* Point : OutPlayerStarts)
		{
			FShooterSpawnRecord Record;
			Scored.Emplace(ScoreSpawnPoint(Point, Team, ForController, Record), Point);
			LastScores.Add(Point, Record);
		}

		for (APlayerStart* Point : GeneratedSpawnPoints)
		{
			if (!IsValid(Point) || OutPlayerStarts.Contains(Point))
			{
				continue;
			}

			// team deathmatch: the generated points of the team's side only
			if (Team != INDEX_NONE && Point->PlayerStartTag != GetTeamPlayerStartTag(static_cast<uint8>(Team)))
			{
				continue;
			}

			// Lot 21, Domination: the match opens from the bases (a bot that spawned in the middle of the map held a flag six
			// seconds into the first test match), and nobody spawns next to a flag
			if (IsDomination())
			{
				const AShooterGameState* FlagState = GetGameState<AShooterGameState>();

				if (!FlagState || FlagState->GetElapsedMatchTime() < DominationOpeningTime)
				{
					continue;
				}

				bool bNearFlag = false;
				for (const AShooterFlag* Flag : FlagState->GetFlags())
				{
					bNearFlag |= Flag && FVector::DistSquared2D(Flag->GetActorLocation(), Point->GetActorLocation()) < FMath::Square(FlagSpawnClearance);
				}

				if (bNearFlag)
				{
					continue;
				}
			}

			FShooterSpawnRecord Record;
			Record.bDynamicPoint = true;
			Scored.Emplace(ScoreSpawnPoint(Point, Team, ForController, Record), Point);
			LastScores.Add(Point, Record);
		}

		Scored.Sort([](const TPair<float, APlayerStart*>& A, const TPair<float, APlayerStart*>& B) { return A.Key > B.Key; });

		OutPlayerStarts.Reset();
		for (const TPair<float, APlayerStart*>& Entry : Scored)
		{
			OutPlayerStarts.Add(Entry.Value);
		}

		return;
	}

	// shuffle so the pawns don't always spawn at the same place
	for (int32 Index = OutPlayerStarts.Num() - 1; Index > 0; --Index)
	{
		OutPlayerStarts.Swap(Index, FMath::RandRange(0, Index));
	}

	// gather the living enemies. Without a team, every living pawn is a threat
	TArray<FVector> EnemyLocations;

	for (TActorIterator<APawn> It(World); It; ++It)
	{
		const int32 PawnTeam = GetPawnTeam(*It);

		if (IsPawnAlive(*It) && PawnTeam != INDEX_NONE && (Team == INDEX_NONE || PawnTeam != Team))
		{
			EnemyLocations.Add(It->GetActorLocation());
		}
	}

	// put the player starts far from every enemy first, keeping the random order inside each group
	const float SafeDistanceSquared = FMath::Square(SafeSpawnDistance);

	TArray<APlayerStart*> SafePlayerStarts;
	TArray<APlayerStart*> ExposedPlayerStarts;

	for (APlayerStart* PlayerStart : OutPlayerStarts)
	{
		const bool bExposed = EnemyLocations.ContainsByPredicate([PlayerStart, SafeDistanceSquared](const FVector& EnemyLocation)
		{
			return FVector::DistSquared(EnemyLocation, PlayerStart->GetActorLocation()) < SafeDistanceSquared;
		});

		(bExposed ? ExposedPlayerStarts : SafePlayerStarts).Add(PlayerStart);
	}

	OutPlayerStarts = MoveTemp(SafePlayerStarts);
	OutPlayerStarts.Append(ExposedPlayerStarts);
}

int32 AShooterGameMode::GetPawnClassTeam(TSubclassOf<APawn> PawnClass)
{
	return PawnClass ? GetPawnTeam(PawnClass->GetDefaultObject<APawn>()) : INDEX_NONE;
}

int32 AShooterGameMode::GetPawnTeam(const APawn* Pawn)
{
	return ShooterTeams::GetActorTeam(Pawn);
}

bool AShooterGameMode::IsPawnAlive(const APawn* Pawn)
{
	return Pawn && ShooterTeams::IsActorAlive(Pawn);
}

FName AShooterGameMode::GetTeamPlayerStartTag(uint8 TeamByte)
{
	static const FName TeamTags[] = { FName("Team0"), FName("Team1") };

	return (TeamByte < UE_ARRAY_COUNT(TeamTags)) ? TeamTags[TeamByte] : NAME_None;
}

//~ Lot 17: dynamic spawn system

void AShooterGameMode::BuildDynamicSpawnPoints()
{
	UWorld* World = GetWorld();
	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);

	GeneratedSpawnPoints.Reset();

	if (!World || !NavSystem || DynamicSpawnPoints <= 0)
	{
		return;
	}

	// the extent of the playable area: player starts, roam and cover points of the level
	TArray<APlayerStart*> MapStarts;
	FVector Sum[2] = { FVector::ZeroVector, FVector::ZeroVector };
	int32 Count[2] = { 0, 0 };
	FBox Area(ForceInit);

	for (TActorIterator<APlayerStart> It(World); It; ++It)
	{
		MapStarts.Add(*It);
		Area += It->GetActorLocation();

		for (uint8 TeamIndex = 0; TeamIndex < 2; ++TeamIndex)
		{
			if (It->PlayerStartTag == GetTeamPlayerStartTag(TeamIndex))
			{
				Sum[TeamIndex] += It->GetActorLocation();
				++Count[TeamIndex];
			}
		}
	}

	for (TActorIterator<ATargetPoint> It(World); It; ++It)
	{
		if (It->ActorHasTag(FName("BotRoamPoint")) || It->ActorHasTag(FName("BotCover")))
		{
			Area += It->GetActorLocation();
		}
	}

	if (MapStarts.IsEmpty() || !Area.IsValid)
	{
		return;
	}

	bHasTeamBases = Count[0] > 0 && Count[1] > 0;
	if (bHasTeamBases)
	{
		TeamBases[0] = Sum[0] / Count[0];
		TeamBases[1] = Sum[1] / Count[1];
	}

	const UCapsuleComponent* Capsule = MapStarts[0]->GetCapsuleComponent();
	const float Radius = Capsule ? Capsule->GetScaledCapsuleRadius() : 40.0f;
	const float HalfHeight = Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 92.0f;
	const FVector Center = Area.GetCenter();
	const float SearchRadius = static_cast<float>(Area.GetExtent().Size2D()) * 1.05f;

	TArray<FVector> Accepted;
	int32 Attempts = 0;

	while (Accepted.Num() < DynamicSpawnPoints && Attempts++ < DynamicSpawnPoints * 30)
	{
		FNavLocation NavPoint;
		if (!NavSystem->GetRandomPointInNavigableRadius(Center, SearchRadius, NavPoint))
		{
			continue;
		}

		const FVector Point = NavPoint.Location + FVector(0.0f, 0.0f, HalfHeight + 4.0f);

		// spread over the map, away from the starts of the map
		if (Accepted.ContainsByPredicate([this, &Point](const FVector& Other) { return FVector::DistSquared(Other, Point) < FMath::Square(DynamicSpawnSpacing); })
			|| MapStarts.ContainsByPredicate([&Point](const APlayerStart* Start) { return FVector::DistSquared(Start->GetActorLocation(), Point) < FMath::Square(500.0f); }))
		{
			continue;
		}

		// standing room, a floor under the feet and a sky or a ceiling high enough above (no spawn under a conveyor)
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterDynamicSpawn), false);
		if (World->OverlapBlockingTestByChannel(Point, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius + 10.0f, HalfHeight), Params))
		{
			continue;
		}

		FHitResult Floor;
		if (!World->LineTraceSingleByChannel(Floor, Point, Point - FVector(0.0f, 0.0f, HalfHeight + 40.0f), ECC_Visibility, Params) || Floor.ImpactNormal.Z < 0.75f)
		{
			continue;
		}

		// Lot 18: never on an upper floor, a roof or a watch post deck (tagged SF_NoSpawn by the map builder): a player
		// must not appear in a power position
		if (Floor.GetActor() && Floor.GetActor()->ActorHasTag(FName("SF_NoSpawn")))
		{
			continue;
		}

		// reachable on foot from the starts of the map (no isolated roof or plinth)
		const UNavigationPath* Path = NavSystem->FindPathToLocationSynchronously(World, MapStarts[0]->GetActorLocation(), NavPoint.Location);
		if (!Path || !Path->IsValid() || Path->IsPartial())
		{
			continue;
		}

		Accepted.Add(Point);
	}

	// the side of each point (team deathmatch), facing the other side or the middle of the map
	for (const FVector& Point : Accepted)
	{
		FName Tag = NAME_None;
		FVector LookAt = Center;

		if (bHasTeamBases)
		{
			const float To0 = static_cast<float>(FVector::Dist2D(Point, TeamBases[0]));
			const float To1 = static_cast<float>(FVector::Dist2D(Point, TeamBases[1]));

			// the middle belongs to nobody in team deathmatch (deathmatch only)
			if (FMath::Abs(To0 - To1) > 1200.0f)
			{
				const uint8 Side = To0 < To1 ? 0 : 1;
				Tag = GetTeamPlayerStartTag(Side);
				LookAt = TeamBases[1 - Side];
			}
		}

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		// Lot 24: the open side nearest to that direction, not a wall a meter away
		const FRotator Facing(0.0f, OpenFacingYaw(Point, static_cast<float>((LookAt - Point).GetSafeNormal2D().Rotation().Yaw)), 0.0f);

		if (APlayerStart* Start = World->SpawnActor<APlayerStart>(APlayerStart::StaticClass(), FTransform(Facing, Point), SpawnParams))
		{
			Start->PlayerStartTag = Tag.IsNone() ? FName("SF_DynamicMiddle") : Tag;
			Start->Tags.Add(FName("SF_DynamicSpawn"));
			GeneratedSpawnPoints.Add(Start);
		}
	}

	UE_LOG(LogStrikeForce, Log, TEXT("Dynamic spawns: %d points generated on the navigation (%d map starts)."), GeneratedSpawnPoints.Num(), MapStarts.Num());
}

float AShooterGameMode::ScoreSpawnPoint(APlayerStart* Point, int32 Team, const AController* ForController, FShooterSpawnRecord& OutRecord) const
{
	UWorld* World = GetWorld();
	const FVector Location = Point->GetActorLocation();
	const double Now = World->GetTimeSeconds();
	const APawn* Self = ForController ? ForController->GetPawn() : nullptr;

	float Score = 0.0f;
	float Nearest = TNumericLimits<float>::Max();
	bool bSeen = false;
	FVector EnemySum = FVector::ZeroVector;
	int32 Enemies = 0;
	float NearestAlly = TNumericLimits<float>::Max();

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterSpawnSight), false);

	for (TActorIterator<APawn> It(World); It; ++It)
	{
		APawn* Other = *It;
		if (Other == Self || !IsPawnAlive(Other))
		{
			continue;
		}

		const int32 OtherTeam = GetPawnTeam(Other);
		const bool bEnemy = (Team == INDEX_NONE) || (OtherTeam != Team);
		const float Distance = static_cast<float>(FVector::Dist(Other->GetActorLocation(), Location));

		if (!bEnemy)
		{
			NearestAlly = FMath::Min(NearestAlly, Distance);
			continue;
		}

		EnemySum += Other->GetActorLocation();
		++Enemies;
		Nearest = FMath::Min(Nearest, Distance);

		// close enemies: the closer, the worse
		Score -= 2500.0f * FMath::Clamp(1.0f - Distance / 1200.0f, 0.0f, 1.0f);
		Score -= 500.0f * FMath::Clamp(1.0f - Distance / 4000.0f, 0.0f, 1.0f);

		// an enemy that sees the point (head or chest of a standing combatant): no spawn in front of it
		if (Distance < 7000.0f)
		{
			Params.ClearIgnoredSourceObjects();
			Params.AddIgnoredActor(Other);
			Params.AddIgnoredActor(Point);
			const FVector Eye = Other->GetPawnViewLocation();
			const bool bHead = !World->LineTraceTestByChannel(Eye, Location + FVector(0.0f, 0.0f, 60.0f), ECC_Visibility, Params);
			const bool bChest = bHead || !World->LineTraceTestByChannel(Eye, Location + FVector(0.0f, 0.0f, 10.0f), ECC_Visibility, Params);

			if (bHead || bChest)
			{
				bSeen = true;
				Score -= 1800.0f * FMath::Clamp(1.2f - Distance / 7000.0f, 0.2f, 1.0f);
			}
			// Lot 18: an enemy running toward a corner sees around it a second later: its eye one second ahead
			else if (Distance < 3500.0f && Other->GetVelocity().Size2D() > 200.0f)
			{
				const FVector Ahead = Eye + Other->GetVelocity() * FVector(1.0, 1.0, 0.0);
				if (!World->LineTraceTestByChannel(Ahead, Location + FVector(0.0f, 0.0f, 40.0f), ECC_Visibility, Params)
					&& !World->LineTraceTestByChannel(Eye, Ahead, ECC_Visibility, Params))
				{
					bSeen = true;
					Score -= 900.0f;
				}
			}
		}
	}

	// sectors where combatants died lately
	for (const FVector4& Death : RecentDeaths)
	{
		const float Age = static_cast<float>(Now - Death.W);
		const float Distance = static_cast<float>(FVector::Dist(FVector(Death.X, Death.Y, Death.Z), Location));
		if (Age < 20.0f && Distance < 1800.0f)
		{
			Score -= 450.0f * (1.0f - Age / 20.0f) * (1.0f - Distance / 1800.0f);
		}
	}

	// Lot 18: the team spreads over its side: the places where its last spawns appeared (10 s) are less attractive, so a
	// wave of respawns uses several zones (and a camper can't wait at one place)
	for (int32 Index = SpawnRecords.Num() - 1; Index >= 0; --Index)
	{
		const FShooterSpawnRecord& Previous = SpawnRecords[Index];
		const float Age = static_cast<float>(Now) - Previous.Time;
		if (Age > 10.0f)
		{
			break;
		}

		const float Distance = static_cast<float>(FVector::Dist(Previous.Location, Location));
		if ((Team == INDEX_NONE || Previous.Team == Team) && Distance < 1500.0f)
		{
			Score -= 320.0f * (1.0f - Age / 10.0f) * (1.0f - Distance / 1500.0f);
		}
	}

	// rotation: a point used lately is avoided, the last point of this player even more
	if (const double* LastUse = SpawnPointUseTimes.Find(Point))
	{
		const float Age = static_cast<float>(Now - *LastUse);
		Score -= 700.0f * FMath::Clamp(1.0f - Age / 15.0f, 0.0f, 1.0f);
	}

	if (const TWeakObjectPtr<APlayerStart>* Last = LastSpawnPoints.Find(ForController); Last && Last->Get())
	{
		if (Last->Get() == Point)
		{
			Score -= 400.0f;
		}
		// Lot 18: not next to the last place of this player either (another point of the same corner of the base)
		else if (FVector::Dist(Last->Get()->GetActorLocation(), Location) < 1000.0f)
		{
			Score -= 220.0f;
		}
	}

	// team deathmatch: near the team is good, on top of an ally is not
	if (Team != INDEX_NONE && NearestAlly < TNumericLimits<float>::Max())
	{
		Score += NearestAlly < 250.0f ? -250.0f : (NearestAlly < 3000.0f ? 150.0f : 0.0f);
	}

	// close enough to the action to play, not in it
	if (Enemies > 0)
	{
		const float ToAction = static_cast<float>(FVector::Dist(EnemySum / Enemies, Location));
		Score += ToAction < 1800.0f ? -350.0f : (ToAction < 6000.0f ? 200.0f : -100.0f);
	}

	// the team's base of the map: safe by design
	if (Team != INDEX_NONE && Point->PlayerStartTag == GetTeamPlayerStartTag(static_cast<uint8>(Team)) && !Point->Tags.Contains(FName("SF_DynamicSpawn")))
	{
		Score += 250.0f;
	}

	// Lot 23, team deathmatch: the bots of a team come back spread over the three lanes of the map, a point in a lane
	// where the team has few fighters alive comes before one in a crowded lane. Where a bot spawns decided where it spent
	// its life (2 to 6 % of it in the east third of Quarry Outpost R4 from a west point, 40 to 55 % from an east one): a
	// life of 25 s is too short to cross the map, and the points nearer the action and the allies, in the middle, were
	// taken for 76 % of the lives. The player is left out, and the safety terms above and below still win
	if (Team != INDEX_NONE && !(ForController && ForController->IsPlayerController()))
	{
		const AShooterGameState* SpreadState = GetGameState<AShooterGameState>();
		const int32 PointLane = AShooterAIController::LaneOfPoint(World, Location);

		if (SpreadState && SpreadState->IsTeamMode() && !SpreadState->IsDomination() && PointLane != INDEX_NONE)
		{
			int32 Allies = 0;
			int32 InLane = 0;

			for (TActorIterator<APawn> It(World); It; ++It)
			{
				if (*It != Self && IsPawnAlive(*It) && GetPawnTeam(*It) == Team)
				{
					++Allies;
					InLane += AShooterAIController::LaneOfPoint(World, It->GetActorLocation()) == PointLane ? 1 : 0;
				}
			}

			// the share of the lane, the one that spawns counted
			const float Deficit = static_cast<float>(Allies + 1) / 3.0f - static_cast<float>(InLane);
			Score += 180.0f * FMath::Clamp(Deficit, -1.5f, 2.0f);
		}
	}

	// Lot 22: a point in sight of an enemy, or closer than 15 m from one, is a last resort: every other point comes before
	// it, whatever the rotation and the recent uses say (once the bots pushed as a team, 2 spawns out of 74 came 12 m from
	// an enemy: the penalty of the distance was close to nothing at 11 m; with a player camping a base of Dockside, 4 of
	// 34 respawns still came 13 m from the camper, behind a wall, which is why the limit is 15 m and not 12)
	if (bSeen || (Enemies > 0 && Nearest < 1500.0f))
	{
		Score -= 3000.0f;
	}

	// no perfectly predictable cycle
	Score += FMath::FRandRange(0.0f, 140.0f);

	OutRecord.Location = Location;
	OutRecord.Score = Score;
	OutRecord.NearestEnemy = Enemies > 0 ? Nearest : 0.0f;
	OutRecord.bEnemyInSight = bSeen;
	OutRecord.bDynamicPoint = Point->Tags.Contains(FName("SF_DynamicSpawn"));
	OutRecord.Team = Team;
	OutRecord.PointIndex = GetSpawnPointIndex(Point);
	return Score;
}

int32 AShooterGameMode::GetSpawnPointIndex(const APlayerStart* Point) const
{
	int32 Index = 0;
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It, ++Index)
	{
		if (*It == Point)
		{
			return Index;
		}
	}
	return INDEX_NONE;
}

void AShooterGameMode::RecordSpawn(APlayerStart* Point, const APawn* Pawn, const AController* ForController)
{
	if (!Point || !GetWorld())
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	SpawnPointUseTimes.Add(Point, Now);
	LastSpawnPoints.Add(ForController, Point);

	FShooterSpawnRecord Record;
	if (const FShooterSpawnRecord* Scored = LastScores.Find(Point))
	{
		Record = *Scored;
	}
	else
	{
		Record.Location = Point->GetActorLocation();
		Record.PointIndex = GetSpawnPointIndex(Point);
	}

	Record.Time = static_cast<float>(Now);
	Record.bPlayer = ForController && ForController->IsPlayerController();
	SpawnRecords.Add(Record);
}
