// Copyright Epic Games, Inc. All Rights Reserved.


#include "ShooterAutoPlayComponent.h"
#include "ShooterAIController.h"
#include "ShooterCharacter.h"
#include "ShooterFlag.h"
#include "ShooterGameState.h"
#include "ShooterPlayerController.h"
#include "ShooterReplaySubsystem.h"
#include "ShooterWeaponDrop.h"
#include "ShooterWeapon.h"
#include "ShooterWeaponFeelComponent.h"
#include "ShooterCharacterMovementComponent.h"
#include "ShooterFPArmsAnimInstance.h"
#include "StrikeForceGameInstance.h"
#include "Engine/TargetPoint.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Camera/CameraActor.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "UnrealClient.h"
#include "UObject/UObjectIterator.h"
#include "AudioDevice.h"
#include "ContentStreaming.h"
#include "Sound/SoundWave.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "StrikeForceAudioTestLibrary.h"
#include "StrikeForce.h"

namespace ShooterAutoPlay
{
	/** Seconds between two looks at the enemies */
	constexpr float PerceptionInterval = 0.1f;

	/** Half angle of what the player watches without turning its head, as a dot product (about 62 degrees) */
	constexpr float ViewDot = 0.47f;

	/** Farthest enemy it notices */
	constexpr float SightRange = 8500.0f;

	/** Seconds without firing, hitting or being hit after which a fight is over */
	constexpr float ContactRelease = 3.0f;

	/** Lot 24, cycle 44: what drives the view, for the picture probe */
	const TCHAR* const PictureBranches[8] = { TEXT("target"), TEXT("hurt"), TEXT("corner"), TEXT("seen"), TEXT("watch"), TEXT("walk"), TEXT("spawn"), TEXT("other") };

	FString Quote(const FString& Text)
	{
		return TEXT("\"") + Text.Replace(TEXT("\\"), TEXT("/")).Replace(TEXT("\""), TEXT("'")) + TEXT("\"");
	}
}

UShooterAutoPlayComponent::UShooterAutoPlayComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bTickEvenWhenPaused = true;
}

void UShooterAutoPlayComponent::Start(const FString& InTag, float InShotInterval, bool bInQuitAtEnd)
{
	Tag = InTag.IsEmpty() ? TEXT("autoplay") : InTag;
	ShotInterval = InShotInterval;
	bQuitAtEnd = bInQuitAtEnd;
	bRunning = true;
	bFinished = false;
	MatchStart = -1.0;
	Events.Reset();
	Samples.Reset();
	ViewProbes = ViewBlocked = WalkProbes = WalkBlocked = ViewNear = WalkNear = HoldProbes = HoldOpen = HealProbes = HealOpen = 0;
	IFileManager::Get().MakeDirectory(*GetShotFolder(), true);
	UE_LOG(LogStrikeForce, Log, TEXT("AutoPlay '%s' started: a screenshot every %.1f s, skill %.2f, profile %s, idle %d."), *Tag, ShotInterval, Skill, *Profile.Name, bIdle ? 1 : 0);
}

FString UShooterAutoPlayComponent::GetJournalPath() const
{
	return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("AutoPlay") / (Tag + TEXT(".json")));
}

FString UShooterAutoPlayComponent::GetShotFolder() const
{
	return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("AutoPlay") / Tag);
}

float UShooterAutoPlayComponent::MatchTime() const
{
	return (GetWorld() && MatchStart >= 0.0) ? static_cast<float>(GetWorld()->GetTimeSeconds() - MatchStart) : 0.0f;
}

void UShooterAutoPlayComponent::Log(const FString& Kind, const FString& Detail)
{
	FEvent& Event = Events.AddDefaulted_GetRef();
	Event.Time = MatchTime();
	Event.Kind = Kind;
	Event.Detail = Detail;
}

void UShooterAutoPlayComponent::NotifyHit(bool bKilled, bool bHeadshot)
{
	if (bRunning && GetWorld())
	{
		LastHitDealtTime = GetWorld()->GetTimeSeconds();
	}
}

void UShooterAutoPlayComponent::NotifyFlagTaken(const AShooterFlag* Flag)
{
	if (bRunning && Flag)
	{
		++FlagsTaken;
		Log(TEXT("flag"), Flag->GetLetter().ToString());
	}
}

void UShooterAutoPlayComponent::HandleElimination(const FShooterElimination& Elimination)
{
	if (Elimination.bKillerIsLocalPlayer)
	{
		++Kills;
		Headshots += Elimination.bHeadshot ? 1 : 0;
		// Lot 24: the distance of each elimination (m, -1 unknown), to compare the fights of a map with those of another
		Log(TEXT("kill"), FString::Printf(TEXT("%s %s%s | dist %.1f"), *Elimination.VictimName.ToString(), *Elimination.WeaponKey.ToString(), Elimination.bHeadshot ? TEXT(" head") : TEXT(""),
			Elimination.Distance >= 0.0f ? Elimination.Distance / 100.0f : -1.0f));
	}
	else if (Elimination.bVictimIsLocalPlayer)
	{
		++Deaths;

		// Lot 23: how the player died. Enemies alive in sight of it and the nearest of them, whether it had a target and
		// since when, whether it was firing: to tell an ambush from a crossfire from a lost duel
		int32 InSight = 0;
		float Nearest = 99999.0f;
		const AShooterCharacter* Me = LastPawn.Get();
		const AShooterGameState* GameState = GetWorld() ? GetWorld()->GetGameState<AShooterGameState>() : nullptr;

		if (Me && GameState)
		{
			const FVector Eye = Me->GetPawnViewLocation();
			const int32 MyTeam = ShooterTeams::GetActorTeam(Me);

			for (const FShooterParticipant& Participant : GameState->GetParticipants())
			{
				const APawn* Other = Participant.Pawn.Get();

				// AreEnemies is false for a dead player: the teams are compared here
				const int32 OtherTeam = Other ? ShooterTeams::GetActorTeam(Other) : INDEX_NONE;
				const bool bEnemy = Other && Other != Me && OtherTeam != INDEX_NONE && (!GameState->IsTeamMode() || OtherTeam != MyTeam);

				if (bEnemy && ShooterTeams::IsActorAlive(Other) && FVector::Dist(Eye, Other->GetActorLocation()) < 4000.0f && CanSee(Eye, Me, Other))
				{
					++InSight;
					Nearest = FMath::Min(Nearest, static_cast<float>(FVector::Dist(Eye, Other->GetActorLocation())));
				}
			}
		}

		const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
		Log(TEXT("death"), FString::Printf(TEXT("%s %s | sight %d nearest %.0f target %s since %.1f firing %d dist %.1f"), *Elimination.KillerName.ToString(), *Elimination.WeaponKey.ToString(),
			InSight, InSight ? Nearest / 100.0f : -1.0f, Target.IsValid() ? TEXT("yes") : TEXT("no"), Target.IsValid() ? static_cast<float>(Now - TargetSince) : -1.0f, bFiring ? 1 : 0,
			Elimination.Distance >= 0.0f ? Elimination.Distance / 100.0f : -1.0f));
	}
	else
	{
		// the rest of the match, to count what each team does without the player
		Log(TEXT("elim"), FString::Printf(TEXT("%d>%d | dist %.1f"), Elimination.KillerTeam, static_cast<int32>(Elimination.VictimTeam), Elimination.Distance >= 0.0f ? Elimination.Distance / 100.0f : -1.0f));
	}
}

void UShooterAutoPlayComponent::SaveJournal(bool bFinal)
{
	const UWorld* World = GetWorld();
	const AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;
	const AShooterPlayerController* PC = Cast<AShooterPlayerController>(GetOwner());

	if (!GameState || !PC)
	{
		return;
	}

	const int32 MyTeam = static_cast<int32>(PC->GetPlayerTeamByte());
	const TCHAR* Mode = GameState->IsDomination() ? TEXT("DOM") : (GameState->IsTeamMode() ? TEXT("TDM") : TEXT("DM"));
	const bool bWon = GameState->HasMatchResult() && (GameState->IsTeamMode() ? GameState->GetWinningTeam() == MyTeam
		: (GameState->GetWinningParticipant() != INDEX_NONE && GameState->GetWinningParticipant() == GameState->GetLocalParticipantIndex()));

	FString Json = TEXT("{\n");
	Json += FString::Printf(TEXT(" \"tag\": %s, \"map\": %s, \"mode\": \"%s\", \"final\": %s, \"skill\": %.2f, \"profile\": %s, \"idle\": %s,\n"), *ShooterAutoPlay::Quote(Tag),
		*ShooterAutoPlay::Quote(UWorld::RemovePIEPrefix(World->GetOutermost()->GetName())), Mode, bFinal ? TEXT("true") : TEXT("false"), Skill,
		*ShooterAutoPlay::Quote(Profile.Name), bIdle ? TEXT("true") : TEXT("false"));
	Json += FString::Printf(TEXT(" \"match_seconds\": %.1f,\n"), GameState->GetElapsedMatchTime());

	// Lot 22: memory of the process now and at its highest, MB (endurance runs)
	const FPlatformMemoryStats Memory = FPlatformMemory::GetStats();
	Json += FString::Printf(TEXT(" \"memory_mb\": %.0f, \"memory_peak_mb\": %.0f, \"memory_virtual_mb\": %.0f,\n"), Memory.UsedPhysical / 1048576.0, Memory.PeakUsedPhysical / 1048576.0,
		Memory.UsedVirtual / 1048576.0);
	Json += FString::Printf(TEXT(" \"summary\": {\"kills\": %d, \"deaths\": %d, \"headshots\": %d, \"bursts\": %d, \"reloads\": %d, \"reloads_done\": %d, \"reloads_cut\": %d, \"switches\": %d, \"streaks\": %d, \"flags\": %d, \"stuck\": %d, \"stuck_jumps\": %d, \"stuck_slides\": %d, \"stuck_ways\": %d, \"recoveries\": %d, \"heals\": %d, \"ammo_trips\": %d, \"ammo_taken\": %d, \"short_aims\": %d, \"aim_hold_walls\": %d, \"aim_near_walls\": %d, \"pose_off\": %d, \"fight_blocks\": %d, \"fight_side_flips\": %d, \"fight_side_drops\": %d, \"distance_m\": %.0f,")
		TEXT(" \"player_team\": %d, \"score\": [%d, %d], \"team_kills\": [%d, %d], \"target\": %d, \"has_result\": %s, \"winner\": %d, \"won\": %s},\n"),
		Kills, Deaths, Headshots, ShotsFiredBursts, Reloads, ReloadsDone, ReloadsCut, WeaponSwitches, StreaksUsed, FlagsTaken, StuckCount, StuckJumps, StuckSlides, StuckWays, Recoveries, Heals, AmmoTrips, AmmoTaken, ShortAims, AimHoldWalls, AimNearWalls, PoseOffLines, FightBlocks, FightSideFlips, FightSideDrops, DistanceWalked / 100.0f, MyTeam,
		GameState->GetTeamScore(0), GameState->GetTeamScore(1), GameState->GetTeamKills(0), GameState->GetTeamKills(1), GameState->GetTargetScore(),
		GameState->HasMatchResult() ? TEXT("true") : TEXT("false"), GameState->GetWinningTeam(), bWon ? TEXT("true") : TEXT("false"));
	Json += FString::Printf(TEXT(" \"view\": {\"look_ahead\": %s, \"probes\": %d, \"blocked\": %d, \"walk_probes\": %d, \"walk_blocked\": %d, \"near\": %d, \"walk_near\": %d, \"hold_probes\": %d, \"hold_open\": %d, \"ally_near\": %d, \"heal_probes\": %d, \"heal_open\": %d, \"walk_front\": %d, \"open_view\": %d, \"far_view\": %d, \"chase_wall\": %d, \"walk_side\": %d, \"wall_gap\": %d, \"corner_gap\": %d, \"squeeze\": %d, \"squeeze_allowed\": %d, \"partial\": %d, \"hold_ways\": %d, \"hold_step_stops\": %d, \"hold_room\": %d, \"narrow_fix\": %d, \"narrow_hold\": %d, \"close_keeps\": %d, \"close_rearm\": %d, \"wall_flick\": %d, \"reway\": %d, \"target_deaths\": %d, \"lost_probes\": %d, \"lost_front\": %d, \"corner_aim\": %d, \"corner_jumps\": %d, \"corner_kept\": %d, \"corner_held\": %d, \"corner_near\": %d, \"corner_thin\": %d, \"corner_wide\": %d, \"corner_walled\": %d, \"close\": %d, \"hurt_wait\": %d, \"turn_hold\": %d, \"near_gun\": %d, \"near_gun_events\": %d, \"near_body\": %d, \"watch_wall\": %d, \"ally_line\": %d, \"ally_line_frames\": %d, \"ally_step\": %d, \"watch_thin\": %d, \"hold_spot\": %d, \"corner_sweep\": %d, \"watch_picture\": %d, \"hurt_edge\": %d, \"corner_picture\": %d, \"low_view\": %d, \"watch\": %s},\n"),
		bLookAhead ? TEXT("true") : TEXT("false"), ViewProbes, ViewBlocked, WalkProbes, WalkBlocked, ViewNear, WalkNear, HoldProbes, HoldOpen, AllyNear, HealProbes, HealOpen,
		WalkFront, OpenViewUses, FarViewUses, ChaseWallUses, WalkSide, WallGapUses, CornerGapMoves, SqueezeRefusals, SqueezeAllowed, PartialRefusals, HoldWays, HoldStepStops, HoldRoomMoves, NarrowFixes, NarrowHolds, CloseKeeps, CloseKeepRearms, WallFlicks, ReWays, TargetDeaths, LostProbes, LostFront, CornerAimUses, CornerAimJumps, CornerAimKept, CornerAimHeld, CornerAimNear, CornerAimThins, CornerAimWides, CornerAimWalledUses, ViewClose, HurtSweepWaits, TurnHolds, NearGunFrames, NearGunEvents, NearBodyEvents, WatchWalls, AllyLineHolds, AllyLineFrames, AllyStepFrames, WatchThins, HoldSpots, CornerSweeps, WatchPictures, HurtEdges, CornerPictures, LowViewRefusals, bWatch ? TEXT("true") : TEXT("false"));

	// Lot 24, cycle 44: the picture probe by what drives the view, [probes, walled]; cycle 49: [probes, walled, low]
	FString Picture;

	for (int32 Index = 0; Index < 8; ++Index)
	{
		Picture += FString::Printf(TEXT("%s\"%s\": [%d, %d, %d]"), Index > 0 ? TEXT(", ") : TEXT(""), ShooterAutoPlay::PictureBranches[Index], PictureProbes[Index], PictureWalled[Index],
			PictureLow[Index]);
	}

	Json += FString::Printf(TEXT(" \"picture\": {%s},\n"), *Picture);

	// Lot 24: the camera of the killcams, how often it came within 1 m of the head of the killer and the nearest
	int32 ReplayFrames = 0;
	int32 ReplayClose = 0;
	float ReplayNearest = 0.0f;
	const UShooterReplaySubsystem* Replay = World->GetSubsystem<UShooterReplaySubsystem>();
	if (Replay)
	{
		Replay->GetCameraStats(ReplayFrames, ReplayClose, ReplayNearest);
	}
	Json += FString::Printf(TEXT(" \"replay\": {\"count\": %d, \"camera_frames\": %d, \"camera_close\": %d, \"camera_nearest\": %.0f, \"camera_wall\": %d, \"camera_blind\": %d},\n"), Replay ? Replay->GetReplayCount() : 0,
		ReplayFrames, ReplayClose, ReplayNearest, Replay ? Replay->GetCameraWallFrames() : 0, Replay ? Replay->GetCameraBlindFrames() : 0);

	Json += TEXT(" \"events\": [");
	for (int32 Index = 0; Index < Events.Num(); ++Index)
	{
		Json += FString::Printf(TEXT("%s[%.2f, %s, %s]"), Index ? TEXT(", ") : TEXT(""), Events[Index].Time, *ShooterAutoPlay::Quote(Events[Index].Kind), *ShooterAutoPlay::Quote(Events[Index].Detail));
	}
	Json += TEXT("],\n \"samples\": [");
	Json += FString::Join(Samples, TEXT(", "));
	Json += TEXT("]\n}\n");

	FFileHelper::SaveStringToFile(Json, *GetJournalPath(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void UShooterAutoPlayComponent::ReleaseControls(AShooterCharacter* Me)
{
	if (Me)
	{
		if (bFiring)
		{
			Me->DoStopFiring();
		}

		if (bAiming)
		{
			Me->DoStopAiming();
		}

		if (bSprinting)
		{
			Me->DoStopSprint();
		}
	}

	bFiring = bAiming = bSprinting = false;
}

void UShooterAutoPlayComponent::Finish()
{
	AShooterPlayerController* PC = Cast<AShooterPlayerController>(GetOwner());
	ReleaseControls(PC ? Cast<AShooterCharacter>(PC->GetPawn()) : nullptr);

	if (bInContact)
	{
		bInContact = false;
		Log(TEXT("contact_end"));
	}

	Log(TEXT("match_end"));

	// Lot 24: the recorded sound beside the journal
	if (bRecordingAudio)
	{
		bRecordingAudio = false;
		const bool bSaved = UStrikeForceAudioTestLibrary::StopOutputRecording(this, Tag + TEXT("_audio"), FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("AutoPlay")));
		Log(TEXT("audio_end"), bSaved ? Tag + TEXT("_audio.wav") : TEXT("not saved"));
	}

	SaveJournal(true);
	bFinished = true;
	QuitAtRealTime = FPlatformTime::Seconds() + 5.0;

	// Lot 22, endurance: a line per match with the memory of the process, and the next match while the time is not over
	if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this); GameInstance && GameInstance->AutoPlayLoopMinutes > 0.0f)
	{
		const double Minutes = (FPlatformTime::Seconds() - GameInstance->AutoPlayLoopStart) / 60.0;
		const FPlatformMemoryStats Memory = FPlatformMemory::GetStats();
		const AShooterGameState* GameState = GetWorld() ? GetWorld()->GetGameState<AShooterGameState>() : nullptr;
		const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("AutoPlay") / (GameInstance->AutoPlayTag + TEXT("_endurance.csv")));
		FString Line;

		if (GameInstance->AutoPlayMatchIndex == 0)
		{
			Line = TEXT("match,real_minutes,used_physical_mb,peak_physical_mb,used_virtual_mb,eliminations,deaths,score_0,score_1\n");
		}

		Line += FString::Printf(TEXT("%d,%.2f,%.0f,%.0f,%.0f,%d,%d,%d,%d\n"), GameInstance->AutoPlayMatchIndex, Minutes, Memory.UsedPhysical / 1048576.0, Memory.PeakUsedPhysical / 1048576.0,
			Memory.UsedVirtual / 1048576.0, Kills, Deaths, GameState ? GameState->GetTeamScore(0) : 0, GameState ? GameState->GetTeamScore(1) : 0);
		FFileHelper::SaveStringToFile(Line, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(),
			GameInstance->AutoPlayMatchIndex == 0 ? FILEWRITE_None : FILEWRITE_Append);

		if (Minutes < GameInstance->AutoPlayLoopMinutes)
		{
			RelaunchAtRealTime = FPlatformTime::Seconds() + 6.0;
		}
	}
	UE_LOG(LogStrikeForce, Log, TEXT("AutoPlay '%s' finished: %d eliminations, %d deaths, journal %s."), *Tag, Kills, Deaths, *GetJournalPath());
}

void UShooterAutoPlayComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	UWorld* World = GetWorld();
	AShooterPlayerController* PC = Cast<AShooterPlayerController>(GetOwner());
	AShooterGameState* GameState = World ? World->GetGameState<AShooterGameState>() : nullptr;

	if (!bRunning || !PC || !GameState)
	{
		return;
	}

	// Lot 24: the interface hidden (?AutoNoHUD): every widget on the screen, those created later too
	if (const UStrikeForceGameInstance* HudInstance = UStrikeForceGameInstance::Get(this); HudInstance && HudInstance->bAutoPlayNoHUD)
	{
		TArray<UUserWidget*> Widgets;
		UWidgetBlueprintLibrary::GetAllWidgetsOfClass(this, Widgets, UUserWidget::StaticClass(), true);

		for (UUserWidget* Widget : Widgets)
		{
			if (Widget && Widget->GetVisibility() != ESlateVisibility::Collapsed)
			{
				Widget->SetVisibility(ESlateVisibility::Collapsed);
			}
		}
	}

	if (bFinished)
	{
		// Lot 22, endurance: the next match of the loop, with the same settings
		if (RelaunchAtRealTime > 0.0)
		{
			if (FPlatformTime::Seconds() >= RelaunchAtRealTime)
			{
				RelaunchAtRealTime = 0.0;

				if (UStrikeForceGameInstance* GameInstance = UStrikeForceGameInstance::Get(this))
				{
					++GameInstance->AutoPlayMatchIndex;

					if (GameInstance->bAutoPlayRotate)
					{
						// the next map at every match, the other mode once the three maps are played (Lot 24): R4, Dockside
						// and Varnovo in team deathmatch, the same three in Domination, and again
						static const FName RotationMaps[] = { FName("QuarryOutpostR4"), FName("Dockside"), FName("Varnovo") };
						constexpr int32 MapCount = UE_ARRAY_COUNT(RotationMaps);
						FShooterMatchSettings Next = GameInstance->GetMatchSettings();
						const int32 Index = GameInstance->AutoPlayMatchIndex;
						Next.MapId = RotationMaps[Index % MapCount];
						Next.Mode = ((Index / MapCount) % 2 == 0) ? EShooterMatchMode::TeamDeathmatch : EShooterMatchMode::Domination;
						Next.ScoreLimit = Next.Mode == EShooterMatchMode::Domination ? 60 : 30;
						GameInstance->SetMatchSettings(Next);
					}

					GameInstance->LaunchMatch();
				}
			}

			return;
		}

		if (bQuitAtEnd && FPlatformTime::Seconds() >= QuitAtRealTime)
		{
			bQuitAtEnd = false;
			UKismetSystemLibrary::QuitGame(World, PC, EQuitPreference::Quit, false);
		}

		return;
	}

	if (GameState->HasMatchResult())
	{
		Finish();
		return;
	}

	if (!GameState->IsMatchInProgress() || World->IsPaused())
	{
		return;
	}

	const double Now = World->GetTimeSeconds();

	if (!EliminationHandle.IsValid())
	{
		// once: the time of the match may read a hair under zero on its first frame
		MatchStart = FMath::Max(Now - GameState->GetElapsedMatchTime(), 0.0);
		EliminationHandle = GameState->OnElimination.AddUObject(this, &UShooterAutoPlayComponent::HandleElimination);
		Log(TEXT("start"));
		// Lot 24: the number of the screenshot taken at the start of the match (a film made of the screenshots finds the
		// events of the journal in it)
		Log(TEXT("film_start"), FString::Printf(TEXT("%d"), ShotIndex));

		// Lot 24: the sound of the match to a file, and the wall clock of its first sample (UTC, milliseconds)
		const UStrikeForceGameInstance* AudioInstance = UStrikeForceGameInstance::Get(this);
		if (AudioInstance && AudioInstance->bAutoPlayAudio && !bRecordingAudio)
		{
			UStrikeForceAudioTestLibrary::StartOutputRecording(this, 900.0f);
			bRecordingAudio = true;
			Log(TEXT("audio_start"), FString::Printf(TEXT("%lld"), FDateTime::UtcNow().ToUnixTimestamp() * 1000 + FDateTime::UtcNow().GetMillisecond()));
		}
	}

	AShooterCharacter* Me = Cast<AShooterCharacter>(PC->GetPawn());
	const bool bAliveNow = Me && !Me->IsDead();

	// Lot 24, cycle 28: in a review, the first shot of every map loaded by the loop was black, taken before the first frame
	// of the map was drawn. Review shots (one every second or more) start half a second in; films keep every frame
	if (ShotInterval >= 1.0f && NextShotTime <= 0.0)
	{
		NextShotTime = Now + 0.5;
	}

	// journal: a screenshot, a sample of where the player is, a copy on the disk
	if (ShotInterval > 0.0f && Now >= NextShotTime)
	{
		NextShotTime = Now + ShotInterval;
		const UStrikeForceGameInstance* ShotInstance = UStrikeForceGameInstance::Get(this);
		const bool bJpeg = ShotInstance && ShotInstance->bAutoPlayJpeg;
		const FString ShotName = bJpeg ? FString::Printf(TEXT("s_%05d.jpg"), ShotIndex) : FString::Printf(TEXT("s_%04d.png"), ShotIndex);
		ShotIndex++;
		FScreenshotRequest::RequestScreenshot(GetShotFolder() / ShotName, true, false);

		// Lot 24: in a filmed match, every shot of the player in the journal, with the number of the frame being taken:
		// the sound of the film is checked against them (Tools/Tests/make_media.py align)
		if (bJpeg)
		{
			const AShooterWeapon* Weapon = Me ? Me->GetCurrentWeapon() : nullptr;
			const int32 Count = Weapon ? Weapon->GetShotCount() : 0;

			if (Weapon && Weapon == ShotLogWeapon.Get() && Count > ShotLogCount)
			{
				Log(TEXT("shot"), FString::Printf(TEXT("%d"), ShotIndex - 1));
			}

			ShotLogWeapon = Weapon;
			ShotLogCount = Count;
		}
	}

	// Lot 24: a full memory report 20 s into every n-th match of an endurance (?AutoMemReport=<n>), written by the engine
	// to Saved/Profiling/MemReports, its name logged in the journal
	if (const UStrikeForceGameInstance* MemInstance = UStrikeForceGameInstance::Get(this);
		MemInstance && MemInstance->AutoPlayMemReportEvery > 0 && !bMemReportDone && MatchTime() >= 20.0f
		&& MemInstance->AutoPlayMatchIndex % MemInstance->AutoPlayMemReportEvery == 0)
	{
		bMemReportDone = true;
		const FPlatformMemoryStats Memory = FPlatformMemory::GetStats();
		Log(TEXT("memreport"), FString::Printf(TEXT("match %d, used %.0f MB"), MemInstance->AutoPlayMatchIndex, Memory.UsedPhysical / 1048576.0));
		GEngine->Exec(World, TEXT("memreport -full"));
	}

	// Lot 25: in an endurance, 20 s into each match, the count of the objects of each class in <tag>_objects.csv beside the
	// journal (match, class, count). The Shipping package has no console and no memory report: this tells whether what a
	// long session keeps from one match to the next is made of objects of the game or of memory held by the engine
	if (const UStrikeForceGameInstance* CountInstance = UStrikeForceGameInstance::Get(this);
		CountInstance && CountInstance->AutoPlayLoopMinutes > 0.0f && !bObjectCountDone && MatchTime() >= 20.0f)
	{
		bObjectCountDone = true;
		const int32 Match = CountInstance->AutoPlayMatchIndex;
		TMap<const UClass*, int32> Counts;
		int32 Total = 0;
		int64 WaveBytes = 0;

		for (TObjectIterator<UObject> It; It; ++It)
		{
			++Counts.FindOrAdd(It->GetClass());
			++Total;

			if (USoundWave* Wave = Cast<USoundWave>(*It))
			{
				WaveBytes += Wave->GetResourceSizeBytes(EResourceSizeMode::EstimatedTotal);
			}
		}

		Counts.ValueSort([](int32 A, int32 B) { return A > B; });
		const FPlatformMemoryStats Memory = FPlatformMemory::GetStats();
		const FAudioDevice* AudioDevice = World->GetAudioDeviceRaw();
		FString Lines = Match == 0 ? TEXT("match,class,count\n") : FString();
		Lines += FString::Printf(TEXT("%d,_used_physical_mb,%.0f\n%d,_objects,%d\n%d,_sound_wave_kb,%lld\n%d,_active_sources,%d\n"), Match, Memory.UsedPhysical / 1048576.0,
			Match, Total, Match, WaveBytes / 1024, Match, AudioDevice ? AudioDevice->GetNumActiveSources() : -1);

		// the summary of the audio stream cache (chunks loaded, inline data, memory in use), its first lines
		TArray<FString> CacheLines;
		IStreamingManager::Get().GetAudioStreamingManager().GenerateMemoryReport().ParseIntoArrayLines(CacheLines);
		for (int32 Index = 0; Index < FMath::Min(4, CacheLines.Num()); ++Index)
		{
			Lines += FString::Printf(TEXT("%d,_audio_cache_%d,\"%s\"\n"), Match, Index, *CacheLines[Index].Replace(TEXT("\""), TEXT("'")));
		}

		for (const TPair<const UClass*, int32>& Count : Counts)
		{
			if (Count.Value >= 10)
			{
				Lines += FString::Printf(TEXT("%d,%s,%d\n"), Match, *Count.Key->GetName(), Count.Value);
			}
		}

		const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("AutoPlay") / (CountInstance->AutoPlayTag + TEXT("_objects.csv")));
		FFileHelper::SaveStringToFile(Lines, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), Match == 0 ? FILEWRITE_None : FILEWRITE_Append);
	}

	// Lot 24: the tour of the review cameras (?AutoTour=<s>). From 20 s into the match the view goes from one camera of the
	// level to the next (tag SF_ReviewCamera, in the order of their names), a PNG without the interface near the end of
	// each view, round after round: the stills of the demo, framed by the builders, with the bots of a real match in them
	if (const UStrikeForceGameInstance* TourInstance = UStrikeForceGameInstance::Get(this); TourInstance && TourInstance->AutoPlayTourHold > 0.0f && PC)
	{
		if (TourCameras.IsEmpty())
		{
			TArray<TPair<FString, ACameraActor*>> Found;
			for (TActorIterator<ACameraActor> It(World); It; ++It)
			{
				if (It->ActorHasTag(FName(TEXT("SF_ReviewCamera"))))
				{
					// the builders tag each camera with its name last
					Found.Emplace(It->Tags.Last().ToString(), *It);
				}
			}

			Found.Sort([](const TPair<FString, ACameraActor*>& A, const TPair<FString, ACameraActor*>& B) { return A.Key < B.Key; });
			for (const TPair<FString, ACameraActor*>& Camera : Found)
			{
				TourNames.Add(Camera.Key);
				TourCameras.Add(Camera.Value);
			}

			Log(TEXT("tour"), FString::Printf(TEXT("%d cameras"), TourCameras.Num()));
		}

		const float Hold = TourInstance->AutoPlayTourHold;
		const float Into = MatchTime() - 20.0f;

		if (!TourCameras.IsEmpty() && Into >= 0.0f)
		{
			const int32 Step = FMath::FloorToInt(Into / Hold);
			const int32 Index = Step % TourCameras.Num();

			if (ACameraActor* Camera = TourCameras[Index].Get())
			{
				if (PC->GetViewTarget() != Camera)
				{
					PC->SetViewTargetWithBlend(Camera, 0.0f);
				}

				// late in the view: the history of the anti-aliasing and of the exposure has settled since the cut
				if (Step != TourShotStep && Into - Step * Hold >= Hold * 0.8f)
				{
					TourShotStep = Step;
					FScreenshotRequest::RequestScreenshot(GetShotFolder() / FString::Printf(TEXT("t_%s_%02d.png"), *TourNames[Index], Step / TourCameras.Num()), false, false);
				}
			}
		}
	}

	if (Now >= NextSampleTime)
	{
		NextSampleTime = Now + 2.0;
		const FVector Where = Me ? Me->GetActorLocation() : FVector::ZeroVector;
		const TCHAR* State = !bAliveNow ? TEXT("dead") : (Target.IsValid() ? TEXT("fight") : (GoalKind.IsEmpty() ? TEXT("idle") : *GoalKind));
		Samples.Add(FString::Printf(TEXT("[%.1f, %.0f, %.0f, %.0f, %.0f, %d, %d, \"%s\"]"), MatchTime(), Where.X, Where.Y, Where.Z, bAliveNow ? Me->GetCurrentHP() : 0.0f,
			GameState->GetTeamScore(0), GameState->GetTeamScore(1), State));
	}

	if (Now >= NextSaveTime)
	{
		NextSaveTime = Now + 15.0;
		SaveJournal(false);
	}

	if (!bAliveNow)
	{
		if (bAlive)
		{
			bAlive = false;
			ReleaseControls(Me);
			Target = nullptr;

			if (bInContact)
			{
				bInContact = false;
				Log(TEXT("contact_end"), TEXT("death"));
			}
		}

		return;
	}

	if (!bAlive || LastPawn.Get() != Me)
	{
		bAlive = true;
		LastPawn = Me;
		LifeStart = Now;
		bFiring = bAiming = bSprinting = bOnSecondary = bPrimaryDry = false;
		LastDroppedAmmoTaken = 0;
		bDryTestPending = true;
		bHasGoal = false;
		NextGoalTime = 0.0;
		Target = nullptr;
		LastTargetSeen = -1000.0;
		bLastTargetDead = bKillViewPending = false;
		LastLocation = StuckAnchor = Me->GetActorLocation();
		Trail.Reset();
		StuckSince = Now;
		bHoldingFlag = false;
		// a fall of the last life ends with it (a death in the air gave a fall of 5 s at the next spawn, film_dock_t 95.7 s)
		bPoseFalling = false;
		bLegBlocked = false;
		LegBlockedSince = 0.0;

		// Lot 24, cycle 38: a new life chooses its flag anew. The flag of the last life kept its bonus of the goal in use
		// (ChooseGoal), and the spawn faced the way to the flag the score gave without it (AShooterGameMode::SpawnFacingYaw):
		// the view turned 138 to 208 degrees in the first 2 s of a life at R4 (rev42_3). SF_AUTO_SPAWNGOAL=0: as before
		static const bool bSpawnGoalOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_SPAWNGOAL")) == TEXT("0");
		if (!bSpawnGoalOff)
		{
			GoalFlag = nullptr;
		}

		// Lot 24: how far the view goes at each spawn (cm, 800 when nothing stops it within 8 m)
		FVector SpawnEye;
		FRotator SpawnView;
		PC->GetPlayerViewPoint(SpawnEye, SpawnView);
		FHitResult SpawnHit;
		FCollisionQueryParams SpawnParams(SCENE_QUERY_STAT(ShooterAutoPlaySpawnView), false, Me);
		const bool bSpawnHit = GetWorld()->LineTraceSingleByChannel(SpawnHit, SpawnEye, SpawnEye + FRotator(0.0f, SpawnView.Yaw, 0.0f).Vector() * 800.0f, ECC_Visibility, SpawnParams);
		// Lot 24, cycle 39: and across the picture, the mean free length of five lines 15 degrees apart (open)
		float SpawnOpen = 0.0f;
		for (const float Offset : { -30.0f, -15.0f, 0.0f, 15.0f, 30.0f })
		{
			FHitResult OpenHit;
			SpawnOpen += GetWorld()->LineTraceSingleByChannel(OpenHit, SpawnEye, SpawnEye + FRotator(0.0f, SpawnView.Yaw + Offset, 0.0f).Vector() * 800.0f, ECC_Visibility, SpawnParams)
				? static_cast<float>(OpenHit.Distance) / 5.0f : 160.0f;
		}
		// Lot 24, cycle 41: and where, facing which way (the spawn of a Dockside Domination match faced a T-wall at 1.5 m)
		Log(TEXT("spawn"), FString::Printf(TEXT("free %.0f open %.0f at %.0f %.0f yaw %.0f"), bSpawnHit ? SpawnHit.Distance : 800.0f, SpawnOpen,
			SpawnEye.X, SpawnEye.Y, FRotator::NormalizeAxis(SpawnView.Yaw)));
		SpawnYaw = SpawnTurnLastYaw = static_cast<float>(SpawnView.Yaw);
		SpawnTurnSum = SpawnTurnStep = 0.0f;
		bSpawnTurnPending = true;
	}

	// Lot 24, cycle 35: how far the view turns in the first 2 s of a life, added up frame by frame, and where it ends from
	// the yaw at the spawn. A half turn there swept the T-wall in front of the spawns of Varnovo and Dockside
	if (bSpawnTurnPending)
	{
		const float TurnYaw = static_cast<float>(PC->GetControlRotation().Yaw);
		const float Step = FMath::Abs(FRotator::NormalizeAxis(TurnYaw - SpawnTurnLastYaw));
		SpawnTurnSum += Step;
		SpawnTurnStep = FMath::Max(SpawnTurnStep, Step);
		SpawnTurnLastYaw = TurnYaw;

		if (Now - LifeStart >= 2.0)
		{
			bSpawnTurnPending = false;
			Log(TEXT("spawn_turn"), FString::Printf(TEXT("%.0f net %.0f step %.1f"), SpawnTurnSum, FMath::Abs(FRotator::NormalizeAxis(TurnYaw - SpawnYaw)), SpawnTurnStep));
		}
	}

	// Lot 24, cycle 35: the weapon of another character within 30 cm of the eye (AShooterCharacter::UpdateNearWeapons)
	const bool bNearGun = Me->GetNearWeaponCount() > 0;
	NearGunFrames += bNearGun ? 1 : 0;

	if (bNearGun && !bNearGunPrev)
	{
		++NearGunEvents;
		Log(TEXT("near_gun"), FString::Printf(TEXT("%.0f"), Me->GetNearWeaponDistance()));
	}

	bNearGunPrev = bNearGun;

	// Lot 24, cycle 39: the body of another character within 20 cm of the eye (AShooterCharacter::UpdateNearBodies)
	const bool bNearBody = Me->GetNearBodyCount() > 0;

	if (bNearBody && !bNearBodyPrev)
	{
		++NearBodyEvents;
		Log(TEXT("near_body"), FString::Printf(TEXT("%.0f"), Me->GetNearBodyDistance()));
	}

	bNearBodyPrev = bNearBody;

	if (bIdle)
	{
		return;
	}

	if (Now >= NextPerceptionTime)
	{
		NextPerceptionTime = Now + ShooterAutoPlay::PerceptionInterval;
		UpdateTarget(PC, Me, GameState, Now);
	}

	if (Now >= NextGoalTime || !bHasGoal)
	{
		ChooseGoal(PC, Me, GameState, Now);
	}

	// Lot 24, cycle 29: ammo taken from a weapon on the ground: the primary weapon is no longer dry (the player goes back
	// to it between two fights)
	if (Me->GetDroppedAmmoTaken() != LastDroppedAmmoTaken)
	{
		LastDroppedAmmoTaken = Me->GetDroppedAmmoTaken();
		++AmmoTaken;
		bPrimaryDry = false;
		Log(TEXT("ammo_taken"), FString::Printf(TEXT("reserve %d trip %d"), Me->GetCurrentWeapon() ? Me->GetCurrentWeapon()->GetReserveAmmo() : -1,
			GoalKind == TEXT("ammo") ? 1 : 0));
	}

	const FVector MoveDirection = UpdateMovement(PC, Me, GameState, Now, DeltaTime);
	UpdateAim(PC, Me, Now, DeltaTime, MoveDirection);
	UpdateWeapon(PC, Me, Now);

	// Lot 24, cycle 24: the poses that carry the weapon across the view, in the journal. In a film of R4 the machine gun
	// rose across the middle of the screen for 0.7 s right after an elimination, and nothing in the journal said why. The
	// sprint of the character, with what the automatic player knew then, the falls of more than 40 cm, the vaults and the
	// inspections of the weapon
	if (const UCharacterMovementComponent* PoseMovement = Me->GetCharacterMovement())
	{
		const bool bSprintNow = Me->IsSprinting();

		if (bSprintNow != bPoseSprint)
		{
			bPoseSprint = bSprintNow;
			Log(bSprintNow ? TEXT("sprint_on") : TEXT("sprint_off"), FString::Printf(TEXT("asked %d enemy %d seen %.1f hurt %.1f"), bSprinting ? 1 : 0, Target.IsValid() ? 1 : 0,
				Now - LastTargetSeen, Now - Me->GetLastDamageTime()));
		}

		const bool bFallingNow = PoseMovement->IsFalling();
		const float PoseZ = static_cast<float>(Me->GetActorLocation().Z);

		if (bFallingNow && !bPoseFalling)
		{
			bPoseFalling = true;
			PoseFallTopZ = PoseZ;
			PoseFallStart = Now;
		}
		else if (bFallingNow)
		{
			PoseFallTopZ = FMath::Max(PoseFallTopZ, PoseZ);
		}
		else if (bPoseFalling)
		{
			bPoseFalling = false;

			if (PoseFallTopZ - PoseZ > 40.0f)
			{
				Log(TEXT("fall"), FString::Printf(TEXT("%.0f cm %.2f s"), PoseFallTopZ - PoseZ, Now - PoseFallStart));
			}
		}

		const bool bTraversingNow = Me->IsTraversing();

		if (bTraversingNow && !bPoseTraversing)
		{
			Log(TEXT("traverse"));
		}

		bPoseTraversing = bTraversingNow;

		// the inspection of the weapon (key I), with what the player was doing then
		const bool bInspectingNow = Me->IsInspectingWeapon();

		if (bInspectingNow != bPoseInspecting)
		{
			bPoseInspecting = bInspectingNow;
			Log(bInspectingNow ? TEXT("inspect_on") : TEXT("inspect_off"), FString::Printf(TEXT("target %d seen %.1f"), Target.IsValid() ? 1 : 0, Now - LastTargetSeen));
		}
	}

	// Lot 24: the view against a wall. One picture in ten of the review matches of the cycle 6 showed a wall from close
	// by. A wall fills the middle of the view when three lines at the height of the eyes, 15 degrees left, straight and
	// 15 degrees right, all stop within 2.5 m: a wall in front, not the side of a street or of a corridor the player walks
	// along (nine lines over the whole picture counted those). And the wall within 1.2 m straight ahead. While the player
	// holds a flag alone: does its view go beyond 15 m
	if (Now >= NextViewProbeTime)
	{
		NextViewProbeTime = Now + 0.25;
		FVector ProbeEye;
		FRotator ProbeView;
		PC->GetPlayerViewPoint(ProbeEye, ProbeView);
		FCollisionQueryParams ProbeParams(SCENE_QUERY_STAT(ShooterAutoPlayView), false, Me);
		TArray<AActor*> Attached;
		Me->GetAttachedActors(Attached);
		ProbeParams.AddIgnoredActors(Attached);
		int32 Stopped = 0;

		bool bFront = false;

		for (const float Yaw : { -15.0f, 0.0f, 15.0f })
		{
			const FVector Line = FRotator(0.0f, ProbeView.Yaw + Yaw, 0.0f).Vector();
			const bool bStopped = GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye + Line * 250.0f, ECC_Visibility, ProbeParams);
			Stopped += bStopped ? 1 : 0;
			bFront |= Yaw == 0.0f && bStopped;
		}

		const bool bBlocked = Stopped == 3;
		const bool bNear = GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye + ProbeView.Vector() * 120.0f, ECC_Visibility, ProbeParams);
		const bool bWalking = !Target.IsValid() && !MoveDirection.IsNearlyZero() && Now - LastTargetSeen >= 2.5 && Now - Me->GetLastDamageTime() >= 1.2;
		++ViewProbes;
		ViewBlocked += bBlocked ? 1 : 0;
		ViewNear += bNear ? 1 : 0;

		// Lot 24, cycle 44: the picture. Three lines within 2.5 m (blocked) counted 0.4 to 0.6 % of the probes in the reviews,
		// while the films showed a wall over most of the picture far more often: a wall 2 to 3 m away, or one the view meets at
		// an angle (the workshop of Dockside in film_dock_ae at 37.0 and 43.5 s). Nine lines over the middle 80 degrees within
		// 3 m, seven stopped or more, counted by what drives the view (picture block of the journal, line picture_wall when it
		// begins, twice a second at most)
		{
			int32 PictureStopped = 0;
			bool bMiddleStopped = false;

			for (int32 Line = -4; Line <= 4; ++Line)
			{
				const bool bLineStopped = GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye + FRotator(0.0f, ProbeView.Yaw + Line * 10.0f, 0.0f).Vector() * 300.0f,
					ECC_Visibility, ProbeParams);
				PictureStopped += bLineStopped ? 1 : 0;
				bMiddleStopped |= Line == 0 && bLineStopped;
			}

			// Lot 24, cycle 49: the low half of the picture. The lines above run at the height of the eye, over a stack of
			// sandbags 1.37 m high that filled the picture from 30 cm at an exit of the R4 base (film_r4_q 69.7 to 70.0 s).
			// Five lines 50 cm under the eye over the middle 40 degrees, four stopped within 1.5 m by something standing (not
			// a floor rising, the normal of the middle one under 0.7 upward), the middle line at the eye free over 3 m: a low
			// obstacle near the eye, counted as the walled pictures (third number of the picture block, line picture_low)
			int32 LowStopped = 0;
			FHitResult LowHit;
			const FVector LowEye = ProbeEye - FVector(0.0f, 0.0f, 50.0f);
			const bool bLowMiddle = GetWorld()->LineTraceSingleByChannel(LowHit, LowEye, LowEye + FRotator(0.0f, ProbeView.Yaw, 0.0f).Vector() * 150.0f, ECC_Visibility, ProbeParams);

			for (int32 Line = -2; Line <= 2; ++Line)
			{
				LowStopped += Line == 0 ? (bLowMiddle ? 1 : 0) : (GetWorld()->LineTraceTestByChannel(LowEye, LowEye + FRotator(0.0f, ProbeView.Yaw + Line * 10.0f, 0.0f).Vector() * 150.0f,
					ECC_Visibility, ProbeParams) ? 1 : 0);
			}

			const bool bPictureLow = LowStopped >= 4 && !bMiddleStopped && !(bLowMiddle && LowHit.ImpactNormal.Z > 0.7f);

			int32 BranchIndex = 7;

			if (Now - LifeStart < 2.0)
			{
				BranchIndex = 6;
			}
			else
			{
				for (int32 Index = 0; Index < 6; ++Index)
				{
					if (FCString::Strcmp(AimBranch, ShooterAutoPlay::PictureBranches[Index]) == 0)
					{
						BranchIndex = Index;
						break;
					}
				}
			}

			const bool bPictureWalled = PictureStopped >= 7;
			++PictureProbes[BranchIndex];
			PictureWalled[BranchIndex] += bPictureWalled ? 1 : 0;

			if (bPictureWalled && !bPictureWalledPrev && Now >= NextPictureLog)
			{
				NextPictureLog = Now + 0.5;
				Log(TEXT("picture_wall"), FString::Printf(TEXT("%s %d of 9 at %.0f %.0f yaw %.0f"), ShooterAutoPlay::PictureBranches[BranchIndex], PictureStopped,
					ProbeEye.X, ProbeEye.Y, FRotator::NormalizeAxis(ProbeView.Yaw)));
			}

			bPictureWalledPrev = bPictureWalled;
			PictureLow[BranchIndex] += bPictureLow ? 1 : 0;

			if (bPictureLow && !bPictureLowPrev && Now >= NextPictureLowLog)
			{
				NextPictureLowLog = Now + 0.5;
				Log(TEXT("picture_low"), FString::Printf(TEXT("%s %d of 5 at %.0f %.0f yaw %.0f, %.0f cm %s"), ShooterAutoPlay::PictureBranches[BranchIndex], LowStopped,
					ProbeEye.X, ProbeEye.Y, FRotator::NormalizeAxis(ProbeView.Yaw), bLowMiddle ? LowHit.Distance : -1.0f,
					bLowMiddle && LowHit.GetActor() ? *LowHit.GetActor()->GetName() : TEXT("none")));
			}

			bPictureLowPrev = bPictureLow;
		}

		WalkProbes += bWalking ? 1 : 0;
		WalkBlocked += (bWalking && bBlocked) ? 1 : 0;
		WalkNear += (bWalking && bNear) ? 1 : 0;
		WalkFront += (bWalking && bFront) ? 1 : 0;

		// Lot 24, cycle 30: the 2.5 s after an enemy went out of sight, when the weapon stays on where it was seen
		const bool bLost = !Target.IsValid() && Now - LastTargetSeen < 2.5 && Now - Me->GetLastDamageTime() >= 1.2;
		LostProbes += bLost ? 1 : 0;
		LostFront += (bLost && bFront) ? 1 : 0;

		// Lot 24, cycle 29: a wall within 1 m square to the view, left or right, while walking (a wall over a side of the picture)
		if (bWalking)
		{
			const FVector Square = FRotator(0.0f, ProbeView.Yaw + 90.0f, 0.0f).Vector();
			WalkSide += (GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye + Square * 100.0f, ECC_Visibility, ProbeParams)
				|| GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye - Square * 100.0f, ECC_Visibility, ProbeParams)) ? 1 : 0;
		}

		if (bWalking && bBlocked && Now >= NextViewWallLog)
		{
			NextViewWallLog = Now + 1.0;
			Log(TEXT("view_wall"), FString::Printf(TEXT("%.0f %.0f yaw %.0f"), ProbeEye.X, ProbeEye.Y, ProbeView.Yaw));
		}

		// Lot 24, cycle 34: the middle of the view stopped within 60 cm, a wall over most of the picture, with the branch of
		// the aim, a slide along what holds the player, its tries to get free and whether an enemy is in sight
		FHitResult CloseHit;
		if (GetWorld()->LineTraceSingleByChannel(CloseHit, ProbeEye, ProbeEye + ProbeView.Vector() * 60.0f, ECC_Visibility, ProbeParams))
		{
			++ViewClose;

			if (Now >= NextViewCloseLog)
			{
				NextViewCloseLog = Now + 0.5;
				Log(TEXT("view_close"), FString::Printf(TEXT("%.0f %s slide %d tries %d target %d"), CloseHit.Distance, AimBranch, Now < SlideUntil ? 1 : 0,
					StuckTries, Target.IsValid() ? 1 : 0));
			}
		}

		// Lot 24, cycle 11: an ally within 1.1 m in front of the eyes (its head or its back fills part of the picture)
		bool bAllyInFace = false;
		for (TActorIterator<ACharacter> It(GetWorld()); It && !bAllyInFace; ++It)
		{
			if (*It == Me || !ShooterTeams::AreTeammates(Me, *It) || !ShooterTeams::IsActorAlive(*It))
			{
				continue;
			}

			const FVector ToAlly = (It->GetActorLocation() - ProbeEye) * FVector(1.0f, 1.0f, 0.0f);
			bAllyInFace = ToAlly.SizeSquared() < FMath::Square(110.0f) && FMath::Abs(It->GetActorLocation().Z - Me->GetActorLocation().Z) < 120.0f
				&& FVector::DotProduct(ToAlly.GetSafeNormal(), FRotator(0.0f, ProbeView.Yaw, 0.0f).Vector()) > 0.6f;
		}
		AllyNear += bAllyInFace ? 1 : 0;

		if (bAllyInFace && Now >= NextAllyNearLog)
		{
			NextAllyNearLog = Now + 2.0;
			Log(TEXT("ally_face"), FString::Printf(TEXT("%.0f %.0f %.0f"), ProbeEye.X, ProbeEye.Y, Me->GetActorLocation().Z));
		}

		if (bHoldingFlag && !Target.IsValid())
		{
			++HoldProbes;
			HoldOpen += GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye + FRotator(0.0f, ProbeView.Yaw, 0.0f).Vector() * 1500.0f, ECC_Visibility, ProbeParams) ? 0 : 1;
		}

		// Lot 24, cycle 14: still, waiting for its health (with or without the watch, to compare)
		if (bHealing && !Target.IsValid() && Me->GetVelocity().SizeSquared2D() < FMath::Square(50.0f))
		{
			++HealProbes;
			HealOpen += GetWorld()->LineTraceTestByChannel(ProbeEye, ProbeEye + FRotator(0.0f, ProbeView.Yaw, 0.0f).Vector() * 1500.0f, ECC_Visibility, ProbeParams) ? 0 : 1;
		}
	}

	// a fight: the player shoots at an enemy it sees, hits one, or is hit
	const bool bContactNow = (Target.IsValid() && bFiring) || Now - Me->GetLastDamageTime() < 0.4 || Now - LastHitDealtTime < 0.4;

	if (bContactNow)
	{
		if (!bInContact)
		{
			bInContact = true;
			Log(TEXT("contact_start"));
		}

		LastContactTime = Now;
	}
	else if (bInContact && Now - LastContactTime > ShooterAutoPlay::ContactRelease)
	{
		bInContact = false;
		FEvent& Event = Events.AddDefaulted_GetRef();
		Event.Time = static_cast<float>(LastContactTime - MatchStart);
		Event.Kind = TEXT("contact_end");
	}
}

FShooterAutoProfile FShooterAutoProfile::Named(const FString& InName)
{
	FShooterAutoProfile P;
	P.Name = InName.ToLower();

	if (P.Name == TEXT("beginner"))
	{
		P.ReactionMin = 0.6f;
		P.ReactionMax = 0.85f;
		P.ViewDot = 0.75f;
		P.AimError = 52.0f;
		P.HeadShare = 0.03f;
		P.AimSpeed = 4.5f;
		P.TurnRate = 280.0f;
		P.BurstMin = 0.8f;
		P.BurstMax = 1.8f;
		P.PauseMin = 0.1f;
		P.PauseMax = 0.25f;
		P.SightsShare = 0.4f;
		P.Strafe = 0.15f;
		P.GiveGroundHealth = 0.0f;
		P.HealHealth = 0.2f;
		P.HealedHealth = 0.5f;
	}
	else if (P.Name == TEXT("good"))
	{
		P.ReactionMin = 0.22f;
		P.ReactionMax = 0.34f;
		P.ViewDot = 0.47f;
		P.AimError = 16.0f;
		P.HeadShare = 0.25f;
		P.AimSpeed = 12.0f;
		P.TurnRate = 620.0f;
		P.BurstMin = 0.25f;
		P.BurstMax = 0.6f;
		P.PauseMin = 0.15f;
		P.PauseMax = 0.3f;
		P.SightsShare = 1.0f;
		P.Strafe = 0.95f;
		P.GiveGroundHealth = 0.4f;
		P.HealHealth = 0.5f;
		P.HealedHealth = 0.85f;
	}
	else
	{
		P.Name = TEXT("average");
	}

	return P;
}

