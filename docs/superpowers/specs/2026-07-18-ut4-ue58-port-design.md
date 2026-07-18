# UT4 → UE 5.8: Build Infrastructure and C++ Port

**Date:** 2026-07-18
**Status:** Design — approved for planning
**Scope:** P0 (build infrastructure) + P1 (UT4 C++ port to UE 5.8), specified together

> **Engine target changed 5.6 → 5.8 on 2026-07-18.** The original choice of 5.6 was
> argued on stability and "community porting knowledge" — the latter was unfounded, since
> §2.2 establishes there is no prior art for a UT4→UE5 port at all. The decision was
> revisited and 5.8 chosen, pinned to tag **`5.8.0-release`** (commit `7deeb413`).
>
> All findings below were re-verified against 5.8.0 source. The re-target cost is
> **+3–5 days** (movement-base migration, §2.6a) **plus unbounded C++20 conformance work**
> (§2.6b). Everything else carried over unchanged. Both are documented rather than
> discovered later.
>
> The UE **5.6** tree is retained on nixtop as a comparison baseline — the same role the
> upstream 4.15 checkout plays (§2.7).

---

## 1. Problem

Unreal Tournament 4 is a 4.15-era game. This repo contains a partial 4.15 → 4.27
port plus a large set of engine patches. The goal is to run UT4 on a current
engine (UE 5.8), build it reproducibly on the `nixtop` Linux box, and reduce the
number of ports the deployed stack requires.

**Platform targets:** amd64 Linux first, then arm64, then Windows and macOS. Earlier
drafts listed Linux-only as a non-goal; that is now a sequencing statement, not an
exclusion — which is why the `UnrealArch.Arm64` guard and the Mac compiler block are
fixed rather than deleted.

That goal decomposes into five sub-projects. **This spec covers P0 and P1 only.**

| # | Sub-project | Status |
|---|---|---|
| **P0** | Reproducible, fast UE 5.6 builds on nixtop | **this spec** |
| **P1** | UT4 C++ port 4.27 → 5.6 | **this spec** |
| P2 | Content pipeline (asset recovery) | unsolved; separate spec |
| P3 | Client online layer (replaces `GithubStubs`) | separate spec |
| P4 | Master server modernization (443-only, Cloudflare) | separate spec |
| P5 | Hub/dedicated server deployment | separate spec |

---

## 2. Verified findings

These were established by direct testing on 2026-07-18. They are the load-bearing
facts behind the design; do not re-derive or relitigate them.

### 2.1 Uncooked content is permanently unavailable

- `EpicGames/UnrealTournament` (`clean-master`, UE 4.15) ships **no Content directory**.
  Content came from `UnrealTournament/Build/Commit.gitdeps.xml` — 7,308 packs / 60,945 files.
- Every UT content pack on `cdn.unrealengine.com/dependencies` returns **403 AccessDenied**
  (6 packs tested across different `RemotePath`s, both http and https). A 4.27 **engine**
  pack from the same host returns **200**, so the CDN is alive — Epic pulled UT's content
  specifically.
- archive.org holds only **cooked** builds: `unreal-tournament-4-pre-alpha` (Linux),
  `UT-4-2014` (Windows, 17.8 GB pak), `ut-4-windows-build.-7z` (Windows + Mac + Linux).
  **No editor build exists** — an editor build is what would have carried uncooked content.

**Epic's shipped-builds S3 bucket is still live** — `s3.amazonaws.com/unrealtournament/ShippedBuilds/++UT+Release-Next-CL-3525360/`
serves `UnrealTournament-Client-XAN-3525360-Linux.zip` (HTTP 200, `Last-Modified: 2017-07-11`)
and `...-Server-XAN-3525360-Linux.zip`. This is a better source than archive.org for
`ut4-install`'s outstanding hash-pinning task. Bucket listing is `AccessDenied`, and probes for
every plausible `-Editor-` artifact name returned 403 — so no editor build is reachable there.

**Local cooked content:** `/Applications/Unreal Tournament 4.15` on the Mac — 26 GB, **112 paks**
(base game plus downloaded community content), main pak `UnrealTournament-MacNoEditor.pak`,
**0 `.uasset`, 0 `.umap`, no editor binary**. Useful as the P2 extraction source since it is local
and more complete than the Linux build (which is reported to be missing some shaders).

**Consequence:** cooking is one-way. There is no path from cooked paks back to `.uasset`.
Any plan step of the form "recook the 4.15 sources in 5.6" is invalid. Subagents, docs, and
migration guides suggest it reflexively — reject it on sight.

### 2.2 No prior art

`r0b3rtf1sh3r/Unreal_Tournament_2025` ("Fork of UT for rebuilding in ue5.4") is a plain
fork of `JimmieKJ/unrealTournament` with **zero work done**: `pushed_at` is 2016-12-26,
one branch at the original commit, Epic's original README describing UE 4.12 and VS2015,
0 stars, 0 forks. Every real community effort (UT4UU, UTCC, `ut4-install`) wraps or patches
the shipped 4.15 binaries instead. **We are first, without a map.**

### 2.3 The 4.27 branch is a bring-up harness, not a working port

`UnrealTournament/Config/DefaultEngine.ini` was rewritten to stock engine classes —
`GameEngine`, `GameInstance`, `GameModeBase`, `/Engine/Maps/Entry` — replacing
`UTGameEngine`, `UTGameInstance`, `UTDMGameMode`, `UT-Entry`. Combined with the added
`EmptyProject/`, commits `aa7a31e9c0e` and `de298d5cb3d` boot the 4.27 engine against
4.15 paks; they do not run UT4. Additionally:

- **Party/Online was stubbed, not ported** (`GithubStubs` + three engine-side `Party*.h`
  header-only stubs).
- `UnrealTournamentServer/` is a **dead module** — only a `Build.cs`, referencing a
  nonexistent `UnrealTournamentGame` module and a Paragon include path. Delete it.

### 2.4 Codebase size

1,011 files / **266,757 lines** C++; **255,727** excluding vendored sqlite.
The `UnrealTournament` module is 99% of it (252,335 lines). The other six live modules
total ~3,400 lines.

