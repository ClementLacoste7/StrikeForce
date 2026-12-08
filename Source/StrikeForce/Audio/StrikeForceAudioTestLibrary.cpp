// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceAudioTestLibrary.h"
#include "AudioDevice.h"
#include "AudioMixerBlueprintLibrary.h"
#include "ActiveSound.h"
#include "Engine/World.h"
#include "Sound/SoundBase.h"
#include "AudioThread.h"
#include "AudioDeviceManager.h"
#include "Audio/AudioDebug.h"
#include "Engine/Engine.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundAttenuation.h"
#include "AudioMixerDevice.h"
#include "AudioMixerPlatformNonRealtime.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "StrikeForce.h"
#include <atomic>

float UStrikeForceAudioTestLibrary::EvaluateAttenuation(const USoundAttenuation* Attenuation, float Distance)
{
	return Attenuation ? Attenuation->Attenuation.Evaluate(FTransform::Identity, FVector(Distance, 0.0f, 0.0f)) : 1.0f;
}

void UStrikeForceAudioTestLibrary::InstallDeterministicAudio()
{
	static bool bInstalled = false;

	if (bInstalled || !FParse::Param(FCommandLine::Get(), TEXT("DeterministicAudio")))
	{
		return;
	}

	bInstalled = true;

	// the device renders by itself at every tick a duration read once at its start (1/30 s before the first frame,
	// whatever -FPS asks): it is driven here instead, with the real duration of each frame. A window out of focus
	// mutes the devices: not this one, nobody listens to it
	if (IConsoleVariable* EveryTick = IConsoleManager::Get().FindConsoleVariable(TEXT("au.nrt.RenderEveryTick")))
	{
		EveryTick->Set(0, ECVF_SetByCode);
	}

	if (IConsoleVariable* NeverMute = IConsoleManager::Get().FindConsoleVariable(TEXT("au.NeverMuteNonRealtimeAudioDevices")))
	{
		NeverMute->Set(1, ECVF_SetByCode);
	}

	FCoreDelegates::OnEndFrame.AddLambda([]()
	{
		FAudioDevice* Device = GEngine ? GEngine->GetMainAudioDeviceRaw() : nullptr;
		Audio::FMixerDevice* Mixer = Device ? static_cast<Audio::FMixerDevice*>(Device) : nullptr;
		Audio::IAudioMixerPlatformInterface* Platform = Mixer ? Mixer->GetAudioMixerPlatform() : nullptr;

		if (Platform && Platform->IsNonRealtime())
		{
			static_cast<Audio::FMixerPlatformNonRealtime*>(Platform)->RenderAudio(FApp::GetDeltaTime());
		}
	});

	UE_LOG(LogStrikeForce, Log, TEXT("Deterministic audio: the sound is rendered at the end of each frame, for the game time of the frame."));
}

void UStrikeForceAudioTestLibrary::StartOutputRecording(const UObject* WorldContextObject, float ExpectedDuration)
{
	UAudioMixerBlueprintLibrary::StartRecordingOutput(WorldContextObject, ExpectedDuration);
}

bool UStrikeForceAudioTestLibrary::StopOutputRecording(const UObject* WorldContextObject, const FString& Name, const FString& Folder)
{
	return UAudioMixerBlueprintLibrary::StopRecordingOutput(WorldContextObject, EAudioRecordingExportType::WavFile, Name, Folder) != nullptr
		|| FPaths::FileExists(FPaths::Combine(Folder, Name + TEXT(".wav")));
}

namespace StrikeForceAudioTests
{
	/** Counts read on the audio thread, the only one allowed to look at the active sounds. One frame late */
	std::atomic<int32> ActiveSounds{ 0 };
	FCriticalSection FilteredLock;
	TMap<FString, int32> FilteredCounts;
}

int32 UStrikeForceAudioTestLibrary::GetActiveSoundCount(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	FAudioDevice* Device = World ? World->GetAudioDeviceRaw() : nullptr;

	if (Device)
	{
		FAudioThread::RunCommandOnAudioThread([Device]()
		{
			StrikeForceAudioTests::ActiveSounds = Device->GetActiveSounds().Num();
		});
	}

	return StrikeForceAudioTests::ActiveSounds;
}

int32 UStrikeForceAudioTestLibrary::CountActiveSounds(const UObject* WorldContextObject, const FString& Filter)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	FAudioDevice* Device = World ? World->GetAudioDeviceRaw() : nullptr;

	if (Device)
	{
		FAudioThread::RunCommandOnAudioThread([Device, Filter]()
		{
			int32 Count = 0;

			for (const FActiveSound* ActiveSound : Device->GetActiveSounds())
			{
				if (ActiveSound && ActiveSound->GetSound() && ActiveSound->GetSound()->GetName().Contains(Filter))
				{
					++Count;
				}
			}

			FScopeLock Lock(&StrikeForceAudioTests::FilteredLock);
			StrikeForceAudioTests::FilteredCounts.Add(Filter, Count);
		});
	}

	FScopeLock Lock(&StrikeForceAudioTests::FilteredLock);
	const int32* Found = StrikeForceAudioTests::FilteredCounts.Find(Filter);
	return Found ? *Found : 0;
}