FShooterAutoProfile FShooterAutoProfile::FromSkill(float Skill)
{
	// between the two named profiles the value falls between
	const FShooterAutoProfile A = Named(Skill < 0.5f ? TEXT("beginner") : TEXT("average"));
	const FShooterAutoProfile B = Named(Skill < 0.5f ? TEXT("average") : TEXT("good"));
	const float T = Skill < 0.5f ? Skill * 2.0f : (Skill - 0.5f) * 2.0f;
	FShooterAutoProfile P;
	P.Name = FString::Printf(TEXT("skill %.2f"), Skill);
	P.ReactionMin = FMath::Lerp(A.ReactionMin, B.ReactionMin, T);
	P.ReactionMax = FMath::Lerp(A.ReactionMax, B.ReactionMax, T);
	P.ViewDot = FMath::Lerp(A.ViewDot, B.ViewDot, T);
	P.AimError = FMath::Lerp(A.AimError, B.AimError, T);
	P.HeadShare = FMath::Lerp(A.HeadShare, B.HeadShare, T);
	P.AimSpeed = FMath::Lerp(A.AimSpeed, B.AimSpeed, T);
	P.TurnRate = FMath::Lerp(A.TurnRate, B.TurnRate, T);
	P.BurstMin = FMath::Lerp(A.BurstMin, B.BurstMin, T);
	P.BurstMax = FMath::Lerp(A.BurstMax, B.BurstMax, T);
	P.PauseMin = FMath::Lerp(A.PauseMin, B.PauseMin, T);
	P.PauseMax = FMath::Lerp(A.PauseMax, B.PauseMax, T);
	P.SightsShare = FMath::Lerp(A.SightsShare, B.SightsShare, T);
	P.Strafe = FMath::Lerp(A.Strafe, B.Strafe, T);
	P.GiveGroundHealth = FMath::Lerp(A.GiveGroundHealth, B.GiveGroundHealth, T);
	P.HealHealth = FMath::Lerp(A.HealHealth, B.HealHealth, T);
	P.HealedHealth = FMath::Lerp(A.HealedHealth, B.HealedHealth, T);
	return P;
}

void UShooterAutoPlayComponent::SetProfile(const FString& InName)
{
	Profile = FShooterAutoProfile::Named(InName);
	Skill = Profile.Name == TEXT("beginner") ? 0.0f : (Profile.Name == TEXT("good") ? 1.0f : 0.5f);
}

bool UShooterAutoPlayComponent::CanSee(const FVector& Eye, const AShooterCharacter* Me, const AActor* Other) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlaySight), true, Me);
	Params.AddIgnoredActor(Other);

	// the weapons in the hands of both are not walls
	TArray<AActor*> Attached;
	Me->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);
	Other->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);

	for (const float Height : { 55.0f, 10.0f })
	{
		if (!GetWorld()->LineTraceTestByChannel(Eye, Other->GetActorLocation() + FVector(0.0f, 0.0f, Height), ECC_Visibility, Params))
		{
			return true;
		}
	}

	return false;
}

void UShooterAutoPlayComponent::UpdateTarget(AShooterPlayerController* PC, AShooterCharacter* Me, const AShooterGameState* GameState, double Now)
{
	FVector Eye;
	FRotator View;
	PC->GetPlayerViewPoint(Eye, View);
	const FVector Forward = View.Vector();

	// under fire the player looks around: the cone no longer limits what it notices
	const bool bAlerted = Now - Me->GetLastDamageTime() < 1.5;
	AActor* Best = nullptr;
	float BestScore = TNumericLimits<float>::Max();

	for (const FShooterParticipant& Participant : GameState->GetParticipants())
	{
		APawn* Other = Participant.Pawn.Get();

		if (!Other || !ShooterTeams::AreEnemies(Me, Other))
		{
			continue;
		}

		const FVector To = Other->GetActorLocation() - Eye;
		const float Distance = static_cast<float>(To.Size());

		if (Distance > ShooterAutoPlay::SightRange)
		{
			continue;
		}

		const bool bInView = FVector::DotProduct(Forward, To.GetSafeNormal()) > Profile.ViewDot || Distance < 500.0f;

		if ((!bInView && !bAlerted && Other != Target.Get()) || !CanSee(Eye, Me, Other))
		{
			continue;
		}

		// the nearest, with a preference for the one already engaged and for what is in front
		const float Score = Distance * (Other == Target.Get() ? 0.65f : 1.0f) * (bInView ? 1.0f : 1.5f);

		if (Score < BestScore)
		{
			BestScore = Score;
			Best = Other;
		}
	}

	// Lot 24, cycle 38: the target died, by this player or another. The weapon stayed up to 2.5 s on where it was last seen
	// alive (or on the edge of a wall beside it), and the player went there: in rev42 at 14.9 s, 1.9 s after a kill at 7 m,
	// the view was pitched 30 degrees down on the ground, the body at the top of the picture. A player glances at the fall
	// and looks for the next one: that place keeps the view 0.3 s, then the walk or the watch takes it, and no chase goes
	// there. SF_AUTO_KILLFREE=0: as before
	static const bool bKillFreeOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_KILLFREE")) == TEXT("0");
	const AActor* Previous = Target.Get();

	if (Previous && !Best && !ShooterTeams::IsActorAlive(Previous))
	{
		++TargetDeaths;
		TargetDeathTime = Now;
		bKillViewPending = true;
		bLastTargetDead = !bKillFreeOff;
		Log(TEXT("target_dead"), FString::Printf(TEXT("%.0f cm seen %.2f free %d"), FVector::Dist(Eye, Previous->GetActorLocation()), Now - LastTargetSeen, bKillFreeOff ? 0 : 1));
	}

	if (Best != Target.Get())
	{
		Target = Best;

		if (Best)
		{
			// the time a player needs to see, decide and bring the weapon on a new target
			TargetSince = Now;
			ReactionReady = Now + FMath::FRandRange(Profile.ReactionMin, Profile.ReactionMax);
			NextAimErrorTime = 0.0;
			bUsesSights = FMath::FRand() < Profile.SightsShare;
		}
	}

	if (Best)
	{
		LastTargetSeen = Now;
		LastTargetLocation = Best->GetActorLocation();
		bLastTargetDead = false;
	}
}

bool UShooterAutoPlayComponent::IsSeenSpotWalled(const AShooterCharacter* Me, const FVector& Eye, const FVector& MoveDirection)
{
	// Lot 24, cycle 28: walking after an enemy gone out of sight, the view stayed on the spot where it was last seen, through
	// the wall the player walked along: 3 s of a T-wall over the whole picture in a film of R4 (film_r4_ov at 120 s). With
	// a wall within 2 m on that line, the view goes with the walk (look ahead and open view) until the line is clear.
	// SF_AUTO_CHASEWALL=0: as before, to compare
	static const bool bOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CHASEWALL")) == TEXT("0");

	if (bOff || MoveDirection.IsNearlyZero() || !GetWorld())
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayChaseWall), false, Me);
	const FVector Line = (LastTargetLocation + FVector(0.0f, 0.0f, 25.0f) - Eye).GetSafeNormal();
	FHitResult Hit;
	const bool bWalled = GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + Line * 200.0f, ECC_Visibility, Params);

	if (bWalled && !bChaseWalled)
	{
		++ChaseWallUses;
	}

	bChaseWalled = bWalled;
	return bWalled;
}

bool UShooterAutoPlayComponent::FindCornerAim(const AShooterCharacter* Me, const FVector& Eye, float CurrentYaw, double Now, FRotator& OutAim)
{
	// Lot 24, cycle 30: an enemy gone out of sight behind a wall close by. The weapon stayed for 2.5 s on where it was seen,
	// through the wall: a wall over two thirds of the picture in the reviews, the player inside a building beside its door
	// or at a corner just before a kill (rev21_6, 84 s). A player aims at the edge the enemy will come out from. With the
	// line to that spot stopped within 3 m (and not by a low cover the line at the height of the eyes passes over), lines
	// at the height of the eyes 10 to 60 degrees each side of it, the nearest one that goes 2 m beyond the wall, the side
	// nearer the view first, then 5 degrees back toward the wall when that line is open too. Beyond 60 degrees a long
	// flat wall would look open. SF_AUTO_CORNERAIM=0: as before, to compare
	static const bool bOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERAIM")) == TEXT("0");
	// Lot 24, cycle 33: the edge in use kept while its line stays open, and the view held on it 0.5 s when no edge is
	// found any more. The edge chosen jumped by more than 15 degrees 41 times in seven matches (rev31, up to 73: the
	// other side opened nearer the line to the enemy as the player moved), and in rev31 at 96.8 s the view went 166
	// degrees to the walk when the edge was lost for one look, back 91 degrees to an edge 0.2 s later, 165 degrees to
	// the walk again. SF_AUTO_CORNERKEEP=0: as before
	static const bool bKeepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERKEEP")) == TEXT("0");
	static const bool bHoldWallOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERHOLDWALL")) == TEXT("0");

	if (bOff || !GetWorld())
	{
		return false;
	}

	if (Now >= NextCornerAimTime)
	{
		NextCornerAimTime = Now + 0.2;
		const bool bWasValid = bCornerAimValid && Now - CornerAimLastTime < 0.1;
		const float PreviousYaw = CornerAimYaw;
		const float PreviousPitch = CornerAimPitch;
		bCornerAimValid = false;
		// Lot 24, cycle 46: the edge given up for a wall over two thirds of the picture is not held 0.5 s on (below)
		bool bWalledOut = false;
		const FVector Seen = LastTargetLocation + FVector(0.0f, 0.0f, 25.0f);
		const FVector ToSeen = Seen - Eye;
		const float SeenDistance = static_cast<float>(ToSeen.Size());
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayCornerAim), false, Me);
		TArray<AActor*> Attached;
		Me->GetAttachedActors(Attached);
		Params.AddIgnoredActors(Attached);
		FHitResult Hit;

		if (SeenDistance > 150.0f
			&& GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + ToSeen.GetSafeNormal() * FMath::Min(SeenDistance, 300.0f), ECC_Visibility, Params)
			&& GetWorld()->LineTraceTestByChannel(Eye, FVector(Seen.X, Seen.Y, Eye.Z), ECC_Visibility, Params))
		{
			const float SeenYaw = static_cast<float>(ToSeen.Rotation().Yaw);
			// Lot 24, cycle 31: and at least 2.2 times as far as the wall, or a long flat wall 2.5 m away looked open at
			// 56 degrees (a line at an angle meets it farther away)
			const float Reach = FMath::Max(static_cast<float>(Hit.Distance) + 200.0f, static_cast<float>(Hit.Distance) * 2.2f);
			const float FirstSign = FMath::FindDeltaAngleDegrees(SeenYaw, CurrentYaw) >= 0.0f ? 1.0f : -1.0f;

			auto IsOpen = [&](float Yaw)
			{
				return !GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, Yaw, 0.0f).Vector() * Reach, ECC_Visibility, Params);
			};

			// Lot 24, cycle 41: a post, a trunk, a pillar, open 10 degrees on both sides of the line to the enemy. The edge 5 to
			// 10 degrees off kept it in the middle of the picture at 1 to 2 m (rev50_2 at 26 s, a tree of Varnovo over a fifth
			// of the picture for 0.8 s). The view goes 22 degrees off on the side nearer the view, the post toward the edge of
			// the picture and the place of the enemy still in it. SF_AUTO_CORNERTHIN=0: as before
			static const bool bThinOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERTHIN")) == TEXT("0");
			bCornerAimThin = false;

			if (!bThinOff && IsOpen(SeenYaw + 10.0f) && IsOpen(SeenYaw - 10.0f))
			{
				for (const float Sign : { FirstSign, -FirstSign })
				{
					if (IsOpen(SeenYaw + Sign * 22.0f))
					{
						CornerAimYaw = SeenYaw + Sign * 22.0f;
						CornerAimPitch = FMath::Clamp(static_cast<float>(ToSeen.Rotation().Pitch), -20.0f, 15.0f);
						bCornerAimValid = true;
						bCornerAimThin = true;
						break;
					}
				}
			}

			for (float Offset = 10.0f; Offset <= 60.0f && !bCornerAimValid; Offset += 10.0f)
			{
				for (const float Sign : { FirstSign, -FirstSign })
				{
					if (IsOpen(SeenYaw + Sign * Offset))
					{
						CornerAimYaw = IsOpen(SeenYaw + Sign * (Offset - 5.0f)) ? SeenYaw + Sign * (Offset - 5.0f) : SeenYaw + Sign * Offset;
						CornerAimPitch = FMath::Clamp(static_cast<float>(ToSeen.Rotation().Pitch), -20.0f, 15.0f);
						bCornerAimValid = true;
						break;
					}
				}
			}

			if (!bKeepOff && bWasValid && bCornerAimValid && FMath::Abs(FMath::FindDeltaAngleDegrees(PreviousYaw, CornerAimYaw)) > 15.0f
				&& FMath::Abs(FMath::FindDeltaAngleDegrees(SeenYaw, PreviousYaw)) <= 65.0f && IsOpen(PreviousYaw))
			{
				CornerAimYaw = PreviousYaw;
				++CornerAimKept;
			}

			// Lot 24, cycle 42: the edge of a wall the player walks along. The line to the edge passes along the face, and
			// the face 1 m away filled two thirds of the picture for 1.4 s, a container of Dockside on the way to flag B
			// (film_dock_z, 196.0 to 197.4 s). Nine lines at the height of the eyes over the middle 80 degrees of the
			// picture; when four or more meet something within 1.5 m, the view goes 10, 20 or 30 degrees farther from the
			// wall, to the first yaw where two at most do, its line open and the spot of the enemy within 45 degrees
			// (counters corner_walled before and corner_wide, line corner_aim ... wide). SF_AUTO_CORNERWIDE=0: as before
			static const bool bWideOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERWIDE")) == TEXT("0");
			// Lot 24, cycle 45: the lines reach 2.5 m. The workshop of Dockside, met at an angle 2 to 3 m away, filled the
			// picture for 0.5 s twice during an edge aim at flag C with no line stopped within 1.5 m (film_dock_ae at 37.0 and
			// 43.5 s), and the picture probe of rev54 found the edge aim the most often walled of what drives the view.
			// SF_AUTO_CORNERREACH=<cm>: another reach (150 as before)
			static const float WallReach = []()
			{
				const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERREACH"));
				return Value.IsEmpty() ? 250.0f : FMath::Clamp(FCString::Atof(*Value), 50.0f, 500.0f);
			}();
			bCornerAimWide = false;

			if (bCornerAimValid)
			{
				auto WalledLines = [&](float Yaw)
				{
					int32 Count = 0;

					for (int32 Line = -4; Line <= 4; ++Line)
					{
						Count += GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, Yaw + Line * 10.0f, 0.0f).Vector() * WallReach, ECC_Visibility, Params) ? 1 : 0;
					}

					return Count;
				};
				CornerAimWalled = WalledLines(CornerAimYaw);

				if (!bWideOff && CornerAimWalled >= 4)
				{
					const float Away = FMath::FindDeltaAngleDegrees(SeenYaw, CornerAimYaw) >= 0.0f ? 1.0f : -1.0f;

					for (const float Shift : { 10.0f, 20.0f, 30.0f })
					{
						const float WideYaw = CornerAimYaw + Away * Shift;

						if (FMath::Abs(FMath::FindDeltaAngleDegrees(SeenYaw, WideYaw)) > 45.0f)
						{
							break;
						}

						const int32 WideWalled = WalledLines(WideYaw);

						if (WideWalled <= 2 && IsOpen(WideYaw))
						{
							CornerAimYaw = WideYaw;
							CornerAimWalled = WideWalled;
							bCornerAimWide = true;
							break;
						}
					}

					// no yaw found and the wall over two thirds of the picture or more (six lines): no edge, the walk takes the
					// view (counted with corner_near). In film_dock_aa at 34.05 s a wall 40 cm away filled the whole picture
					if (!bCornerAimWide && CornerAimWalled >= 6)
					{
						bCornerAimValid = false;
						bWalledOut = true;
						++CornerAimNear;
					}
				}
			}

			// Lot 24, cycle 47: the picture of the edge to 3 m. The lines of the test above stop at 2.5 m, those of the picture
			// probe at 3 m: at flag C of Dockside, 1.2 to 1.6 m from the east wall of the gatehouse, edges with three to five
			// lines stopped within 2.5 m had seven to nine within 3 m, and after a jump of the edge the wall filled the picture
			// for 0.5 to 1 s (film_dock_ai at 127.7, 205.3, 210.6 and 217.1 s). With seven lines of nine or more within 3 m, the
			// edge goes 10 to 40 degrees farther from the wall, to the first yaw with five at most, its line open and the spot
			// of the enemy within 60 degrees; else it is given up as above (line corner_picture). SF_AUTO_CORNERPICTURE=0: as before
			static const bool bPictureOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERPICTURE")) == TEXT("0");

			if (!bPictureOff && bCornerAimValid)
			{
				auto PictureLines = [&](float Yaw)
				{
					int32 Count = 0;

					for (int32 Line = -4; Line <= 4; ++Line)
					{
						Count += GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, Yaw + Line * 10.0f, 0.0f).Vector() * 300.0f, ECC_Visibility, Params) ? 1 : 0;
					}

					return Count;
				};
				const int32 Picture = PictureLines(CornerAimYaw);

				if (Picture >= 7)
				{
					const float Away = FMath::FindDeltaAngleDegrees(SeenYaw, CornerAimYaw) >= 0.0f ? 1.0f : -1.0f;
					const float FromYaw = CornerAimYaw;
					bool bMoved = false;

					for (const float Shift : { 10.0f, 20.0f, 30.0f, 40.0f })
					{
						const float WideYaw = FromYaw + Away * Shift;

						if (FMath::Abs(FMath::FindDeltaAngleDegrees(SeenYaw, WideYaw)) > 60.0f)
						{
							break;
						}

						if (PictureLines(WideYaw) <= 5 && IsOpen(WideYaw))
						{
							CornerAimYaw = WideYaw;
							bMoved = true;
							break;
						}
					}

					if (!bMoved)
					{
						bCornerAimValid = false;
						bWalledOut = true;
					}

					++CornerPictures;
					Log(TEXT("corner_picture"), FString::Printf(TEXT("%d %s %.0f"), Picture, bMoved ? TEXT("moved") : TEXT("out"),
						FMath::FindDeltaAngleDegrees(FromYaw, CornerAimYaw)));
				}
			}
		}

		// Lot 24, cycle 46: the edge lost is not held when the wall gave it up. Walking toward a stair of Varnovo, the edge
		// measured 0.2 s before met a wall 1 to 2 m away over the whole picture, and the hold kept the view on it for 0.3 s
		// (film_towndom_af, 192.25 s, nine lines of nine within 3 m; line corner_out). SF_AUTO_CORNERHOLDWALL=0: held as before
		if (bWalledOut && bWasValid && !bHoldWallOff)
		{
			Log(TEXT("corner_out"), FString::Printf(TEXT("walled %d after %.2f"), CornerAimWalled, Now - CornerAimFoundTime));
		}

		if (bCornerAimValid)
		{
			CornerAimFoundTime = Now;
		}
		else if (!bKeepOff && bWasValid && Now - CornerAimFoundTime < 0.5 && !(bWalledOut && !bHoldWallOff))
		{
			CornerAimYaw = PreviousYaw;
			CornerAimPitch = PreviousPitch;
			bCornerAimValid = true;
			++CornerAimHeld;
		}

		// Lot 24, cycle 44: a jump of the edge across something beside the eye. Pressed against a leg of the gantry crane of
		// Dockside in a fight, the edge went from one side of the leg to the other, 60 then 84 degrees, and the dark leg 38 cm
		// away filled two thirds of the picture twice (film_dock_ad, 186.9 to 187.5 s). A jump of more than 30 degrees whose
		// arc, every 15 degrees, meets something within 70 cm of the eye is not made: the edge in use stays while its line is
		// open for 1.5 m, else the walk takes the view (line corner_sweep, counter corner_sweep). SF_AUTO_CORNERSWEEP=0: as before
		static const bool bSweepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERSWEEP")) == TEXT("0");

		if (!bSweepOff && bWasValid && bCornerAimValid && FMath::Abs(FMath::FindDeltaAngleDegrees(PreviousYaw, CornerAimYaw)) > 30.0f)
		{
			const float JumpDelta = FMath::FindDeltaAngleDegrees(PreviousYaw, CornerAimYaw);
			const int32 SweepSteps = FMath::CeilToInt(FMath::Abs(JumpDelta) / 15.0f);
			bool bSwept = false;

			for (int32 SweepStep = 1; SweepStep < SweepSteps && !bSwept; ++SweepStep)
			{
				bSwept = GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, PreviousYaw + JumpDelta * SweepStep / SweepSteps, 0.0f).Vector() * 70.0f,
					ECC_Visibility, Params);
			}

			if (bSwept)
			{
				++CornerSweeps;
				const bool bKeepEdge = !GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, PreviousYaw, 0.0f).Vector() * 150.0f, ECC_Visibility, Params);
				Log(TEXT("corner_sweep"), FString::Printf(TEXT("%.0f %s"), JumpDelta, bKeepEdge ? TEXT("kept") : TEXT("walk")));

				if (bKeepEdge)
				{
					CornerAimYaw = PreviousYaw;
					CornerAimPitch = PreviousPitch;
				}
				else
				{
					bCornerAimValid = false;
				}
			}
		}

		// Lot 24, cycle 33: the edge chosen jumped while the view was on it
		if (bWasValid && bCornerAimValid && FMath::Abs(FMath::FindDeltaAngleDegrees(PreviousYaw, CornerAimYaw)) > 15.0f)
		{
			++CornerAimJumps;
			Log(TEXT("corner_jump"), FString::Printf(TEXT("%.0f"), FMath::FindDeltaAngleDegrees(PreviousYaw, CornerAimYaw)));
		}

		// Lot 24, cycle 34: not on an edge whose line is stopped within 1 m of the eye. In film_towndom_m at 31.5 s the player,
		// held against the wall of a doorway, kept the view on that wall at 30 cm for 0.5 s, the wall over the whole picture
		// but a strip of the street. The walk then takes the view, toward the most open side when a wall stops it.
		// SF_AUTO_CORNERNEAR=0: as before
		static const bool bNearOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CORNERNEAR")) == TEXT("0");
		if (!bNearOff && bCornerAimValid
			&& GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(CornerAimPitch, CornerAimYaw, 0.0f).Vector() * 100.0f, ECC_Visibility, Params))
		{
			bCornerAimValid = false;
			++CornerAimNear;
		}
	}

	if (!bCornerAimValid)
	{
		return false;
	}

	OutAim = FRotator(CornerAimPitch, CornerAimYaw, 0.0f);
	return true;
}

bool UShooterAutoPlayComponent::IsHurtTurnSwept(AShooterCharacter* Me, const FVector& Eye, const FRotator& View, double Now)
{
	// Lot 24, cycle 39: hit, the view turned toward the shot whatever stood beside the eye. Going out by a door of Varnovo,
	// shot from behind, it turned 120 degrees across the wall beside the door at 35 cm: a rusty door leaf laid against that
	// wall over the whole picture for 0.5 s (film_town_j, 26.6 to 27.4 s). The turn waits while a line of the arc it sweeps,
	// every 15 degrees from the view to the shot, meets a wall within 70 cm (the doorway, the corner of a wall); a step or
	// two later the arc is clear and the view turns. SF_AUTO_HURTSWEEP=0: as before
	static const bool bHurtSweepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HURTSWEEP")) == TEXT("0");

	if (bHurtSweepOff)
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayHurtSweep), false, Me);
	TArray<AActor*> Attached;
	Me->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);
	const float From = static_cast<float>(View.Yaw);
	const float Delta = static_cast<float>(FRotator::NormalizeAxis(Me->GetLastDamageDirection().Rotation().Yaw - From));

	// a small turn sweeps nothing, and a view already on a wall within 70 cm may turn away from it (C39_towndom_a waited
	// on turns of 1 and 2 degrees, the view on the edge of a wall the shot came by)
	if (FMath::Abs(Delta) < 30.0f || GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, From, 0.0f).Vector() * 70.0f, ECC_Visibility, Params))
	{
		return false;
	}

	const int32 Steps = FMath::Max(1, FMath::CeilToInt(FMath::Abs(Delta) / 15.0f));

	for (int32 Step = 1; Step <= Steps; ++Step)
	{
		const FVector Line = FRotator(0.0f, From + Delta * Step / Steps, 0.0f).Vector();

		if (GetWorld()->LineTraceTestByChannel(Eye, Eye + Line * 70.0f, ECC_Visibility, Params))
		{
			++HurtSweepWaits;

			if (Now >= NextHurtSweepLog)
			{
				NextHurtSweepLog = Now + 1.0;
				Log(TEXT("hurt_wait"), FString::Printf(TEXT("%.0f at %.0f"), Delta, Delta * Step / Steps));
			}

			return true;
		}
	}

	return false;
}

bool UShooterAutoPlayComponent::FindHurtEdge(AShooterCharacter* Me, const FVector& Eye, float ShotYaw, float& OutYaw)
{
	// Lot 24, cycle 46: hit by someone it does not see, the view turned straight toward the shot. Sliding along a wall, the
	// shot came by its edge and the view stopped on that wall at 43 and 44 cm for most of a second (C45_towndom 83.2 s,
	// C45_r4dom_a 67.7 s, seven and nine of the nine lines of the picture probe within 3 m). When the line of the shot meets
	// something within 2.5 m, the view turns to the nearest yaw, 10 to 60 degrees aside, whose line runs 4 m free, the way
	// the shot came by. A new hit measures again and tries the side of the last answer first, so the view does not flip from
	// one edge to the other. SF_AUTO_HURTEDGE=0: as before
	static const bool bHurtEdgeOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HURTEDGE")) == TEXT("0");

	if (bHurtEdgeOff)
	{
		return false;
	}

	const double HitTime = Me->GetLastDamageTime();

	if (HitTime == HurtEdgeHitTime)
	{
		OutYaw = ShotYaw + HurtEdgeOffset;
		return bHurtEdgeValid;
	}

	const bool bHadEdge = bHurtEdgeValid && HitTime - HurtEdgeHitTime < 1.2;
	const float LastSign = HurtEdgeOffset < 0.0f ? -1.0f : 1.0f;
	HurtEdgeHitTime = HitTime;
	bHurtEdgeValid = false;

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayHurtEdge), false, Me);
	TArray<AActor*> Attached;
	Me->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);

	// how far a flat line at the height of the eyes runs, a character not counted as a wall
	auto Reach = [&](float Yaw, float Length) -> float
	{
		FHitResult Hit;

		if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + FRotator(0.0f, Yaw, 0.0f).Vector() * Length, ECC_Visibility, Params)
			&& !Cast<APawn>(Hit.GetActor()))
		{
			return static_cast<float>(Hit.Distance);
		}

		return Length;
	};

	const float Wall = Reach(ShotYaw, 250.0f);

	if (Wall >= 250.0f)
	{
		return false;
	}

	const float FirstSign = bHadEdge ? LastSign : 1.0f;

	for (float Offset = 10.0f; Offset <= 60.0f; Offset += 10.0f)
	{
		for (const float Sign : { FirstSign, -FirstSign })
		{
			if (Reach(ShotYaw + Sign * Offset, 400.0f) >= 400.0f)
			{
				HurtEdgeOffset = Sign * Offset;
				bHurtEdgeValid = true;
				++HurtEdges;
				Log(TEXT("hurt_edge"), FString::Printf(TEXT("%.0f wall %.0f at %.0f %.0f"), HurtEdgeOffset, Wall, Eye.X, Eye.Y));
				OutYaw = ShotYaw + HurtEdgeOffset;
				return true;
			}
		}
	}

	return false;
}