| Module | Type | Files | Lines |
|---|---|---|---|
| UnrealTournament | Runtime | 971 | 263,365 |
| BlueprintContext | Runtime | 14 | 1,726 |
| UnrealTournamentEditor | Editor | 11 | 875 |
| BlueprintContextEditor | Editor | 5 | 367 |
| GithubStubs | Runtime | 6 | 168 |
| UnrealTournamentFullScreenMovie | Runtime (PreLoadingScreen) | 2 | 152 |
| UTReplayStreamer | Runtime (dynamic) | 2 | 104 |
| UnrealTournamentServer | — | **0** | **0** |

`Private/Slate/` alone is 180 files / 48,202 lines (19% of the module).

### 2.5 The engine delta is ~35 files, mostly disposable

| Category | Files | Disposition |
|---|---|---|
| **(a)** `private:` → `public:` rollbacks so unported game code compiles | 9 | **Delete.** 5.6 has accessors; fix ~100 call sites instead. Target: 0 engine files. |
| **(b)** macOS 26 / Apple Silicon fixes | ~6 | **Evaluate individually.** Keep Metal cryptex toolchain discovery if still needed. **Reject** the `GetReturnCode`-always-true and `LoadModuleChecked`-dummy-module changes — both mask failures. |
| **(c)** 4.15 cooked-content hacks | ~20 | **Delete all.** Includes version-505 spoofing, **EDL disabled engine-wide**, **GPU Scene disabled**, ~25 assertions downgraded, silenced serial-size-mismatch fatals. |

Category (c) also introduced real defects — a non-thread-safe `static TSet<FString>` in a
hot serialize path, and an `AssetDataTagMap::Find()` returning a pointer invalidated by the
next call on the same object.

**Category (c) cannot survive to 5.6 regardless of preference**: it disables the
Event-Driven Loader, and IoStore/Zen is the only supported loading path in 5.6.

### 2.6 UE API status for UT4's dependencies

**Verified against `EpicGames/UnrealEngine` source directly, not from documentation.**
An earlier doc-derived version of this section overstated several risks; those are corrected here.
The table was first built against 5.6, then **re-verified against 5.8.0 (`7deeb413`)** — every
row below still holds in 5.8 unless noted. Deltas found only in 5.8 are in §2.6a–c.

| Dependency | 4.27 path | Status (5.6, re-confirmed 5.8) |
|---|---|---|
| `OnlineFramework` (Party, Lobby, Qos) | `Engine/Plugins/Online/OnlineFramework/` | **PRESENT** — also Hotfix, LoginFlow, PatchCheck, PlayTimeLimit, Rejoin |
| OSSv1 (`IOnlineSubsystem`) | — | **PRESENT**, not deprecated. OSSv2 is Beta and coexists |
| `Navmesh` | `Engine/Source/Runtime/Navmesh` | **PRESENT**, same path |
| `HTTPServer` | `Runtime/Online/HTTPServer/HttpServer.Build.cs` | **PRESENT**, byte-identical path and casing |
| `GameplayCameras` | `Engine/Plugins/Cameras/GameplayCameras/` | **PRESENT**, same path |
| `WebBrowser` | `Engine/Source/Runtime/WebBrowser` | **PRESENT**; `WebBrowserWidget` plugin also present |
| `MoviePlayer` | `Engine/Source/Runtime/MoviePlayer` | **PRESENT**; `PreLoadScreen` also present |
| `SQLiteCore` | — | **PRESENT** (`Plugins/Runtime/Database/SQLiteCore`) |
| Cascade **runtime** | `Runtime/Engine/Classes/Particles` | **PRESENT** (42 entries) |
| Cascade **editor** | `Engine/Source/Editor/Cascade` | **PRESENT — moved** to `Engine/Plugins/FX/Cascade` (`"Type": "Editor"`, `"EnabledByDefault": true`). Particle assets load, render, and remain editable. |
| `UMatineeCameraShake` | present in 4.27 | **REMOVED** tree-wide. UT4 has 2 sites — introduced *by the 4.27 port* (`UCameraShake` → `UMatineeCameraShake`). Also `ClientPlayCameraShake` is gone from `PlayerController.h`. Replacement lives in the `EngineCameras` plugin (`ULegacyCameraShake`). |
| `AActor::Role` | public in 4.27 | **`private:` in 5.6** (`Actor.h:811` precedes `:814`). ~255 bare sites in UT4 → `GetLocalRole()`/`SetRole()`. |
| Matinee | — | **REMOVED** (5.0) |
| PhysX | — | **REMOVED**; Chaos only, `FPhysicsActorHandle` → `FSingleParticlePhysicsProxy*` |

**Open question 1 is resolved:** `OnlineFramework` ships in public 5.6 **and 5.8** — all 8 modules
at the same path, Party/Lobby public headers effectively identical between versions.

**But two corrections to how that was scoped, both found during 5.8 re-verification:**

- **The "84 files Party / 82 Lobby" figure was word-frequency, not coupling.** Real hard
  dependency is **6 files on Party, 6 on Qos, and 0 on Lobby** — UT4's `Lobby` hits are almost
  entirely its own `AUTLobbyGameState` / `AUTLobbyMatchInfo` / `AUTLobbyPlayerState` classes.
  The scope risk this finding "retired" was smaller than believed in *both* directions.
- **Party is a rewrite, not a port — and always was.** UT4 subclasses `UPartyGameState` and
  `UPartyMemberState`, which are absent from **5.6 and 5.8 alike**; Epic replaced them with
  `USocialParty`/`USocialManager` around 4.20. This is not a 5.8 delta, but the earlier claim
  that Party is "ported, not deleted" was wrong for either engine version. Per §4.2 Phase 5 the
  goal here is *compiling*, so the header-only stubs stay — the real replacement is P3's job.

**Two false alarms, recorded so they don't come back.** Both were "absent from the 5.6 tree,
therefore removed" inferences, and both were wrong:

- **Cascade's editor was not removed** — it moved from `Engine/Source/Editor/Cascade` to
  `Engine/Plugins/FX/Cascade`. Checking one path and concluding removal is exactly the error
  this document warns about elsewhere; it happened here too.
- **`FComponentBasedPosition` is UT4's own struct**, declared at `UTPathNode.h:49` and present
  identically in the 4.15 baseline. Epic wrote it in 2015 *because* the engine's `FBasedPosition`
  only works with `RootComponent`. It reads as "deleted from 5.6" because it was never an engine
  type. **All 70 sites stay as-is; port impact zero.** This was briefly mis-scoped as the
  project's highest risk.

Related: `AAIController::GetFocalPoint` was **already non-virtual in 4.27** (`AIController.h:286`),
so UT4's `virtual FVector GetFocalPoint()` has always been name-hiding rather than an override.
No change needed.

