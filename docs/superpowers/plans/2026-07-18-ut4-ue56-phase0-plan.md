# Phase 0 Plan — Week-One Spikes

**Date:** 2026-07-18
**Spec:** `docs/superpowers/specs/2026-07-18-ut4-ue56-port-design.md` (§4.2 Phase 0)
**Status:** Ready for execution

Phase 0 exists to replace estimates with data **before** the P1 schedule is committed.
Five spikes: error census, `UTRecastNavMesh` spike, content-reference audit,
editor-on-nixtop smoke test, behavioural baseline capture. (The spec's §4.2 says "all
four are days, not weeks" while listing five — editorial slip; there are five, and one
of them — the census — is gated on a multi-hour engine build, so Phase 0 is roughly one
calendar week, not four days.)

**Every task below has a decision attached.** A spike whose outcome cannot change the
plan is not run.

---

## 1. Exit criteria

Phase 0 is done when all of the following exist and have been reviewed with the user:

1. `docs/superpowers/notes/phase0/error-census.md` + `error-census.csv` — every compile
   error from pointing UBT at the UT4 module against stock 5.6, categorized, each
   category mapped to a P1 phase **or explicitly flagged as unplanned**.
2. `docs/superpowers/notes/phase0/navmesh-spike.md` — a one-word verdict
   (PORTS / NEEDS-ENGINE-SHIM / FALLBACK) with the evidence, and the enumerated edit
   list if PORTS.
3. `docs/superpowers/notes/phase0/content-audit.tsv` + `content-audit.md` — every
   `ConstructorHelpers` / `/Game/` site classified R (required for G6), S (stub or
   null-guard), or D (defer). The R-list is Phase 8's work list.
4. `docs/superpowers/notes/phase0/editor-smoke.md` — measured answer to "can Phase 8's
   interactive editor workflow run on nixtop," with numbers (startup time, shader-compile
   time, peak RSS, PIE frame rate) or a documented failure mode.
5. `docs/superpowers/notes/phase0/behavioural-baseline.md` — numeric movement baseline
   (table of shipped values) + archived reference footage + frame-derived timings.
6. A **revised P1 schedule** incorporating the five findings, signed off by the user.
   This is the actual deliverable; 1–5 are its inputs.

Results live in this repo (`docs/superpowers/notes/phase0/`); large artifacts (videos,
asset dumps, full build logs) live on nixtop at `~/artifacts/phase0/` because the Mac
has ~8 GB free. Each results file ends with a **Decision:** section — the spike is not
complete until that section is written.

---

## 2. Prerequisites the spec does not cover

The spec's §4.1 describes the container architecture but skips the bootstrap. These are
gaps; each is a task (P-series) below or a decision the user must make.

### 2.1 A buildable UE 5.6 tree does not exist yet

`~/workspace/ue56` on nixtop is a **sparse checkout of Engine/Source + Engine/Plugins
only** (2.7 GB). It has no `Setup.sh` dependencies, no `Engine/Binaries`, no
`Engine/Content`, and cannot build anything. It remains useful for header recon (T3a)
but Phase 0 needs a real tree:

- Fresh clone of `EpicGames/UnrealEngine` branch `5.6` (shallow is fine for Phase 0;
  a full-history clone can replace it later if `git diff upstream/5.6` auditing wants it —
  a shallow clone can still diff against its own HEAD, which is all G4 needs).
- `Setup.sh` → `GitDependencies` downloads the binary deps from Epic's CDN.
  **Size uncertain: expect 40–60 GB downloaded, similar again unpacked.** The gitdeps
  cache doubles the download on disk unless pruned (`.git/ue4-gitdeps` /
  `~/.cache`, or run with `--no-cache`).
- **`GitDependencies` is a self-contained .NET binary and will not exec on NixOS**
  (non-FHS dynamic linker). Therefore: **clone on the host (git works via libsecret
  credential helper), run `Setup.sh` and everything after it inside the container.**
  This forces the ordering P2 (image) before P1's second half.

### 2.2 Epic GitHub access from nixtop — verify, don't assume

`EpicGames/UnrealEngine` is private-to-linked-accounts. `git` on nixtop reaches "EpicGames
repos" per prior verification, but confirm it reaches **this** repo before anything queues
behind the clone:

```
ssh -o BatchMode=yes lucaspick@192.168.72.19 \
  'git ls-remote https://github.com/EpicGames/UnrealEngine.git refs/heads/5.6'
```

Success: a SHA is printed. Failure: fix credentials before Day 1 ends — everything on the
nixtop track queues behind this.

