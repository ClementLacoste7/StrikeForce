// Copyright Epic Games, Inc. All Rights Reserved.

#include "StrikeForceAudioSubsystem.h"
#include "StrikeForceUserSettings.h"
#include "StrikeForce.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"
#include "Sound/SoundEffectSubmix.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Components/AudioComponent.h"

UStrikeForceAudioSettings::UStrikeForceAudioSettings()
{
	SettingsMix = TSoftObjectPtr<USoundMix>(FSoftObjectPath(TEXT("/Game/Audio/Mixes/SM_SF_Settings.SM_SF_Settings")));
	MasterLimiter = TSoftObjectPtr<USoundEffectSubmixPreset>(FSoftObjectPath(TEXT("/Game/Audio/Mixes/SFX_SF_MasterLimiter.SFX_SF_MasterLimiter")));
	MasterClass = TSoftObjectPtr<USoundClass>(FSoftObjectPath(TEXT("/Game/Audio/Mixes/SC_SF_Master.SC_SF_Master")));
	EffectsClass = TSoftObjectPtr<USoundClass>(FSoftObjectPath(TEXT("/Game/Audio/Mixes/SC_SF_Effects.SC_SF_Effects")));
	AmbienceClass = TSoftObjectPtr<USoundClass>(FSoftObjectPath(TEXT("/Game/Audio/Mixes/SC_SF_Ambience.SC_SF_Ambience")));
	MusicClass = TSoftObjectPtr<USoundClass>(FSoftObjectPath(TEXT("/Game/Audio/Mixes/SC_SF_Music.SC_SF_Music")));
	MenuMusic = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/Music/SW_SF_Music_Menu.SW_SF_Music_Menu")));

	for (const TCHAR* Name : { TEXT("SC_SF_Weapons"), TEXT("SC_SF_Impacts"), TEXT("SC_SF_Footsteps") })
	{
		WorldClasses.Add(TSoftObjectPtr<USoundClass>(FSoftObjectPath(FString::Printf(TEXT("/Game/Audio/Mixes/%s.%s"), Name, Name))));
	}

	HeartbeatSound = TSoftObjectPtr<USoundBase>(FSoftObjectPath(TEXT("/Game/Audio/UI/Waves/SW_SF_Heartbeat_Loop.SW_SF_Heartbeat_Loop")));

	static const TCHAR* InterfaceNames[] = { TEXT("Navigate"), TEXT("Select"), TEXT("Confirm"), TEXT("Cancel"), TEXT("Apply"), TEXT("Victory"), TEXT("Defeat"), TEXT("Draw") };
	static_assert(UE_ARRAY_COUNT(InterfaceNames) == static_cast<int32>(EStrikeForceUISound::Count), "one default per interface sound");

	for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceUISound::Count); ++Index)
	{
		InterfaceSounds[Index] = TSoftObjectPtr<USoundBase>(FSoftObjectPath(FString::Printf(TEXT("/Game/Audio/UI/SCUE_UI_%s.SCUE_UI_%s"), InterfaceNames[Index], InterfaceNames[Index])));
	}
}

void UStrikeForceAudioSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		SettingsChangedHandle = Settings->OnSettingsChanged.AddUObject(this, &UStrikeForceAudioSubsystem::HandleSettingsChanged);
	}

	PostLoadMapHandle = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &UStrikeForceAudioSubsystem::HandlePostLoadMap);
	LoadedInterfaceSounds.SetNum(static_cast<int32>(EStrikeForceUISound::Count));
}

void UStrikeForceAudioSubsystem::Deinitialize()
{
	if (UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get())
	{
		Settings->OnSettingsChanged.Remove(SettingsChangedHandle);
	}

	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(PostLoadMapHandle);

	if (MenuMusicComponent)
	{
		MenuMusicComponent->Stop();
		MenuMusicComponent = nullptr;
	}

	Super::Deinitialize();
}

void UStrikeForceAudioSubsystem::HandleSettingsChanged()
{
	ApplyVolumes();
}