void UShooterAutoPlayComponent::UpdateAim(AShooterPlayerController* PC, AShooterCharacter* Me, double Now, float DeltaTime, const FVector& MoveDirection)
{
	FVector Eye;
	FRotator View;
	PC->GetPlayerViewPoint(Eye, View);

	FRotator Desired = PC->GetControlRotation();
	float Speed = 5.0f;
	const bool bWasCornerAiming = bCornerAiming;
	bCornerAiming = false;
	FRotator CornerAim;
	// Lot 24, cycle 33: the branch the aim takes, for the journal when a view on the edge of a wall ends
	const TCHAR* Branch = TEXT("none");

	// Lot 24, cycle 14: hurt, it waits for its health where it stepped back to, and watches the ways in as on a flag. Its
	// view stayed where the walk back left it: the films showed a door frame for 1.5 s (Varnovo) and the side of a
	// corridor for 5 s (Dockside). SF_AUTO_HEALWATCH=0: as before, to compare
	static const bool bHealWatchOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HEALWATCH")) == TEXT("0");
	const bool bHealWatch = bHealing && bWatch && !bHealWatchOff && MoveDirection.IsNearlyZero();

	if (bHealWatch && !bHealWatching)
	{
		NextWatchTime = 0.0;
		WatchYaw = static_cast<float>(Desired.Yaw);
		WatchPitch = 0.0f;
	}

	bHealWatching = bHealWatch;

	if (const AActor* Enemy = Target.Get())
	{
		const float Distance = static_cast<float>(FVector::Dist(Eye, Enemy->GetActorLocation()));

		if (Now >= NextAimErrorTime)
		{
			// the hand never holds the exact point: a new error a few times a second, wider far away
			const float Radius = Profile.AimError * FMath::Clamp(FMath::Sqrt(Distance / 1500.0f), 0.6f, 1.9f);
			AimError = FMath::VRand() * FMath::FRand() * Radius;
			NextAimErrorTime = Now + FMath::FRandRange(0.25f, 0.5f);
			bAimAtHead = FMath::FRand() < Profile.HeadShare;
		}

		const FVector AimPoint = Enemy->GetActorLocation() + FVector(0.0f, 0.0f, bAimAtHead ? 60.0f : 25.0f) + AimError;
		Desired = (AimPoint - Eye).Rotation();
		Speed = Profile.AimSpeed;
		Branch = TEXT("target");
	}
	else if (Now - Me->GetLastDamageTime() < 1.2 && !Me->GetLastDamageDirection().IsNearlyZero() && !IsHurtTurnSwept(Me, Eye, View, Now))
	{
		// hit by someone it does not see: it turns toward the shot
		Desired = Me->GetLastDamageDirection().Rotation();
		Speed = 8.0f;
		Branch = TEXT("hurt");
		float EdgeYaw = 0.0f;

		if (FindHurtEdge(Me, Eye, static_cast<float>(Desired.Yaw), EdgeYaw))
		{
			Desired.Yaw = EdgeYaw;
		}
	}
	else if (Now - LastTargetSeen < (bLastTargetDead ? 0.3 : 2.5) && FindCornerAim(Me, Eye, static_cast<float>(View.Yaw), Now, CornerAim))
	{
		// Lot 24, cycle 30: the enemy went behind a wall close by: on the edge it will come out from
		Desired = CornerAim;
		Speed = 6.0f;
		bCornerAiming = true;
		CornerAimLastTime = Now;

		if (!bWasCornerAiming)
		{
			CornerAimStart = Now;
			++CornerAimUses;
			CornerAimThins += bCornerAimThin ? 1 : 0;
			CornerAimWides += bCornerAimWide ? 1 : 0;
			CornerAimWalledUses += CornerAimWalled >= 4 ? 1 : 0;
			Log(TEXT("corner_aim"), FString::Printf(TEXT("%.0f%s%s walled %d"), FRotator::NormalizeAxis(CornerAim.Yaw - View.Yaw), bCornerAimThin ? TEXT(" thin") : TEXT(""),
				bCornerAimWide ? TEXT(" wide") : TEXT(""), CornerAimWalled));
		}
	}
	else if (Now - LastTargetSeen < (bLastTargetDead ? 0.3 : 2.5) && !IsSeenSpotWalled(Me, Eye, MoveDirection))
	{
		// the enemy just went out of sight: the weapon stays on where it was
		Desired = (LastTargetLocation + FVector(0.0f, 0.0f, 25.0f) - Eye).Rotation();
		// Lot 24, cycle 38: no steeper than the edge of a wall (FindCornerAim), the player walking up to that place.
		// SF_AUTO_KILLFREE=0: as before
		static const bool bKillFreeOffAim = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_KILLFREE")) == TEXT("0");
		if (!bKillFreeOffAim)
		{
			Desired.Pitch = FMath::Clamp(Desired.Pitch, -20.0, 15.0);
		}
		Speed = 6.0f;
		Branch = TEXT("seen");
	}
	else if ((bHoldingFlag || bHealWatch) && bWatch)
	{
		// Lot 24: alone on a flag it takes, it watches the ways in one after the other. It kept the yaw it came in with,
		// and a film of Varnovo watched a T-wall for six seconds while it took the flag C
		// Lot 24, cycle 8: 2.5 to 4 s on each way and a quicker turn (1.8 to 3.2 s and 3.5 at first: the turns, across the
		// walls between two ways, took a third of the watch)
		// Lot 24, cycle 42: a watch chosen where the player stood goes on after it moves (toward the middle of the zone,
		// a heal). At flag C of Dockside the player walked 2 m to the middle with its watch on the wall beside the shutter
		// of the workshop, the wall over the whole picture for 2.1 s (film_dock_aa, 20.2 to 22.3 s). Four times a second,
		// a watch whose line meets something within 2 m is chosen again at once, once a second at most (journal line
		// watch_wall, counter watch_wall of the view block). SF_AUTO_WATCHWALL=0: as before
		static const bool bWatchWallOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WATCHWALL")) == TEXT("0");

		if (!bWatchWallOff && Now < NextWatchTime && Now >= NextWatchWallCheck)
		{
			NextWatchWallCheck = Now + 0.25;
			FCollisionQueryParams WatchParams(SCENE_QUERY_STAT(ShooterAutoPlayWatchWall), false, Me);
			TArray<AActor*> WatchAttached;
			Me->GetAttachedActors(WatchAttached);
			WatchParams.AddIgnoredActors(WatchAttached);
			FHitResult WatchHit;

			if (GetWorld()->LineTraceSingleByChannel(WatchHit, Eye, Eye + FRotator(0.0f, WatchYaw, 0.0f).Vector() * 200.0f, ECC_Visibility, WatchParams)
				&& !Cast<APawn>(WatchHit.GetActor()))
			{
				NextWatchTime = Now;
				NextWatchWallCheck = Now + 1.0;
				++WatchWalls;
				Log(TEXT("watch_wall"), FString::Printf(TEXT("%.0f %.0f yaw %.0f by %s at %.0f"), Eye.X, Eye.Y, WatchYaw,
					WatchHit.GetActor() ? *WatchHit.GetActor()->GetName() : TEXT("none"), WatchHit.Distance));
			}
		}

		if (Now >= NextWatchTime)
		{
			NextWatchTime = Now + FMath::FRandRange(2.5f, 4.0f);
			bool bThin = false;
			bool bPicture = false;
			WatchYaw = ChooseWatchYaw(Me, GetWorld()->GetGameState<AShooterGameState>(), Eye, static_cast<float>(PC->GetControlRotation().Yaw), Now, WatchPitch, &bThin, &bPicture);

			if (bThin)
			{
				++WatchThins;
				Log(TEXT("watch_thin"), FString::Printf(TEXT("%.0f %.0f yaw %.0f"), Eye.X, Eye.Y, WatchYaw));
			}

			if (bPicture)
			{
				++WatchPictures;
				Log(TEXT("watch_picture"), FString::Printf(TEXT("%.0f %.0f yaw %.0f"), Eye.X, Eye.Y, WatchYaw));
			}
		}

		Desired = FRotator(WatchPitch, WatchYaw, 0.0f);
		Speed = 6.0f;
		Branch = TEXT("watch");
	}
	else if (!MoveDirection.IsNearlyZero())
	{
		// Lot 24: to the point of the way ahead that is in sight (UpdateMovement), else along the next point of the path
		Desired = (bLookAhead && bLookAheadValid) ? (LookAheadPoint - Eye).Rotation() : MoveDirection.Rotation();

		if (bLookAhead && bOpenViewValid)
		{
			Desired.Yaw = OpenViewYaw;
		}

		Desired.Pitch = 0.0f;
		Branch = TEXT("walk");

		// Lot 24, cycle 41: round the end of a baffle of the base, the view went to the way ahead at the pace of the look
		// ahead and swept the back of the base line 4 m away: half the picture or more 0.6 s, the whole picture 0.15 s, at
		// the first spawn of a Dockside match (film_dock_x, 0.70 to 1.30 s). While the line of the view meets a wall within
		// 4 m and the way ahead is more than 25 degrees aside, the view turns as a player flicks past a wall (speed 12,
		// within the turn rate of the profile). SF_AUTO_WALLFLICK=0: as before
		static const bool bWallFlickOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WALLFLICK")) == TEXT("0");
		bool bFlick = false;

		if (!bWallFlickOff && FMath::Abs(FRotator::NormalizeAxis(Desired.Yaw - View.Yaw)) > 25.0f)
		{
			FCollisionQueryParams FlickParams(SCENE_QUERY_STAT(ShooterAutoPlayWallFlick), false, Me);
			TArray<AActor*> FlickAttached;
			Me->GetAttachedActors(FlickAttached);
			FlickParams.AddIgnoredActors(FlickAttached);
			bFlick = GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, View.Yaw, 0.0f).Vector() * 400.0f, ECC_Visibility, FlickParams);
		}

		if (bFlick)
		{
			Speed = 12.0f;
			WallFlicks += bWallFlicking ? 0 : 1;
		}

		bWallFlicking = bFlick;
	}
	else
	{
		bWallFlicking = false;
	}

	if (bWasCornerAiming && !bCornerAiming)
	{
		Log(TEXT("corner_end"), FString::Printf(TEXT("%.2f %s %.0f seen %.2f"), Now - CornerAimStart, Branch,
			FRotator::NormalizeAxis(Desired.Yaw - CornerAimYaw), Now - LastTargetSeen));
	}

	AimBranch = bCornerAiming ? TEXT("corner") : Branch;

	// Lot 24, cycle 38: the view 1.5 s after the target died, its branch and its pitch
	if (bKillViewPending && Now - TargetDeathTime >= 1.5)
	{
		bKillViewPending = false;
		Log(TEXT("kill_view"), FString::Printf(TEXT("%s pitch %.0f"), AimBranch, FRotator::NormalizeAxis(PC->GetControlRotation().Pitch)));
	}

	// Lot 24, cycle 39: a turn of 90 degrees or more with no enemy in sight swept the wall beside the eye. In a doorway of
	// Varnovo the walk turned 155 degrees after a new way and the wall at 40 cm filled the picture (film_town_j, 24.0 s).
	// The view keeps its yaw while a line of the arc it would sweep, every 15 degrees, meets a wall within 70 cm and the
	// line of the view itself does not; 0.6 s at most, then the turn goes on and no hold comes for 1 s.
	// SF_AUTO_TURNSWEEP=0: as before
	static const bool bTurnSweepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_TURNSWEEP")) == TEXT("0");
	// Lot 24, cycle 45: and only when the view is free over 1.5 m. On a stair of Varnovo the view already met a wall about
	// 1 m away, the hold kept it there 0.6 s, the wall over the whole picture (rev54_2 at 141.2 s, picture probe 9 of 9).
	// SF_AUTO_TURNHOLDFREE=<cm>: another length (70 as before)
	static const float TurnHoldFree = []()
	{
		const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_TURNHOLDFREE"));
		return Value.IsEmpty() ? 150.0f : FMath::Clamp(FCString::Atof(*Value), 70.0f, 500.0f);
	}();
	bool bTurnHold = false;
	float TurnDelta = 0.0f;

	if (!bTurnSweepOff && !Target.IsValid() && Now >= TurnHoldOffUntil)
	{
		const float From = static_cast<float>(PC->GetControlRotation().Yaw);
		// Lot 24, cycle 40: the wanted yaw is not always within one turn of the view (FindDeltaAngleDegrees unwinds once):
		// deltas of 355 to 374 degrees held the view on 2 to 3 degree turns, against a wall, nine times in a match (rev45_4)
		TurnDelta = static_cast<float>(FRotator::NormalizeAxis(Desired.Yaw - From));

		if (FMath::Abs(TurnDelta) >= 90.0f)
		{
			FCollisionQueryParams SweepParams(SCENE_QUERY_STAT(ShooterAutoPlayTurnSweep), false, Me);
			TArray<AActor*> SweepAttached;
			Me->GetAttachedActors(SweepAttached);
			SweepParams.AddIgnoredActors(SweepAttached);

			if (!GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, From, 0.0f).Vector() * TurnHoldFree, ECC_Visibility, SweepParams))
			{
				const int32 Steps = FMath::CeilToInt(FMath::Abs(TurnDelta) / 15.0f);

				for (int32 Index = 1; Index <= Steps && !bTurnHold; ++Index)
				{
					bTurnHold = GetWorld()->LineTraceTestByChannel(Eye, Eye + FRotator(0.0f, From + TurnDelta * Index / Steps, 0.0f).Vector() * 70.0f,
						ECC_Visibility, SweepParams);
				}
			}
		}
	}

	if (bTurnHold)
	{
		if (TurnHoldSince < 0.0)
		{
			TurnHoldSince = Now;
			++TurnHolds;
			Log(TEXT("turn_hold"), FString::Printf(TEXT("%.0f %s"), TurnDelta, AimBranch));
		}

		if (Now - TurnHoldSince >= 0.6)
		{
			TurnHoldSince = -1.0;
			TurnHoldOffUntil = Now + 1.0;
		}
		else
		{
			Desired.Yaw = PC->GetControlRotation().Yaw;
		}
	}
	else
	{
		TurnHoldSince = -1.0;
	}

	const FRotator Control = PC->GetControlRotation();
	FRotator Step = (FMath::RInterpTo(Control, Desired, DeltaTime, Speed) - Control).GetNormalized();

	// no faster than a hand on a mouse
	const float MaxStep = Profile.TurnRate * DeltaTime;
	Step.Yaw = FMath::Clamp(Step.Yaw, -MaxStep, MaxStep);
	Step.Pitch = FMath::Clamp(Step.Pitch, -MaxStep, MaxStep);
	Step.Roll = 0.0f;
	PC->SetControlRotation(Control + Step);

	// Lot 24, cycle 35, diagnosis (SF_LOG_SPAWN_VIEW=1): the first 3 s of each life, ten times a second, the branch of the aim,
	// the yaw of the view and the one it goes to, the goal, the point of the way ahead and the open side when found, the walk
	static const bool bLogSpawnView = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_LOG_SPAWN_VIEW")) == TEXT("1");

	if (bLogSpawnView && Now - LifeStart < 3.0 && Now >= NextSpawnViewLog)
	{
		NextSpawnViewLog = Now + 0.1;
		Log(TEXT("spawn_view"), FString::Printf(TEXT("%.2f %s yaw %.0f desired %.0f goal %d %s path %d/%d ahead %.0f open %.0f move %.0f"),
			Now - LifeStart, Branch, Control.Yaw, Desired.Yaw, bHasGoal ? 1 : 0, *GoalKind, PathIndex, PathPoints.Num(),
			bLookAheadValid ? (LookAheadPoint - Eye).Rotation().Yaw : -999.0, bOpenViewValid ? OpenViewYaw : -999.0f,
			MoveDirection.IsNearlyZero() ? -999.0 : MoveDirection.Rotation().Yaw));
	}
}

float UShooterAutoPlayComponent::ChooseWatchYaw(const AShooterCharacter* Me, const AShooterGameState* GameState, const FVector& Eye, float CurrentYaw, double Now, float& OutPitch, bool* bOutThin, bool* bOutPicture) const
{
	// Lot 24, cycle 43: a thin obstacle beside the line watched. At flag B of Dockside the line passed beside the light mast
	// 2 m away, and the mast stood in the middle of the picture for 1.5 to 2 s (film_dock_ac at 140.5 and 186.5 s). Lines 3, 6
	// and 9 degrees each side: one stopped within 4 m while the middle line goes on beyond twice that costs the way 500.
	// SF_AUTO_WATCHTHIN=0: as before
	static const bool bWatchThinOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WATCHTHIN")) == TEXT("0");
	// Lot 24, cycle 45: a way seen through a narrow gap. Holding flag C of Dockside the view watched 2.6 s a slit between
	// two walls 1 to 2 m away, the walls over most of the picture (film_dock_ae). Lines 20 and 35 degrees each side: each
	// one stopped within 3 m while the middle line goes on beyond costs the way 450 (a slit 1800, a door 3 m away nothing).
	// SF_AUTO_WATCHPICTURE=0: as before
	static const bool bWatchPictureOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WATCHPICTURE")) == TEXT("0");
	// Lot 24, cycle 46: within 4 m, 500 each. The hold of flag C still watched the slit (film_dock_af, 103.8 to 104.8 s): from
	// its place the walls beside the slit stand 2.5 to 3.4 m away, one line of four within 3 m cost 450 while the way of the
	// last enemy and of flag B added 1000 (c45_watch_probe.txt, yaws 160 to 180). SF_AUTO_WATCHPICTUREREACH=<cm>: another
	// reach (300 for the rule of cycle 45, with 450 each)
	static const float WatchPictureReach = []()
	{
		const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WATCHPICTUREREACH"));
		return Value.IsEmpty() ? 400.0f : FMath::Clamp(FCString::Atof(*Value), 100.0f, 800.0f);
	}();
	const float WatchPictureCost = WatchPictureReach > 350.0f ? 500.0f : 450.0f;
	float BestRawYaw = CurrentYaw;
	float BestRawScore = -1.0e9f;
	float BestThinYaw = CurrentYaw;
	float BestThinScore = -1.0e9f;

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayWatch), false, Me);
	TArray<AActor*> Attached;
	Me->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);

	const AShooterFlag* HereFlag = GameState ? GameState->GetFlagAt(Me) : nullptr;
	const bool bSeenLately = Now - LastTargetSeen < 30.0;
	const FVector ToSeen = (LastTargetLocation - Eye).GetSafeNormal2D();
	float BestYaw = CurrentYaw;
	float BestPitch = 0.0f;
	float BestScore = -1.0e9f;

	for (int32 Step = 0; Step < 12; ++Step)
	{
		const float Yaw = CurrentYaw + 30.0f * static_cast<float>(Step);
		const FVector Line = FRotator(0.0f, Yaw, 0.0f).Vector();
		FHitResult Hit;
		const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + Line * 2500.0f, ECC_Visibility, Params);
		float Score = bHit ? static_cast<float>(Hit.Distance) : 2500.0f;
		const float Middle = Score;
		float Pitch = 0.0f;

		// Lot 24, cycle 20: from a raised place (a few steps up a stair, a landing, an upper window) the level line passes
		// over the lintel of the door below and meets the wall: the film of Dockside watched a green wall 1.5 m away for
		// 4.5 s, the door at the foot of the picture. A line 10 or 20 degrees down that reaches beyond 8 m opens that way.
		// Tried only where the level line meets something within 8 m, which mostly stops the lower lines too on flat ground
		if (Score < 800.0f)
		{
			for (const float Down : {-10.0f, -20.0f})
			{
				FHitResult Low;
				const bool bLowHit = GetWorld()->LineTraceSingleByChannel(Low, Eye, Eye + FRotator(Down, Yaw, 0.0f).Vector() * 2500.0f, ECC_Visibility, Params);
				const float Reach = bLowHit ? static_cast<float>(Low.Distance) : 2500.0f;

				if (Reach >= 800.0f && Reach > Score)
				{
					Score = Reach;
					Pitch = Down;
					break;
				}
			}
		}

		// a way shorter than 8 m is a wall, watched only when nothing else opens
		if (Score < 800.0f)
		{
			Score -= 1500.0f;
		}

		// where an enemy was seen lately, and the other flags: the ways the enemies come by
		if (bSeenLately && FVector::DotProduct(Line, ToSeen) > 0.7)
		{
			Score += 700.0f;
		}

		if (GameState)
		{
			for (const AShooterFlag* Flag : GameState->GetFlags())
			{
				if (Flag && Flag != HereFlag && FVector::DotProduct(Line, (Flag->GetActorLocation() - Eye).GetSafeNormal2D()) > 0.7)
				{
					Score += 300.0f;
					break;
				}
			}
		}

		// the way watched now counts less, so the view goes on to the next one; a little chance between ways alike
		if (FMath::Abs(FRotator::NormalizeAxis(Yaw - WatchYaw)) < 40.0f)
		{
			// Lot 24, cycle 43: 40 % less of its size, also for a score below zero (a wall near), which the old factor
			// of 0.6 made better
			Score -= 0.4f * FMath::Abs(Score);
		}

		Score += FMath::FRandRange(0.0f, 250.0f);

		if (Score > BestRawScore)
		{
			BestRawScore = Score;
			BestRawYaw = Yaw;
		}

		if (!bWatchThinOff && Middle > 200.0f)
		{
			for (const float Aside : { -9.0f, -6.0f, -3.0f, 3.0f, 6.0f, 9.0f })
			{
				FHitResult SideHit;

				if (GetWorld()->LineTraceSingleByChannel(SideHit, Eye, Eye + FRotator(0.0f, Yaw + Aside, 0.0f).Vector() * 400.0f, ECC_Visibility, Params)
					&& SideHit.Distance * 2.0f < Middle)
				{
					Score -= 500.0f;
					break;
				}
			}
		}

		if (Score > BestThinScore)
		{
			BestThinScore = Score;
			BestThinYaw = Yaw;
		}

		if (!bWatchPictureOff && Middle > WatchPictureReach)
		{
			for (const float Aside : { -35.0f, -20.0f, 20.0f, 35.0f })
			{
				FHitResult SideHit;

				if (GetWorld()->LineTraceSingleByChannel(SideHit, Eye, Eye + FRotator(0.0f, Yaw + Aside, 0.0f).Vector() * WatchPictureReach, ECC_Visibility, Params)
					&& !Cast<APawn>(SideHit.GetActor()))
				{
					Score -= WatchPictureCost;
				}
			}
		}

		if (Score > BestScore)
		{
			BestScore = Score;
			BestYaw = Yaw;
			BestPitch = Pitch;
		}
	}

	if (bOutThin)
	{
		*bOutThin = FMath::Abs(FRotator::NormalizeAxis(BestRawYaw - BestThinYaw)) > 1.0f;
	}

	if (bOutPicture)
	{
		*bOutPicture = FMath::Abs(FRotator::NormalizeAxis(BestThinYaw - BestYaw)) > 1.0f;
	}

	OutPitch = BestPitch;
	return FRotator::NormalizeAxis(BestYaw);
}