### 2.3 Container base image — decision needed (recommendation included)

Options:

- **(a) Recommended: our own Dockerfile from `ubuntu:22.04` pinned by digest.**
  Packages: `build-essential`-adjacent basics are NOT needed (UE uses its bundled clang
  cross-toolchain, downloaded by Setup.sh), but the image needs: `git curl unzip xz-utils
  python3 libicu70 libssl3 zlib1g` (for GitDependencies' .NET and UBT's bundled dotnet),
  plus editor-runtime libs for T5: `libvulkan1 mesa-vulkan-drivers libxcb1 libx11-6
  libxext6 libsm6 libice6 libfontconfig1` (RADV covers the Radeon 680M). Run as the host
  UID so the bind-mounted tree isn't root-owned.
- (b) Epic's own dev Dockerfiles ship **in the source tree** at `Engine/Extras/Containers/`
  — once the clone lands, check them and steal their package list even if we keep our own
  Dockerfile.
- (c) `ghcr.io/epicgames/unreal-engine` prebuilt dev images — needs a GHCR PAT from an
  Epic-linked account (no `gh` on nixtop, but `docker login ghcr.io` with a PAT works).
  Multi-hundred-GB images; rejected as default, note as fallback if our image fights us.

**Toolchain versions:** do not install clang or dotnet in the image. UE 5.6's Linux build
uses the bundled clang toolchain that `Setup.sh` downloads into
`Engine/Extras/ThirdPartyNotUE/SDKs/HostLinux/Linux_x64/` and the dotnet runtime UBT
carries in `Engine/Binaries/ThirdParty/DotNet/`. Verify after Setup.sh completes
(`ls` both paths) and record the exact toolchain version string in the foundations note.

### 2.4 How UT4 source gets into the 5.6 tree, and git strategy — decision needed

The spec says "copy `UnrealTournament/Source` in" but never decides where the canonical
repo lives. Recommendation:

- **Engine tree on nixtop is a pinned, near-pristine clone, not a fork we commit to.**
  Its identity is `ENGINE_COMMIT` (a SHA recorded in the game repo). The ≤2 engine patch
  files (G4) live in the game repo as `engine-patches/*.patch`, applied idempotently by
  the container entrypoint. `git diff` inside the engine clone then *is* the G4 audit.
- **Game code gets a new repo** (working name `ut4-ue5`): `UnrealTournament.uproject`,
  `Config/`, `Source/`, `engine-patches/`, `docker/`. Seeded from
  `~/workspace/ut4-source-427` **plus** the `.uproject` and `Config/` from this Mac repo
  (the nixtop copies are 1,011 source files — verify whether they include `.uproject`
  and `Config`; if not, `scp` them from the Mac).
- **Layout for the census:** place the game at `<engine-tree>/UnrealTournament/`
  (engine-embedded, matching the historical UT repo layout) via bind-mount or symlink.
  Embedded avoids foreign-project path assumptions in the old `Build.cs` files during
  the census; the foreign-project layout can be revisited in P1 Phase 1.
- This Mac repo (`ut4-mac-port-427`) is frozen as reference — the spec's §2.7 diagnostic
  diff source — and continues to hold docs/plans/notes.

**User decision required:** bless the two-repo split (engine pinned + `ut4-ue5` game
repo), or ask for a monorepo fork. The plan proceeds on the split.

### 2.5 Disk budget on nixtop (416 GB free)

| Item | Estimate |
|---|---|
| Shallow 5.6 clone (working tree + .git) | ~20 GB |
| GitDeps download cache + unpacked | ~80–110 GB (prune cache after: −40–55 GB) |
| Stock editor build intermediates + binaries | ~100–150 GB |
| DDC + shader caches (T5) | ~10–50 GB |
| Prebuilt Linux editor (optional, P4) | ~45 GB zip+unpacked |
| Phase 0 artifacts (pak copy, videos, logs) | ~20 GB |

Worst case ≈ 350 GB against 416 free — **fits, but thin.** Prune the gitdeps cache after
Setup.sh, skip P4 if the source build lands first, and check `df -h` before each large
step. Docker volumes must never be pruned (Vaultwarden — spec §4.1).

### 2.6 RAM / OOM discipline (30 GB, no swap)

For every build in Phase 0: pass an explicit `-MaxParallelActions` (start at 12 for
compile-heavy stock engine; drop to 8 if the OOM killer appears in `dmesg`), and run
builds under `docker run --memory=28g` so the container, not Vaultwarden's nginx or sshd,
is what dies. Record peak memory (`docker stats` sampled to a file) during the stock
build — this number feeds the "better host?" decision (spec open question 3).