void UStrikeForceAudioSubsystem::HandlePostLoadMap(UWorld* World)
{
	ApplyVolumes();

	// Lot 22: a new map starts with a clear mix (the heart of the map before went with its world)
	if (World && LowHealthMix)
	{
		UGameplayStatics::PopSoundMixModifier(World, LowHealthMix);
	}

	bLowHealthMix = false;
	Heartbeat = nullptr;
}

bool UStrikeForceAudioSubsystem::EnsureDynamicMixes()
{
	if (LowHealthMix && BlastMix)
	{
		return true;
	}

	const UStrikeForceAudioSettings* AudioSettings = UStrikeForceAudioSettings::Get();
	TArray<USoundClass*> Classes;

	for (const TSoftObjectPtr<USoundClass>& Class : AudioSettings->WorldClasses)
	{
		if (USoundClass* Loaded = Class.LoadSynchronous())
		{
			Classes.Add(Loaded);
		}
	}

	USoundClass* Ambience = AudioSettings->AmbienceClass.LoadSynchronous();

	if (Classes.IsEmpty() || !Ambience)
	{
		return false;
	}

	// the ambience goes lower than the rest: it is what is far
	auto Fill = [&Classes, Ambience](USoundMix* Mix, float Cutoff, float Volume)
	{
		for (int32 Index = 0; Index <= Classes.Num(); ++Index)
		{
			const bool bAmbience = Index == Classes.Num();
			FSoundClassAdjuster Adjuster;
			Adjuster.SoundClassObject = bAmbience ? Ambience : Classes[Index];
			Adjuster.VolumeAdjuster = bAmbience ? Volume * 0.7f : Volume;
			Adjuster.PitchAdjuster = 1.0f;
			Adjuster.LowPassFilterFrequency = bAmbience ? Cutoff * 0.6f : Cutoff;
			Adjuster.bApplyToChildren = true;
			Mix->SoundClassEffects.Add(Adjuster);
		}

		Mix->InitialDelay = 0.0f;
	};

	// low health: comes quickly, stays until it is popped, leaves slowly with the health
	LowHealthMix = NewObject<USoundMix>(this, TEXT("SM_SF_LowHealth"));
	Fill(LowHealthMix, LowHealthCutoff, LowHealthVolume);
	LowHealthMix->FadeInTime = 0.3f;
	LowHealthMix->Duration = -1.0f;
	LowHealthMix->FadeOutTime = 1.4f;

	// blast: at once, a moment, then the hearing comes back by itself
	BlastMix = NewObject<USoundMix>(this, TEXT("SM_SF_Blast"));
	Fill(BlastMix, BlastCutoff, BlastVolume);
	BlastMix->FadeInTime = 0.03f;
	BlastMix->Duration = BlastHold;
	BlastMix->FadeOutTime = BlastFadeOut;
	return true;
}

void UStrikeForceAudioSubsystem::SetPlayerState(const UObject* WorldContextObject, float HealthRatio, bool bAlive)
{
	UStrikeForceAudioSubsystem* Subsystem = GetFrom(WorldContextObject);
	UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;

	if (!Subsystem || !World)
	{
		return;
	}

	// between the two thresholds the mix keeps its state: a health that hovers around one of them does not make it flutter
	const bool bWanted = bAlive && HealthRatio < (Subsystem->bLowHealthMix ? Subsystem->LowHealthOff : Subsystem->LowHealthOn);

	if (bWanted == Subsystem->bLowHealthMix)
	{
		return;
	}

	if (!bWanted)
	{
		// dead: at once (the killcam and the death screen are heard clear); healed: with the fade of the mix
		Subsystem->EndLowHealth(World, bAlive ? 1.2f : 0.25f);
		return;
	}

	if (!Subsystem->EnsureDynamicMixes())
	{
		return;
	}

	Subsystem->bLowHealthMix = true;
	++Subsystem->LowHealthMixCount;
	UGameplayStatics::PushSoundMixModifier(World, Subsystem->LowHealthMix);

	if (!Subsystem->Heartbeat || Subsystem->HeartbeatWorld.Get() != World)
	{
		USoundBase* Sound = UStrikeForceAudioSettings::Get()->HeartbeatSound.LoadSynchronous();
		Subsystem->Heartbeat = Sound ? UGameplayStatics::CreateSound2D(World, Sound, 1.0f, 1.0f, 0.0f, nullptr, false, false) : nullptr;
		Subsystem->HeartbeatWorld = World;
	}

	if (Subsystem->Heartbeat)
	{
		Subsystem->Heartbeat->FadeIn(0.4f, 1.0f);
	}
}