void UShooterAutoPlayComponent::UpdateWeapon(AShooterPlayerController* PC, AShooterCharacter* Me, double Now)
{
	const AShooterWeapon* Weapon = Me->GetCurrentWeapon();

	if (!Weapon)
	{
		return;
	}

	// Lot 24, cycle 26, a test: SF_AUTO_DRYTEST=<rounds> gives the primary weapon of each life that many spare rounds, so
	// that it runs dry within a minute (the switch to the sidearm, "switch" "secondary dry" in the journal)
	if (bDryTestPending && !bOnSecondary)
	{
		bDryTestPending = false;
		const FString DryTest = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_DRYTEST"));

		if (!DryTest.IsEmpty() && DryTest.IsNumeric())
		{
			Me->GetCurrentWeapon()->SetReserveAmmo(FCString::Atoi(*DryTest));
			Log(TEXT("drytest"), DryTest);
		}
	}

	// Lot 24, cycle 14: a reload that ends: finished if the weapon holds more rounds than at its start, else cut short
	const bool bReloadingNow = Weapon->IsReloading();

	if (bReloadingNow && !bWasReloading)
	{
		ReloadStartBullets = Weapon->GetBulletCount();
		ReloadWeapon = Weapon;
		ReloadTicks = 0;
		bReloadBeganAimed = bAiming;
	}
	else if (!bReloadingNow && bWasReloading)
	{
		if (ReloadWeapon.Get() == Weapon && Weapon->GetBulletCount() > ReloadStartBullets)
		{
			++ReloadsDone;
		}
		else
		{
			++ReloadsCut;
			Log(TEXT("reload_cut"), FString::Printf(TEXT("%d"), ReloadStartBullets));
		}
	}

	bWasReloading = bReloadingNow;
	ReloadTicks += bReloadingNow ? 1 : 0;

	FVector Eye;
	FRotator View;
	PC->GetPlayerViewPoint(Eye, View);

	const AActor* Enemy = Target.Get();
	const float Distance = Enemy ? static_cast<float>(FVector::Dist(Eye, Enemy->GetActorLocation())) : 0.0f;
	bool bOnTarget = false;

	if (Enemy && Now >= ReactionReady)
	{
		const FVector ToCenter = (Enemy->GetActorLocation() + FVector(0.0f, 0.0f, 25.0f) - Eye).GetSafeNormal();
		const float Angle = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(static_cast<float>(FVector::DotProduct(View.Vector(), ToCenter)), -1.0f, 1.0f)));
		bOnTarget = Angle <= FMath::RadiansToDegrees(FMath::Atan2(40.0f, Distance)) + 0.5f;
	}

	// the sights beyond 9 m
	// Lot 24, cycle 31: and held for 0.5 s at least, and 0.5 s after the enemy was last seen. An enemy seen for a few
	// frames raised them and dropped them in 0.2 s, the machine gun sweeping across the middle of the screen (R4 film,
	// 96.7 s), where a player keeps the sights up on the corner it went behind. SF_AUTO_AIMHOLD=0: as before, to compare
	static const bool bAimHoldOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_AIMHOLD")) == TEXT("0");
	const bool bSeenAim = Enemy && Now >= ReactionReady && Distance > 900.0f && bUsesSights;
	bool bHoldAim = !bAimHoldOff && bAiming && bUsesSights && (Now - AimStartTime < 0.5 || Now - LastTargetSeen < 0.5);

	// Lot 24, cycle 32: not on a wall close ahead (the sights stayed 0.5 s on the side of a container 1.5 m away, Dockside
	// film at 101.1 s), once they have been up 0.4 s: let go sooner, the hold made an aim shorter than 0.4 s itself (0.24
	// to 0.64 per minute, reviews rev23 and rev24). SF_AUTO_AIMHOLDWALL=0: held there as well
	static const bool bAimHoldWallOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_AIMHOLDWALL")) == TEXT("0");

	// Lot 24, cycle 46: and at once on a wall within 1.5 m. Turned toward a shot or onto the edge an enemy went behind in the
	// 0.4 s after the sights came up, they stayed on the side of a container 40 cm away, the whole picture grey around the
	// sight (film_dock_af, 64.5 to 64.8 s and 123.4 to 123.6 s). SF_AUTO_AIMNEARWALL: the reach in cm (0: as before)
	static const float AimNearWall = []()
	{
		const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_AIMNEARWALL"));
		return Value.IsEmpty() ? 150.0f : FMath::Clamp(FCString::Atof(*Value), 0.0f, 250.0f);
	}();
	const bool bAimLongEnough = Now - AimStartTime >= 0.4;

	if (bHoldAim && !bSeenAim && (bAimLongEnough || AimNearWall > 0.0f) && !bAimHoldWallOff)
	{
		FCollisionQueryParams HoldParams(SCENE_QUERY_STAT(ShooterAutoPlayAimHold), false, Me);
		TArray<AActor*> HoldAttached;
		Me->GetAttachedActors(HoldAttached);
		HoldParams.AddIgnoredActors(HoldAttached);
		FHitResult HoldHit;

		if (GetWorld()->LineTraceSingleByChannel(HoldHit, Eye, Eye + View.Vector() * 250.0f, ECC_Visibility, HoldParams)
			&& (bAimLongEnough || (HoldHit.Distance < AimNearWall && !Cast<APawn>(HoldHit.GetActor()))))
		{
			bHoldAim = false;
			++AimHoldWalls;

			if (!bAimLongEnough)
			{
				++AimNearWalls;
				Log(TEXT("aim_wall_near"), FString::Printf(TEXT("%.0f after %.2f"), HoldHit.Distance, Now - AimStartTime));
			}
		}
	}

	const bool bWantAim = bSeenAim || bHoldAim;

	if (bWantAim != bAiming)
	{
		bAiming = bWantAim;

		if (bWantAim)
		{
			AimStartTime = Now;
			Me->DoStartAiming();
		}
		else
		{
			ShortAims += Now - AimStartTime < 0.4 ? 1 : 0;
			Me->DoStopAiming();
		}
	}

	// Lot 24, cycle 32: the aim during a reload, every 0.2 s: progress, the shares of the aim, of the reload pose and of the
	// hip place given back in the weapon feel, the sprint, and the weapon in the view (cm, x forward, y right, z up)
	// Lot 24, cycle 33: in every reload, aimed or not (SF_AUTO_RELOADLOG=aim: aimed only, as before)
	static const bool bReloadLogAimOnly = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_RELOADLOG")) == TEXT("aim");
	// Lot 24, cycle 43: and each of the first six ticks of a reload begun aiming (a film of Dockside showed the rifle drawn
	// back through the eye on the first picture of each, film_dock_ab at 153.20 s; the line ends with the tick)
	if (Weapon->IsReloading() && (bAiming || !bReloadLogAimOnly) && (Now - LastAimReloadLog >= 0.2 || (bReloadBeganAimed && ReloadTicks <= 6)))
	{
		LastAimReloadLog = Now;
		const UShooterWeaponFeelComponent* Feel = Me->FindComponentByClass<UShooterWeaponFeelComponent>();
		const FVector Shares = Feel ? Feel->GetReloadHipState() : FVector::ZeroVector;
		const UShooterCharacterMovementComponent* Movement = Me->GetShooterMovement();
		const FVector InView = View.UnrotateVector(Weapon->GetFirstPersonMesh()->GetComponentLocation() - Eye);
		// and the weight of the third person clip, the angle of the weapon to its rest before and after the correction, and
		// that rest (cm in the view)
		const FVector Correction = Feel ? Feel->GetAnimationCorrection() : FVector::ZeroVector;
		const FVector Rest = Feel ? Feel->GetRestWeaponLocation() : FVector::ZeroVector;
		// Lot 24, cycle 33: and the weapon hand in the view, how far the arms layer moved the shoulders (weight, cm), the
		// yaw of the body and of the first person mesh to the view, the view pitch and the frame time
		USkeletalMeshComponent* ArmsMesh = Me->GetFirstPersonMesh();
		const FVector Hand = ArmsMesh ? View.UnrotateVector(ArmsMesh->GetSocketLocation(FName("hand_r")) - Eye) : FVector::ZeroVector;
		const UShooterFPArmsAnimInstance* Arms = ArmsMesh ? Cast<UShooterFPArmsAnimInstance>(ArmsMesh->GetPostProcessInstance()) : nullptr;
		const TArray<float> End = Arms ? Arms->GetReloadEndValues() : TArray<float>();
		const float BodyYaw = FRotator::NormalizeAxis(static_cast<float>(Me->GetActorRotation().Yaw - View.Yaw));
		const float MeshYaw = ArmsMesh ? FRotator::NormalizeAxis(static_cast<float>(ArmsMesh->GetComponentRotation().Yaw - View.Yaw)) : 0.0f;
		Log(TEXT("aim_reload"), FString::Printf(TEXT("%.2f aim %.2f pose %.2f hip %.2f sprint %.2f weapon %.0f %.0f %.0f clip %.2f %.0f %.0f rest %.0f %.0f %.0f hand %.0f %.0f %.0f shoulders %.2f %.0f yaw %.0f %.0f pitch %.0f dt %.3f tick %d"), Weapon->GetReloadProgress(),
			Shares.X, Shares.Y, Shares.Z, Movement ? Movement->GetSprintAlpha() : 0.0f, InView.X, InView.Y, InView.Z,
			Correction.X, Correction.Y, Correction.Z, Rest.X, Rest.Y, Rest.Z, Hand.X, Hand.Y, Hand.Z,
			End.Num() > 9 ? End[8] : -1.0f, End.Num() > 9 ? End[9] : -1.0f, BodyYaw, MeshYaw, static_cast<float>(View.Pitch), GetWorld()->GetDeltaSeconds(), ReloadTicks));
	}

	// Lot 24, cycle 34: the weapon far from its rest place outside a reload. In rev24_3 at 167 s a capture showed the rifle
	// upright at the right edge of the screen, the left hand open beside it, and nothing in the journal said why. The angle
	// is the one the weapon feel works out in its own update (the place of the weapon read here lags one frame behind the
	// view, by up to 50 cm in a long frame). Every 0.1 s at most while that angle passes 35 degrees: the weight of the clip,
	// the angles before and after the correction, the aim, the sprint, a fall, a vault, a switch, an inspection, the time
	// since the last hurt, the speed, the montages of the body and of the arms, and the frame time
	if (!Weapon->IsReloading() && Now - LastPoseOffLog >= 0.1)
	{
		const UShooterWeaponFeelComponent* Feel = Me->FindComponentByClass<UShooterWeaponFeelComponent>();
		const FVector Correction = Feel ? Feel->GetAnimationCorrection() : FVector::ZeroVector;
		const UShooterCharacterMovementComponent* Movement = Me->GetShooterMovement();

		// not in a sprint, whose pose turns the weapon across the body on purpose (rev36: 72 lines at a sprint share of 0.44 to
		// 0.49 while running at full speed)
		if (Correction.Z > 35.0f && (!Movement || Movement->GetSprintAlpha() < 0.05f))
		{
			LastPoseOffLog = Now;
			++PoseOffLines;
			const UAnimInstance* Body = Me->GetMesh() ? Me->GetMesh()->GetAnimInstance() : nullptr;
			const UAnimInstance* ArmsAnim = Me->GetFirstPersonMesh() ? Me->GetFirstPersonMesh()->GetAnimInstance() : nullptr;
			const UAnimMontage* BodyMontage = Body ? Body->GetCurrentActiveMontage() : nullptr;
			const UAnimMontage* ArmsMontage = ArmsAnim ? ArmsAnim->GetCurrentActiveMontage() : nullptr;
			Log(TEXT("pose_off"), FString::Printf(TEXT("clip %.2f %.0f %.0f aim %.2f sprint %.2f fall %d vault %d switch %d inspect %d hurt %.1f speed %.0f body %s arms %s dt %.3f"),
				Correction.X, Correction.Y, Correction.Z, Feel ? Feel->GetReloadHipState().X : -1.0f, Movement ? Movement->GetSprintAlpha() : 0.0f,
				Me->GetCharacterMovement() && Me->GetCharacterMovement()->IsFalling() ? 1 : 0, Me->IsTraversing() ? 1 : 0, Me->GetPendingWeapon() ? 1 : 0,
				Me->IsInspectingWeapon() ? 1 : 0, Now - Me->GetLastDamageTime(), Me->GetVelocity().Size2D(), *GetNameSafe(BodyMontage), *GetNameSafe(ArmsMontage),
				GetWorld()->GetDeltaSeconds()));
		}
	}

	bool bWantFire = bOnTarget;

	if (Weapon->IsReloading() || Me->GetPendingWeapon())
	{
		bWantFire = false;
	}
	else if (Weapon->GetBulletCount() <= 0)
	{
		bWantFire = false;

		// Lot 24, cycle 26: the primary weapon with no round left at all, its reserve spent too. The sidearm at once, an
		// enemy in sight or not, and it stays in hand until the next life. A film of Dockside showed the empty rifle aimed at
		// enemies for 27 s (the sidearm came only for an enemy within 15 m), then swapped back and forth with the pistol.
		// SF_AUTO_DRYSWITCH=0: as before, to compare
		static const bool bDrySwitchOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_DRYSWITCH")) == TEXT("0");
		const bool bDry = Weapon->GetReserveAmmo() <= 0 && !Weapon->HasInfiniteReserveAmmo();

		if (bDry && !bOnSecondary && !bDrySwitchOff && Me->GetOwnedWeaponCount() > 1 && Now - LastSwitchTime > 1.0)
		{
			Me->DoEquipWeaponSlot(1);
			bOnSecondary = true;
			bPrimaryDry = true;
			LastSwitchTime = Now;
			++WeaponSwitches;
			Log(TEXT("switch"), TEXT("secondary dry"));
		}
		else if (Enemy && Distance < 1500.0f && !bOnSecondary && Me->GetOwnedWeaponCount() > 1 && Now - LastSwitchTime > 4.0)
		{
			// empty with an enemy close: the sidearm is faster than the reload
			Me->DoEquipWeaponSlot(1);
			bOnSecondary = true;
			LastSwitchTime = Now;
			++WeaponSwitches;
			Log(TEXT("switch"), TEXT("secondary"));
		}
		else if (Now - LastReloadTime > 0.8 && Weapon->GetReserveAmmo() > 0)
		{
			Me->DoReload();
			LastReloadTime = Now;
			++Reloads;
			Log(TEXT("reload"), TEXT("empty"));
		}
	}
	else if (!Enemy && Now - LastTargetSeen > 1.8)
	{
		if (bOnSecondary && !bPrimaryDry && Now - LastSwitchTime > 2.5)
		{
			Me->DoEquipWeaponSlot(0);
			bOnSecondary = false;
			LastSwitchTime = Now;
			++WeaponSwitches;
			Log(TEXT("switch"), TEXT("primary"));
		}
		else if (Weapon->GetBulletCount() * 2 < Weapon->GetMagazineSize() && Weapon->GetReserveAmmo() > 0 && Now - LastReloadTime > 3.0)
		{
			// a quiet moment: a fresh magazine
			Me->DoReload();
			LastReloadTime = Now;
			++Reloads;
			Log(TEXT("reload"), TEXT("tactical"));
		}
	}

	// Lot 24, cycle 43: an ally on the line of fire. In a film of Dockside an ally ran across the sights 40 cm in front of
	// the player, which fired five rounds into its head and back (film_dock_ab, 148.9 to 149.5 s). A player holds the fire
	// until the line is clear: within 15 cm of the capsule of an ally nearer than the enemy. SF_AUTO_ALLYLINE=0: as before
	static const bool bAllyLineOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_ALLYLINE")) == TEXT("0");
	bool bAllyLine = false;

	if (bWantFire && Enemy && !bAllyLineOff)
	{
		const ACharacter* Ally = FindAllyOnSegment(Me, Eye, Eye + View.Vector() * FMath::Max(Distance - 60.0f, 0.0f), 15.0f);
		bAllyLine = Ally != nullptr;

		if (bAllyLine)
		{
			bWantFire = false;
			++AllyLineFrames;

			if (!bAllyLinePrev)
			{
				++AllyLineHolds;
				Log(TEXT("ally_line"), FString::Printf(TEXT("%.0f %.0f at %.0f enemy %.0f"), Eye.X, Eye.Y, FVector::Dist(Eye, Ally->GetActorLocation()), Distance));
			}
		}
	}

	bAllyLinePrev = bAllyLine;

	if (bWantFire)
	{
		if (Weapon->IsFullAuto())
		{
			// bursts, shorter far away, with the time to bring the weapon back between two
			if (!bFiring && Now >= NextShot)
			{
				Me->DoStartFiring();
				bFiring = true;
				BurstEnd = Now + FMath::FRandRange(Profile.BurstMin, Profile.BurstMax) * (Distance > 2500.0f ? 0.6f : 1.0f);
				++ShotsFiredBursts;
			}
			else if (bFiring && Now >= BurstEnd)
			{
				Me->DoStopFiring();
				bFiring = false;
				NextShot = Now + FMath::FRandRange(Profile.PauseMin, Profile.PauseMax);
			}
		}
		else if (bFiring)
		{
			Me->DoStopFiring();
			bFiring = false;
		}
		else if (Now >= NextShot)
		{
			Me->DoStartFiring();
			bFiring = true;
			NextShot = Now + FMath::Max(Weapon->GetRefireRate(), FMath::FRandRange(0.16f, 0.3f));
			++ShotsFiredBursts;
		}
	}
	else if (bFiring)
	{
		Me->DoStopFiring();
		bFiring = false;
	}

	// kill streaks: the drones as soon as they are earned, the strike on an enemy in the sights and not too close
	if (PC->IsArmedDroneReady() && PC->UseStreak())
	{
		++StreaksUsed;
		Log(TEXT("streak"), TEXT("armed drone"));
	}
	else if (PC->IsAirstrikeReady())
	{
		if (Enemy && bOnTarget && Distance > 1500.0f && PC->UseStreak())
		{
			++StreaksUsed;
			Log(TEXT("streak"), TEXT("airstrike"));
		}
	}
	else if (PC->IsUavReady() && PC->UseStreak())
	{
		++StreaksUsed;
		Log(TEXT("streak"), TEXT("drone"));
	}
}

bool UShooterAutoPlayComponent::SetPathTo(AShooterCharacter* Me, const FVector& Destination)
{
	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());

	if (!NavSystem)
	{
		return false;
	}

	FVector End = Destination;
	FNavLocation OnNav;

	if (NavSystem->ProjectPointToNavigation(Destination, OnNav, FVector(350.0f, 350.0f, 450.0f)))
	{
		End = OnNav.Location;
	}

	const UNavigationPath* Path = UNavigationSystemV1::FindPathToLocationSynchronously(GetWorld(), Me->GetActorLocation(), End, Me);

	if (!Path || !Path->IsValid() || Path->PathPoints.Num() < 2)
	{
		return false;
	}

	// Lot 24, cycle 36: a way that stops short of where it was asked to go. The place asked for, put on the navigation,
	// can fall on a piece of it nothing leads to (the inside of a container at Dockside, a floor whose stair is elsewhere):
	// the navigation then gives the way to the reachable point nearest to it, against the wall in between, and the player
	// pushed into that wall facing it over the whole picture for 1 to 3 s before it gave up (Dockside along x -3563 in four
	// matches, a corner of a room of Varnovo in five, a camp bed of Dockside under a roam point on the floor above). Such a
	// way is refused when it ends more than 1.5 m from the place, and the goal chooser takes another one. SF_AUTO_PARTIAL=0:
	// taken, as before
	static const bool bPartialOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_PARTIAL")) == TEXT("0");

	if (!bPartialOff && Path->IsPartial() && FVector::Dist(Path->PathPoints.Last(), End) > 150.0f)
	{
		++PartialRefusals;
		const double Now = GetWorld()->GetTimeSeconds();

		if (Now - LastPartialLogTime > 5.0 || FVector::DistSquared2D(End, LastPartialPlace) > FMath::Square(300.0f))
		{
			LastPartialLogTime = Now;
			LastPartialPlace = End;
			const FVector& Last = Path->PathPoints.Last();
			Log(TEXT("partial"), FString::Printf(TEXT("%.0f %.0f %.0f ends %.0f %.0f %.0f"), End.X, End.Y, End.Z, Last.X, Last.Y, Last.Z));
		}

		return false;
	}

	// (kept to be put back if the new way is refused below: the way being walked goes on)
	TArray<FVector> KeptPoints = PathPoints;
	PathPoints = Path->PathPoints;

	// Lot 24, cycle 29: the corners of the way moved away from the walls. A path turns at the corners of the walls, at the
	// radius of the player, and the view rounded the end of each container within a metre of it (the container over half
	// the picture in the Dockside film at 50.5 to 51.6 s). Each corner is moved up to 90 cm away from what stands within
	// 1.2 m of it (eight lines at chest height), when the moved corner is on the navigation and both legs to it stay on it
	// SF_AUTO_WALLGAP=0: as before, to compare
	static const bool bCornerGapOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WALLGAP")) == TEXT("0");

	if (!bCornerGapOff)
	{
		FCollisionQueryParams CornerParams(SCENE_QUERY_STAT(ShooterAutoPlayCornerGap), false, Me);

		for (int32 Index = 1; Index + 1 < PathPoints.Num(); ++Index)
		{
			const FVector Corner = PathPoints[Index];
			const FVector Chest = Corner + FVector(0.0f, 0.0f, 130.0f);
			FVector Push = FVector::ZeroVector;

			for (int32 Step = 0; Step < 8; ++Step)
			{
				const FVector Direction = FRotator(0.0f, Step * 45.0f, 0.0f).Vector();
				FHitResult Hit;

				if (GetWorld()->LineTraceSingleByChannel(Hit, Chest, Chest + Direction * 120.0f, ECC_Visibility, CornerParams))
				{
					Push -= Direction * (120.0f - Hit.Distance);
				}
			}

			Push.Z = 0.0f;

			if (Push.SizeSquared() < 100.0f)
			{
				continue;
			}

			FNavLocation Moved;
			FVector Blocked;

			if (NavSystem->ProjectPointToNavigation(Corner + Push.GetClampedToMaxSize(90.0f), Moved, FVector(30.0f, 30.0f, 120.0f))
				&& !UNavigationSystemV1::NavigationRaycast(this, PathPoints[Index - 1], Moved.Location, Blocked)
				&& !UNavigationSystemV1::NavigationRaycast(this, Moved.Location, PathPoints[Index + 1], Blocked))
			{
				PathPoints[Index] = Moved.Location;
				++CornerGapMoves;
			}
		}
	}

	// Lot 24, cycle 36: room for the player along the way. Some things the navigation does not know stand on it (the drums
	// on the upper pallet beside the container of Dockside where the player stopped, a door leaf, a prop without effect on
	// the navigation): the player is held there and faces it over the whole picture. Its capsule (34 cm, the radius of the
	// agent of the navigation) is tried along the way, and a way it cannot follow is refused: the goal chooser takes
	// another one. SF_AUTO_SQUEEZE=0: every way, as before
	static const bool bSqueezeOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_SQUEEZE")) == TEXT("0");

	// Lot 24, cycle 37: the middle of the narrow passages. The navigation passed a door of the gatehouse of Dockside up to
	// 60 cm from its middle while the frame of the door stands 91 cm from it: the capsule of the player (34 cm) rubbed the
	// frame, and the player slid along the wall inside for 2 s with the wall over the picture (film_dock_t, 109.4 s;
	// spot_dock3). Where the capsule fits only moved aside, a point of the way is put at that place, the way goes through
	// the middle. SF_AUTO_NARROWFIX=0: as before
	static const bool bNarrowFixOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_NARROWFIX")) == TEXT("0");

	if (!bNarrowFixOff && !bSqueezeOff)
	{
		NarrowFixes += CenterNarrowWays(GetWorld(), Me, PathPoints);
	}

	FVector Squeeze;
	FString SqueezeWhat;

	if (!bSqueezeOff && !bSqueezeAllowed && FindSqueeze(GetWorld(), Me, PathPoints, Squeeze, &SqueezeWhat))
	{
		++SqueezeRefusals;
		++ChoiceSqueezes;
		const double Now = GetWorld()->GetTimeSeconds();

		if (Now - LastSqueezeLogTime > 5.0 || FVector::DistSquared2D(Squeeze, LastSqueezePlace) > FMath::Square(300.0f))
		{
			LastSqueezeLogTime = Now;
			LastSqueezePlace = Squeeze;
			Log(TEXT("squeeze"), FString::Printf(TEXT("%.0f %.0f %.0f from %.0f %.0f by %s"), Squeeze.X, Squeeze.Y, Squeeze.Z, PathPoints[0].X, PathPoints[0].Y, *SqueezeWhat));
		}

		PathPoints = MoveTemp(KeptPoints);
		return false;
	}

	PathIndex = 1;
	Goal = End;
	bHasGoal = true;
	return true;
}

int32 UShooterAutoPlayComponent::CenterNarrowWays(UWorld* World, const ACharacter* Me, TArray<FVector>& Points)
{
	UNavigationSystemV1* NavSystem = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
	const UCapsuleComponent* Capsule = Me ? Me->GetCapsuleComponent() : nullptr;

	if (!World || !NavSystem || !Capsule || Points.Num() < 2)
	{
		return 0;
	}

	// the capsule of the room check (FindSqueeze), at its full radius: the way has to leave the player free of the frames.
	// Lot 24, cycle 41: and 6 cm more. The way out of the east door of the gatehouse of Dockside fitted the capsule with
	// 0.8 cm to spare by the north jamb, so no point was put in the middle; walking, the player caught the jamb, slid back
	// into the room and was held there under fire (C41_dockdom, 82 to 85 s). SF_AUTO_NARROWMARGIN: the margin in cm
	static const float Margin = [] { const FString Value = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_NARROWMARGIN")); return Value.IsEmpty() ? 6.0f : FCString::Atof(*Value); }();
	const float Radius = Capsule->GetScaledCapsuleRadius() + Margin;
	const float Lift = 60.0f;
	const float HalfHeight = FMath::Max((Capsule->GetScaledCapsuleHalfHeight() * 2.0f - Lift) * 0.5f, Radius);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, HalfHeight);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayNarrow), false, Me);
	FCollisionResponseParams Response;
	Response.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	Response.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
	const FVector NavExtent(10.0f, 10.0f, 100.0f);

	const auto Fits = [World, &Shape, &Params, &Response, Lift, HalfHeight](const FVector& Ground)
	{
		return !World->OverlapBlockingTestByChannel(Ground + FVector(0.0f, 0.0f, Lift + HalfHeight), FQuat::Identity, ECC_Pawn, Shape, Params, Response);
	};

	// Lot 24, cycle 41: a new leg stays on the navigation, or the capsule itself (without the margin) passes along it. Out of
	// the east door of the gatehouse of Dockside the point put in the middle of the door was refused: the leg from it to the
	// next point cut the corner of the navigation where the strip through the door meets the open ground, 30 cm from the
	// wall, where nothing stands (probe C41g_dock). SF_AUTO_NARROWSWEEP=0: the navigation alone, as before
	static const bool bNarrowSweepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_NARROWSWEEP")) == TEXT("0");
	const FCollisionShape Body = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), HalfHeight);
	const auto LegFree = [World, &Body, &Params, &Response, Lift, HalfHeight](const FVector& A, const FVector& B)
	{
		FVector Blocked;

		if (!UNavigationSystemV1::NavigationRaycast(World, A, B, Blocked))
		{
			return true;
		}

		if (bNarrowSweepOff)
		{
			return false;
		}

		const FVector Up(0.0f, 0.0f, Lift + HalfHeight);
		return !World->SweepTestByChannel(A + Up, B + Up, FQuat::Identity, ECC_Pawn, Body, Params, Response);
	};

	// every 20 cm of each leg, out of its ends (the corners have their own gap, cycle 29): where the capsule does not fit,
	// a place 8 to 32 cm to the side where it fits, on the navigation. A run of such places gives one point, at
	// their middle, when both new legs stay on the navigation
	TArray<FVector> Result;
	Result.Reserve(Points.Num() + 8);
	Result.Add(Points[0]);
	int32 Added = 0;
	int32 Samples = 0;

	for (int32 Index = 0; Index + 1 < Points.Num(); ++Index)
	{
		const FVector From = Points[Index];
		const FVector To = Points[Index + 1];
		const float Leg = static_cast<float>(FVector::Dist2D(From, To));
		const FVector Side = FVector::CrossProduct(FVector::UpVector, (To - From).GetSafeNormal2D());
		FVector RunSum = FVector::ZeroVector;
		int32 RunCount = 0;

		const auto CloseRun = [&]()
		{
			if (RunCount > 0 && Added < 8)
			{
				FNavLocation Middle;

				if (NavSystem->ProjectPointToNavigation(RunSum / RunCount, Middle, NavExtent)
					&& LegFree(Result.Last(), Middle.Location)
					&& LegFree(Middle.Location, To))
				{
					Result.Add(Middle.Location);
					++Added;
				}
			}

			RunSum = FVector::ZeroVector;
			RunCount = 0;
		};

		for (float Distance = 40.0f; Distance < Leg - 20.0f; Distance += 20.0f)
		{
			if (++Samples > 300)
			{
				break;
			}

			FNavLocation OnNav;
			const FVector Sample = From + (To - From) * (Distance / FMath::Max(Leg, 1.0f));

			if (!NavSystem->ProjectPointToNavigation(Sample, OnNav, NavExtent))
			{
				CloseRun();
				continue;
			}

			// Lot 24, cycle 41: the place on the straight line the player walks, at the height of the navigation. The
			// projection moved the samples by the north jamb of the east door of the gatehouse of Dockside 6 cm back to the
			// edge of the navigation, where the capsule fitted, while the line itself passed 0.8 cm from the jamb
			const FVector Ground(Sample.X, Sample.Y, OnNav.Location.Z);

			if (Fits(Ground))
			{
				CloseRun();
				continue;
			}

			// the places aside where it fits, on each side; the side where it fits nearest, and there the middle one of the
			// places that fit (the first one alone left the capsule 2 cm from the frame of a door)
			TArray<FVector, TInlineAllocator<4>> Fitting[2];
			int32 Nearest[2] = { INDEX_NONE, INDEX_NONE };

			for (int32 SideIndex = 0; SideIndex < 2; ++SideIndex)
			{
				for (int32 Step = 1; Step <= 4; ++Step)
				{
					const float Offset = (SideIndex == 0 ? 8.0f : -8.0f) * Step;
					FNavLocation Aside;

					if (NavSystem->ProjectPointToNavigation(Ground + Side * Offset, Aside, FVector(4.0f, 4.0f, 100.0f)) && Fits(Aside.Location))
					{
						Nearest[SideIndex] = Nearest[SideIndex] == INDEX_NONE ? Step : Nearest[SideIndex];
						Fitting[SideIndex].Add(Aside.Location);
					}
				}
			}

			const bool bFound = Nearest[0] != INDEX_NONE || Nearest[1] != INDEX_NONE;

			if (bFound)
			{
				const int32 Pick = Nearest[1] == INDEX_NONE || (Nearest[0] != INDEX_NONE && Nearest[0] <= Nearest[1]) ? 0 : 1;
				RunSum += Fitting[Pick][Fitting[Pick].Num() / 2];
				++RunCount;
			}

			if (!bFound)
			{
				// no room aside either: the room check below refuses the way
				CloseRun();
			}
		}

		CloseRun();
		Result.Add(To);
	}

	if (Added > 0)
	{
		Points = MoveTemp(Result);
	}

	return Added;
}