### 2.7 Recording conventions

- Every spike writes its results file in `docs/superpowers/notes/phase0/` **the same day
  the work happens**, ending with a filled **Decision:** section.
- Every command that produced a number is pasted verbatim with its output trimmed to the
  relevant lines. No "it worked" without the line that shows it.
- Unblock-only source edits made during the census (see T4) are committed to a
  `phase0-census` branch of the game repo, one commit per unblock, so the census is
  reproducible and the edits are reviewable — they are *data*, not the port.

---

## 3. Task graph and ordering

Two independent tracks. The Mac track needs nothing from nixtop; start both Day 1.

```
Mac track   : T1 audit ──────────────┐
              T2 baseline (capture)──┤ (T2's pak dump runs on nixtop, needs only scp)
              T3a navmesh recon ─────┤
                                     ├──► §1.6 revised schedule + user review
nixtop track: P0 access check        │
              └► P1 clone ─► P2 image ─► P1b Setup.sh ─► P3 stock build ─► T4 census ─► T3b verdict
                                     └► P4 prebuilt editor (parallel, optional) ─► T5 smoke
```

What unblocks the most: **P0→P1→P2 on Day 1**, because everything slow (Setup.sh
download, stock engine build) queues behind them and runs unattended. T1/T2/T3a fill the
foreground while nixtop churns. T4 is the long pole's dependent; T5 can jump the queue
via P4 (prebuilt editor) if the source build drags.

| Day | Foreground | Background on nixtop |
|---|---|---|
| 1 | P0 check; write P2 Dockerfile; T1 script + start classification; T3a recon | P1 clone |
| 2 | T2 in-game capture on Mac; T1 classification | P2 image build; P1b Setup.sh |
| 3 | T2 pak dump (nixtop container); finish T1 | P3 stock editor build (into night) |
| 4 | T4 census: Target.cs unblocks, UHT sweep | P4 prebuilt editor download (if P3 slow) |
| 5 | T4 compile sweep + categorization; T3b verdict | T5 editor smoke |
| 6–7 | Buffer (P3 failures, census iteration); write §1.6 schedule; user review | — |

**Biggest schedule risk in Phase 0 itself:** iterating a broken Dockerfile against an
8–16 h engine build. Mitigation: validate the image cheaply first (P2's success
criterion is *Setup.sh completes*, not *engine builds*), and treat P3's first attempt
as likely to fail once.

---

## 4. Prerequisite tasks (P-series)

### P0 — Access check (5 min, Day 1, first thing)

Command and success criterion in §2.2. Also check disk: `ssh nixtop 'df -h /'` — record
free space in the foundations note.

### P1 — Clone the 5.6 tree (30 min active, hours of download)

```
ssh nixtop 'git clone --branch 5.6 --single-branch --depth 1 \
  https://github.com/EpicGames/UnrealEngine.git ~/workspace/ue56-build'
```

**Success:** `ssh nixtop 'cd ~/workspace/ue56-build && git rev-parse HEAD && ls Setup.sh
Engine/Extras/Containers'` prints a SHA and both paths. Record the SHA — it is
`ENGINE_COMMIT` for the whole project.

### P2 — Toolchain container image (0.5–1 day, uncertain: package-list iteration)

Write `docker/Dockerfile` per §2.3(a), consulting `Engine/Extras/Containers/` from the
P1 checkout. Build and tag `ut4-build:phase0`, record the base-image digest in the
Dockerfile.

**Success:** inside the container with the tree bind-mounted,
`Engine/Build/BatchFiles/Linux/Setup.sh` (or top-level `Setup.sh`) **runs to completion**
(exit 0), and `ls Engine/Binaries/ThirdParty/DotNet Engine/Extras/ThirdPartyNotUE/SDKs/HostLinux`
shows the bundled dotnet and clang toolchain landed. This is P1b; it is P2's success
criterion because the image exists to make Setup.sh possible.

### P3 — Stock engine builds in the container (1–2 h active; 6–16 h wall, **very uncertain**)

```
docker run --memory=28g -v ~/workspace/ue56-build:/ue -w /ue ut4-build:phase0 bash -c '
  ./GenerateProjectFiles.sh &&
  ./Engine/Build/BatchFiles/Linux/Build.sh UnrealEditor Linux Development \
      -MaxParallelActions=12 2>&1 | tee /ue/phase0-stock-build.log'
```