Corrections worth stating explicitly, because they were wrong in the first draft and shrink the
estimate: `HTTPServer` is **not** a porting issue at all — path and build-file casing are identical
in 4.27 and 5.6, so what works today keeps working. `GameplayCameras`, `Navmesh`, `WebBrowser`, and
`MoviePlayer` all live at the **same paths** in both versions; they were not moved. Internals may
still differ, but "the module relocated" is not a cost we need to plan for.

A third correction, found during the 5.8 re-verification: **`UMatineeCameraShake` does not exist
in 5.6 either.** `MatineeCameraShake.h` survives in both trees as a 10-line
`UE_DEPRECATED_HEADER(5.5, ...)` shim that just includes `LegacyCameraShake.h` — so UT4's
`#include` resolves but the *type* does not. The 4.27 port introduced these 2 sites
(`UTProj_FlakShardMain.h:5,37`, `.cpp:33`) when it rewrote `UCameraShake`. Replacement is
**`ULegacyCameraShake`** (`Engine/Plugins/Cameras/EngineCameras/.../LegacyCameraShake.h`), and
`ClientPlayCameraShake` → `ClientStartCameraShake` (`PlayerController.h:1087`).

### 2.6a 5.8 delta: `FMovementBaseInterfaceData` — +3–5 days, and it fails **silently**

UE 5.8 replaced `UPrimitiveComponent*` movement bases with a `FMovementBaseInterfaceData`
struct throughout `Character.h` and `CharacterMovementComponent.h` (new include:
`Interfaces/MovementBaseInterface.h`). **52 call sites across 14 UT4 files.**

**This is the most dangerous finding in the document, because it compiles.** Every
movement-base function gained a deprecated `UPrimitiveComponent*` forwarder alongside the new
primary — and the forwarders remain `virtual`. UT4's overrides therefore build with nothing
worse than a deprecation warning, while the engine calls the struct overload instead:

- **`AUTCharacter::SetBase` (`UTCharacter.h:278`, `.cpp:226`) will never fire.**
  `ACharacter::SetBase(UPrimitiveComponent*)` (`Character.cpp:1146`) is now a 4-line forwarder
  into the struct overload at `:1152`; every internal engine call site
  (`CharacterMovementComponent.cpp` lines 1471, 2457, 2472, 2547, 2707, 5470, 5476, 11371,
  13285) targets the struct version. UT4's base-change notification dies → **lifts and
  elevators break with no error**.
- **Client corrections silently stop arriving.** `ClientAdjustPosition_Implementation(...
  UPrimitiveComponent* ...)` (`CharacterMovementComponent.cpp:11223`) is likewise a forwarder;
  the real correction path (`ClientHandleMoveResponse`, `:11019`) calls the struct overload.
  UT4's override at `UTCharMovementReplication.cpp:104` quietly stops receiving corrections —
  a **networking-correctness failure invisible to the build**.

Affected files: `UTCharMovementReplication.cpp`, `UTCharacterMovement.cpp/.h`,
`UTCharacter.cpp/.h`, `UTBot.cpp`, `UTLift.cpp`, `UTReachSpec_Lift.h`, `UTFlag.cpp`,
`UTFlagRunGame.cpp`, `UTPlayerCameraManager.cpp`, `UTRecastNavMesh.cpp`,
`UTWeap_Translocator.cpp`, `UTWeap_RocketLauncher.cpp`.

**Planning consequence:** a 5.8 port can reach "builds clean, launches, plays" with lifts and
movement correction broken. These are **must-fix before first playtest**, not warnings to be
triaged later, and G6 verification must include multiplayer testing on a lift-bearing map.

What did *not* change in movement: `FSavedMove_Character`'s 14 virtuals are identical and still
derive from `FSavedMove_Character_FixLayout`; the legacy compressed-flags path
(`UpdateFromCompressedFlags` `:2462`, `GetCompressedFlags` `:3117`) is **not** deprecated;
`DEPRECATED_CHARACTER_MOVEMENT_RPC` still macro-gates the 14 legacy RPCs;
`FNetworkPredictionData_Client_Character` is additive only. The `ClientAdjustPosition`
9th-parameter break (`TOptional<FRotator> OptionalRotation`) exists in both 5.6 and 5.8.

### 2.6b 5.8 delta: C++17 is removed — one config line, unbounded conformance tail

Verified by direct diff of `UnrealBuildTool/System/CppCompileEnvironment.cs`:

| | 5.6 | 5.8 |
|---|---|---|
| `CppStandardVersion.Minimum` | `Cpp17` | **`Cpp20`** |

Enforcement is a hard error (`UEBuildModuleCPP.cs:379`), and the default resolver is identical
in both versions — `DefaultBuildSettings < V4 ? Cpp17 : Default`. **UT4 is on V2, so it resolves
to `Cpp17` and every module fails immediately.**

Fix applied: `CppStandard = CppStandardVersion.Cpp20` set explicitly in all three `.Target.cs`
files while **keeping `DefaultBuildSettings = V2`**. Bumping V2 instead would also escalate the
V4–V7 warning levels to errors (5.8 added V6 and V7; `Latest = V7`), and would enable
`UE_VALIDATE_FORMAT_STRINGS`, which is gated at `>= V5` and would turn UT4's **978 `UE_LOG`
sites** into static_assert candidates. That gate did **not** move down in 5.8 — V2 remains safe.

The unbounded part is pushing 1,011 files of 2017-era C++ through a C++20 front end they have
never seen: ambiguous `operator==` from rewritten comparison candidates, `u8` literal type
changes, stricter two-phase template lookup. **This cannot be sized by inspection** — it is
the one open variable in the 5.8 re-target, and Phase 0's error census is what closes it.

### 2.6c 5.8-only removals: ~20 hard-error sites

Found by intersecting "deprecated in 5.6" ∩ "used by UT4" ∩ "absent from 5.8". All fail loudly
at compile time — no silent failures in this group.

