// Copyright Epic Games, Inc. All Rights Reserved.


#include "StrikeForceAnnouncer.h"
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "StrikeForceAudioSubsystem.h"
#include "StrikeForce.h"

UStrikeForceAnnouncer* UStrikeForceAnnouncer::Get(const UObject* WorldContextObject)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;
	return GameInstance ? GameInstance->GetSubsystem<UStrikeForceAnnouncer>() : nullptr;
}

USoundBase* UStrikeForceAnnouncer::GetLineSound(EStrikeForceAnnouncerLine Line)
{
	const int32 Index = static_cast<int32>(Line);

	if (LoadedLines.Num() != static_cast<int32>(EStrikeForceAnnouncerLine::Count))
	{
		LoadedLines.SetNum(static_cast<int32>(EStrikeForceAnnouncerLine::Count));
	}

	if (!LoadedLines[Index])
	{
		const FString Name = TEXT("SW_SF_Radio_") + GetLineName(Line);
		LoadedLines[Index] = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/Announcer/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}

	return LoadedLines[Index];
}

void UStrikeForceAnnouncer::Preload(const UObject* WorldContextObject)
{
	if (UStrikeForceAnnouncer* Announcer = Get(WorldContextObject))
	{
		for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceAnnouncerLine::Count); ++Index)
		{
			Announcer->GetLineSound(static_cast<EStrikeForceAnnouncerLine>(Index));
		}
	}
}

int32 UStrikeForceAnnouncer::GetLoadedLineCount() const
{
	int32 Loaded = 0;

	for (const USoundBase* Sound : LoadedLines)
	{
		Loaded += Sound ? 1 : 0;
	}

	return Loaded;
}

FString UStrikeForceAnnouncer::GetLineName(EStrikeForceAnnouncerLine Line)
{
	return StaticEnum<EStrikeForceAnnouncerLine>()->GetNameStringByValue(static_cast<int64>(Line));
}

#define LOCTEXT_NAMESPACE "StrikeForceAnnouncer"

FText UStrikeForceAnnouncer::GetLineText(EStrikeForceAnnouncerLine Line)
{
	switch (Line)
	{
	case EStrikeForceAnnouncerLine::MatchStartTeam: return LOCTEXT("MatchStartTeam", "Match à mort par équipe. Éliminez l'ennemi.");
	case EStrikeForceAnnouncerLine::MatchStartSolo: return LOCTEXT("MatchStartSolo", "Match à mort. Chacun pour soi.");
	case EStrikeForceAnnouncerLine::MatchStartDomination: return LOCTEXT("MatchStartDomination", "Domination. Prenez et tenez les objectifs.");
	case EStrikeForceAnnouncerLine::UavReady: return LOCTEXT("UavReady", "Drone de reconnaissance disponible.");
	case EStrikeForceAnnouncerLine::AirstrikeReady: return LOCTEXT("AirstrikeReady", "Frappe aérienne disponible.");
	case EStrikeForceAnnouncerLine::UavOnline: return LOCTEXT("UavOnline", "Drone en ligne.");
	case EStrikeForceAnnouncerLine::AirstrikeInbound: return LOCTEXT("AirstrikeInbound", "Frappe aérienne en approche.");
	case EStrikeForceAnnouncerLine::FlagCapturedA: return LOCTEXT("FlagCapturedA", "Objectif Alpha capturé.");
	case EStrikeForceAnnouncerLine::FlagCapturedB: return LOCTEXT("FlagCapturedB", "Objectif Bravo capturé.");
	case EStrikeForceAnnouncerLine::FlagCapturedC: return LOCTEXT("FlagCapturedC", "Objectif Charlie capturé.");
	case EStrikeForceAnnouncerLine::FlagLostA: return LOCTEXT("FlagLostA", "L'ennemi tient l'objectif Alpha.");
	case EStrikeForceAnnouncerLine::FlagLostB: return LOCTEXT("FlagLostB", "L'ennemi tient l'objectif Bravo.");
	case EStrikeForceAnnouncerLine::FlagLostC: return LOCTEXT("FlagLostC", "L'ennemi tient l'objectif Charlie.");
	case EStrikeForceAnnouncerLine::AllFlagsHeld: return LOCTEXT("AllFlagsHeld", "Tous les objectifs sont à nous.");
	case EStrikeForceAnnouncerLine::LeadTaken: return LOCTEXT("LeadTaken", "Nous prenons la tête.");
	case EStrikeForceAnnouncerLine::LeadLost: return LOCTEXT("LeadLost", "L'ennemi prend la tête.");
	case EStrikeForceAnnouncerLine::LastMinute: return LOCTEXT("LastMinute", "Plus qu'une minute.");
	default: return FText::GetEmpty();
	}
}

#undef LOCTEXT_NAMESPACE

