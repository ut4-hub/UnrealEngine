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
		// UE 5.8 removed C++17: CppStandardVersion.Minimum = Cpp20
		// (5.6 had Minimum = Cpp17). Set the standard explicitly rather than
		// bumping DefaultBuildSettings, which would also escalate the V4-V7
		// warning levels to errors.
		CppStandard = CppStandardVersion.Cpp20;
		// UT4 changes engine-level settings (logging/checks in Shipping), so it
		// cannot share build products with UnrealGame under an Installed Build.
		BuildEnvironment = TargetBuildEnvironment.Unique;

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
			if (Target.Architectures.Contains(UnrealArch.Arm64))
			{
				bCompileCEF3 = false;
			}
		}
	}
}