void UStrikeForceAudioSubsystem::EndLowHealth(UWorld* World, float FadeOutTime)
{
	bLowHealthMix = false;

	if (LowHealthMix)
	{
		UGameplayStatics::PopSoundMixModifier(World, LowHealthMix);
	}

	if (Heartbeat && Heartbeat->IsPlaying())
	{
		Heartbeat->FadeOut(FadeOutTime, 0.0f);
	}
}

void UStrikeForceAudioSubsystem::NotifyBlast(const UObject* WorldContextObject, float Damage)
{
	UStrikeForceAudioSubsystem* Subsystem = GetFrom(WorldContextObject);
	UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;

	if (!Subsystem || !World || Damage < Subsystem->BlastMinDamage || !Subsystem->EnsureDynamicMixes())
	{
		return;
	}

	++Subsystem->BlastMixCount;
	UGameplayStatics::PushSoundMixModifier(World, Subsystem->BlastMix);
}

void UStrikeForceAudioSubsystem::NotifyLoudMoment(const UObject* WorldContextObject)
{
	if (UStrikeForceAudioSubsystem* Subsystem = GetFrom(WorldContextObject))
	{
		Subsystem->LastLoudTime = FPlatformTime::Seconds();
	}
}

float UStrikeForceAudioSubsystem::GetSecondsSinceLoud() const
{
	return static_cast<float>(FPlatformTime::Seconds() - LastLoudTime);
}

bool UStrikeForceAudioSubsystem::IsHeartbeatPlaying() const
{
	return Heartbeat && Heartbeat->IsPlaying();
}

void UStrikeForceAudioSubsystem::ApplyVolumes()
{
	UWorld* World = GetGameInstance() ? GetGameInstance()->GetWorld() : nullptr;
	const UStrikeForceUserSettings* Settings = UStrikeForceUserSettings::Get();
	const UStrikeForceAudioSettings* AudioSettings = UStrikeForceAudioSettings::Get();

	if (!World || !Settings || !AudioSettings)
	{
		return;
	}

	USoundMix* Mix = AudioSettings->SettingsMix.LoadSynchronous();

	if (!Mix)
	{
		UE_LOG(LogStrikeForce, Warning, TEXT("Audio: the settings sound mix '%s' is missing, the volume settings have no effect."), *AudioSettings->SettingsMix.ToString());
		return;
	}

	const TSoftObjectPtr<USoundClass>* Classes[] = { &AudioSettings->MasterClass, &AudioSettings->EffectsClass, &AudioSettings->AmbienceClass, &AudioSettings->MusicClass };

	for (int32 Index = 0; Index < static_cast<int32>(EStrikeForceVolume::Count); ++Index)
	{
		USoundClass* SoundClass = Classes[Index]->LoadSynchronous();
		const float Volume = Settings->GetVolume(static_cast<EStrikeForceVolume>(Index));

		if (SoundClass)
		{
			// short fade: a slider drag sounds smooth, without zipper noise
			UGameplayStatics::SetSoundMixClassOverride(World, Mix, SoundClass, Volume, 1.0f, 0.05f, true);
			AppliedVolumes[Index] = Volume;
		}
	}

	// the mix stays on the audio device across maps; push it again for a new world only
	if (MixWorld.Get() != World)
	{
		UGameplayStatics::PushSoundMixModifier(World, Mix);
		MixWorld = World;
	}

	if (!bLimiterAdded)
	{
		if (USoundEffectSubmixPreset* Limiter = AudioSettings->MasterLimiter.LoadSynchronous())
		{
			UAudioMixerBlueprintLibrary::AddMasterSubmixEffect(World, Limiter);
			bLimiterAdded = true;
		}
	}
}