void UStrikeForceAnnouncer::Say(const UObject* WorldContextObject, EStrikeForceAnnouncerLine Line, bool bNow)
{
	UStrikeForceAnnouncer* Announcer = Get(WorldContextObject);
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;

	if (!Announcer || !World || Line >= EStrikeForceAnnouncerLine::Count)
	{
		return;
	}

	++Announcer->Requests[static_cast<int32>(Line)];

	// a line of another map is never said in this one
	if (Announcer->VoiceWorld.Get() != World)
	{
		Announcer->Queue.Reset();
		Announcer->Voice = nullptr;
		Announcer->VoiceEndTime = 0.0;
		Announcer->VoiceWorld = World;
	}

	if (bNow)
	{
		// the end of the match: the line being said is cut, the ones waiting are forgotten
		Announcer->Dropped += Announcer->Queue.Num();
		Announcer->Queue.Reset();

		if (Announcer->Voice && Announcer->Voice->IsPlaying())
		{
			Announcer->Voice->Stop();
		}

		Announcer->Voice = nullptr;
		Announcer->VoiceEndTime = 0.0;
		Announcer->StartLine(World, Line);
		return;
	}

	// the same line twice in the queue says nothing more
	for (const FPendingLine& Pending : Announcer->Queue)
	{
		if (Pending.Line == Line)
		{
			return;
		}
	}

	FPendingLine& Pending = Announcer->Queue.AddDefaulted_GetRef();
	Pending.Line = Line;
	Pending.QueuedAt = FPlatformTime::Seconds();

	Announcer->PlayNext();
}

bool UStrikeForceAnnouncer::IsSpeaking() const
{
	return FPlatformTime::Seconds() < VoiceEndTime;
}

void UStrikeForceAnnouncer::PlayNext()
{
	UWorld* World = VoiceWorld.Get();

	if (!World || Queue.IsEmpty())
	{
		return;
	}

	const double Now = FPlatformTime::Seconds();

	if (Now < VoiceEndTime)
	{
		// a line is being said: come back when it ends. The timer is set again each time: called from the timer itself a
		// moment too early, it still counts as active, and the queue would wait for ever
		World->GetTimerManager().SetTimer(NextTimer, FTimerDelegate::CreateUObject(this, &UStrikeForceAnnouncer::PlayNext),
			FMath::Max(static_cast<float>(VoiceEndTime - Now) + 0.02f, 0.05f), false);

		return;
	}

	while (!Queue.IsEmpty())
	{
		const FPendingLine Pending = Queue[0];
		Queue.RemoveAt(0);

		// its turn comes too late: the moment has passed
		if (Now - Pending.QueuedAt > MaxWait)
		{
			++Dropped;
			continue;
		}

		if (StartLine(World, Pending.Line))
		{
			break;
		}
	}

	if (!Queue.IsEmpty())
	{
		World->GetTimerManager().SetTimer(NextTimer, FTimerDelegate::CreateUObject(this, &UStrikeForceAnnouncer::PlayNext),
			FMath::Max(static_cast<float>(VoiceEndTime - FPlatformTime::Seconds()) + 0.02f, 0.05f), false);
	}
}

bool UStrikeForceAnnouncer::StartLine(UWorld* World, EStrikeForceAnnouncerLine Line)
{
	const FString Name = TEXT("SW_SF_Radio_") + GetLineName(Line);
	USoundBase* Sound = GetLineSound(Line);

	if (!Sound)
	{
		++Missing;
		++Dropped;
		UE_LOG(LogStrikeForce, Warning, TEXT("Announcer: no sound for the line '%s'."), *Name);
		return false;
	}

	// two lines at once would be a fault of the queue: counted for the tests
	const int32 Simultaneous = (Voice && Voice->IsPlaying() ? 1 : 0) + 1;
	MaxSimultaneous = FMath::Max(MaxSimultaneous, Simultaneous);

	// a 2D sound of the interface: it also plays while the game is paused (result of the match)
	// Lot 22: louder when a shot was just heard close to the player
	const UStrikeForceAudioSubsystem* Audio = World->GetGameInstance() ? World->GetGameInstance()->GetSubsystem<UStrikeForceAudioSubsystem>() : nullptr;
	const bool bLoud = Audio && Audio->GetSecondsSinceLoud() < LoudWindow;
	LastLineVolume = Volume * (bLoud ? LoudBoost : 1.0f);
	BoostedLines += bLoud ? 1 : 0;

	Voice = UGameplayStatics::SpawnSound2D(World, Sound, LastLineVolume, 1.0f, 0.0f, nullptr, false, true);
	VoiceEndTime = FPlatformTime::Seconds() + Sound->GetDuration() + Gap;

	++Starts[static_cast<int32>(Line)];
	++Spoken;
	SpokenLog += (SpokenLog.IsEmpty() ? TEXT("") : TEXT(",")) + GetLineName(Line);
	SpokenTimeline += FString::Printf(TEXT("%s%s@%.2f@%.2f"), SpokenTimeline.IsEmpty() ? TEXT("") : TEXT(","), *GetLineName(Line), World->GetTimeSeconds(), Sound->GetDuration());
	OnLineStarted.Broadcast(Line);
	return true;
}

int32 UStrikeForceAnnouncer::GetRequestCount(EStrikeForceAnnouncerLine Line) const
{
	return Line < EStrikeForceAnnouncerLine::Count ? Requests[static_cast<int32>(Line)] : 0;
}

int32 UStrikeForceAnnouncer::GetStartCount(EStrikeForceAnnouncerLine Line) const
{
	return Line < EStrikeForceAnnouncerLine::Count ? Starts[static_cast<int32>(Line)] : 0;
}

void UStrikeForceAnnouncer::ResetCounters()
{
	FMemory::Memzero(Requests);
	FMemory::Memzero(Starts);
	Spoken = 0;
	Dropped = 0;
	Missing = 0;
	MaxSimultaneous = 0;
	SpokenLog.Reset();
	SpokenTimeline.Reset();
}
