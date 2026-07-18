# UT4 → UE 5.6: Build Infrastructure and C++ Port

**Date:** 2026-07-18
**Status:** Design — approved for planning
**Scope:** P0 (build infrastructure) + P1 (UT4 C++ port to UE 5.6), specified together

---

## 1. Problem

Unreal Tournament 4 is a 4.15-era game. This repo contains a partial 4.15 → 4.27
port plus a large set of engine patches. The goal is to run UT4 on a current
engine (UE 5.6), build it reproducibly on the `nixtop` Linux box, and reduce the
number of ports the deployed stack requires.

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

### 2.6 UE 5.6 API status for UT4's dependencies

**Verified against the `5.6` branch of `EpicGames/UnrealEngine` directly, not from documentation.**
An earlier doc-derived version of this section overstated several risks; those claims are corrected here.

| Dependency | 4.27 path | 5.6 status |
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
| Cascade **editor** | `Engine/Source/Editor/Cascade` | **REMOVED** — particles run but cannot be authored |
| Matinee | — | **REMOVED** (5.0) |
| PhysX | — | **REMOVED**; Chaos only, `FPhysicsActorHandle` → `FSingleParticlePhysicsProxy*` |

**Open question 1 is resolved:** `OnlineFramework` ships in public 5.6, so UT4's Party/Lobby code
(84 and 82 file references) is **ported, not deleted**.

Corrections worth stating explicitly, because they were wrong in the first draft and shrink the
estimate: `HTTPServer` is **not** a porting issue at all — path and build-file casing are identical
in 4.27 and 5.6, so what works today keeps working. `GameplayCameras`, `Navmesh`, `WebBrowser`, and
`MoviePlayer` all live at the **same paths** in both versions; they were not moved. Internals may
still differ, but "the module relocated" is not a cost we need to plan for.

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

**Implication for P1:** a full major-version port of this codebase cost ~4,000 changed lines of
almost entirely mechanical work. That is evidence the 4.27 → 5.6 port may be similarly shaped, with
real risk concentrated in LWC (new, pervasive, no 4.15→4.27 analogue) and the specific subsystems
in Phase 5 — rather than distributed across the whole tree. Keep the upstream checkout available
throughout P1; it is the only way to distinguish "UT4 always did this" from "the 4.27 port did this."

### 2.7 Build host: nixtop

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

**Phase ordering** — each phase ends in a compiling (or explicitly-known-broken) state:

1. **Foundations.** Clean 5.6 checkout; container builds stock engine; disk and toolchain
   verified. Keep the upstream 4.15 sparse checkout available for baseline diffing (§2.7).
2. **Build plumbing.** Three `.Target.cs` files: add `IncludeOrderVersion`, fix
   `Target.Architecture == "arm64"` (now `UnrealArch`, not `string` — a hard compile error),
   drop the Mac warning-suppression block for a Linux-only build. (`HTTPServer` needs no
   change — §2.6.) Delete `UnrealTournamentServer/`. Get UBT to *plan* a build.
3. **Mechanical migrations.** Codebase-wide, scriptable, low-judgement:
   `FStringAssetReference` → `FSoftObjectPath` (39), `FStringClassReference` → `FSoftClassPath` (42),
   `UProperty` → `FProperty` (16), direct `bTearOff`/`bHidden`/`Role`/`Instigator` member access
   → 5.6 accessors (~100 sites — this is what deletes engine category (a)).
4. **Large World Coordinates.** `FVector`/`FRotator`/`FTransform` are double-precision in 5.6.
   Expect the widest blast radius: implicit float↔double narrowing, component assignments to
   `float`, printf-style formatting of components, and any custom serialization. Concentrated in
   `UTCharacter.cpp` (7,496), `UTCharacterMovement.cpp` (2,340), `UTBot.cpp` (5,047).
5. **Subsystem ports**, hardest last:
   - `UTRecastNavMesh.cpp` (3,122) — subclasses Recast internals. **Highest risk**; gates bot
     navigation, which G6 requires.
   - `UTCharacterMovement.cpp` (2,340) — custom dodge/wall-dodge with network prediction.
     Second-highest risk, and gameplay-critical.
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

| Risk | Severity | Mitigation |
|---|---|---|
| **No playable game at the end** (§2.1) | Certain | Stated as a non-goal. P2 decision point below. |
| `UTRecastNavMesh` doesn't port | High | Isolate in Phase 5. Fallback: stock `ARecastNavMesh`, accepting bot-behaviour regressions. |
| Custom movement net-prediction breaks | High | Gameplay-critical and hard to detect without content to test against. May be undiagnosable until P2 lands. |
| ~~`OnlineFramework` absent from 5.6~~ | — | **Retired** — verified present (§2.6). |
| OOM during link (30 GB, no swap) | Medium | Cap link parallelism up front. |
| LWC fallout wider than estimated | Medium | Phase 4 is the schedule's main uncertainty. |
| Build times make iteration painful | Medium | G2 measures; escalation is a beefier build host. |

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