int32 UShooterAutoPlayComponent::TestNarrowWay(ACharacter* Pawn, FVector To, TArray<FVector>& OutPoints)
{
	OutPoints.Reset();
	UWorld* World = Pawn ? Pawn->GetWorld() : nullptr;
	const UNavigationPath* Path = World ? UNavigationSystemV1::FindPathToLocationSynchronously(World, Pawn->GetActorLocation(), To, Pawn) : nullptr;

	if (!Path || !Path->IsValid())
	{
		return 0;
	}

	OutPoints = Path->PathPoints;
	return CenterNarrowWays(World, Pawn, OutPoints);
}

bool UShooterAutoPlayComponent::TestPathRoom(ACharacter* Pawn, FVector To, FVector& OutPlace, FString& OutWhat)
{
	OutPlace = FVector::ZeroVector;
	OutWhat.Reset();
	UWorld* World = Pawn ? Pawn->GetWorld() : nullptr;
	const UNavigationPath* Path = World ? UNavigationSystemV1::FindPathToLocationSynchronously(World, Pawn->GetActorLocation(), To, Pawn) : nullptr;
	return Path && Path->IsValid() && FindSqueeze(World, Pawn, Path->PathPoints, OutPlace, &OutWhat);
}

bool UShooterAutoPlayComponent::FindSqueeze(UWorld* World, const ACharacter* Me, const TArray<FVector>& Points, FVector& OutPlace, FString* OutWhat)
{
	UNavigationSystemV1* NavSystem = World ? FNavigationSystem::GetCurrent<UNavigationSystemV1>(World) : nullptr;
	const UCapsuleComponent* Capsule = Me ? Me->GetCapsuleComponent() : nullptr;

	if (!World || !NavSystem || !Capsule || Points.Num() < 2)
	{
		return false;
	}

	// the capsule of the player 1 cm narrower, from 60 cm over the ground to its top: the steps, the curbs and what a
	// player steps over are left out, and the pawns and the bodies too (an ally in the way moves on)
	const float Radius = Capsule->GetScaledCapsuleRadius() - 1.0f;
	const float Lift = 60.0f;
	const float HalfHeight = FMath::Max((Capsule->GetScaledCapsuleHalfHeight() * 2.0f - Lift) * 0.5f, Radius);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, HalfHeight);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlaySqueeze), false, Me);
	FCollisionResponseParams Response;
	Response.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	Response.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);

	const auto Fits = [World, &Shape, &Params, &Response, Lift, HalfHeight](const FVector& Ground)
	{
		return !World->OverlapBlockingTestByChannel(Ground + FVector(0.0f, 0.0f, Lift + HalfHeight), FQuat::Identity, ECC_Pawn, Shape, Params, Response);
	};

	// every 40 cm of the way past its first 80 (where the player stands, it fits), up to 60 m: the capsule on the ground of
	// the navigation there, else 15 or 30 cm to either side of the way (a way passes the corners at the radius of the
	// agent, and the player slides along a single wall). Not on a stair or a ramp: the navigation there is a slope under
	// the steps, and the capsule set on it met the edge of the well or the railing (all 7 ways refused out of 160 at
	// Varnovo, C36_room_town2, in the middle of the two stairs of the shops, where the players go up). Nor where the way
	// is off the navigation. SF_AUTO_SQUEEZESLOPE=0: those places tried too, as at first
	static const bool bSlopeTried = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_SQUEEZESLOPE")) == TEXT("0");
	const FVector NavExtent(10.0f, 10.0f, 100.0f);
	float Along = 0.0f;
	int32 Samples = 0;

	for (int32 Index = 0; Index + 1 < Points.Num(); ++Index)
	{
		const FVector From = Points[Index];
		const FVector To = Points[Index + 1];
		const float Leg = static_cast<float>(FVector::Dist(From, To));
		const FVector Side = FVector::CrossProduct(FVector::UpVector, (To - From).GetSafeNormal2D());

		for (float Distance = 0.0f; Distance < Leg; Distance += 40.0f)
		{
			if (Along + Distance < 80.0f)
			{
				continue;
			}

			if (++Samples > 150)
			{
				return false;
			}

			FVector Ground = From + (To - From) * (Distance / FMath::Max(Leg, 1.0f));
			FNavLocation OnNav;

			if (NavSystem->ProjectPointToNavigation(Ground, OnNav, NavExtent))
			{
				Ground = OnNav.Location;
			}
			else if (!bSlopeTried)
			{
				continue;
			}

			if (!bSlopeTried)
			{
				// the ground 30 cm further along the way: more than 9 cm higher or lower is a slope of 17 degrees or more
				const FVector Further = From + (To - From) * (FMath::Min(Distance + 30.0f, Leg) / FMath::Max(Leg, 1.0f));
				FNavLocation FurtherOnNav;

				if (Leg - Distance > 10.0f && NavSystem->ProjectPointToNavigation(Further, FurtherOnNav, NavExtent)
					&& FMath::Abs(FurtherOnNav.Location.Z - Ground.Z) > 9.0f * FMath::Max(static_cast<float>(FVector::Dist2D(FurtherOnNav.Location, Ground)), 1.0f) / 30.0f)
				{
					continue;
				}
			}

			if (Fits(Ground))
			{
				continue;
			}

			bool bRoom = false;

			for (const float Offset : { 15.0f, -15.0f, 30.0f, -30.0f })
			{
				if (Fits(Ground + Side * Offset))
				{
					bRoom = true;
					break;
				}
			}

			if (!bRoom)
			{
				OutPlace = Ground;

				// what stands there, for the journal and the probes
				if (OutWhat)
				{
					TArray<FOverlapResult> Overlaps;
					World->OverlapMultiByChannel(Overlaps, Ground + FVector(0.0f, 0.0f, Lift + HalfHeight), FQuat::Identity, ECC_Pawn, Shape, Params, Response);

					for (const FOverlapResult& Overlap : Overlaps)
					{
						const UPrimitiveComponent* Component = Overlap.GetComponent();

						if (Overlap.bBlockingHit && Component)
						{
							const UStaticMeshComponent* MeshComponent = Cast<UStaticMeshComponent>(Component);
							*OutWhat = FString::Printf(TEXT("%s/%s"), Component->GetOwner() ? *Component->GetOwner()->GetName() : TEXT("none"),
								MeshComponent && MeshComponent->GetStaticMesh() ? *MeshComponent->GetStaticMesh()->GetName() : *Component->GetName());
							break;
						}
					}
				}

				return true;
			}
		}

		Along += Leg;
	}

	return false;
}

void UShooterAutoPlayComponent::ChooseGoal(AShooterPlayerController* PC, AShooterCharacter* Me, const AShooterGameState* GameState, double Now)
{
	NextGoalTime = Now + 1.5;
	ChoiceSqueezes = 0;

	const FVector Here = Me->GetActorLocation();
	const int32 MyTeam = static_cast<int32>(Me->GetTeamByte());

	// in a fight the movement is the fight's own
	if (Target.IsValid())
	{
		return;
	}

	// Domination: a flag to take, or a flag of the team under attack (not while leaving a place that held the player)
	if (GameState->IsDomination() && Now >= ForceRoamUntil)
	{
		AShooterFlag* Best = nullptr;
		float BestScore = 0.8f;
		// Lot 24, cycle 47, for the films that check one flag: SF_AUTO_FLAGBIAS=<letter> adds 2 to the score of that flag while
		// it is to take or threatened, so that the player goes and holds it more often than its distance would make it. Not
		// once it is held: the player then walked from place to place of a zone it already held for minutes (C47_dockC_pre,
		// 150 s), which no match does
		static const FString FlagBias = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_FLAGBIAS"));

		for (AShooterFlag* Flag : GameState->GetFlags())
		{
			if (!Flag)
			{
				continue;
			}

			const bool bOurs = Flag->GetOwnerTeam() == MyTeam;
			const bool bThreatened = bOurs && (Flag->GetCapturingTeam() == 1 - MyTeam || Flag->GetTeamCount(1 - MyTeam) > 0);
			float Score = bOurs ? (bThreatened ? 3.4f : 0.0f) : 3.0f;
			Score -= FMath::Min(static_cast<float>(FVector::Dist2D(Flag->GetActorLocation(), Here)), 9000.0f) / 3000.0f;
			Score += (Flag == GoalFlag.Get()) ? 0.6f : 0.0f;
			Score += (!FlagBias.IsEmpty() && (!bOurs || bThreatened) && Flag->GetLetter().ToString() == FlagBias) ? 2.0f : 0.0f;

			if (Score > BestScore)
			{
				BestScore = Score;
				Best = Flag;
			}
		}

		if (Best)
		{
			if (Best == GoalFlag.Get() && bHasGoal)
			{
				return;
			}

			// a place in the zone, off the pole
			const FVector Spot = Best->GetActorLocation() + FVector(FMath::FRandRange(-1.0f, 1.0f), FMath::FRandRange(-1.0f, 1.0f), 0.0f).GetSafeNormal() * Best->GetZoneRadius() * 0.45f;

			if (SetPathTo(Me, Spot) || SetPathTo(Me, Best->GetActorLocation()))
			{
				GoalFlag = Best;
				GoalKind = TEXT("flag");
				return;
			}
		}

		GoalFlag = nullptr;
	}

	// hurt, and nobody in sight: a few meters back the way it came, the time for the health to come back, as a player who
	// knows that it does. Not on a flag it is taking
	const float Health = Me->GetCurrentHP() / FMath::Max(Me->GetMaxHP(), 1.0f);
	const bool bHurtLately = Now - Me->GetLastDamageTime() < 10.0;
	bHealing = bHurtLately && Profile.HealHealth > 0.0f && (bHealing ? Health < Profile.HealedHealth : Health < Profile.HealHealth);

	if (bHealing)
	{
		if (GoalKind != TEXT("heal"))
		{
			bHasGoal = false;
			GoalFlag = nullptr;

			if (Trail.Num() >= 4)
			{
				SetPathTo(Me, Trail[0]);
			}

			GoalKind = TEXT("heal");
			++Heals;
		}

		return;
	}

	if (GoalKind == TEXT("heal"))
	{
		GoalKind.Reset();
		bHasGoal = false;
	}

	// held again and again at the same place a moment ago: no chase and no support, a far roam point
	const bool bLeaving = Now < ForceRoamUntil;

	// Lot 24, cycle 29: short of ammo (the primary weapon dry, or less than a magazine left behind the one in it) and nobody
	// in sight for 2 s: the nearest weapon an enemy dropped within 20 m, as a player goes over a body for its ammo
	// SF_AUTO_AMMOTRIP=0: never
	static const bool bAmmoTripOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_AMMOTRIP")) == TEXT("0");
	const AShooterWeapon* HeldWeapon = Me->GetCurrentWeapon();
	const bool bShortOfAmmo = bPrimaryDry || (!bOnSecondary && HeldWeapon && !HeldWeapon->HasInfiniteReserveAmmo()
		&& HeldWeapon->GetReserveAmmo() < HeldWeapon->GetMagazineSize());

	if (!bAmmoTripOff && bShortOfAmmo && !bLeaving && Now - LastTargetSeen > 2.0)
	{
		if (GoalKind == TEXT("ammo") && bHasGoal && AmmoDrop.IsValid())
		{
			return;
		}

		AShooterWeaponDrop* NearestDrop = nullptr;
		float NearestDistance = 2000.0f;

		for (TActorIterator<AShooterWeaponDrop> It(GetWorld()); It; ++It)
		{
			const float Distance = static_cast<float>(FVector::Dist(It->GetActorLocation(), Here));

			if (It->HasLanded() && Distance < NearestDistance)
			{
				NearestDrop = *It;
				NearestDistance = Distance;
			}
		}

		// Lot 24, cycle 30: to the middle of the weapon, where its pickup sphere is, and one trip per weapon in the journal
		// (the end of the way reached 1.2 m from it, outside the sphere, started the trip again three or four times)
		if (NearestDrop && SetPathTo(Me, NearestDrop->GetBoxCenter()))
		{
			if (AmmoDrop.Get() != NearestDrop)
			{
				++AmmoTrips;
				Log(TEXT("ammo_trip"), FString::Printf(TEXT("%.1f"), NearestDistance / 100.0f));
			}

			AmmoDrop = NearestDrop;
			GoalKind = TEXT("ammo");
			return;
		}
	}

	if (bLeaving && bHasGoal && GoalKind == TEXT("roam"))
	{
		return;
	}

	// an enemy seen a moment ago: after it
	if (!bLeaving && !bLastTargetDead && Now - LastTargetSeen < 6.0 && FVector::DistSquared2D(LastTargetLocation, Here) > FMath::Square(250.0f))
	{
		if (GoalKind == TEXT("chase") && bHasGoal && FVector::DistSquared2D(Goal, LastTargetLocation) < FMath::Square(400.0f))
		{
			return;
		}

		if (SetPathTo(Me, LastTargetLocation))
		{
			GoalKind = TEXT("chase");
			return;
		}
	}

	if (!bLeaving && bHasGoal && (GoalKind == TEXT("support") || GoalKind == TEXT("roam")))
	{
		return;
	}

	// where the team fights: the nearest enemy an ally is shooting at (what the sound and the kill feed tell a player)
	const AActor* Nearest = nullptr;
	float NearestDistance = 7000.0f;

	for (TActorIterator<AShooterAIController> It(GetWorld()); It; ++It)
	{
		const AActor* Engaged = It->GetCurrentTarget();

		if (Engaged && It->GetPawn() && ShooterTeams::AreTeammates(It->GetPawn(), Me))
		{
			const float Distance = static_cast<float>(FVector::Dist2D(Engaged->GetActorLocation(), Here));

			if (Distance < NearestDistance && Distance > 900.0f)
			{
				NearestDistance = Distance;
				Nearest = Engaged;
			}
		}
	}

	if (Nearest && !bLeaving)
	{
		// short of it: the last stretch is done with the eyes
		const FVector Short = Nearest->GetActorLocation() + (Here - Nearest->GetActorLocation()).GetSafeNormal2D() * 700.0f;

		if (SetPathTo(Me, Short))
		{
			GoalKind = TEXT("support");
			return;
		}
	}

	// nothing known: the roam points of the map, far first, never the last ones visited
	TArray<AActor*> Points;

	for (TActorIterator<ATargetPoint> It(GetWorld()); It; ++It)
	{
		// (leaving a place: any floor, and far)
		if (It->ActorHasTag(FName("BotRoamPoint")) && !RecentRoamPoints.Contains(*It) && (bLeaving || FMath::Abs(It->GetActorLocation().Z - Here.Z) < 400.0f))
		{
			const float Distance = static_cast<float>(FVector::Dist2D(It->GetActorLocation(), Here));

			if (Distance > (bLeaving ? 2500.0f : 1500.0f) && Distance < 7000.0f)
			{
				Points.Add(*It);
			}
		}
	}

	// Lot 24, cycle 35: just spawned, a roam point ahead of the facing the spawn gave (the way out of it), as a player sets
	// off the way he faces. A point behind turned the view by 140 degrees in the first second of the match (C35_sv_dock).
	// SF_AUTO_ROAMAHEAD=0: any of them, as before
	static const bool bRoamAheadOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_ROAMAHEAD")) == TEXT("0");

	if (!bRoamAheadOff && Now - LifeStart < 1.0 && Points.Num() > 1)
	{
		const FVector Facing = FRotator(0.0f, PC->GetControlRotation().Yaw, 0.0f).Vector();
		TArray<AActor*> Ahead = Points.FilterByPredicate([&Here, &Facing](const AActor* Point)
		{
			return FVector::DotProduct((Point->GetActorLocation() - Here).GetSafeNormal2D(), Facing) > 0.0;
		});

		if (!Ahead.IsEmpty())
		{
			Points = MoveTemp(Ahead);
		}
	}

	for (int32 Try = 0; Try < 4 && !Points.IsEmpty(); ++Try)
	{
		AActor* Point = Points[FMath::RandRange(0, Points.Num() - 1)];

		if (SetPathTo(Me, Point->GetActorLocation()))
		{
			RecentRoamPoints.Insert(Point, 0);
			RecentRoamPoints.SetNum(FMath::Min(RecentRoamPoints.Num(), 5));
			GoalKind = TEXT("roam");
			return;
		}
	}

	// a map without roam points: anywhere reachable
	if (UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		FNavLocation Anywhere;

		const bool bAnywhere = NavSystem->GetRandomReachablePointInRadius(Here, 4000.0f, Anywhere);

		if (bAnywhere && SetPathTo(Me, Anywhere.Location))
		{
			GoalKind = TEXT("roam");
			return;
		}

		// Lot 24, cycle 36: every way refused for want of room (FindSqueeze), as in a room whose only way out is narrow: the
		// last one is taken all the same rather than standing there, the slide and the jump do what they can
		if (bAnywhere && ChoiceSqueezes > 0)
		{
			bSqueezeAllowed = true;
			const bool bTaken = SetPathTo(Me, Anywhere.Location);
			bSqueezeAllowed = false;

			if (bTaken)
			{
				++SqueezeAllowed;
				GoalKind = TEXT("roam");
				return;
			}
		}

		// no way found from here: wedged off the ground the paths know. Straight back to the last place a path started from,
		// or to the nearest ground they know, as a player would back out the way he came
		FNavLocation Near;
		const bool bKnown = Trail.Num() >= 3 && FVector::DistSquared2D(Trail[0], Here) > FMath::Square(120.0f);

		if (bKnown || NavSystem->ProjectPointToNavigation(Here, Near, FVector(900.0f, 900.0f, 500.0f)))
		{
			PathPoints.Reset();
			PathPoints.Add(Here);
			PathPoints.Add(bKnown ? Trail[0] : Near.Location);
			PathIndex = 1;
			Goal = PathPoints[1];
			bHasGoal = true;
			GoalKind = TEXT("recover");
			NextGoalTime = Now + 2.5;
			++Recoveries;
			Log(TEXT("recover"), FString::Printf(TEXT("%.0f %.0f %.0f"), Here.X, Here.Y, Here.Z));

			// the next try, if this one fails too, goes to the nearest ground the paths know
			Trail.Reset();
		}
	}
}

bool UShooterAutoPlayComponent::FindSlideFace(const AShooterCharacter* Me, const FVector& Direction, FVector& OutNormal, FString& OutWhat) const
{
	const FVector Ahead = Direction.GetSafeNormal2D();
	OutWhat = TEXT("none");

	if (Ahead.IsNearlyZero())
	{
		return false;
	}

	const float Radius = Me->GetSimpleCollisionRadius();
	const float HalfHeight = Me->GetSimpleCollisionHalfHeight();
	const FVector Center = Me->GetActorLocation();
	const float Feet = static_cast<float>(Center.Z) - HalfHeight;
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Ahead);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayTallBlock), false, Me);
	TArray<AActor*> Attached;
	Me->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);

	// a line a step long ahead of the capsule, at a height over the feet and across it (-1 to 1 of its radius)
	auto TraceAhead = [&](float Height, float Offset, FHitResult& Hit)
	{
		const FVector Start(Center.X + Side.X * Radius * Offset, Center.Y + Side.Y * Radius * Offset, Feet + Height);
		return GetWorld()->LineTraceSingleByChannel(Hit, Start, Start + Ahead * (Radius + 45.0f), ECC_Pawn, Params) && !Hit.bStartPenetrating;
	};

	// 1.5 m over the feet: over the sandbags, the Jersey barriers and the low walls the jump and the vault deal with
	// (UShooterTraversalComponent vaults up to 1.25 m and mantles up to 1.45 m), under the lintels of the doors
	float Nearest = TNumericLimits<float>::Max();

	for (const float Offset : { 0.0f, -0.9f, 0.9f })
	{
		FHitResult Hit;

		if (TraceAhead(150.0f, Offset, Hit) && Hit.Distance < Nearest)
		{
			Nearest = static_cast<float>(Hit.Distance);
			OutNormal = Hit.ImpactNormal.GetSafeNormal2D();
		}
	}

	if (Nearest < TNumericLimits<float>::Max() && !OutNormal.IsNearlyZero())
	{
		OutWhat = TEXT("tall");
		return true;
	}

	// something low in the middle, at the height of the knees: a curb, a pile of snow, sandbags; the jump (or the vault
	// it turns into) clears it
	FHitResult Low;

	if (TraceAhead(40.0f, 0.0f, Low))
	{
		OutWhat = TEXT("low");
		return false;
	}

	// nothing in the middle: the capsule is caught on its side, by a door jamb, the corner of a wall or an ally, and the
	// jump faced the wall with the weapon raised (the review rev14, at 4 s and 76 s of a match of Varnovo). The capsule
	// swept a step along the way finds the face; its foot raised 30 cm, over the curbs and the steps, a little thinner so
	// that it does not start inside what it touches
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius - 2.0f, HalfHeight - 15.0f);
	const FVector SweepStart = Center + FVector(0.0f, 0.0f, 15.0f);
	FHitResult Hit;

	if (GetWorld()->SweepSingleByChannel(Hit, SweepStart, SweepStart + Ahead * 30.0f, FQuat::Identity, ECC_Pawn, Shape, Params) && !Hit.bStartPenetrating)
	{
		const FVector Normal = Hit.ImpactNormal.GetSafeNormal2D();

		if (!Normal.IsNearlyZero())
		{
			OutNormal = Normal;
			OutWhat = TEXT("side");
			return true;
		}
	}

	return false;
}

bool UShooterAutoPlayComponent::IsStepFree(const AShooterCharacter* Me, const FVector& Direction, float Length) const
{
	const FVector Step = Direction.GetSafeNormal2D();

	if (Step.IsNearlyZero() || !GetWorld())
	{
		return true;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayFightStep), false, Me);
	TArray<AActor*> Attached;
	Me->GetAttachedActors(Attached);
	Params.AddIgnoredActors(Attached);

	// the capsule a little thinner, its foot raised 40 cm over the curbs and the steps it walks up, so that it does not
	// start inside the floor or a wall it stands against. Other characters block it too: no side step into an ally
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Me->GetSimpleCollisionRadius() - 4.0f, Me->GetSimpleCollisionHalfHeight() - 20.0f);
	const FVector Start = Me->GetActorLocation() + FVector(0.0f, 0.0f, 20.0f);
	FHitResult Hit;

	if (!GetWorld()->SweepSingleByChannel(Hit, Start, Start + Step * Length, FQuat::Identity, ECC_Pawn, Shape, Params))
	{
		return true;
	}

	// started against something: blocked only when that face is toward the step
	if (Hit.bStartPenetrating)
	{
		return FVector::DotProduct(Hit.ImpactNormal.GetSafeNormal2D(), Step) > -0.3f;
	}

	// Lot 24, cycle 40: a slope it can walk is not a block. With the foot raised 20 cm, 60 cm up a slope of 25 degrees
	// already touched the ground, and a side step uphill counted as blocked
	static const bool bStepSlopeOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_STEPSLOPE")) == TEXT("0");
	const UCharacterMovementComponent* Movement = Me->GetCharacterMovement();
	return !bStepSlopeOff && Movement && Hit.ImpactNormal.Z >= Movement->GetWalkableFloorZ() && !Cast<APawn>(Hit.GetActor());
}

const ACharacter* UShooterAutoPlayComponent::FindAllyOnSegment(const AShooterCharacter* Me, const FVector& From, const FVector& To, float Clearance) const
{
	const ACharacter* Best = nullptr;
	double BestAlong = TNumericLimits<double>::Max();

	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const ACharacter* Other = *It;

		if (Other == Me || !ShooterTeams::AreTeammates(Me, Other) || !ShooterTeams::IsActorAlive(Other))
		{
			continue;
		}

		// the axis of its capsule, from the foot to the top of the head
		const FVector Center = Other->GetActorLocation();
		const FVector Up(0.0f, 0.0f, Other->GetSimpleCollisionHalfHeight());
		FVector OnSegment;
		FVector OnAxis;
		FMath::SegmentDistToSegmentSafe(From, To, Center - Up, Center + Up, OnSegment, OnAxis);

		if (FVector::DistSquared(OnSegment, OnAxis) < FMath::Square(Other->GetSimpleCollisionRadius() + Clearance))
		{
			const double Along = FVector::DistSquared(From, OnSegment);

			if (Along < BestAlong)
			{
				BestAlong = Along;
				Best = Other;
			}
		}
	}

	return Best;
}

