# UT4 macOS Apple Silicon Build Process

## Machine
- Apple M1 Max, 32GB RAM
- macOS 26.3, Xcode 26.2
- Storage: Internal APFS SSD (crucial — ExFAT is catastrophically slow for UBT)

## Prerequisites
- Homebrew ARM64 mono: `/opt/homebrew/opt/mono/bin/mono` (v6.14.1)
  - **Do NOT use bundled UE4 mono** — it's x86_64/Rosetta and 10x slower for file scanning
- Xcode CLI tools with `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer`
- Must use `env -i` to isolate from nix/direnv which overrides DEVELOPER_DIR
- **CRITICAL: `ulimit -n 65536`** — nix/direnv sets `ulimit -n unlimited`, which causes Mono's `close_my_fds()` to spin for ~7 minutes per subprocess trying to close 2^63 file descriptors. This makes the action graph phase take 15+ hours instead of <1 minute.

## Build Command

```bash
cd ~/workspace/UnrealEngine && ulimit -n 65536 && env -i \
  HOME="$HOME" \
  PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/opt/homebrew/opt/mono/bin" \
  DEVELOPER_DIR="/Applications/Xcode.app/Contents/Developer" \
  TMPDIR="$TMPDIR" \
  /opt/homebrew/opt/mono/bin/mono Engine/Binaries/DotNET/UnrealBuildTool.exe \
  UnrealTournamentEditor Mac Development \
  -Project="$HOME/workspace/UnrealEngine/UnrealTournament/UnrealTournament.uproject"
```

## Build Phases & Timings

### Phase 1: Makefile Creation
- **What:** UBT scans all Build.cs/Target.cs files, resolves module dependencies, discovers plugins
- **Duration:** ~1-2 minutes (APFS) / ~45+ minutes (ExFAT)
- **Output:** "Creating makefile for UnrealTournamentEditor (no existing makefile)"
- **Notes:** First run also compiles UE4Rules.dll and UE4ProgramRules.dll from Build.cs files

### Phase 2: UHT (UnrealHeaderTool) Compilation
- **What:** Compiles UHT from source (Core, CoreUObject, Json, Projects modules)
- **Duration:** ~118 minutes (~2 hours) via Rosetta x86_64
- **Actions:** 48 compile+link actions, 10 parallel
- **Output:** "Performing 48 actions (10 in parallel)" → "[48/48] UnrealBuildTool.exe UnrealHeaderTool.target"
- **Total executor time:** 7102.57 seconds
- **Notes:** UHT runs as x86_64 via Rosetta 2. Subsequent builds skip this if UHT is already built.

### Phase 3: UHT Header Parsing (Reflection Code Generation)
- **What:** UHT parses all game and engine headers, generates `*.generated.h` files
- **Duration:** ~657 seconds (~11 minutes)
- **Output:** "Reflection code generated for UnrealTournamentEditor in 657 seconds"
- **Notes:** This is where USTRUCT/UCLASS/UFUNCTION validation happens. Most 4.15→4.27 API fixes were needed to pass this phase.

### Phase 4: Action Graph Computation
- **What:** UBT scans all source files, computes include dependencies, determines which files need compilation
- **Duration:** <1 minute (with `ulimit -n 65536`) / 15+ hours (with unlimited fd limit — Mono bug) / never completes (ExFAT)
- **Output:** Writes updated intermediate Module.*.cpp files, then outputs "Performing N actions (M in parallel)"
- **Notes:** UBT spawns child mono processes for this phase, each running ~7-10 minutes at 100% CPU

### Phase 5: C++ Compilation + Linking
- **What:** Compiles all engine and game C++ source via clang (x86_64 via Rosetta), then links into dylibs
- **Duration:** ~30 minutes (1828 seconds) for 3361 actions, 10 parallel
- **Actions:** 3361 compile+link actions (engine + game + plugins)
- **Output:** "[N/total] Compile Module.*.cpp" and "[N/total] Link UE4Editor-*.dylib"
- **Notes:** Engine modules compile cleanly. UT4 game modules have 4.15→4.27 API errors that must be fixed iteratively.

