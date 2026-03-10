// Copyright 1998-2016 Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;
using System.Collections.Generic;
using System.IO;

public class UnrealTournamentServerTarget : TargetRules
{
	public UnrealTournamentServerTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Server;
		DefaultBuildSettings = BuildSettingsVersion.V2;

		ExtraModuleNames.AddRange(new string[] {
			"UnrealTournament"
		});

		bUseLoggingInShipping = true;
		bUseChecksInShipping = true;
	}
}