| Removed API | UT4 sites | 5.8 replacement |
|---|---|---|
| `ANY_PACKAGE` | 3 | Real Outer or `FTopLevelAssetPath`. `#define` gone from `ObjectMacros.h`, all `bAnyPackage` `StaticFindObject*` overloads deleted. Sites: `UTAudioSettings.cpp:15`, `UnrealTournament.cpp:526`, `UTGameMode.cpp:1156` |
| `APawn::GetPawnPhysicsVolume()` | 10 | `GetPhysicsVolume()` — **a virtual override** at `UTCharacter.h:953` |
| `AActor::MarkComponentsAsPendingKill()` | 2 | `MarkComponentsAsGarbage(bool bModify=true)` — **a virtual override** at `UTWeaponAttachment.h:179` |
| `GConfig->GetSectionPrivate(...)` | 1 | `GetSection(Section, Force, Filename)` — returns `const FConfigSection*`, drops the `Const` param |
| `FAudioDevice::GetSoundClassPropertyMap()` | 1 | No direct replacement; `SoundClasses` is now private. Use `GetSoundClassCurrentProperties()` — needs restructuring |
| `GTrue` / `GFalse` | 3 | `FCoreTexts::Get().True` / `.False` |
| `FTextStringHelper::ReadFromString` | 2 | `ReadFromBuffer` |
| `FTexture2DRHIRef` | 1 | `FTextureRHIRef` (`UTCheatManager.cpp:771`) |

Two of these are `override`s of virtuals that no longer exist, so they fail unambiguously
rather than hiding — the opposite of the §2.6a movement-base problem.

Also changed but harmless: `FCollisionObjectQueryParams::ObjectTypesToQuery` widened to 64-bit
with the `int32` field kept as `UE_DEPRECATED(5.8)`; UT4's 3 uses pass an `ECollisionChannel`
to the constructor and are unaffected. Not new, but confirmed absent in both trees: `FTicker`
(4 UT4 sites) → `FTSTicker`.

### 2.6d 5.8-only: the include-order floor rose three releases

`EngineIncludeOrderVersion.Oldest` moved **`Unreal5_3` → `Unreal5_6`**:

```csharp
Latest = Unreal5_8,
Oldest = Unreal5_6,
```

`Unreal5_1`…`Unreal5_5` are all `[Obsolete("...is unsupported.")]`, and `GetDeprecationDefine`
now **throws** below the floor. Only the `UE_ENABLE_INCLUDE_ORDER_DEPRECATED_IN_5_6/_5_7/_5_8`
guards remain.

**This reverses the advice in §4.2 Phase 2.** Leaving `IncludeOrderVersion` unset no longer
buys maximum compatibility — UT4's three 4.27-era targets land on `Oldest` = `Unreal5_6` and
must absorb all 5.3→5.6 include fallout unconditionally. Set it explicitly to
`EngineIncludeOrderVersion.Unreal5_6` so the constraint is documented rather than implicit, and
budget revisiting it at 5.9, when `Unreal5_6` is itself scheduled to become unsupported.

Note also: `TargetRules.cs` moved to `Configuration/Rules/TargetRules.cs` in 5.8. Any patch
script keyed on the old path silently no-ops.
- `FCollisionObjectQueryParams::ObjectTypesToQuery` widened to 64-bit with the `int32` field
  kept as `UE_DEPRECATED(5.8)`. UT4's 3 uses pass an `ECollisionChannel` to the constructor —
  unaffected.
- Not new, but confirmed still absent in both trees: `FTicker` (4 UT4 sites,
  `DataProvider.h`, `UTTextBlock.cpp`) → `FTSTicker`.

### 2.7 The 4.15 → 4.27 game-source diff is now recoverable — and it is small

The 4.27 port was imported as a single commit with no baseline, so its changes were invisible.
A sparse checkout of upstream `EpicGames/UnrealTournament` (`clean-master`, 4.15) makes them
diffable. Results:

- **739 of 1,011 files differ** — real differences, not line-ending noise (both trees are LF;
  verified with `--strip-trailing-cr`).
- But the diff is only **17,063 lines: 2,144 added / 2,018 removed** — roughly **1.6% of the
  255,700-line codebase**.
- It is overwhelmingly **mechanical**: IWYU include-path modernization
  (`UnrealNetwork.h` → `Net/UnrealNetwork.h` ×51, `UserWidget.h` → `Blueprint/UserWidget.h` ×12,
  `SNumericEntryBox.h` → `Widgets/Input/SNumericEntryBox.h` ×11, `CoreMinimal.h` added ×27),
  plus `USTRUCT()` → `USTRUCT(BlueprintType)` ×26 for 4.27 UHT strictness.

**Do NOT extrapolate this to a schedule.** An earlier draft of this section argued the 4.27→5.6
port "may be similarly shaped." That is a category error, and it is the most dangerous sentence
this document has contained:

- §2.3 establishes that the 4.27 branch **does not run UT4**. It boots a stock engine with the UT
  classes removed from config.
- So the 17,063-line diff measures the cost of getting UT4 code to **compile** across a minor
  version step *within UE4*. The runtime half of that port's cost was never paid, so it never
  appeared in the diff.
- The 4.27→5.6 step crosses the UE5 boundary: LWC, Chaos, Matinee removal, IoStore, and five
  releases of deprecation deletions. Nothing in the 4.15→4.27 diff bounds any of that.

The diff's real value is diagnostic, not predictive: keep the upstream checkout available
throughout P1 as the only way to distinguish "UT4 always did this" from "the 4.27 port did this."
§4.2's ordering is built to generate **runtime signal early** precisely because this analogy
cannot be trusted.

### 2.8 Content is referenced from C++ by hardcoded path — and those assets are gone

Verified by grep on 2026-07-18. This is the gap between "the code compiles" and "a match runs":

- **140 `ConstructorHelpers` sites across 52 files**; **234 hardcoded `"/Game/..."` string literals**.
- The playable pawn is a **Blueprint**: `UTGameMode.cpp:86` sets
  `PlayerPawnObject = FStringAssetReference("/Game/RestrictedAssets/Blueprints/DefaultCharacter.DefaultCharacter_C")`.
- `UTCharacter.cpp:72` resolves `CharacterData` via
  `ConstructorHelpers::FObjectFinder<UClass>("Class'/Game/RestrictedAssets/Character/Malcom_New/Malcolm_New.Malcolm_New_C'")`.

Both are cooked-only Blueprint assets and are **permanently unavailable** (§2.1). With
`CharacterData` null, `CharacterData.GetDefaultObject()->JumpSound` (`UTCharacter.cpp:3895`)
is a **null dereference on the first jump** — and the same pattern recurs on death, pain, and
swim. These fail at *runtime*, not compile time.