namespace StrikeForceAudioTests
{
	/** A sound seen playing, until its waves are known */
	struct FTrackedSound
	{
		double Start = 0.0;
		bool bLogged = false;
	};

	/** Audio thread only */
	TMap<uint32, FTrackedSound> TrackedSounds;
	bool bSoundLogActive = false;

	/** Lines ready for the game thread */
	FCriticalSection LogLock;
	TArray<FString> LogLines;

	FString DescribeSound(const FActiveSound& ActiveSound, double Start)
	{
		TArray<FString> Waves;

		for (const TPair<UPTRINT, FWaveInstance*>& Pair : ActiveSound.GetWaveInstances())
		{
			if (Pair.Value && Pair.Value->WaveData)
			{
				Waves.AddUnique(Pair.Value->WaveData->GetName());
			}
		}

		const USoundBase* Sound = ActiveSound.GetSound();
		const USoundClass* SoundClass = ActiveSound.GetSoundClass();
		const FVector Location = ActiveSound.Transform.GetLocation();

		return FString::Printf(TEXT("%.4f|%s|%s|%s|%.0f %.0f %.0f|%.3f|%s"), Start, Sound ? *Sound->GetName() : TEXT("?"),
			*FString::Join(Waves, TEXT(",")), *ActiveSound.GetOwnerName(), Location.X, Location.Y, Location.Z,
			ActiveSound.GetVolume(), SoundClass ? *SoundClass->GetName() : TEXT("-"));
	}

	/** On the audio thread: notes the sounds that started, logs them once their waves are chosen */
	void ScanSounds(FAudioDevice* Device)
	{
		const double Now = FPlatformTime::Seconds();
		TSet<uint32> Playing;
		TArray<FString> Ready;

		for (const FActiveSound* ActiveSound : Device->GetActiveSounds())
		{
			if (!ActiveSound)
			{
				continue;
			}

			const uint32 Id = ActiveSound->GetPlayOrder();
			Playing.Add(Id);

			FTrackedSound& Tracked = TrackedSounds.FindOrAdd(Id);

			if (Tracked.Start == 0.0)
			{
				// started between two scans: the start is known to a frame
				Tracked.Start = Now;
			}

			// the waves of a cue are chosen at its first update
			if (!Tracked.bLogged && (ActiveSound->GetWaveInstances().Num() > 0 || Now - Tracked.Start > 0.2))
			{
				Ready.Add(DescribeSound(*ActiveSound, Tracked.Start));
				Tracked.bLogged = true;
			}
		}

		for (auto It = TrackedSounds.CreateIterator(); It; ++It)
		{
			if (!Playing.Contains(It.Key()))
			{
				It.RemoveCurrent();
			}
		}

		if (Ready.Num() > 0)
		{
			FScopeLock Lock(&LogLock);
			LogLines.Append(Ready);
		}
	}
}

void UStrikeForceAudioTestLibrary::StartSoundLog(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	FAudioDevice* Device = World ? World->GetAudioDeviceRaw() : nullptr;

	if (Device)
	{
		FAudioThread::RunCommandOnAudioThread([Device]()
		{
			// the sounds already playing are not new: seen, not logged
			StrikeForceAudioTests::TrackedSounds.Reset();

			for (const FActiveSound* ActiveSound : Device->GetActiveSounds())
			{
				if (ActiveSound)
				{
					StrikeForceAudioTests::FTrackedSound& Tracked = StrikeForceAudioTests::TrackedSounds.Add(ActiveSound->GetPlayOrder());
					Tracked.Start = FPlatformTime::Seconds();
					Tracked.bLogged = true;
				}
			}

			StrikeForceAudioTests::bSoundLogActive = true;
		});
	}

	FScopeLock Lock(&StrikeForceAudioTests::LogLock);
	StrikeForceAudioTests::LogLines.Reset();
}

TArray<FString> UStrikeForceAudioTestLibrary::ReadSoundLog(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	FAudioDevice* Device = World ? World->GetAudioDeviceRaw() : nullptr;

	if (Device)
	{
		FAudioThread::RunCommandOnAudioThread([Device]()
		{
			if (StrikeForceAudioTests::bSoundLogActive)
			{
				StrikeForceAudioTests::ScanSounds(Device);
			}
		});
	}

	FScopeLock Lock(&StrikeForceAudioTests::LogLock);
	TArray<FString> Lines = MoveTemp(StrikeForceAudioTests::LogLines);
	StrikeForceAudioTests::LogLines.Reset();
	return Lines;
}

double UStrikeForceAudioTestLibrary::GetSoundLogClock()
{
	return FPlatformTime::Seconds();
}

bool UStrikeForceAudioTestLibrary::SetDebugMuteSoundCue(const FString& Name, bool bMute)
{
#if ENABLE_AUDIO_DEBUG
	if (GEngine && GEngine->GetAudioDeviceManager())
	{
		GEngine->GetAudioDeviceManager()->GetDebugger().SetMuteSoundCue(FName(*Name), bMute);
		return true;
	}
#endif
	return false;
}

void UStrikeForceAudioTestLibrary::ClearDebugMutes()
{
#if ENABLE_AUDIO_DEBUG
	if (GEngine && GEngine->GetAudioDeviceManager())
	{
		GEngine->GetAudioDeviceManager()->GetDebugger().ClearMutesAndSolos();
	}
#endif
}
