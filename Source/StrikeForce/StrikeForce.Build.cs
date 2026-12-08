// Copyright Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;

public class StrikeForce : ModuleRules
{
	public StrikeForce(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[] {
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"AIModule",
			"NavigationSystem",
			"PhysicsCore",
			"StateTreeModule",
			"GameplayStateTreeModule",
			"UMG",
			"Slate",
			"SlateCore",
			"DeveloperSettings"
		});

		PrivateDependencyModuleNames.AddRange(new string[] {
			// two bone IK of the first person arms
			"AnimationCore",
			// output recording of the automated audio tests
			"AudioMixer",
			// Lot 24: the sound of the demo films, rendered frame by frame (-DeterministicAudio)
			"AudioMixerCore",
			"NonRealtimeAudioRenderer"
		});

		// editor only: the asset setup helpers of UShooterAnimationEditorLibrary (blend spaces, Anim Blueprint graph)
		if (Target.bBuildEditor)
		{
			PrivateDependencyModuleNames.AddRange(new string[] { "UnrealEd", "AnimGraph", "BlueprintGraph",
				// Lot 17: the Anim Blueprints of the operator skins (Retarget Pose From Mesh node)
				"IKRig", "IKRigDeveloper" });
		}

		PublicIncludePaths.AddRange(new string[] {
			"StrikeForce",
			"StrikeForce/Audio",
			"StrikeForce/Settings",
			"StrikeForce/Variant_Horror",
			"StrikeForce/Variant_Horror/UI",
			"StrikeForce/Variant_Shooter",
			"StrikeForce/Variant_Shooter/AI",
			"StrikeForce/Variant_Shooter/Animation",
			"StrikeForce/Variant_Shooter/UI",
			"StrikeForce/Variant_Shooter/Weapons"
		});

		// Uncomment if you are using Slate UI
		// PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore" });

		// Uncomment if you are using online features
		// PrivateDependencyModuleNames.Add("OnlineSubsystem");

		// To include OnlineSubsystemSteam, add it to the plugins section in your uproject file with the Enabled attribute set to true
	}
}