**Success:** exit 0 and `Engine/Binaries/Linux/UnrealEditor` exists. Record: wall time,
peak RSS, peak disk. This satisfies spec success criterion 2 early and is the gate for T4.
The 6–16 h spread is honest uncertainty — no one has timed a UE5.6 build on a 6800U here;
the measured number is itself a Phase 0 deliverable (it prices every future iteration and
feeds the better-host decision).

### P4 — Prebuilt Linux editor (optional shortcut for T5; ~2 h download)

Epic distributes a prebuilt Linux editor zip (`Linux_Unreal_Engine_5.6.x.zip`, via
unrealengine.com/linux, Epic-account login required). If P3 has not produced a binary by
Day 4, download this instead so T5 is not blocked on the source build. **Skip if P3 is
done — disk is thin (§2.5).** Success: `UnrealEditor` from the zip launches inside the
container far enough to print its version banner.

---

## 5. The five spikes

### T1 — Content-reference audit (Mac; 0.5 day script + 1–1.5 days classification)

**Goal:** the categorized inventory that becomes Phase 8's work list. Spec §2.8 counts
140 `ConstructorHelpers` sites / 52 files; the spec's "234 `/Game/` literals" measures
as **257** with a plain grep on this tree — the audit script's number is authoritative,
the spec's is approximate.

**Step 1 — generate the raw inventory (script, committed to this repo):**

```
cd /Users/lucaspick/workspace/UnrealEngine/UnrealTournament/Source
{ grep -rn --include='*.cpp' --include='*.h' 'ConstructorHelpers' . \
    | sed 's/^/CH\t/';
  grep -rn --include='*.cpp' --include='*.h' -oE '"/Game/[^"]*"' . \
    | sed 's/^/LIT\t/'; } \
  | awk -F'\t' '...' > docs/superpowers/notes/phase0/content-audit.tsv
```

(Real script: merge the two greps on file:line so a `ConstructorHelpers` line containing
a `/Game/` literal is **one row**, not two; extract the asset path and the finder
template type where present.)

**TSV columns:**

| col | content |
|---|---|
| file, line | site |
| mechanism | `ConstructorHelpers<FObjectFinder/FClassFinder>` / `FStringAssetReference` / `LoadObject` / bare literal |
| asset_path | the `/Game/...` string |
| asset_type | from finder template or path convention (Blueprint `_C`, SoundCue, Material, Texture, AnimBP…) |
| subsystem | derived from file path: Character / Movement / Weapons / GameMode / HUD / Announcer / Slate-menu / Online / other |
| g6_class | **R** required for bots-vs-player DM / **S** stub-or-null-guard acceptable / **D** deferred (menus, cosmetics, online) |
| null_guarded | for R and S rows only: does the consuming code null-check? (the §2.8 crash class) |
| standin_plan | for R rows: authored-BP name / engine-default asset / config value |

**Step 2 — classify.** Heuristics first pass (`Slate/` → D, announcer sound banks → S),
then eyeball all 52 `ConstructorHelpers` files by hand. Known R rows going in:
`UTGameMode.cpp:86` (`DefaultCharacter` pawn BP), `UTCharacter.cpp:72` (`Malcolm_New`
CharacterData), plus whatever the default weapon/projectile/HUD classes resolve to.

**Step 3 — summarize** in `content-audit.md`: counts per class, the deduplicated R-list
of **distinct assets to author** (many sites will reference the same asset), and the
S-list of null-guards to add.

**Success criterion:**
`awk -F'\t' '$7==""' content-audit.tsv | wc -l` prints **0** (every row classified), and
`content-audit.md` names each distinct R asset with its authoring plan.

**Decision rule:** if the deduplicated R-list exceeds **~20 authored assets**, or any R
asset is an animation blueprint whose behaviour C++ depends on (not just a mesh/sound
slot), Phase 8 is bigger than the spec assumes → either grow Phase 8's estimate or lower
the G6 bar (e.g., accept silent jumps/deaths) — user picks. If it comes in under ~10,
Phase 8 shrinks and the schedule says so.

### T2 — Behavioural baseline (Mac + nixtop; 1.5–2 days total, methods A–C independent)

**Goal:** the golden reference the ported `UTCharacterMovement` is validated against
(spec §4.2 Phase 5, §5 movement risk). Two kinds of truth, captured separately: the
**numbers** the shipped game runs on, and **footage** of the behaviour they produce.