float UStrikeForceAudioSubsystem::GetAppliedVolume(EStrikeForceVolume Channel) const
{
	return AppliedVolumes[FMath::Clamp(static_cast<int32>(Channel), 0, static_cast<int32>(EStrikeForceVolume::Count) - 1)];
}

void UStrikeForceAudioSubsystem::PlayInterfaceSound(const UObject* WorldContextObject, EStrikeForceUISound Sound)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;
	UStrikeForceAudioSubsystem* Subsystem = GameInstance ? GameInstance->GetSubsystem<UStrikeForceAudioSubsystem>() : nullptr;
	const int32 Index = static_cast<int32>(Sound);

	if (!Subsystem || Index < 0 || Index >= static_cast<int32>(EStrikeForceUISound::Count))
	{
		return;
	}

	TObjectPtr<USoundBase>& Loaded = Subsystem->LoadedInterfaceSounds[Index];

	if (!Loaded)
	{
		Loaded = UStrikeForceAudioSettings::Get()->InterfaceSounds[Index].LoadSynchronous();
	}

	if (Loaded)
	{
		// menus can be open while the game is paused: interface sounds play regardless (bIsUISound)
		UGameplayStatics::PlaySound2D(WorldContextObject, Loaded, 1.0f, 1.0f, 0.0f, nullptr, nullptr, true);
	}
}

UStrikeForceAudioSubsystem* UStrikeForceAudioSubsystem::GetFrom(const UObject* WorldContextObject)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;
	return GameInstance ? GameInstance->GetSubsystem<UStrikeForceAudioSubsystem>() : nullptr;
}

void UStrikeForceAudioSubsystem::PlayMenuMusic(const UObject* WorldContextObject, float FadeInTime)
{
	UStrikeForceAudioSubsystem* Subsystem = GetFrom(WorldContextObject);

	if (!Subsystem)
	{
		return;
	}

	const bool bWasWanted = Subsystem->bMenuMusicWanted;
	Subsystem->bMenuMusicWanted = true;

	// one component for the whole game: created once, not destroyed when it stops, kept across map loads
	if (!Subsystem->MenuMusicComponent)
	{
		USoundBase* Music = UStrikeForceAudioSettings::Get()->MenuMusic.LoadSynchronous();

		if (!Music)
		{
			UE_LOG(LogStrikeForce, Warning, TEXT("Audio: the menu music '%s' is missing."), *UStrikeForceAudioSettings::Get()->MenuMusic.ToString());
			return;
		}

		Subsystem->MenuMusicComponent = UGameplayStatics::CreateSound2D(WorldContextObject, Music, 1.0f, 1.0f, 0.0f, nullptr, true, false);

		if (!Subsystem->MenuMusicComponent)
		{
			return;
		}

		++Subsystem->MenuMusicComponentCount;
	}

	UAudioComponent* Component = Subsystem->MenuMusicComponent;

	if (Component->IsPlaying())
	{
		// already playing: only cancel a fade out in progress, never restart the music
		if (!bWasWanted)
		{
			Component->AdjustVolume(FadeInTime, 1.0f);
		}

		return;
	}

	Component->FadeIn(FadeInTime, 1.0f);
	++Subsystem->MenuMusicStartCount;
}

void UStrikeForceAudioSubsystem::StopMenuMusic(const UObject* WorldContextObject, float FadeOutTime)
{
	UStrikeForceAudioSubsystem* Subsystem = GetFrom(WorldContextObject);

	if (!Subsystem)
	{
		return;
	}

	Subsystem->bMenuMusicWanted = false;

	if (Subsystem->MenuMusicComponent && Subsystem->MenuMusicComponent->IsPlaying())
	{
		Subsystem->MenuMusicComponent->FadeOut(FadeOutTime, 0.0f);
	}
}

bool UStrikeForceAudioSubsystem::IsMenuMusicPlaying() const
{
	return MenuMusicComponent && MenuMusicComponent->IsPlaying();
}

FString UStrikeForceAudioSubsystem::GetMenuMusicSoundPath() const
{
	return (MenuMusicComponent && MenuMusicComponent->Sound) ? MenuMusicComponent->Sound->GetPathName() : FString();
}
