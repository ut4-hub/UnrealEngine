// Copyright 1998-2015 Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;

public class PackageContent : ModuleRules
{
    public PackageContent(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "BlueprintGraph",
                "CoreUObject",
                "Engine",
                "InputCore",
                "DesktopPlatform",
                "Slate",
                "EditorStyle",
                "AssetTools",
                "UnrealTournament",
                "UnrealTournamentEditor",
                "TargetPlatform",
                "ClassViewer"
            }
        );

        PrivateDependencyModuleNames.AddRange(
            new string[]
            {
                "OnlineSubSystem",
                "SlateCore",
                "UnrealEd",
            }
        );

        PrivateIncludePathModuleNames.AddRange(
            new string[] {
                "LevelEditor"
            }
        );

        DynamicallyLoadedModuleNames.AddRange(
            new string[]
            {
                "ImageWrapper",
                "LevelEditor",
                "MainFrame"
            }
        );
    }
}