The C++ CDO defaults are already known from source (`UTCharacterMovement.cpp:23–98`):
MaxWalkSpeed 940, MaxWalkSpeedCrouched 315, JumpZVelocity 730, DodgeImpulseHorizontal
1500, DodgeImpulseVertical 500, DodgeMaxHorizontalVelocity 1700, WallDodgeImpulseHorizontal
1300, WallDodgeImpulseVertical 470, WallDodgeSecondImpulseVertical 320, DodgeResetInterval
0.35, WallDodgeResetInterval 0.2, MaxWallDodges 99, MultiJumpImpulse 600, DodgeJumpImpulse
600, MaxMultiJumpZSpeed 280, DodgeAirControl 0.41, MultiJumpAirControl 0.55, floor-slide
family (MaxInitialFloorSlideSpeed 1350, MaxFloorSlideSpeed 900, FloorSlideDuration 0.7).
**The open question is whether the shipped `DefaultCharacter` Blueprint overrides any of
them** — that is what method A answers.

**Method A — dump the shipped values from the pak (nixtop, timeboxed 1 day):**

1. `scp "/Applications/Unreal Tournament 4.15/UnrealTournament/Content/Paks/UnrealTournament-MacNoEditor.pak" nixtop:~/artifacts/phase0/`
   (confirm exact pak path/size first; LAN copy of ~15 GB ≈ 10–25 min).
2. In a container on nixtop, use **CUE4Parse** (cross-platform .NET; UE 4.15 supported)
   to JSON-dump `/Game/RestrictedAssets/Blueprints/DefaultCharacter` and its inherited
   `UTCharacterMovement` component defaults, plus `Malcolm_New` and the default
   `DefaultGame.ini`/`DefaultEngine.ini` inside the pak (GravityZ, game speed).
   UT4 paks are believed unencrypted (the 4.27 harness mounts them with no AES key);
   **verify — if an AES key is demanded, this method dies and C is the fallback.**
3. Emit the table: property | C++ default | shipped BP value | delta.

**Success criterion (A):** the table exists and every movement property above has a
"shipped value" cell filled (even if identical to the C++ default). GravityZ included —
it closes the physics loop for method B.

**Method B — reference footage with frame-derived timings (Mac, 0.5 day):**

The shipped build runs (it wrote `~/Library/Logs/UnrealTournament/UnrealTournament.log`
as recently as 2026-05). Record with QuickTime/`screencapture -v` at 60 fps, offline DM,
flat section of any stock map. Clips, each performed 3×:

1. single ground dodge (airborne frame count → dodge air time)
2. dodge attempted twice within 0.35 s (lockout visibly denied → DodgeResetInterval)
3. jump to apex (frames to apex ≈ 60 × 730/|GravityZ| — cross-check against A's numbers)
4. wall dodge, then second wall dodge (impulse decay 470→320 visible as lower second hop)
5. dodge-jump chain
6. floor slide (duration ≈ 0.7 s → ~42 frames)

Archive clips to `nixtop:~/artifacts/phase0/baseline-video/` (Mac disk is full). Extract
frame counts (ffmpeg frame-step or QuickTime stepper) into the baseline doc.

**Success criterion (B):** ≥6 labeled clips archived; frame-derived timings for dodge
air time, jump apex, dodge lockout, slide duration recorded and **within ±10% of the
values computed from method A's numbers**. If they disagree by more, something is wrong
with our model of the movement code — that finding is *more* valuable than agreement,
write it up.

**Method C — fallback if A fails (encryption) or the game no longer launches:** baseline
= C++ constants + method B timings only; note reduced confidence. If the game won't
launch on macOS 26 at all, baseline = constants + community wiki cross-checks, and the
Phase 5 validation bar in P1 must soften from "matches shipped build" to "matches 4.15
source constants" — record that explicitly.

**Decision rule:** none of this changes Phase 0's plan; it *arms* Phase 5's acceptance
test. The decision it feeds: if A shows the shipped BP **does** override movement values,
those overrides — not the C++ defaults — go into the Phase 8 placeholder character, and
the audit (T1) R-list gains a config-values entry.

### T3 — `UTRecastNavMesh` spike (T3a: 0.5 day, no dependencies; T3b: 0.5–1 day after P3)

**Goal:** settle the one unknown the spec says can resize P1 (§4.2 Phase 5, §5).

**T3a — static recon against the sparse `~/workspace/ue56` checkout (Day 1, Mac+ssh):**

Extract the exhaustive list of engine symbols UT4's navmesh layer touches, then check
each against 5.6 headers. Known going in (verified in this tree today):

- Includes: `NavMesh/PImplRecastNavMesh.h`, `Runtime/Navmesh/Public/Detour/DetourNavMesh.h`,
  `Detour/DetourNavMeshQuery.h` (`UTRecastNavMesh.cpp:6–8`).
- Engine internals used: `ARecastNavMesh::GetRecastNavMeshImpl()`,
  `FPImplRecastNavMesh::GetRecastMesh()`, `FPImplRecastNavMesh::SharedNavQuery`,
  `FPImplRecastNavMesh::DetourNavMesh` (member), `dtNavMeshQuery::init`, plus whatever a
  full grep of `UTRecastNavMesh.cpp`/`.h` and `UTReachSpec*.cpp` adds — the spike's first
  output is that complete list.
- The five `NavData->` calls `UTBot.cpp` depends on are **UT4's own methods**
  (`HasReachedTarget`, `RaycastWithZCheck`, `GetMovePoints`, `UTFindNearestPoly`,
  `GetPolyNeighbors` — UTBot.cpp:611/665/830/918–921/955), so the risk is not their
  signatures but whether their *implementations'* engine internals survive.
- Matinee: `UTRecastNavMesh.cpp:20,628–641` (`FMatineeGuard` over `TActorIterator
  <AUTMatineeActor>`); `AUTMatineeActor : AMatineeActor`, removed in 5.0.

Checks to run against `~/workspace/ue56` (each is a grep/ls with a recorded result):

```
# header exists, and in which visibility?
find Engine/Source/Runtime/NavigationSystem -name PImplRecastNavMesh.h   # Public/ or Private/?
grep -n "GetRecastNavMeshImpl" Engine/Source/Runtime/NavigationSystem/Public/NavMesh/RecastNavMesh.h
grep -n "SharedNavQuery\|dtNavMesh\* DetourNavMesh\|GetRecastMesh" <PImpl header>
grep -n "dtReal\|typedef double\|using dtReal" Engine/Source/Runtime/Navmesh/Public/Detour/DetourNavMesh.h
grep -rn "class AMatineeActor" Engine/Source   # expect zero hits
```

**Success criterion (T3a):** a table in `navmesh-spike.md` — one row per touched symbol,
columns: symbol | 5.6 status (present-public / present-private / changed / gone) |
required edit. Zero rows left "unknown".

**T3b — compile probe (after P3, folds into T4's run):** during the census build, pull
every error attributed to `UTRecastNavMesh.cpp`, `UTRecastNavMesh.h`, `UTReachSpec*`,
`UTPathNode*`, and `UTMatineeActor*` into a dedicated section and reconcile against
T3a's table (did the static recon predict every error?).

**Success criterion (T3b):** the verdict line, one of:

- **PORTS** — enumerated edit list (expected per spec §5: ~22 `dtReal` sites + excising
  `FMatineeGuard`, 1–2 days). Also record the plan for the Matinee excision: the guard
  exists to pause movers during path-network building; decide delete vs. replace with a
  UTLift-based guard, in writing.
- **NEEDS-ENGINE-SHIM** — `PImplRecastNavMesh.h` moved private or lost members; a shim
  or re-export costs **one of G4's two engine-delta slots**. Record which member forces it.
- **FALLBACK** — cannot port; stock `ARecastNavMesh` fallback, which per the spec is a
  **bot redesign** (`UTBot.cpp`'s 5,047 lines sit on the custom POI/reachspec graph) and
  a redefinition of G6's "bots navigate and engage."

**Decision rule:** PORTS → P1 proceeds as spec'd. NEEDS-ENGINE-SHIM → spend an engine
slot, G4 budget now 1 remaining; flag to user. FALLBACK → **stop and escalate before
committing any schedule** — this adds weeks and changes G6; the user decides between
bot-redesign, G6 reduction, or reconsidering the engine version.

### T4 — Error census (nixtop; 1–2 days active after P3; the spec's "~1 day" undercounts the UHT gate)

**Goal:** every compile error from UT4's modules against stock 5.6, categorized —
replacing estimation-by-analogy (which §2.7 forbids) with data.

**Setup:** symlink/mount the game into the tree (`~/workspace/ue56-build/UnrealTournament/`
← game repo per §2.4), with `.uproject` + `Config/` from the Mac repo if the nixtop
source copies lack them (check first: `ssh nixtop 'ls ~/workspace/ut4-source-427'`).

**Known pre-blockers — fix minimally, one commit each on `phase0-census`:**

1. The three `.Target.cs` files: `Target.Architecture == "arm64"` string compare is a
   hard UBT error in 5.6 (`UnrealArch` type); drop Mac-only blocks (spec §4.2 Phase 2).
2. Delete the dead `UnrealTournamentServer/` **module** dir (keep the `.Target.cs`).
3. `CircularlyReferencedDependentModules` (`BlueprintContext`) — leave as-is unless UBT
   refuses to plan; if it refuses, that is a census finding, not a thing to fix now.

**Run:**

```
docker run --memory=28g -v ...:/ue -w /ue ut4-build:phase0 bash -c '
  ./Engine/Build/BatchFiles/Linux/Build.sh UnrealTournamentEditor Linux Development \
    -project=/ue/UnrealTournament/UnrealTournament.uproject \
    -MaxParallelActions=10 2>&1 | tee /ue/phase0-census-editor.log'
# and the same for the UnrealTournamentServer target (server-target-first — spec §2.9/§4.2):
#   ... UnrealTournamentServer Linux Development ... | tee phase0-census-server.log
```

**The UHT gate (this is why "1 day" was optimistic):** UnrealHeaderTool parses all
headers before any C++ compiles; UHT errors (UPROPERTY type validity — the 58 dead
`TAssetPtr`/`FStringAssetReference` sites are prime suspects — interface macro changes,
etc.) stop the build before producing a single C++ error. Protocol: fix or `#if 0`-stub
the minimum to get UHT through, **one commit per unblock, each logged in the census as
category `UHT-BLOCKING`** — these are findings, not fixes. Timebox: if UHT is not
through after **1 day** of unblocking, stop — that itself is the census result (see
decision rule).

**After UHT passes:** clang keeps compiling independent TUs past failures, so one build
invocation yields errors across the breadth of the module. Consider
`-DisableUnity` for the census run only — unity blobs attribute errors to the blob, not
the file, and per-file attribution is the point (accept the slower compile). Iterate 2–3
times if early header errors mask later ones.

**Categorize** with a script (`scripts/phase0-census.py` in the game repo): parse
`file:line: error: message`, normalize messages (strip identifiers), cluster, and map
clusters to the spec's phases: `MECHANICAL-P3` (Role/Hit.Actor/UProperty/ARRAY_COUNT…),
`SOFTPTR-P3+` (TAssetPtr family), `LWC-P4`, `NAVMESH-P5` (→ feeds T3b), `MOVEMENT-P5`,
`VIRTUAL-SIG-P5` (PreSave/InputKey/CalcSceneView…), `SLATE-P6`, `ONLINE-P5-compileonly`,
`UHT-BLOCKING`, and — the money category — **`UNPLANNED`**.

**Success criteria:**

1. `phase0-census-editor.log` and `phase0-census-server.log` exist; UHT completed
   (`grep -c "error" ...` on the UHT section = 0 after unblocking).
2. `error-census.csv` (file, line, cluster-id, category, message) covers every error in
   both logs; `error-census.md` has the cluster table with counts, split editor vs server
   target — the server split validates the server-target-first strategy with numbers
   (how many errors does skipping Slate actually skip?).
3. The `UNPLANNED` section is explicitly present, even if empty.

**Decision rules:**

- `UNPLANNED` clusters > ~10% of total errors, or any single unplanned cluster > 200
  sites → the P1 phase list is wrong; add/resize phases before committing the schedule.
- UHT not through after 1 day → the reflection-layer migration (likely the soft-pointer
  family) is a real phase, not a Phase-3 line item; insert it as Phase 2.5 with its own
  estimate.
- Server-target error count NOT meaningfully smaller than editor's → §2.9's
  server-first lever is weaker than believed; re-order P1 accordingly.
- Census total lands under ~2,000 errors dominated by known mechanical clusters → good
  news is also a decision: tighten the P1 estimate rather than padding it.

### T5 — Editor-on-nixtop smoke test (0.5–1 day after P3 or P4)

**Goal:** answer whether Phase 8's interactive workflow (editor sessions, navmesh
builds, editor+client+server concurrently) can live on nixtop — Radeon 680M iGPU, 30 GB,
no swap, and possibly **no attached display** (unverified — check first:
`ssh nixtop 'loginctl list-sessions; ls /dev/dri; echo $XDG_SESSION_TYPE'`).

**Steps (all inside the container, `--device /dev/dri --memory=28g`):**

1. **Headless sanity first:** `UnrealEditor <proj> -run=... -nullrhi` equivalent —
   cheap proof the binary executes in the container at all.
2. **Vulkan up:** `vulkaninfo --summary` in-container shows RADV + the 680M.
3. **First launch** with a display path: if nixtop has a seat, plain launch; if headless,
   `-RenderOffscreen` + `HighResShot` screenshots as the interactivity proxy, and note
   that real Phase 8 interactivity then needs a streaming layer (Sunshine/Moonlight or
   Pixel Streaming) — set up only if the rendering numbers justify it.
   Use a trivial third-person-template project (not UT4 — its modules don't compile yet).
4. **Measure and record:** wall time to first viewport/screenshot; shader-compile
   duration and whether it OOMs (`dmesg | grep -i oom`); steady-state editor RSS;
   PIE frame time (`stat unit` via `-ExecCmds`); then **navmesh build** on a template
   map with a `NavMeshBoundsVolume` (this is the exact operation Phase 8 needs).
5. **Concurrency probe:** editor open + one packaged/`-game` client + one `-server`
   process simultaneously; record combined RSS and whether anything dies.

**Success criterion:** `editor-smoke.md` contains all five numbers/outcomes. "Editor
runs" means: reaches viewport (or produces a correct screenshot offscreen), survives
shader compilation, builds a navmesh, and PIE ticks at **≥15 fps**; the concurrency
probe stays under 28 GB combined.

**Decision rules:**

- Pass → Phase 8 stays on nixtop; if headless, budget 0.5 day in Phase 8 for a
  streaming layer.
- Marginal (runs, but PIE <15 fps or shader compile OOMs) → Phase 8 workflow shifts to
  scripted/headless content authoring (editor Python + commandlets to author the
  gray-box map and placeholder BPs, cook headlessly, verify in the packaged client) —
  viable but changes Phase 8's shape; write the delta.
- Fail (crash, Vulkan init failure, sustained OOM) → this **forces spec open question 3**
  (better build host) from "worth deciding early" to "decide now"; user decision before
  the P1 schedule is committed.

---

## 6. Spec discrepancies and open decisions for the user

Called out rather than papered over:

1. **§4.2 "All four are days, not weeks" — there are five spikes,** and the census is
   gated on the first full engine build (6–16 h wall, itself uncertain). Phase 0 is one
   calendar week with the build on the critical path, not four days of foreground work.
2. **The spec never covers bootstrap:** buildable-tree acquisition, Setup.sh-in-container
   (GitDependencies cannot exec on NixOS), container package list, git/repo strategy,
   results conventions. All covered in §2 here; two need **user sign-off**:
   - **Repo strategy** (§2.4): pinned pristine engine clone + new `ut4-ue5` game repo
     carrying `engine-patches/*.patch`. Recommended; alternative is a monorepo fork.
   - **Container image** (§2.3): own Ubuntu 22.04 Dockerfile vs Epic's ghcr images.
     Recommended: own Dockerfile, informed by `Engine/Extras/Containers/`.
3. **Numbers drift:** spec says 234 `/Game/` literals; a plain grep counts 257. The
   audit TSV becomes the authoritative count; do not chase the delta.
4. **The census's "~1 day" ignores the UHT gate.** Budgeted at 1–2 days active here,
   with a hard 1-day timebox on UHT unblocking that converts overrun into a finding.
5. **The editor smoke test may be display-blocked, not GPU-blocked.** The spec frames
   the risk as the iGPU/RAM; if nixtop is headless, the answer arrives via
   `-RenderOffscreen` numbers plus a streaming decision. Both are covered in T5, but
   "is there a monitor/seat on nixtop?" is a fact the user can answer in one sentence
   and should.
6. **Disk is adequate but thin** (§2.5: worst case ~350 of 416 GB). P4 (prebuilt
   editor) is skipped unless P3 stalls; gitdeps cache gets pruned.
7. **Spec success criterion 3** (incremental rebuild timing) is *not* a Phase 0
   deliverable — it needs the UT4 module compiling, which is P1 work. Phase 0 records
   full stock-build time only; noting this so nobody marks criterion 3 done early.
8. **Build-host longevity (spec open Q3) gets decided at Phase 0 exit,** with data:
   stock build wall time (P3), census iteration cost (T4), and editor viability (T5)
   are exactly the inputs that question was waiting for.

---

## 7. Phase 0 exit review

One sitting, with the user: walk the five **Decision:** sections, resolve the
user-decision items above (repo split, image choice, host question, G6 bar if T1 forces
it), and produce the revised P1 schedule (§1.6). Only then is the P1 schedule committed —
which was the entire point of Phase 0.