FVector UShooterAutoPlayComponent::UpdateMovement(AShooterPlayerController* PC, AShooterCharacter* Me, const AShooterGameState* GameState, double Now, float DeltaTime)
{
	const FVector Here = Me->GetActorLocation();
	const float Stride = static_cast<float>(FVector::Dist2D(Here, LastLocation));
	DistanceWalked += Stride < 500.0f ? Stride : 0.0f;
	LastLocation = Here;

	const int32 MyTeam = static_cast<int32>(Me->GetTeamByte());
	const AShooterFlag* HereFlag = GameState->IsDomination() ? GameState->GetFlagAt(Me) : nullptr;
	const bool bTaking = HereFlag && HereFlag->GetOwnerTeam() != MyTeam;
	const AActor* Enemy = Target.Get();
	UNavigationSystemV1* NavSystem = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
	FVector Move = FVector::ZeroVector;
	float Remaining = 0.0f;
	const bool bWasHolding = bHoldingFlag;
	bHoldingFlag = false;

	// Lot 24, cycle 36: alone on a flag to take, the player walked straight to the middle of the zone from 60 % of its
	// radius. The zone of flag C of Dockside reaches into the gatehouse: from inside, that line went into its east wall and
	// onto the camp bed along it, off the navigation, and the player stayed there 1 to 3 s at a time with the wall over the
	// picture (rev39_4, four times at 2936 270 to 360, 107 to 115 s; rev38_4 76 s). When the line to the middle is cut on
	// the navigation, it goes there by a way, as to a flag out of the zone. SF_AUTO_HOLDWAY=0: the straight line, as before
	static const bool bHoldWayOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HOLDWAY")) == TEXT("0");
	bool bHoldByWay = false;
	// Lot 24, cycle 40: in a fight the side step went into the wall or the car beside the player, which slowed it, and the
	// unblocking made it jump in the middle of the fire fight, the view and the weapon lifted (since rev38, 73 jumps and 71
	// slides in a fight against 20 and 31 out of one; film_dock_v at 108.5 s, aiming down a lane of containers). The side
	// step and the step back are tried with the capsule five times a second: a blocked side turns to the other, both
	// blocked, no side step. A block in a fight turns the side step, a second one stops it 1 s, never a jump.
	// SF_AUTO_FIGHTSTEP=0: as before
	static const bool bFightStepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_FIGHTSTEP")) == TEXT("0");

	if (!bHoldWayOff && !Enemy && bTaking && NavSystem
		&& FVector::DistSquared2D(HereFlag->GetActorLocation(), Here) > FMath::Square(HereFlag->GetZoneRadius() * 0.6f))
	{
		const FVector FlagGround = HereFlag->GetActorLocation();
		const FVector FeetHere(Here.X, Here.Y, Here.Z - Me->GetSimpleCollisionHalfHeight());
		FVector Blocked;

		if (UNavigationSystemV1::NavigationRaycast(this, FeetHere, FlagGround, Blocked))
		{
			bHoldByWay = true;

			if (Now >= NextHoldWayTime || !bHasGoal || !PathPoints.IsValidIndex(PathIndex))
			{
				NextHoldWayTime = Now + 2.0;

				if (SetPathTo(Me, FlagGround))
				{
					GoalKind = TEXT("flag");
					++HoldWays;
				}
			}
		}
	}

	if (Enemy)
	{
		// the fight: side steps, and the distance the weapon likes
		bLookAheadValid = false;
		if (Now >= NextStrafeFlip)
		{
			StrafeSign = FMath::RandBool() ? 1.0f : -1.0f;
			NextStrafeFlip = Now + FMath::FRandRange(0.6f, 1.3f);
			NextFightStepCheck = 0.0;
		}

		const FVector ToEnemy = (Enemy->GetActorLocation() - Here).GetSafeNormal2D();
		const float Distance = static_cast<float>(FVector::Dist2D(Enemy->GetActorLocation(), Here));
		const AShooterWeapon* Weapon = Me->GetCurrentWeapon();
		const float Far = Weapon ? FMath::Clamp(Weapon->GetMaxRange() * 0.3f, 1200.0f, 3500.0f) : 2000.0f;
		// badly hurt: it gives ground while it fights
		const bool bGiveGround = Me->GetCurrentHP() < Me->GetMaxHP() * Profile.GiveGroundHealth;
		const float Forward = bGiveGround ? -0.8f : (Distance > Far ? 1.0f : (Distance < 450.0f ? -0.7f : 0.0f));
		float Toward = Forward;
		float SideScale = 1.0f;

		// Lot 24, cycle 40: the side step and the step back tried with the capsule (bFightStepOff above)
		if (!bFightStepOff)
		{
			if (Now >= NextFightStepCheck)
			{
				NextFightStepCheck = Now + 0.2;
				const bool bWasBlocked = bFightSideBlocked;
				bFightSideBlocked = false;
				const FVector SideNow = FVector::CrossProduct(FVector::UpVector, ToEnemy) * StrafeSign;

				if (Profile.Strafe > 0.0f && !IsStepFree(Me, SideNow, 60.0f))
				{
					if (IsStepFree(Me, -SideNow, 60.0f))
					{
						StrafeSign = -StrafeSign;
						NextStrafeFlip = Now + FMath::FRandRange(0.6f, 1.3f);
						++FightSideFlips;
					}
					else
					{
						bFightSideBlocked = true;
						FightSideDrops += bWasBlocked ? 0 : 1;
					}
				}

				bFightBackBlocked = Forward < 0.0f && !IsStepFree(Me, -ToEnemy, 60.0f);
			}

			SideScale = bFightSideBlocked ? 0.0f : 1.0f;
			Toward = (bFightBackBlocked && Forward < 0.0f) ? 0.0f : Forward;

			// held twice in a row: it stands and fires for a second
			if (Now < FightStillUntil)
			{
				SideScale = 0.0f;
				Toward = FMath::Max(Toward, 0.0f);
			}
		}

		// Lot 24, cycle 43: an ally ahead. In the same film the player walked on 1.2 m toward the enemy into the back of an
		// ally that was reloading, and its face filled the picture (film_dock_ab, 153.4 to 154.1 s). With an ally within 1.6 m
		// on the way to the enemy: no step toward it, the side step away from its side, if the capsule can take it.
		// SF_AUTO_ALLYSTEP=0: as before
		static const bool bAllyStepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_ALLYSTEP")) == TEXT("0");

		if (!bAllyStepOff)
		{
			if (const ACharacter* Ally = FindAllyOnSegment(Me, Here, Here + ToEnemy * 160.0f, 25.0f))
			{
				const FVector Right = FVector::CrossProduct(FVector::UpVector, ToEnemy);
				StrafeSign = FVector::DotProduct(Ally->GetActorLocation() - Here, Right) >= 0.0f ? -1.0f : 1.0f;
				NextStrafeFlip = FMath::Max(NextStrafeFlip, Now + 0.6);
				Toward = FMath::Min(Toward, 0.0f);
				SideScale = IsStepFree(Me, Right * StrafeSign, 60.0f) ? 1.0f : 0.0f;
				++AllyStepFrames;

				if (Now >= NextAllyStepLog)
				{
					NextAllyStepLog = Now + 1.0;
					Log(TEXT("ally_step"), FString::Printf(TEXT("%.0f %.0f at %.0f side %d"), Here.X, Here.Y, FVector::Dist2D(Here, Ally->GetActorLocation()),
						SideScale > 0.0f ? static_cast<int32>(StrafeSign) : 0));
				}
			}
		}

		const FVector Side = FVector::CrossProduct(FVector::UpVector, ToEnemy) * StrafeSign * SideScale;
		// Lot 23: a beginner hardly moves while firing, a good player keeps stepping aside
		Move = Side * (0.9f * Profile.Strafe) + ToEnemy * Toward;
		Move = Move.SizeSquared() > 0.01f ? Move.GetSafeNormal() * FMath::Min(1.0f, static_cast<float>(Move.Size())) : FVector::ZeroVector;

		// on a flag being taken, the fight stays in the zone
		if (bTaking && !HereFlag->IsLocationInZone(Here + Move * 130.0f))
		{
			Move = (HereFlag->GetActorLocation() - Here).GetSafeNormal2D();
		}

		// never a side step off the ground it can walk
		FNavLocation Ahead;
		if (NavSystem && !NavSystem->ProjectPointToNavigation(Here + Move * 160.0f, Ahead, FVector(60.0f, 60.0f, 160.0f)))
		{
			NextStrafeFlip = 0.0;
			Move = ToEnemy * FMath::Max(Toward, 0.0f);
		}
	}
	else if (bTaking && !bHoldByWay)
	{
		// alone on a flag to take: it stays, near the middle of the zone
		GoalKind = TEXT("hold");
		bLookAheadValid = false;
		bHoldingFlag = true;

		// a new watch at once, away from the way it came in by (UpdateAim)
		if (!bWasHolding)
		{
			NextWatchTime = 0.0;
			WatchYaw = static_cast<float>(PC->GetControlRotation().Yaw);
			WatchPitch = 0.0f;
		}

		// Lot 24, cycle 43: the player held where it came within 0.6 of the radius, and the watch was chosen from there. At
		// flag C of Dockside that place is between the gatehouse and the containers, and it watched walls 1 to 3 m away for
		// 7 s at the start of the match and again at 158 s (film_dock_ac). When a hold begins it measures the middle of the
		// zone and sixteen places around it, at 0.35 and 0.55 of the radius, on the navigation, reachable in a straight line:
		// twelve lines at the height of the eyes up to 15 m, a wall within 2.5 m costing 400 more, and 1.5 for each cm of
		// the walk. It walks to the best one when it is clearly more open than where it stands, 4 s at most.
		// SF_AUTO_HOLDSPOT=0: as before
		static const bool bHoldSpotOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HOLDSPOT")) == TEXT("0");

		// Lot 24, cycle 44: a hold cut by a fight for less than 3 s at the same flag takes its place again. At flag B of
		// Dockside the same place was chosen eight times in 7 s between looks at the enemy (film_dock_ad, 189.6 to 196.2 s)
		const bool bResumeSpot = bHasHoldSpot && Now - LastHoldTime < 3.0 && HoldSpotMiddle.Equals(HereFlag->GetActorLocation(), 1.0);

		if (!bWasHolding && !bResumeSpot)
		{
			bHasHoldSpot = false;
			bHoldSpotReached = false;
		}
		else if (!bWasHolding && !bHoldSpotReached)
		{
			HoldSpotSince = Now;
		}

		if (!bWasHolding && !bResumeSpot && !bHoldSpotOff && NavSystem)
		{
			FCollisionQueryParams SpotParams(SCENE_QUERY_STAT(ShooterAutoPlayHoldSpot), false, Me);
			TArray<AActor*> SpotAttached;
			Me->GetAttachedActors(SpotAttached);
			SpotParams.AddIgnoredActors(SpotAttached);

			auto Openness = [this, &SpotParams](const FVector& Eye)
			{
				float Open = 0.0f;

				for (int32 SpotStep = 0; SpotStep < 12; ++SpotStep)
				{
					FHitResult SpotHit;
					const bool bSpotHit = GetWorld()->LineTraceSingleByChannel(SpotHit, Eye, Eye + FRotator(0.0f, SpotStep * 30.0f, 0.0f).Vector() * 1500.0f,
						ECC_Visibility, SpotParams) && !Cast<APawn>(SpotHit.GetActor());
					const float SpotReach = bSpotHit ? SpotHit.Distance : 1500.0f;
					Open += SpotReach - (SpotReach < 250.0f ? 400.0f : 0.0f);
				}

				return Open;
			};

			const float HalfHeight = Me->GetSimpleCollisionHalfHeight();
			const FVector EyeUp(0.0f, 0.0f, HalfHeight + Me->BaseEyeHeight);
			const FVector FeetHere(Here.X, Here.Y, Here.Z - HalfHeight);
			const float HereOpen = Openness(Here + FVector(0.0f, 0.0f, Me->BaseEyeHeight));
			const FVector Middle = HereFlag->GetActorLocation();
			const float Radius = HereFlag->GetZoneRadius();
			float BestOpen = -1.0e9f;
			FVector BestSpot = FVector::ZeroVector;
			int32 SpotsValid = 0;

			for (int32 SpotIndex = 0; SpotIndex < 17; ++SpotIndex)
			{
				const float SpotRing = SpotIndex == 0 ? 0.0f : (SpotIndex <= 8 ? 0.35f : 0.55f);
				const float SpotYaw = (SpotIndex - 1) % 8 * 45.0f + (SpotIndex > 8 ? 22.5f : 0.0f);
				const FVector Want = Middle + FRotator(0.0f, SpotYaw, 0.0f).Vector() * Radius * SpotRing;
				FNavLocation OnNav;
				FVector SpotBlocked;

				if (!NavSystem->ProjectPointToNavigation(Want, OnNav, FVector(60.0f, 60.0f, 200.0f))
					|| !HereFlag->IsLocationInZone(OnNav.Location + FVector(0.0f, 0.0f, HalfHeight))
					|| UNavigationSystemV1::NavigationRaycast(this, FeetHere, OnNav.Location, SpotBlocked))
				{
					continue;
				}

				const float SpotOpen = Openness(OnNav.Location + EyeUp) - 1.5f * static_cast<float>(FVector::Dist2D(OnNav.Location, Here));
				++SpotsValid;

				if (SpotOpen > BestOpen)
				{
					BestOpen = SpotOpen;
					BestSpot = OnNav.Location;
				}
			}

			if (BestOpen > HereOpen + 2000.0f)
			{
				HoldSpot = BestSpot;
				bHasHoldSpot = true;
				HoldSpotSince = Now;
				++HoldSpots;
				HoldSpotMiddle = Middle;
				Log(TEXT("hold_spot"), FString::Printf(TEXT("%.0f %.0f to %.0f %.0f open %.0f here %.0f"), Here.X, Here.Y, BestSpot.X, BestSpot.Y, BestOpen, HereOpen));
			}
			else
			{
				// Lot 24, cycle 44: where it stays, why (the place of the hold of flag C of Dockside beside the truck)
				Log(TEXT("hold_stay"), FString::Printf(TEXT("%.0f %.0f here %.0f best %.0f at %.0f %.0f of %d places"), Here.X, Here.Y, HereOpen, BestOpen, BestSpot.X, BestSpot.Y, SpotsValid));
			}
		}

		// Lot 24, cycle 41: in the zone but pressed against something. The player stopped where it came within 0.6 of the
		// radius, at Dockside 50 cm from the back of the truck beside flag A, and watched over its bed, the tyres over the
		// lower half of the picture (C41h_dockdom_a at 122 s, rev50_4 at 60 s). Twice a second, eight lines at the height of
		// the hips and eight at the knees: with something within 40 cm of the capsule it walks on toward the middle, to a
		// quarter of the radius.
		// SF_AUTO_HOLDROOM=0: as before
		static const bool bHoldRoomOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HOLDROOM")) == TEXT("0");

		if (!bHoldRoomOff && Now >= NextHoldRoomCheck)
		{
			NextHoldRoomCheck = Now + 0.5;
			const bool bWasCrowded = bHoldCrowded;
			bHoldCrowded = false;
			const float RoomReach = Me->GetCapsuleComponent()->GetScaledCapsuleRadius() + 40.0f;
			FCollisionQueryParams RoomParams(SCENE_QUERY_STAT(ShooterAutoPlayHoldRoom), false, Me);
			TArray<AActor*> RoomAttached;
			Me->GetAttachedActors(RoomAttached);
			RoomParams.AddIgnoredActors(RoomAttached);
			FHitResult RoomHit;

			// at the height of the knees (wheels, low walls) and of the hips (a bed, a crate)
			for (int32 RoomStep = 0; RoomStep < 16 && !bHoldCrowded; ++RoomStep)
			{
				const FVector Hips(Here.X, Here.Y, Here.Z - Me->GetSimpleCollisionHalfHeight() + (RoomStep < 8 ? 100.0f : 50.0f));
				bHoldCrowded = GetWorld()->LineTraceSingleByChannel(RoomHit, Hips, Hips + FRotator(0.0f, (RoomStep % 8) * 45.0f, 0.0f).Vector() * RoomReach, ECC_Visibility,
					RoomParams) && !Cast<APawn>(RoomHit.GetActor());
			}

			if (bHoldCrowded && !bWasCrowded)
			{
				++HoldRoomMoves;
				Log(TEXT("hold_room"), FString::Printf(TEXT("%.0f %.0f %.0f by %s at %.0f"), Here.X, Here.Y, Here.Z, RoomHit.GetActor() ? *RoomHit.GetActor()->GetName() : TEXT("none"),
					RoomHit.Distance));
			}
		}

		LastHoldTime = Now;
		const float HoldReach = (!bHoldRoomOff && bHoldCrowded) ? 0.25f : 0.6f;

		// the place of the hold (cycle 43) is given up when something presses on the capsule there, once reached (on the way
		// the player moves anyway), or when it is not reached in 4 s; then the middle, as before
		if (bHasHoldSpot && ((bHoldSpotReached && bHoldCrowded) || (!bHoldSpotReached && Now - HoldSpotSince > 4.0)))
		{
			bHasHoldSpot = false;
			Log(TEXT("hold_spot_drop"), FString::Printf(TEXT("%.0f %.0f %s"), Here.X, Here.Y, bHoldCrowded ? TEXT("crowded") : TEXT("late")));
		}

		if (bHasHoldSpot && !bHoldSpotReached && FVector::DistSquared2D(HoldSpot, Here) <= FMath::Square(40.0f))
		{
			// the watch is chosen again from the new place
			bHoldSpotReached = true;
			NextWatchTime = 0.0;
		}

		const bool bToSpot = bHasHoldSpot && FVector::DistSquared2D(HoldSpot, Here) > FMath::Square(40.0f);

		if (bToSpot || (!bHasHoldSpot && FVector::DistSquared2D(HereFlag->GetActorLocation(), Here) > FMath::Square(HereFlag->GetZoneRadius() * HoldReach)))
		{
			Move = ((bToSpot ? HoldSpot : HereFlag->GetActorLocation()) - Here).GetSafeNormal2D();

			// Lot 24, cycle 40: a step of the ground between the player and the middle. The bank inside the zone of flag B
			// of R4 rises 93 cm at 54 degrees, and the ground at its foot is off the navigation, so the line test of the
			// way above does not see it: the player walked into it and jumped (rev45 at 77.2 s, rev39 at 67.8 s). When the
			// capsule cannot step 60 cm toward the middle, it stays where it is, in the zone. SF_AUTO_HOLDSTEP=0: as before
			static const bool bHoldStepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_HOLDSTEP")) == TEXT("0");

			if (!bHoldStepOff && Now >= NextHoldStepCheck)
			{
				NextHoldStepCheck = Now + 0.25;
				const bool bWasStopped = bHoldStepStopped;
				bHoldStepStopped = !IsStepFree(Me, Move, 60.0f);
				HoldStepStops += (bHoldStepStopped && !bWasStopped) ? 1 : 0;
			}

			if (!bHoldStepOff && bHoldStepStopped)
			{
				Move = FVector::ZeroVector;
			}
		}
	}
	else if (bHasGoal && PathPoints.IsValidIndex(PathIndex))
	{
		// a point of the path is passed when the player stands on it, on its floor. From a little farther it is passed only
		// when the next leg can be walked straight from here: cutting a corner by its distance alone sent the player along
		// the railing of a stairwell instead of down the stairs, and into the end of a wall instead of around it
		const float Feet = static_cast<float>(Here.Z) - Me->GetSimpleCollisionHalfHeight();

		while (PathPoints.IsValidIndex(PathIndex))
		{
			const FVector& Point = PathPoints[PathIndex];
			const float Distance2D = static_cast<float>(FVector::Dist2D(Point, Here));
			bool bPassed = FMath::Abs(static_cast<float>(Point.Z) - Feet) < 120.0f && Distance2D < 45.0f;

			// Lot 24, cycle 41: a point near enough is not passed while the capsule cannot set off toward the next one and can
			// reach the point. Against the east face of a container of R4, 30 cm short of the corner point of the way, the
			// player counted the corner as passed and walked west into the face; it stood there and jumped (C40_r4dom_a
			// 38.7 s, rev47_3 42.9 s). 109 of 190 lines reway were walls within 5 cm of the capsule, 13 followed by a jump.
			// It walks on to the point (within 12 cm), 1 s at most. SF_AUTO_CLOSEKEEP=0: as before
			static const bool bCloseKeepOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CLOSEKEEP")) == TEXT("0");

			if (bPassed && !bCloseKeepOff && Distance2D >= 12.0f && PathPoints.IsValidIndex(PathIndex + 1)
				&& FVector::DotProduct((Here - Point) * FVector(1.0f, 1.0f, 0.0f), (PathPoints[PathIndex + 1] - Point) * FVector(1.0f, 1.0f, 0.0f)) <= 0.0f)
			{
				// Lot 24, cycle 41: 1 s for each try, not for each point. At the back of the truck of the lane A of Dockside the
				// corner point was kept 0.5 s, a fight began, and 6 s later the same point was passed at once from 23 cm and the
				// capsule cut the corner into the truck: reway, slide, stuck (rev50_4, 61.8 to 70.7 s). Kept again when its last
				// keep is 1.5 s old. SF_AUTO_CLOSEREARM=0: once for each point, as before
				static const bool bCloseRearmOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_CLOSEREARM")) == TEXT("0");
				const bool bNewPoint = !CloseKeepPoint.Equals(Point, 1.0f) || (!bCloseRearmOff && CloseKeepLast > 0.0 && Now - CloseKeepLast > 1.5);

				if (bNewPoint)
				{
					CloseKeepRearms += CloseKeepPoint.Equals(Point, 1.0f) ? 1 : 0;
					CloseKeepPoint = Point;
					CloseKeepSince = Now;
					CloseKeepLast = 0.0;
					bCloseKeepLogged = false;
				}

				if (Now - CloseKeepSince < 1.0)
				{
					const float KeepRadius = Me->GetCapsuleComponent()->GetScaledCapsuleRadius() - 2.0f;
					const float KeepHalfHeight = FMath::Max((Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 2.0f - 60.0f) * 0.5f, KeepRadius);
					const FVector KeepLift(0.0f, 0.0f, 60.0f + KeepHalfHeight);
					const FVector Next = PathPoints[PathIndex + 1];
					const FVector KeepStart = FVector(Here.X, Here.Y, Feet) + KeepLift;
					const FVector TowardNext = FVector(Next.X, Next.Y, FMath::Max(static_cast<float>(Next.Z), Feet)) + KeepLift;
					const FVector TowardPoint = FVector(Point.X, Point.Y, FMath::Max(static_cast<float>(Point.Z), Feet)) + KeepLift;
					FCollisionQueryParams KeepParams(SCENE_QUERY_STAT(ShooterAutoPlayCloseKeep), false, Me);
					TArray<AActor*> KeepAttached;
					Me->GetAttachedActors(KeepAttached);
					KeepParams.AddIgnoredActors(KeepAttached);
					FCollisionResponseParams KeepResponse;
					KeepResponse.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
					KeepResponse.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
					const FCollisionShape KeepShape = FCollisionShape::MakeCapsule(KeepRadius, KeepHalfHeight);
					FHitResult KeepHit;

					if (GetWorld()->SweepSingleByChannel(KeepHit, KeepStart, KeepStart + (TowardNext - KeepStart).GetClampedToMaxSize(60.0f), FQuat::Identity, ECC_Pawn,
							KeepShape, KeepParams, KeepResponse)
						&& !KeepHit.bStartPenetrating && KeepHit.Distance < 20.0f
						&& !GetWorld()->SweepTestByChannel(KeepStart, TowardPoint, FQuat::Identity, ECC_Pawn, KeepShape, KeepParams, KeepResponse))
					{
						bPassed = false;
						CloseKeepLast = Now;

						if (!bCloseKeepLogged)
						{
							bCloseKeepLogged = true;
							++CloseKeeps;
							Log(TEXT("close_keep"), FString::Printf(TEXT("%.0f %.0f %.0f point %.0f %.0f at %.0f by %s"), Here.X, Here.Y, Here.Z, Point.X, Point.Y, Distance2D,
								KeepHit.GetActor() ? *KeepHit.GetActor()->GetName() : TEXT("none")));
						}
					}
				}
			}

			// Lot 24, cycle 39: a point left behind, the player already on the side of the next leg, counts up to 2.5 m when
			// the next leg can be walked straight from here. At the first spawn of Varnovo the player went 1 m past the
			// first point, turned round to touch it and turned again to the second: 346 degrees of turns in 2 s
			// (C39_towndom_a, 0.8 s). SF_AUTO_PASSBEYOND=0: within 95 cm only, as before
			static const bool bPassBeyondOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_PASSBEYOND")) == TEXT("0");
			const bool bBeyond = !bPassBeyondOff && PathPoints.IsValidIndex(PathIndex + 1)
				&& FVector::DotProduct((Here - Point) * FVector(1.0f, 1.0f, 0.0f), (PathPoints[PathIndex + 1] - Point) * FVector(1.0f, 1.0f, 0.0f)) > 0.0f;

			if (!bPassed && (Distance2D < 95.0f || (bBeyond && Distance2D < 250.0f)) && FMath::Abs(static_cast<float>(Point.Z) - Feet) < 120.0f)
			{
				FVector Blocked;
				bPassed = !PathPoints.IsValidIndex(PathIndex + 1)
					|| !UNavigationSystemV1::NavigationRaycast(this, FVector(Here.X, Here.Y, Feet), PathPoints[PathIndex + 1], Blocked);

				// Lot 24, cycle 37: and when the capsule goes straight to the next point without rubbing (a line on the
				// navigation can pass a door frame within the radius of the player), from 60 cm over the ground over 4 m of the
				// leg. SF_AUTO_NARROWFIX=0: the line of the navigation alone, as before
				static const bool bNarrowPassOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_NARROWFIX")) == TEXT("0");

				if (bPassed && !bNarrowPassOff && PathPoints.IsValidIndex(PathIndex + 1))
				{
					const float Radius = Me->GetCapsuleComponent()->GetScaledCapsuleRadius() - 1.0f;
					const float HalfHeight = FMath::Max((Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 2.0f - 60.0f) * 0.5f, Radius);
					const FVector Lift(0.0f, 0.0f, 60.0f + HalfHeight);
					const FVector Next = PathPoints[PathIndex + 1];
					const FVector Start = FVector(Here.X, Here.Y, Feet) + Lift;
					const FVector Toward = FVector(Next.X, Next.Y, FMath::Max(static_cast<float>(Next.Z), Feet)) + Lift;
					const FVector End = Start + (Toward - Start).GetClampedToMaxSize(400.0f);
					FCollisionQueryParams PassParams(SCENE_QUERY_STAT(ShooterAutoPlayNarrowPass), false, Me);
					FCollisionResponseParams PassResponse;
					PassResponse.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
					PassResponse.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);

					if (GetWorld()->SweepTestByChannel(Start, End, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius, HalfHeight), PassParams, PassResponse))
					{
						bPassed = false;
						++NarrowHolds;
					}
				}
			}

			// Lot 24, cycle 30: the end of a way to a weapon on the ground is reached on the weapon (within 60 cm of its middle)
			// or at the end of the way when the weapon itself is out of reach
			if (bPassed && GoalKind == TEXT("ammo") && !PathPoints.IsValidIndex(PathIndex + 1) && AmmoDrop.IsValid()
				&& Distance2D >= 45.0f && FVector::Dist2D(AmmoDrop->GetBoxCenter(), Here) >= 60.0f)
			{
				bPassed = false;
			}

			if (!bPassed)
			{
				break;
			}

			// Lot 24, cycle 41: the points passed within 3 s of a way taken again (reway), to see where it leads
			if (Now - (NextReWayTime - 2.0) < 3.0)
			{
				Log(TEXT("reway_pass"), FString::Printf(TEXT("%d %.0f %.0f at %.0f from %.0f %.0f %.0f"), PathIndex, Point.X, Point.Y, Distance2D, Here.X, Here.Y, Here.Z));
			}

			++PathIndex;
		}

		if (PathPoints.IsValidIndex(PathIndex))
		{
			Move = (PathPoints[PathIndex] - Here).GetSafeNormal2D();
			Remaining = static_cast<float>(FVector::Dist2D(PathPoints[PathIndex], Here));

			// Lot 24, cycle 37: the straight way of the capsule to the next point. Off the line of its way (after a slide, a
			// fight or the lean away from a wall), the player walked from inside the gatehouse of Dockside straight to a point
			// beyond its west door, into the wall beside the door, the wall over the picture for 2 s (film_dock_u, 198 s).
			// Five times a second the capsule is swept toward the next point from 60 cm over the feet: stopped within 1.5 m,
			// the lean away from the walls stops, and after 0.3 s the way is taken again from here, 2 s apart at most (journal
			// line reway, with what stood in the way). SF_AUTO_REWAY=0: as before
			static const bool bReWayOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_REWAY")) == TEXT("0");

			if (!bReWayOff && Now >= NextLegCheckTime)
			{
				NextLegCheckTime = Now + 0.2;
				const float LegRadius = Me->GetCapsuleComponent()->GetScaledCapsuleRadius() - 2.0f;
				const float LegHalfHeight = FMath::Max((Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 2.0f - 60.0f) * 0.5f, LegRadius);
				const FVector LegLift(0.0f, 0.0f, 60.0f + LegHalfHeight);
				const FVector Next = PathPoints[PathIndex];
				const FVector LegStart = FVector(Here.X, Here.Y, Feet) + LegLift;
				const FVector LegToward = FVector(Next.X, Next.Y, FMath::Max(static_cast<float>(Next.Z), Feet)) + LegLift;
				const FVector LegEnd = LegStart + (LegToward - LegStart).GetClampedToMaxSize(400.0f);
				FCollisionQueryParams LegParams(SCENE_QUERY_STAT(ShooterAutoPlayLeg), false, Me);
				TArray<AActor*> LegAttached;
				Me->GetAttachedActors(LegAttached);
				LegParams.AddIgnoredActors(LegAttached);
				FCollisionResponseParams LegResponse;
				LegResponse.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
				LegResponse.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
				FHitResult LegHit;

				bLegBlocked = GetWorld()->SweepSingleByChannel(LegHit, LegStart, LegEnd, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(LegRadius, LegHalfHeight),
					LegParams, LegResponse) && !LegHit.bStartPenetrating && LegHit.Distance < FMath::Min(150.0f, Remaining);
				LegBlockedSince = bLegBlocked ? (LegBlockedSince > 0.0 ? LegBlockedSince : Now) : 0.0;

				if (bLegBlocked && Now - LegBlockedSince >= 0.3 && Now >= NextReWayTime)
				{
					NextReWayTime = Now + 2.0;
					const FVector Destination = PathPoints.Last();
					const FString Kind = GoalKind;
					const AActor* HitActor = LegHit.GetActor();
					Log(TEXT("reway"), FString::Printf(TEXT("%.0f %.0f %.0f to %.0f %.0f %.0f by %s at %.0f"), Here.X, Here.Y, Here.Z, Next.X, Next.Y, Next.Z,
						HitActor ? *HitActor->GetName() : TEXT("none"), LegHit.Distance));

					const bool bReWayPath = SetPathTo(Me, Destination);
					FString WayText = bReWayPath ? FString() : FString(TEXT("refused"));

					for (int32 WayIndex = PathIndex - 1; bReWayPath && WayIndex < PathPoints.Num() && WayIndex < PathIndex + 6; ++WayIndex)
					{
						WayText += FString::Printf(TEXT("%s%.0f %.0f %.0f"), WayText.IsEmpty() ? TEXT("") : TEXT(" | "), PathPoints[WayIndex].X, PathPoints[WayIndex].Y, PathPoints[WayIndex].Z);
					}

					// Lot 24, cycle 41: the new way, from the point it starts at (C41g_dockdom_a, 22 s: the player went on toward
					// a point beyond the wall south of the west door of the gatehouse after a reway)
					Log(TEXT("reway_path"), WayText);

					if (bReWayPath)
					{
						GoalKind = Kind;
						++ReWays;
						LegBlockedSince = 0.0;
						Move = (PathPoints[PathIndex] - Here).GetSafeNormal2D();
						Remaining = static_cast<float>(FVector::Dist2D(PathPoints[PathIndex], Here));
					}
				}
			}

			// Lot 24, cycle 29: the gap to the walls along a leg of the way. The path goes from corner to corner at the radius of
			// the player, so along a container or a wall the player walked within a metre of it and the wall filled a third of
			// the picture for seconds (Dockside film, 59 to 62 s). Ten times a second, a line each side at chest height: with a
			// wall within 1.5 m on one side and the other side more open, the walk leans away from the wall (at most 30 degrees,
			// on ground it can walk), until 2.5 m before the next point of the way, where the corner is turned as before
			// SF_AUTO_WALLGAP=0: as before, to compare
			static const bool bWallGapOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_WALLGAP")) == TEXT("0");

			// (and while the straight way of the capsule to the next point is blocked, cycle 37)
			if (bWallGapOff || Remaining < 250.0f || Now < SlideUntil || bLegBlocked)
			{
				WallGapPush = FVector::ZeroVector;
			}
			else
			{
				if (Now >= NextWallGapTime)
				{
					NextWallGapTime = Now + 0.1;
					WallGapPush = FVector::ZeroVector;
					const FVector Chest(Here.X, Here.Y, Feet + 130.0f);
					const FVector Side = FVector::CrossProduct(FVector::UpVector, Move);
					FCollisionQueryParams GapParams(SCENE_QUERY_STAT(ShooterAutoPlayWallGap), false, Me);
					TArray<AActor*> GapAttached;
					Me->GetAttachedActors(GapAttached);
					GapParams.AddIgnoredActors(GapAttached);
					float Clear[2] = { 250.0f, 250.0f };

					for (int32 Index = 0; Index < 2; ++Index)
					{
						FHitResult Hit;
						const FVector Direction = Index == 0 ? Side : -Side;

						if (GetWorld()->LineTraceSingleByChannel(Hit, Chest, Chest + Direction * 250.0f, ECC_Visibility, GapParams))
						{
							Clear[Index] = static_cast<float>(Hit.Distance);
						}
					}

					const int32 NearSide = Clear[0] < Clear[1] ? 0 : 1;
					const float Gap = Clear[NearSide];

					if (Gap < 150.0f && Clear[1 - NearSide] > Gap + 60.0f)
					{
						const FVector Away = NearSide == 0 ? -Side : Side;
						FVector Blocked;

						if (!UNavigationSystemV1::NavigationRaycast(this, FVector(Here.X, Here.Y, Feet), FVector(Here.X, Here.Y, Feet) + Away * 80.0f, Blocked))
						{
							WallGapPush = Away * (0.58f * FMath::Clamp((150.0f - Gap) / 90.0f, 0.0f, 1.0f));
							++WallGapUses;
						}
					}
				}

				Move = (Move + WallGapPush).GetSafeNormal2D();
			}

			// Lot 24: the view goes ahead along the way, to the farthest point of it in sight within 9 m, as a player looks
			// where they are going and around the corner they are about to turn. Looking along the next point of the path
			// alone, the view swung into the wall at each corner the path cut close, and stayed on it along the walls
			if (Now >= NextLookAheadTime)
			{
				NextLookAheadTime = Now + 0.1;
				bLookAheadValid = false;
				FVector Eye;
				FRotator View;
				PC->GetPlayerViewPoint(Eye, View);
				const float EyeHeight = static_cast<float>(Eye.Z) - Feet;
				FCollisionQueryParams Params(SCENE_QUERY_STAT(ShooterAutoPlayLookAhead), false, Me);
				TArray<AActor*> Attached;
				Me->GetAttachedActors(Attached);
				Params.AddIgnoredActors(Attached);

				// the point at this length along the way: from the feet to the next point of the path, then from point to point
				auto PointAlong = [&](float Length)
				{
					FVector Previous(Here.X, Here.Y, Feet);
					FVector Point = PathPoints.Last();
					float Left = Length;

					for (int32 Index = PathIndex; Index < PathPoints.Num(); ++Index)
					{
						const float Leg = static_cast<float>(FVector::Dist(Previous, PathPoints[Index]));

						if (Leg >= Left)
						{
							Point = Previous + (PathPoints[Index] - Previous) * (Left / FMath::Max(Leg, 1.0f));
							break;
						}

						Left -= Leg;
						Previous = PathPoints[Index];
					}

					return Point;
				};

				// Lot 24, cycle 39: the ways out of the bases of R4 go through baffles of T-walls and sandbags. Neither the point
				// at 9 m nor the one at 6 m was in sight there, the view went to the point at 3.5 m on the first leg, then
				// along the next leg the other way: 180 to 270 degrees of turns in the first 2 s for 20 to 57 net, a T-wall at
				// 2 m then sandbags over the whole picture (film_r4_a 39.8 to 40.8 s, a red container at 76.5 s). Between the
				// far points in sight and the near one, the view now goes toward the point at 12 or 9 m when the line toward it
				// is free over 5 m (a wall beyond is no wall in the face) within 80 degrees of the walk, as a player looks
				// where the baffle leads. SF_AUTO_FARVIEW=0: as before
				static const bool bFarViewOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_FARVIEW")) == TEXT("0");

				// Lot 24, cycle 49: those lines run at the height of the eye. At the exits of the R4 base the guard post of
				// sandbags is 1.37 m high: the line toward the way beyond the corner passed over it, the view went across the
				// bags as the player walked by them, and from 1 m to 30 cm they filled the picture (film_r4_q 69.7 to 70.0 s,
				// 33 close keeps at that corner in five matches). A point is not in sight either when a line 50 cm under the
				// eye toward it meets something within 1.8 m, unless the way rises toward it (stairs, a ramp: the floor).
				// SF_AUTO_LOWVIEW=0: as before
				static const bool bLowViewOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_LOWVIEW")) == TEXT("0");
				const FVector LowEye(Eye.X, Eye.Y, Feet + FMath::Max(EyeHeight - 50.0f, 60.0f));
				auto LowStopped = [&](const FVector& Toward, const FVector& Point)
				{
					if (bLowViewOff || static_cast<float>(Point.Z) - Feet > 50.0f
						|| !GetWorld()->LineTraceTestByChannel(LowEye, LowEye + Toward * 180.0f, ECC_Visibility, Params))
					{
						return false;
					}

					++LowViewRefusals;
					return true;
				};

				for (const float Length : { 900.0f, 600.0f, 350.0f })
				{
					if (Length < 400.0f && !bFarViewOff)
					{
						for (const float Far : { 1200.0f, 900.0f })
						{
							const FVector FarPoint = PointAlong(Far);
							const FVector Toward = (FarPoint - Here).GetSafeNormal2D();
							const float FarDistance = static_cast<float>(FVector::Dist2D(FarPoint, Here));

							if (FarDistance < 600.0f || Toward.IsNearlyZero() || FVector::DotProduct(Toward, Move) < FMath::Cos(FMath::DegreesToRadians(80.0f)))
							{
								continue;
							}

							const FVector EyeLevel(Eye.X, Eye.Y, Feet + EyeHeight);

							if (!GetWorld()->LineTraceTestByChannel(EyeLevel, EyeLevel + Toward * 500.0f, ECC_Visibility, Params) && !LowStopped(Toward, FarPoint))
							{
								LookAheadPoint = FarPoint + FVector(0.0f, 0.0f, EyeHeight);
								bLookAheadValid = true;
								++FarViewUses;
								break;
							}
						}

						if (bLookAheadValid)
						{
							break;
						}
					}

					const FVector Point = PointAlong(Length);

					// too close, its direction is not a direction
					if (FVector::DistSquared2D(Point, Here) < FMath::Square(150.0f))
					{
						continue;
					}

					const FVector Wanted = Point + FVector(0.0f, 0.0f, EyeHeight);

					if (!GetWorld()->LineTraceTestByChannel(Eye, Wanted, ECC_Visibility, Params) && !LowStopped((Wanted - Eye).GetSafeNormal2D(), Point))
					{
						LookAheadPoint = Wanted;
						bLookAheadValid = true;
						break;
					}
				}

				// Lot 24, cycle 27: the view toward a wall. After a spawn or before a corner, the point of the way in sight is
				// often past the end of a wall (or none is, and the view goes along the next point of the path, into the
				// wall): reviews showed a container or a wall over the whole picture as the player walked by. With a wall
				// within 3 m in that direction, the view goes to the most open side within 75 degrees of the way, the free
				// length weighted toward the way. SF_AUTO_OPENVIEW=0: as before, to compare
				static const bool bOpenViewOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_OPENVIEW")) == TEXT("0");
				bOpenViewValid = false;

				if (!bOpenViewOff)
				{
					const FVector Aim = bLookAheadValid ? (LookAheadPoint - Eye).GetSafeNormal2D() : Move;
					const float AimYaw = static_cast<float>(Aim.Rotation().Yaw);
					const FVector EyeLevel(Eye.X, Eye.Y, Feet + EyeHeight);
					auto FreeLength = [this, &EyeLevel, &Params](float Yaw)
					{
						FHitResult Hit;
						const FVector End = EyeLevel + FRotator(0.0f, Yaw, 0.0f).Vector() * 1500.0f;
						return GetWorld()->LineTraceSingleByChannel(Hit, EyeLevel, End, ECC_Visibility, Params) ? static_cast<float>(Hit.Distance) : 1500.0f;
					};
					const float Ahead = FreeLength(AimYaw);

					if (Ahead < 300.0f)
					{
						float BestScore = -1.0f;
						float BestYaw = AimYaw;
						float BestFree = Ahead;

						for (int32 Step = -5; Step <= 5; ++Step)
						{
							const float Yaw = AimYaw + Step * 15.0f;
							const float Free = Step == 0 ? Ahead : FreeLength(Yaw);
							const float Score = Free * (0.6f + 0.4f * FMath::Cos(FMath::DegreesToRadians(Step * 15.0f)));

							if (Score > BestScore)
							{
								BestScore = Score;
								BestYaw = Yaw;
								BestFree = Free;
							}
						}

						if (BestFree > Ahead + 150.0f)
						{
							OpenViewYaw = FRotator::NormalizeAxis(BestYaw);
							bOpenViewValid = true;
							++OpenViewUses;
						}
					}
				}
			}

			for (int32 Index = PathIndex; Index + 1 < PathPoints.Num(); ++Index)
			{
				Remaining += static_cast<float>(FVector::Dist2D(PathPoints[Index], PathPoints[Index + 1]));
			}
		}
		else
		{
			// arrived: another goal at once
			bLookAheadValid = false;
			bOpenViewValid = false;
			bHasGoal = false;
			NextGoalTime = 0.0;
		}
	}

	// the sprint between two fights, on a long way. Lot 24: not during a reload, which the sprint cancels: the tactical
	// reload comes 1.8 s after the last enemy seen and the sprint 0.7 s later, so the films showed the weapon raised,
	// lowered and raised again without the magazine changed (the machine gun kept 40 rounds of 100 from one fight to the next)
	// SF_AUTO_RELOADSPRINT=1: as before, to compare
	static const bool bSprintCutsReload = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_RELOADSPRINT")) == TEXT("1");
	const AShooterWeapon* HeldWeapon = Me->GetCurrentWeapon();
	const bool bReloadingNow = HeldWeapon && HeldWeapon->IsReloading() && !bSprintCutsReload;
	const bool bWantSprint = !Enemy && !bTaking && !bReloadingNow && Remaining > 1200.0f && Now - LastTargetSeen > 2.5 && Now - Me->GetLastDamageTime() > 2.5;

	if (bWantSprint != bSprinting)
	{
		bSprinting = bWantSprint;

		if (bWantSprint)
		{
			Me->DoStartSprint();
		}
		else
		{
			Me->DoStopSprint();
		}
	}

	// Lot 24, cycle 21: the slide along what held the player (below). SF_AUTO_STUCKJUMP=1: a jump every time, as before
	static const bool bStuckJumpAlways = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_STUCKJUMP")) == TEXT("1");

	if (!Enemy && Now < SlideUntil)
	{
		// Lot 24, cycle 41: the slide ends once the capsule can go straight to the point of the way over 1.5 m (or up to it).
		// Inside the gatehouse of Dockside, held by the jamb south of the west door, the player slid 0.6 s north along the
		// wall, past the whole door, and was held again north of it (C41g_dockdom_a, 22.3 s, a block). Checked from 0.15 s
		// into the slide. SF_AUTO_SLIDESTOP=0: the whole slide, as before
		static const bool bSlideStopOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_SLIDESTOP")) == TEXT("0");

		if (!bSlideStopOff && Now - (SlideUntil - 0.6) > 0.15 && PathPoints.IsValidIndex(PathIndex))
		{
			const float StopRadius = Me->GetCapsuleComponent()->GetScaledCapsuleRadius() - 2.0f;
			const float StopHalfHeight = FMath::Max((Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 2.0f - 60.0f) * 0.5f, StopRadius);
			const float StopFeet = static_cast<float>(Here.Z) - Me->GetSimpleCollisionHalfHeight();
			const FVector StopLift(0.0f, 0.0f, 60.0f + StopHalfHeight);
			const FVector StopPoint = PathPoints[PathIndex];
			const FVector StopStart = FVector(Here.X, Here.Y, StopFeet) + StopLift;
			const FVector StopToward = FVector(StopPoint.X, StopPoint.Y, FMath::Max(static_cast<float>(StopPoint.Z), StopFeet)) + StopLift;
			FCollisionQueryParams StopParams(SCENE_QUERY_STAT(ShooterAutoPlaySlideStop), false, Me);
			TArray<AActor*> StopAttached;
			Me->GetAttachedActors(StopAttached);
			StopParams.AddIgnoredActors(StopAttached);
			FCollisionResponseParams StopResponse;
			StopResponse.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
			StopResponse.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);

			if (!GetWorld()->SweepTestByChannel(StopStart, StopStart + (StopToward - StopStart).GetClampedToMaxSize(150.0f), FQuat::Identity, ECC_Pawn,
				FCollisionShape::MakeCapsule(StopRadius, StopHalfHeight), StopParams, StopResponse))
			{
				Log(TEXT("slide_stop"), FString::Printf(TEXT("%.0f %.0f %.0f after %.2f"), Here.X, Here.Y, Here.Z, Now - (SlideUntil - 0.6)));
				SlideUntil = Now;
			}
		}

		if (Now < SlideUntil)
		{
			Move = SlideDirection;
		}
	}

	if (!Move.IsNearlyZero())
	{
		Me->AddMovementInput(Move, 1.0f);
	}

	// Lot 24, cycle 23: in a fight the side steps turn back and forth (a side drawn again every 0.6 to 1.3 s), which keeps
	// the player within 70 cm of the anchor with nothing holding it: 92 of the 116 tries of the review rev15 made in a
	// fight were jumps with nothing ahead, hops in the middle of a fire fight. In a fight the player is held only when it
	// goes at less than 35 % of the speed it asks for. SF_AUTO_FIGHTHOP=1: the anchor alone, as before
	static const bool bFightHop = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_FIGHTHOP")) == TEXT("1");
	const UCharacterMovementComponent* Movement = Me->GetCharacterMovement();
	const bool bFightMoving = Enemy && !bFightHop && Movement
		&& Me->GetVelocity().Size2D() > 0.35f * Movement->GetMaxSpeed() * FMath::Min(static_cast<float>(Move.Size()), 1.0f);

	if (Move.Size() > 0.5f && bFightMoving)
	{
		StuckAnchor = Here;
		StuckSince = Now;
		StuckTries = 0;

		if (Me->bPressedJump)
		{
			Me->StopJumping();
		}
	}
	// held by something: a jump, then another way. Lot 23: only when it means to go somewhere; the small steps of a
	// player who hardly moves while firing (the beginner) are not a block
	else if (Move.Size() > 0.5f)
	{
		if (FVector::DistSquared2D(Here, StuckAnchor) > FMath::Square(70.0f))
		{
			// the last meters walked, to back out of a place nothing leads out of
			Trail.Add(Here);

			if (Trail.Num() > 8)
			{
				Trail.RemoveAt(0);
			}

			StuckAnchor = Here;
			StuckSince = Now;
			StuckTries = 0;
			Me->StopJumping();
		}
		else if (Now - StuckSince > 0.7 && Enemy && !bFightStepOff)
		{
			// Lot 24, cycle 40: held in a fight, no jump nor slide: the side step turns, and held again the player stands
			// and fires 1 s. The journal notes what held it (fight_block)
			StuckSince = Now;
			++StuckTries;
			++FightBlocks;
			FVector BlockNormal;
			FString BlockWhat = TEXT("off");
			FindSlideFace(Me, Move, BlockNormal, BlockWhat);

			if (Now >= NextFightBlockLog)
			{
				NextFightBlockLog = Now + 1.0;
				Log(TEXT("fight_block"), FString::Printf(TEXT("%s %s %.0f %.0f %.0f side %d back %d"), StuckTries >= 2 ? TEXT("still") : TEXT("turn"), *BlockWhat,
					Here.X, Here.Y, Here.Z, bFightSideBlocked ? 1 : 0, bFightBackBlocked ? 1 : 0));
			}

			if (StuckTries >= 2)
			{
				FightStillUntil = Now + 1.0;
				StuckTries = 0;
			}

			StrafeSign = -StrafeSign;
			NextStrafeFlip = Now + FMath::FRandRange(0.6f, 1.3f);
			NextFightStepCheck = 0.0;

			if (Me->bPressedJump)
			{
				Me->StopJumping();
			}
		}
		else if (Now - StuckSince > 0.7)
		{
			StuckSince = Now;
			++StuckTries;

			FVector BlockNormal;
			FString BlockWhat = TEXT("off");
			bool bSlide = StuckTries == 1 && !bStuckJumpAlways && FindSlideFace(Me, Move, BlockNormal, BlockWhat);
			bool bGiveUp = StuckTries >= 2;

			if (bSlide)
			{
				// Lot 24, cycle 21b: a slide carries the player more than 70 cm, which starts the count of the tries again,
				// so a way that leads into a wall made it slide back and forth for 10 s, facing the wall, without a block
				// ever counted (film_dock_g, 12.8 to 23.8 s, six slides along the same wall). The second slide within 8 s
				// and 4.5 m: the way does not work, a block, and the next goals are far roam points for a while
				SlideRepeats = (Now - LastSlideTime < 8.0 && FVector::DistSquared(Here, LastSlidePlace) < FMath::Square(450.0f)) ? SlideRepeats + 1 : 1;
				LastSlideTime = Now;
				LastSlidePlace = Here;

				if (SlideRepeats >= 2)
				{
					SlideRepeats = 0;
					bSlide = false;
					bGiveUp = true;
					StuckRepeats = FMath::Max(StuckRepeats, 2);
					LastStuckTime = Now;
					LastStuckPlace = Here;
				}
			}

			// Lot 24, cycle 41: nothing in front at chest or knee height and nothing caught on the side (FindSlideFace "none"):
			// a jump clears nothing there. Since rev46 every jump of the reviews was of that kind, in a room of the gatehouse
			// of Dockside twice in a second (C41_dockdom 83.6 and 84.3 s), on the landing of a stair facing the wall
			// (rev48_1, 165.8 s, toward a point 38 cm away). The way to the same place is taken again from here instead, and
			// a second block gives up as before. SF_AUTO_NONEJUMP=1: the jump, as before
			static const bool bNoneJump = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_NONEJUMP")) == TEXT("1");
			const bool bNoneWay = !bSlide && !bGiveUp && !bNoneJump && !bStuckJumpAlways && BlockWhat == TEXT("none") && PathPoints.Num() > 0;

			if (StuckTries == 1)
			{
				// Lot 24, cycle 36: and the point of the way it was going to, with the kind of goal
				const FVector To = PathPoints.IsValidIndex(PathIndex) ? PathPoints[PathIndex] : Here;
				Log(TEXT("unblock"), FString::Printf(TEXT("%s %s %.0f %.0f %.0f to %.0f %.0f %.0f %s"), bSlide ? TEXT("slide") : (bGiveUp ? TEXT("again") : (bNoneWay ? TEXT("way") : TEXT("jump"))), *BlockWhat,
					Here.X, Here.Y, Here.Z, To.X, To.Y, To.Z, GoalKind.IsEmpty() ? TEXT("none") : *GoalKind));
			}

			if (bSlide)
			{
				// Lot 24, cycle 21: held by something a jump does not clear (a container, a wall, an ally), or caught
				// on the side by a door jamb or a corner (FindSlideFace), the player steps along it instead. The jump
				// raised the weapon to the sky in the arms for a second each time, and at the corner of a container of
				// Dockside the film showed it four times in 5 s (film_dock_f, 102 to 107 s). In a fight the side step
				// turns the other way; on a way, the player slides along the face it met, a little away from it, for 0.6 s
				++StuckSlides;

				if (Enemy)
				{
					StrafeSign = -StrafeSign;
					NextStrafeFlip = Now + FMath::FRandRange(0.6f, 1.3f);
				}
				else
				{
					FVector Along = Move - BlockNormal * FVector::DotProduct(Move, BlockNormal);
					Along.Z = 0.0f;

					if (Along.SizeSquared() < 0.04f)
					{
						// Lot 24, cycle 41: pushed nearly square into the face, the side of the slide was drawn at random,
						// and half the time it went away from the door the way passes (C41e_dockdom at 18 s, the west door
						// of the gatehouse of Dockside: 2.4 m north along the inner wall, back on the same jamb 2.5 s later,
						// a block). The side from which a line at chest height reaches the point of the way is taken, else
						// the side the push leans to, else one at random. SF_AUTO_SLIDESIDE=0: at random, as before
						static const bool bSlideSideOff = FPlatformMisc::GetEnvironmentVariable(TEXT("SF_AUTO_SLIDESIDE")) == TEXT("0");
						const FVector Across = FVector::CrossProduct(FVector::UpVector, BlockNormal).GetSafeNormal2D();
						float Sign = FMath::RandBool() ? 1.0f : -1.0f;
						const TCHAR* Why = TEXT("random");

						if (!bSlideSideOff && PathPoints.IsValidIndex(PathIndex) && !Across.IsNearlyZero())
						{
							FCollisionQueryParams SideParams(SCENE_QUERY_STAT(ShooterAutoPlaySlideSide), false, Me);
							TArray<AActor*> SideAttached;
							Me->GetAttachedActors(SideAttached);
							SideParams.AddIgnoredActors(SideAttached);
							const FVector Chest = Here + FVector(0.0f, 0.0f, 20.0f);
							const FVector Point = PathPoints[PathIndex];
							const FVector SideGoal(Point.X, Point.Y, Point.Z + 110.0f);
							bool bOpen[2] = { false, false };

							for (int32 Index = 0; Index < 2; ++Index)
							{
								const FVector Start = Chest + Across * (Index == 0 ? 60.0f : -60.0f);
								bOpen[Index] = !GetWorld()->LineTraceTestByChannel(Chest, Start, ECC_Pawn, SideParams)
									&& !GetWorld()->LineTraceTestByChannel(Start, SideGoal, ECC_Visibility, SideParams);
							}

							if (bOpen[0] != bOpen[1])
							{
								Sign = bOpen[0] ? 1.0f : -1.0f;
								Why = TEXT("open");
							}
							else if (Along.SizeSquared() > 0.0001f)
							{
								Sign = FVector::DotProduct(Along, Across) >= 0.0f ? 1.0f : -1.0f;
								Why = TEXT("lean");
							}
						}

						Along = Across * Sign;
						Log(TEXT("slide_side"), FString::Printf(TEXT("%s %.0f %.0f %.0f to %.0f %.0f"), Why, Here.X, Here.Y, Here.Z, Along.X * 100.0f, Along.Y * 100.0f));
					}

					SlideDirection = (Along.GetSafeNormal2D() + BlockNormal.GetSafeNormal2D() * 0.35f).GetSafeNormal2D();
					SlideUntil = Now + 0.6;
				}
			}
			else if (bNoneWay)
			{
				const FVector Destination = PathPoints.Last();
				const FString Kind = GoalKind;
				++StuckWays;

				if (SetPathTo(Me, Destination))
				{
					GoalKind = Kind;
				}
			}
			else if (!bGiveUp)
			{
				++StuckJumps;
				Me->DoJumpStart();
			}
			else
			{
				Me->StopJumping();
				++StuckCount;
				Log(TEXT("stuck"), FString::Printf(TEXT("%.0f %.0f %.0f"), Here.X, Here.Y, Here.Z));

				// the third time at the same place within half a minute: the way does not work, the next goals are far roam
				// points for a while
				StuckRepeats = (Now - LastStuckTime < 30.0 && FVector::DistSquared(Here, LastStuckPlace) < FMath::Square(400.0f)) ? StuckRepeats + 1 : 1;
				LastStuckPlace = Here;
				LastStuckTime = Now;

				if (StuckRepeats >= 3)
				{
					StuckRepeats = 0;
					ForceRoamUntil = Now + 12.0;
					++ForcedRoams;
					RecentRoamPoints.Reset();
					Log(TEXT("leave"), FString::Printf(TEXT("%.0f %.0f %.0f"), Here.X, Here.Y, Here.Z));
				}
				bHasGoal = false;
				GoalKind.Reset();
				GoalFlag = nullptr;
				NextGoalTime = 0.0;
				NextStrafeFlip = 0.0;
				StuckTries = 0;
			}
		}
	}
	else
	{
		StuckAnchor = Here;
		StuckSince = Now;
	}

	return Move;
}
