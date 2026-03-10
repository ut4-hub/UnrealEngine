// Copyright 1998-2016 Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;
using System.Collections.Generic;
using System.IO;

public class UnrealTournamentTarget : TargetRules
{
	public UnrealTournamentTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V2;

		ExtraModuleNames.AddRange(new string[] {
			"UnrealTournament",
			"UnrealTournamentFullScreenMovie"
		});

		bUseLoggingInShipping = true;
		bUseChecksInShipping = true;

		if (Target.Platform == UnrealTargetPlatform.Mac)
		{
			bOverrideBuildEnvironment = true;
			AdditionalCompilerArguments = "-Wno-error -Wno-bitwise-instead-of-logical -Wno-unused-but-set-variable -Wno-ordered-compare-function-pointers -Wno-deprecated-builtins";

			// CEF3 (Chromium Embedded Framework) has no ARM64 Mac binaries
			if (Target.Architecture == "arm64")
			{
				bCompileCEF3 = false;
			}
		}
	}
}