## Total Build Time (Clean, from scratch, with ulimit fix)
- **Phase 1 (Makefile):** ~1-2 min
- **Phase 2 (UHT compile):** ~2 hours (skipped if UHT already built)
- **Phase 3 (UHT parse):** ~11 min (skipped if headers unchanged)
- **Phase 4 (Action graph):** <1 min (with `ulimit -n 65536`)
- **Phase 5 (C++ compile+link):** ~30 min
- **Total:** ~2.75 hours first build, ~30 min incremental
- **ExFAT:** Effectively infinite — Phase 4 alone takes 9+ hours without completing

## Filesystem Performance Impact

| Phase | APFS SSD | ExFAT External |
|-------|----------|----------------|
| Makefile creation | ~2 min | ~45 min |
| UHT compilation | ~2 hours | ~2 hours (CPU-bound) |
| UHT parsing | ~11 min | ~11 min (CPU-bound) |
| Action graph | <1 min (ulimit fix) | 9+ hours (never finished) |
| C++ compilation | TBD | TBD |

## Key Warnings (Safe to Ignore)
- `ld: warning: -ld_classic is deprecated` — harmless linker warning from Xcode 26
- `Couldn't find PLCrashReporter in folder 'lib-Xcode-26.2', using default 'lib-Xcode-12.4'` — uses older compatible lib
- `Referenced directory 'Private/Slate/Toasts' does not exist` — missing UT4 source directory, non-fatal

## API Fixes Required (4.15 → 4.27)

### UHT Phase Fixes (Must fix before Phase 3 passes)
1. Build.cs format: `(TargetInfo Target)` → `(ReadOnlyTargetRules Target) : base(Target)`
2. PCHUsage: added `PCHUsageMode.UseExplicitOrSharedPCHs`
3. Removed `MinFilesUsingPrecompiledHeader`
4. `UEBuildConfiguration.bBuildEditor` → `Target.Type == TargetType.Editor`
5. Removed namespace `UnrealBuildTool.Rules` wrappers
6. Added `BlueprintType` to ~25 USTRUCTs (UHT 4.27 strict validation)
7. Removed UFUNCTION from 11 overrides (parent already declares it)
8. `UCameraShake` → `UMatineeCameraShake` + new include
9. Removed `#if WITH_PROFILE` around UFUNCTION declarations
10. Removed `UMETA(Hidden)` from enum used as UFUNCTION default

### C++ Phase Fixes (Expected, will fix during Phase 5)
- `DetachRootComponentFromParent()` → `DetachFromActor(FDetachmentTransformRules(...))`
- `GetWorldFromContextObject()` → added `EGetWorldErrorMode` param
- `ESlateDrawEffect::Type` → `ESlateDrawEffect` (enum class)
- `FSlateDrawElement::MakeBox()` - removed clipping rect parameter
- `GetRelativeLayoutScale()` signature change
- NavigationSystem API changes
- `UBackgroundBlurWidget` → `UBackgroundBlur`
- `bTearOff` direct access (17 usages) — deprecated, should use `GetTearOff()`/`TearOff()`
- `FStringAssetReference` (39 usages) — deprecated, should be `FSoftObjectPath`
- `FStringClassReference` (42 usages) — deprecated, should be `FSoftClassPath`
- `UProperty` (16 usages) — deprecated, compat header exists
- Party API complete rewrite (stubs provided)

## Incremental Build Tips
- UHT and engine modules are cached after first build — only game code recompiles
- Delete `Intermediate/` directories to force full rebuild
- If UHT needs changes, delete `Engine/Binaries/Mac/UnrealHeaderTool*`
- Keep `._*` resource fork files cleaned on ExFAT: `find . -name "._*" -delete`