Consequence: G6 is not "author three placeholder assets." It is an audit of ~52 files plus
authoring Blueprint stand-ins for every content class the C++ demands. All the base classes are
C++, so the stand-ins are authorable — this is bounded work, not a trap — but it must be scoped
explicitly. **Do the audit grep in Phase 1**, not Phase 8.

### 2.9 Slate is compiled out of the server target

**87 of 89** `.cpp` files under `Private/Slate/` are wrapped in `#if !UE_SERVER`. The dedicated
server target therefore skips almost the entire 48,202-line Slate body. This is the single most
useful scheduling fact in this document — see §4.2's ordering.

### 2.10 Build host: nixtop

`192.168.72.19`, hostname `nixtop`, SSH as `lucaspick` (key auth; `lucas` is rejected).
Same machine as the `nixtop` ssh alias at `.110`.

- NixOS 25.11, Docker 28.4.0 with a buildx builder, `cloudflared`/`kubectl`/`talosctl` installed.
- **Ryzen 7 6800U** — mobile, 15–28 W, 8C/16T, 30 GB RAM, **no swap**, integrated Radeon only.
- Disk 1.8 TB, was **100% full**. Reclaimable: Docker held 422 GB of images with 421.9 GB (99%)
  unused across 2,018 images; `/nix/store` 803 GB; `~/old-computer` 101 GB; `~/vms` 68 GB.
- Ports 80/443 are held by an `nginx:1.15-alpine` container proxying Vaultwarden.

**Unreal does not build cleanly on NixOS.** UE's build scripts assume hardcoded `/usr/bin`
paths; NixOS is non-FHS. The community pattern is `buildFHSUserEnv`/`steam-run`, and the most
detailed public writeup abandons that approach and switches to a Docker image.

---

## 3. Goals and non-goals

### Goals

- **G1.** A reproducible, containerized UE 5.6 + UT4 build on nixtop, invocable by one command.
- **G2.** Incremental rebuilds fast enough for iteration on an 8C/16T mobile CPU.
- **G3.** UT4's C++ modules compile and link against a **clean, unpatched** UE 5.6 tree.
- **G4.** Engine delta of **0–2 files**, down from ~35. Every remaining patch justified in writing.
- **G5.** The UE 5.6 editor launches with UT4 game modules loaded and `DefaultEngine.ini`
  restored to the real UT classes.

- **G6.** A **playable local match** — `UTDMGameMode` with bots, on placeholder content.
- **G7.** The **dedicated server target** (`UnrealTournamentServer.Target.cs`) builds and hosts
  a local match in sync with the client.

### Non-goals

- **UT4's original look and feel.** Content is unavailable (§2.1), so G6 runs on gray-box
  geometry, engine-default meshes, and the UE5 mannequin standing in for `UTCharacter`. The
  *code* is validated; the *game* looks nothing like UT4 until P2.
- Content recovery (P2), the online layer (P3), master server (P4), deployment (P5).
- Windows and macOS builds. **Linux only** for this phase.
- Preserving any category (c) engine patch.

### Explicit completion definition

P0+P1 is done when, on nixtop, a single command produces UE 5.6 client and dedicated-server
binaries with UT4's modules linked in, from an engine tree diverging from upstream `5.6` by at
most two files, repeatable from a clean checkout — **and a local deathmatch against bots is
playable on a placeholder map.**

Playable means: the match starts, a player pawn spawns and moves under `UTCharacterMovement`
(including dodge), bots navigate and engage, at least one weapon fires and applies damage,
the HUD renders, and the match reaches its end condition. Placeholder art throughout is expected.

**Why this bar, not "the editor launches":** UT4's gameplay is C++, so a local match needs *any*
content, not *UT4's* content. Reaching this bar exercises the exact subsystems carrying the most
port risk — `UTCharacterMovement` net prediction, `UTRecastNavMesh` bot navigation, Chaos-backed
damage and ragdolls — none of which a clean startup log would touch. It is the cheapest available
test that would actually catch a broken port.

### Note on naming

Two distinct things share the name `UnrealTournamentServer`:

- **The module** (`Source/UnrealTournamentServer/`) — zero source files, only a `Build.cs`
  referencing a nonexistent `UnrealTournamentGame` module and a Paragon include path. Not in
  the `.uproject`. **Delete this.**
- **The target** (`Source/UnrealTournamentServer.Target.cs`) — the real dedicated-server target,
  which builds the `UnrealTournament` module. **Keep and port this** (G7).

---

## 4. Architecture

### 4.1 P0 — containerized build

> **Updated 2026-07-18: the engine is no longer built from source.** Epic's prebuilt
> `Linux_Unreal_Engine_5.8.0.zip` (39,811,310,408 bytes) ships **both** binaries and source —
> 296,565 entries: 18,895 engine C++ source files, 9,301 Linux binaries, 492 UnrealBuildTool
> entries, 61,402 content files. That removes the objection to an Installed Build (loss of
> engine-source modification and debugging) *and* the ~2.5h stock build. A source build remains
> the fallback if the prebuilt cannot compile game modules.
>
> The container work below is still required — it is what runs UBT and compiles the game
> modules. `Setup.sh`/GitDependencies is confirmed unable to exec on NixOS directly but runs
> correctly inside the container (112,644 files, ~26 GB, verified `Setup successful`).

**Decision: build in a Docker container, not a Nix FHS environment.**

Rationale: it sidesteps the non-FHS problem entirely rather than fighting it; nixtop already
runs Docker with a buildx builder; the one detailed public attempt at the Nix-native route
failed and fell back to Docker; and a container image is a far better artifact to hand to CI
later than a `buildFHSUserEnv` that works on exactly one machine.

Four components, each independently testable:

1. **Toolchain image** — Ubuntu base + Epic's bundled clang cross-toolchain, dotnet, mono,
   and UE's Linux prerequisites. Pinned by digest. Rebuilt rarely.
2. **Source volume** — the engine + game tree bind-mounted from the host, *not* baked into
   the image. The tree is >100 GB built; baking it would be unusable.
3. **Build cache volume** — DDC and intermediates on a named volume that survives container
   restarts. This is what makes G2 achievable.
4. **Entrypoint script** — wraps `Setup.sh`, `GenerateProjectFiles.sh`, and the UBT
   invocation, with the target/configuration as arguments.

**Build efficiency (G2)** — a mobile 8C/16T part with no swap is the binding constraint.
Measures, in expected order of payoff:

- **Shared DDC on the cache volume** — the single largest win for repeat builds.
- **Unity builds enabled** with a tuned blob size; UT4's 971-file module is the main cost.
- **Explicit `IncludeOrderVersion`** in all three targets. Absent, UE 5.2+ defaults to legacy
  include ordering, which is both slower and semantically wrong for a 5.6 port.
- **Editor-only, Development-only** builds during the port. No Shipping, no client/server
  targets, no other platforms, until the code compiles.
- **Link-time memory ceiling.** 30 GB with no swap will OOM under a parallel link of a
  monolithic UT4 module. Cap linker parallelism explicitly rather than discovering this
  as a mysterious build failure.
- **Delete `UnrealTournamentServer/`** (§2.3) — removes a target from every build matrix.

**Prerequisite:** disk. `docker system prune -a` (images + build cache, **never** `--volumes`,
which would destroy Vaultwarden data) recovers ~422 GB, which is sufficient. `nix-collect-garbage -d`
is available if more is needed.

### 4.2 P1 — port strategy

**Strategy: rebase onto a clean 5.6 tree; do not carry the 4.27 patches forward.**

The current tree's value is the *game source* and the knowledge of what broke. Its engine
delta is ~90% cooked-content hacks (§2.5) that are invalid on 5.6. Attempting to merge
`ut4-mac-port-427` onto 5.6 would drag all of it along and bury the real work in conflicts.

Instead: check out clean `5.6`, copy `UnrealTournament/Source` in, and port forward against
a pristine engine. The 4.27 branch stays as a reference for *why* things were changed.

**Phase ordering.** Two principles override "easiest first":

- **Resolve schedule-resizing unknowns in week 1**, not month 4. A finding that changes P1's
  size is worth more early, even if the work is harder.
- **Generate runtime signal as early as possible.** §2.7 explains why compile-only gates give
  false confidence here. The server target is the lever: per §2.9, **87 of 89 Slate files are
  `#if !UE_SERVER`**, so `UnrealTournamentServer.Target.cs` can reach first full link while
  skipping ~48,000 lines of Slate. **Build the server target first.** It yields a runnable
  headless match loop potentially months before the client links.

0. **Week-one spikes.** Before committing to the schedule. All four are days, not weeks:
   - **Error census.** Point UBT at the module against stock 5.6, capture every error,
     categorize. Replaces estimation-by-analogy with data. (~1 day.)
   - **`UTRecastNavMesh` spike.** The one unknown that can resize P1 — see Phase 5.
   - **Content-reference audit.** Grep the 140 `ConstructorHelpers` / 234 `/Game/` literals
     (§2.8) and classify what G6 actually requires. It is a grep; do it now.
   - **Editor-on-nixtop smoke test.** Can UE 5.6's editor *run* on a Radeon 680M iGPU with
     30 GB and no swap, through first-launch shader compilation? Phase 8 needs interactive
     editor sessions plus concurrent editor/client/server. Answer this before depending on it.
   - **Behavioral baseline.** The shipped 4.15 build in `/Applications/Unreal Tournament 4.15`
     *runs*. Record dodge/wall-dodge timings and velocities from it now, as the golden
     reference for validating the ported movement code.
1. **Foundations.** Clean 5.6 checkout; container builds stock engine; disk and toolchain
   verified. Keep the upstream 4.15 sparse checkout for baseline diffing (§2.7).
2. **Build plumbing — DONE 2026-07-18** (commit `ccd423b` in the game repo):
   - `CppStandard = CppStandardVersion.Cpp20` in all three targets (§2.6b — mandatory in 5.8).
   - `Target.Architecture == "arm64"` → `UnrealArch.Arm64` (typed value in UE5, not a string).
     Kept rather than deleted, since arm64 is a real platform target.
   - Deleted the dead `UnrealTournamentServer/` **module** — one `Build.cs`, no sources,
     references a nonexistent `UnrealTournamentGame` module and a Paragon include path, absent
     from the `.uproject`. The dedicated-server **target** is kept and ported.
   - **Kept `DefaultBuildSettings = BuildSettingsVersion.V2`.** Bumping it — the reflexive
     UE5-port move — enables format-string validation (gated `>= V5`) and turns **978 `UE_LOG`
     sites** into static_assert candidates, and in 5.8 also escalates the V6/V7 warning levels
     to errors.
   - The Mac compiler block is **fixed, not dropped** — macOS is a target (§1).
   - `HTTPServer` needs no change, and the "`PreLoadingScreen` → `PreLoadScreen`" rename is a
     non-issue: `PreLoadingScreen` is a *LoadingPhase* enum value, still present in 5.8
     (`ModuleDescriptor.h:41`), and UT4 never references the `PreLoadScreen` *module*.
   - **TODO — set `IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_6` explicitly.**
     An earlier draft said to leave it unset for maximum compatibility; §2.6d shows that is
     wrong in 5.8, where `Oldest` rose to `Unreal5_6` and anything lower now throws. Unset
     lands on `Oldest` anyway, so making it explicit costs nothing and documents the constraint.
     Not yet applied — pending the Phase 0 census, which will size the 5.3→5.6 include fallout
     this forces us to absorb.
3. **Mechanical migrations.** Codebase-wide, scriptable, low-judgement:
   `UProperty` → `FProperty` (16), `ARRAY_COUNT` → `UE_ARRAY_COUNT` (27), `ESPMode::Fast` (1),
   `bAllowShrinking` → `EAllowShrinking` (3), direct `bTearOff`/`bHidden`/`Role`/`Instigator`
   member access → 5.6 accessors (~100 sites — this is what deletes engine category (a)),
   and `Hit.Actor` → `Hit.GetActor()` (**94 sites**; `FHitResult::Actor` was removed in 5.0).
   - **`TAssetPtr`/`FStringAssetReference` (58 sites) is NOT sed-tier.** These are deleted in
     5.6, and they are UPROPERTY *types* — renaming changes serialized property names, so saved
     assets need redirectors or values drop silently. The 4.27 port already half-migrated this
     (`UTGlobals.h:76` uses `ToSoftObjectPath()` while the types remain dead aliases); that
     half-state is what breaks. Plan it; don't script it.
