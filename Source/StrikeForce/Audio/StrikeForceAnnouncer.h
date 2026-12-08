// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "StrikeForceAnnouncer.generated.h"

class UAudioComponent;
class USoundBase;
class UWorld;

/**
 *  Lot 21: the lines of the announcer. Lot 25: the voice made with a speech synthesizer is replaced by radio signals, one
 *  per line (/Game/Audio/Announcer/SW_SF_Radio_<name of the line>), and the words of the line are shown on screen
 */
UENUM(BlueprintType)
enum class EStrikeForceAnnouncerLine : uint8
{
	MatchStartTeam,
	MatchStartSolo,
	MatchStartDomination,
	UavReady,
	AirstrikeReady,
	UavOnline,
	AirstrikeInbound,
	FlagCapturedA,
	FlagCapturedB,
	FlagCapturedC,
	FlagLostA,
	FlagLostB,
	FlagLostC,
	AllFlagsHeld,
	LeadTaken,
	LeadLost,
	LastMinute,
	Victory,
	Defeat,
	Draw,
	Count UMETA(Hidden)
};

/**
 *  Lot 21: the voice of the match. One line at a time: a line asked while another one plays waits for its turn, and is dropped
 *  if its turn comes too late to mean anything. The lines of the end of the match cut whatever is being said.
 *  Not spatialized, in the announcer sound class: while a line plays, the mix lowers the ambience, the shots and the impacts
 */
UCLASS()
class STRIKEFORCE_API UStrikeForceAnnouncer : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:

	static UStrikeForceAnnouncer* Get(const UObject* WorldContextObject);

	/** Says a line, after the ones already waiting. bNow: at once, in place of everything else (end of the match) */
	UFUNCTION(BlueprintCallable, Category="Announcer", meta=(WorldContext="WorldContextObject"))
	static void Say(const UObject* WorldContextObject, EStrikeForceAnnouncerLine Line, bool bNow = false);

	/**
	 *  Loads the sounds of every line now and keeps them: called at the start of a match, so that no line is loaded from the
	 *  disk in the middle of a fight (a line loaded when it was first said cost one long frame)
	 */
	UFUNCTION(BlueprintCallable, Category="Announcer", meta=(WorldContext="WorldContextObject"))
	static void Preload(const UObject* WorldContextObject);

	/** Lines whose sound is loaded (tests) */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetLoadedLineCount() const;

	/** Name of a line, as in the name of its sound */
	UFUNCTION(BlueprintPure, Category="Announcer")
	static FString GetLineName(EStrikeForceAnnouncerLine Line);

	/** Lot 25: the words of a line, shown on screen when its radio signal plays. Empty for the result of the match, which has its own screen */
	UFUNCTION(BlueprintPure, Category="Announcer")
	static FText GetLineText(EStrikeForceAnnouncerLine Line);

	/** Lot 25: a line starts (its signal plays), for the screen of the local player */
	DECLARE_MULTICAST_DELEGATE_OneParam(FOnLineStarted, EStrikeForceAnnouncerLine);
	FOnLineStarted OnLineStarted;

	//~ Tests: what was asked, what was said

	/** Times a line was asked since the last reset */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetRequestCount(EStrikeForceAnnouncerLine Line) const;

	/** Times a line started to play since the last reset */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetStartCount(EStrikeForceAnnouncerLine Line) const;

	/** Lines started, all together */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetSpokenCount() const { return Spoken; }

	/** Lines dropped because their turn came too late, or because their sound is missing */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetDroppedCount() const { return Dropped; }

	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetMissingCount() const { return Missing; }

	/** Most lines that played at the same time (1 when the queue does its work) */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetMaxSimultaneous() const { return MaxSimultaneous; }

	/** Names of the lines started, in order, separated by commas */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	FString GetSpokenLog() const { return SpokenLog; }

	/** Lot 22: the lines started with the time of the world at their start and their length, "name@start@seconds" separated
	 *  by commas: where the voice is in a recording of the output of the game */
	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	FString GetSpokenTimeline() const { return SpokenTimeline; }

	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	bool IsSpeaking() const;

	UFUNCTION(BlueprintCallable, Category="Announcer|Test")
	void ResetCounters();

protected:

	/** A line waits for its turn this long at most: the time of two lines before it (three events at once are all said) */
	float MaxWait = 6.0f;

	/** Silence between two lines */
	float Gap = 0.25f;

	/** Volume of the lines. Lot 22: over their file, whose words sit near -18 dBFS. At 0.9 the voice stood 2 dB over a
	 *  firefight on the recorded output of the matches, at 1.7 it stood 4 dB over it with peaks at -4.5 dBFS */
	float Volume = 2.2f;

	/** Lot 22: a line that starts less than LoudWindow seconds after a shot heard close to the player is said this much
	 *  louder (UStrikeForceAudioSubsystem::NotifyLoudMoment) */
	float LoudBoost = 1.35f;
	float LoudWindow = 2.5f;

	/** Volume of the last line said, and how many lines got the boost (tests) */
	float LastLineVolume = 0.0f;
	int32 BoostedLines = 0;

public:

	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	float GetLastLineVolume() const { return LastLineVolume; }

	UFUNCTION(BlueprintPure, Category="Announcer|Test")
	int32 GetBoostedLineCount() const { return BoostedLines; }

protected:

	struct FPendingLine
	{
		EStrikeForceAnnouncerLine Line = EStrikeForceAnnouncerLine::Count;
		double QueuedAt = 0.0;
	};

	TArray<FPendingLine> Queue;

	/** The line being said */
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> Voice;

	/** The sound of each line, loaded by Preload and kept */
	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundBase>> LoadedLines;

	USoundBase* GetLineSound(EStrikeForceAnnouncerLine Line);

	/** Real time at which the line being said ends */
	double VoiceEndTime = 0.0;

	TWeakObjectPtr<UWorld> VoiceWorld;
	FTimerHandle NextTimer;

	int32 Requests[static_cast<int32>(EStrikeForceAnnouncerLine::Count)] = {};
	int32 Starts[static_cast<int32>(EStrikeForceAnnouncerLine::Count)] = {};
	int32 Spoken = 0;
	int32 Dropped = 0;
	int32 Missing = 0;
	int32 MaxSimultaneous = 0;
	FString SpokenLog;
	FString SpokenTimeline;

	/** Starts the next line that is still worth saying, if nothing plays */
	void PlayNext();

	bool StartLine(UWorld* World, EStrikeForceAnnouncerLine Line);
};