4. **Large World Coordinates — fold into compile burn-down, do not schedule as a phase.**
   The scary numbers are noise: 303 double→float narrowing sites and 950 `float` UPROPERTYs
   need **no action** (UE doesn't enable `-Wconversion`; `float` is still a valid UPROPERTY
   type; precision loss at UT4's ±20k-unit scale is irrelevant). `TObjectPtr` is near-zero work.
   `FMath::Min/Max/Clamp` mixed float/double compiles via 5.6's mixing overloads. Note also
   that printf-style formatting is **not** an LWC hazard — varargs promote `float` to `double`,
   so `%f` is unchanged. Targeted attention belongs on exactly two things: the 19 float-pointer
   aliasing sites in `UTRecastNavMesh.cpp` (Phase 5) and `UTCharacterMovement`'s saved-move
   serialization and net quantization.
5. **Subsystem ports.** `UTRecastNavMesh` is spiked in Phase 0 and resolved here:
   - `UTRecastNavMesh.cpp` (3,122) — **the one unknown that can resize P1.** Three distinct
     breakage vectors: (a) it includes `NavMesh/PImplRecastNavMesh.h` and raw
     `Detour/DetourNavMesh.h` internals — `FPImplRecastNavMesh` is a *private* engine class, so
     header availability and shape in 5.6 must be checked, not assumed; (b) 19 float/double
     aliasing sites against Detour's now-`double` `dtReal`, all loud compile errors, ~half a
     day; (c) **it depends on Matinee** — `UTRecastNavMesh.cpp:20` includes `UTMatineeActor.h`
     and `:628-635` uses `FMatineeGuard(AUTMatineeActor*)`, where
     `AUTMatineeActor : public AMatineeActor` (`UTMatineeActor.h:9`) and **Matinee was removed
     in 5.0** (§2.6). That dependency has no owner in any other phase.
     If the spike says this file cannot port, the fallback is stock `ARecastNavMesh` — but that
     is **not a local mitigation**: `UTBot.cpp` (5,047 lines) is built on UTRecastNavMesh's
     custom POI/reachspec graph, so the fallback forces a bot redesign and changes what G6's
     "bots navigate and engage" means. That is why it is spiked first.
   - `UTCharacterMovement.cpp` (2,340) — custom dodge/wall-dodge with network prediction.
     The saved-move machinery is **not** the problem: `FSavedMove_Character`'s virtuals are
     signature-identical, `FNetworkPredictionData_Client_Character` is additive only, and packed
     movement RPCs were already the 4.27 default. Two real breaks:
     (a) `ClientAdjustPosition_Implementation` gained a 9th parameter
     (`TOptional<FRotator> OptionalRotation`) — present in both 5.6 and 5.8 — plus its
     `ClientNoBaseAdjustPosition` helper;
     (b) **the `FMovementBaseInterfaceData` migration (§2.6a), 52 sites / 14 files, +3–5 days.**
     Treat (b) as the highest-priority item in this phase: it compiles clean and breaks lifts and
     client corrections *silently*, so it cannot be caught by chasing compile errors.
     Validate against the Phase 0 behavioural baseline under `Net PktLag`/`PktLoss` emulation —
     both LWC precision drift and a missed movement-base override manifest as desync, not errors.
   - **Other confirmed virtual signature breaks:** `PreSave` (14 sites, now takes
     `FObjectPreSaveContext`), `CalcSceneView`, `GetLedgeMove`, and `InputKey`/`InputAxis` —
     where `InputAxis` no longer exists on `APlayerController` and one `InputKey` overload is
     `final`. Those two need real rework via `FInputKeyEventArgs`; the rest are edits.
   - Chaos physics — ragdolls and constraints in `UTCharacter.cpp`.
   - `GameplayCameras` — present at the same path in 5.6; source-compatibility TBD by survey.
     Note UT4's only reference is `UnrealTournament.Build.cs:79` — check whether it is used at all.
   - WebBrowser cluster (21 files) — module present in 5.6; CEF3 phase-out is the real question.
     **Menu-only; not on the G6 path** — stub it out rather than block a playable match on it.
   - `MoviePlayer` — present in 5.6. Startup movies are not on the G6 path either.
   - Vendored sqlite → UE's `SQLiteCore` plugin (current vendoring has no Mac/Linux linkage anyway).
   - **Online (`Private/Online/`, 17 files / 5,815 lines) — compile-only.** The goal here is
     *linking*, not working matchmaking. Port against OSSv1 (present in 5.6, §2.6), keep
     `GithubStubs` as-is, and leave the ~139 `WITH_PROFILE`/`WITH_SOCIAL` blocks compiled out
     as they already are. P3 replaces this layer wholesale; do not invest in it here beyond
     what G3 requires.
6. **Slate/UMG.** 180 files / 48,202 lines. Individually mechanical, collectively the largest
   line count. Deferred deliberately: it is volume, not risk. **Not on the G6 path** — a local
   match needs the HUD, not the menu system. Get it compiling; defer polish.
7. **Restore UT identity.** Revert `DefaultEngine.ini` to `UTGameEngine`/`UTGameInstance`/
   `UTDMGameMode`, and confirm the editor launches with UT modules loaded (G5).
8. **Placeholder content + playable match (G6, G7).** The payoff phase. Build the minimum
   content set for a deathmatch, all authored fresh in the 5.6 editor:
   - One gray-box map with a `NavMeshBoundsVolume` (bot navigation needs a built navmesh —
     this is what actually exercises `UTRecastNavMesh`).
   - `PlayerStart` actors, a skeletal mesh for `UTCharacter` (UE5 mannequin; expect retarget
     work for UT4's animation blueprints, or accept T-posing initially).
   - One weapon with placeholder mesh and no VFX — enough to fire and apply damage.
   Then verify the completion definition in §3: match starts, movement and dodge work, bots
   navigate and engage, a weapon damages, HUD renders, match ends. Run it against the
   dedicated-server target too (G7), not just standalone/PIE — client-server is where the
   ported net-prediction code actually gets tested.

**Ordering rationale.** Phases 5 and 8 carry nearly all the risk; Phases 3, 4, and 6 carry
nearly all the volume. If schedule pressure appears, cut scope from 6 (Slate polish) and the
non-G6 items in 5 (WebBrowser, MoviePlayer) — never from 8, which is the only phase that
proves the port actually works.

**The circular dependency** between `UnrealTournament` and `BlueprintContext`
(`CircularlyReferencedDependentModules`) is a known friction point under 5.6's stricter IWYU.
If it obstructs Phase 2, break it rather than working around it — `BlueprintContext` is only
1,726 lines.

**Known non-ports.** Three `#if 0` blocks must not be naively re-enabled:
`SetHRTFEnabled()` (calls APIs that no longer exist in UE5's AudioMixer), the party
member-invite menu items, and the QoS datacenter lookup (fakes success; no QoS servers exist).

---

## 5. Risks

**The risk profile inverted once surveyed against real 5.6 source.** Four of the five subsystems
originally ranked hardest are low-risk or non-issues. What remains is mechanical volume plus one
genuine unknown.

| Risk | Severity | Mitigation |
|---|---|---|
| **No original content at the end** (§2.1) | Certain | Non-goal. G6 runs on placeholders. P2 decision point below. |
| **Movement-base overrides silently dead** (§2.6a) | **High** | 5.8-only. Compiles with a deprecation warning; lifts and client corrections break at runtime with no error. Must-fix before first playtest; G6 must include multiplayer on a lift map. |
| **C++20 conformance tail** (§2.6b) | **High / unbounded** | 5.8-only. 1,011 files of 2017-era C++ through a C++20 front end. Cannot be sized by inspection — Phase 0's error census closes it. The only genuinely open variable in the re-target. |
| **C++ hard-references to missing Blueprint assets** (§2.8) | **High** | 140 `ConstructorHelpers` / 52 files / 234 `/Game/` literals. Null-derefs at runtime, not compile time — `CharacterData` null → crash on first jump. Audit in Phase 0; author stand-ins in Phase 8. |
| **Late runtime signal** (§2.7) | **High** | The plan's structural risk: every gate through Phase 6 is "compiles," and the monolithic 971-file module has no partial link. Mitigated by server-target-first (§2.9) and the Phase 0 spikes. |
| The 5 `NavData->` signatures UTBot depends on | Medium | `UTBot.cpp:611,830,665/955,918/919,921`. If the navmesh port changes their shape, cost cascades into `UTBot::Tick` and reclassifies AI from moderate to hard. Settled by the Phase 0 spike. |
| `TAssetPtr`/`FStringAssetReference` (58 sites) | Medium | The only **silent-data-loss** finding: UPROPERTY type renames change serialized property names. Needs redirectors. The 4.27 port left this half-migrated. |
| `WORLD_MAX` → `UE_LARGE_WORLD_MAX` | Medium | Compiles clean; produces a pathological dirty-area box in navmesh building. Silent behavioural break. |
| OOM during link (30 GB, no swap) | Medium | Cap link parallelism up front. |
| **Editor may not run on nixtop** | Medium | Radeon 680M iGPU, 30 GB, no swap, hours of first-launch shader compilation — and Phase 8 needs editor+client+server concurrently. Phase 0 smoke test. |
| ~~`UTRecastNavMesh` doesn't port~~ | **Downgraded** | Does *not* subclass the generator, does *not* override engine pathfinding (`FindPath`/`TestPath` are non-virtual shadows that `checkSlow(false)`), defines no custom nav areas. Real work is 22 `dtReal` sites + Matinee removal. **1–2 days.** |
| ~~Movement net-prediction breaks~~ | **Downgraded** | `FSavedMove_Character` signature-identical; legacy compressed-flags path not deprecated; packed RPCs already 4.27's default. Validate against the Phase 0 behavioural baseline under `Net PktLag`. |
| ~~PhysX → Chaos~~ | **Retired** | UT4 has **zero** PhysX exposure — 0 hits for `physx::`, `Px*`, `WITH_PHYSX`, `FPhysicsActorHandle`. It only ever used Epic's wrapper layer. |
| ~~AI/bot port~~ | **Downgraded** | All 8 `AAIController` overrides signature-identical. UT4 replaced the engine AI stack wholesale in 2015 — 0 uses of PathFollowing, BehaviorTree, Blackboard, EQS, or Perception. **1–2 days**, conditional on the navmesh signatures. |
| ~~`OnlineFramework` absent~~ | **Retired** | Verified present (§2.6). |
| ~~Cascade editor removed~~ | **Retired** | False alarm — moved to a plugin (§2.6). |
| ~~`FComponentBasedPosition` deleted~~ | **Retired** | False alarm — it is UT4's own struct (§2.6). |

### The P2 decision point

At the end of Phase 7 the code is alive on 5.6 and the game has no assets. Content recovery
is then the sole remaining blocker, and its realistic shape is **extraction and re-import**
(umodel/FModel), where meshes, textures, sounds, and most animations survive, but **Blueprints,
Cascade particles, UMG widgets, materials graphs, and level layouts do not**.

UT4's gameplay is overwhelmingly C++ — the ~255,700 lines *are* the logic — so the losses
concentrate in maps, VFX, materials, and UI rather than in behaviour. Even so, content
re-authoring is open-ended and likely exceeds the entire code port in effort.

**This should be re-evaluated before starting P3–P5**, since those only pay off if there is
eventually a playable game.

---

## 6. Success criteria

1. ~~`docker system prune -a` has freed sufficient disk; nixtop has ≥400 GB free.~~
   **DONE 2026-07-18** — 421.8 GB reclaimed, images 2,018 → 4, **416 GB free** (77% used).
   Volumes deliberately untouched (Vaultwarden data).
2. A single documented command on nixtop builds the stock UE 5.6 editor in a container from
   a clean checkout.
3. Incremental rebuild after a one-file change in `UnrealTournament` completes in a measured,
   recorded time. Full and incremental build times are both documented.
4. All seven UT4 modules (minus the deleted `UnrealTournamentServer`) compile and link
   against UE 5.6.
5. `git diff upstream/5.6 -- Engine/` touches **at most two files**, each with a written
   justification.
6. The editor launches with `DefaultEngine.ini` pointing at `UTGameEngine`/`UTGameInstance`/
   `UTDMGameMode` and does not crash on startup.
7. No category (c) patch from §2.5 exists in the tree — verified by grepping for
   `legacy content`, `UT4 compat`, `legacy 4.15` under `Engine/Source/`.

---

## 7. Open questions

1. ~~**Does public UE 5.6 ship `OnlineFramework` (Party/Lobby/Qos)?**~~ **RESOLVED 2026-07-18: yes**
   — verified against the `5.6` branch. Party/Lobby code is ported, not deleted. See §2.6.
2. **Is the Metal cryptex toolchain patch still needed on 5.6?** Only relevant if macOS
   returns to scope; irrelevant for a Linux-only build.
3. **Build host longevity.** A 15–28 W mobile CPU is workable but slow for a 255k-line port.
   Worth deciding early whether a better host is available before the schedule depends on this one.
