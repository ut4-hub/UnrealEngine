# Port debt ledger

**MILESTONE 2026-07-19: UnrealTournamentServer compiles (0 errors) and LINKS.**
Census log: census32.log. Editor target build in progress.

Smoke test (docker, content bind-mounted): binary boots, engine initializes,
then SIGSEGV loading the 4.15-era uncooked UT-Entry package
(FPackageFileSummary / FEngineVersion read past buffer). Uncooked 4.15 assets
must go through the editor upgrade path before runtime targets can use them.

Grep tag: `UE5-PORT-DEFERRED`. Anything that COMPILES but is wrong at runtime
goes here. The census loop cannot see these — that is the whole point.

## 1. `tearoff` — TearOff() is net-mode gated. **RESOLVED 2026-07-19.**

`AActor::TearOff()` (Actor.cpp:3345) only sets `bTearOff` on ListenServer or
DedicatedServer. The 4.15 code wrote `bTearOff = true` directly, which worked in
every net mode. UT4 reads `GetTearOff()` in **41 places** as a death/destroyed
flag — `AUTCharacter::IsDead()` is literally `GetTearOff() || IsPendingKillPending()`.

Consequence: in **standalone** (the G6 completion bar) and on clients, characters
never register as dead. Feign-death, corpse handling, `CanPickupObject`, ragdoll
gating and bot target selection all key off it.

`bTearOff` is private with no public unconditional setter (only a `friend
UE::Net::FTearOffSetter`). **Needs a UT-side replicated flag, not a substitution.**
Sites: UTCharacter.cpp:1691, UTProjectile.cpp:978, UTRemoteRedeemer.cpp:276/353,
UTProj_WeaponScreen.cpp:120.

**Resolution:** `UUTGameplayStatics::ForceTearOff(AActor*)` (UTGameplayStatics.cpp).
Calls the engine `TearOff()` first — on listen/dedicated servers that sets the flag
and fires `NotifyActorTearOff` on every net driver (Actor.cpp:3345). If the gate
refused (standalone), it writes `bTearOff` through the property system —
legitimate because it is `UPROPERTY(Replicated)` (Actor.h:367) — and calls
`UNetPushModelHelpers::MarkPropertyDirty` for demo-driver coherence. An
`ensureMsgf` trips loudly if a future engine drops the UPROPERTY. All 5 write
sites converted; all 41 `GetTearOff()` read sites untouched by design.

## 2. `movementbase` — AUTCharacter::SetBase is dead. **RESOLVED 2026-07-19.**

5.8 routes base changes through the `FMovementBaseInterfaceData*` overload; the
`UPrimitiveComponent*` form UT4 overrides is a deprecated forwarder the engine
never calls. Lifts and elevators break silently.

## 3. `movementbase` — ClientAdjustPosition_Implementation is dead. **RESOLVED 2026-07-19.**

Same cause. Client-side movement correction silently stops arriving; manifests as
desync, not as an error. Tagged at UTCharacterMovement.h:705.

**Resolution (2 and 3):** both overrides migrated to the `FMovementBaseInterfaceData*`
signatures the engine actually dispatches to (UCharacterMovementComponent::SetBase
CharacterMovementComponent.cpp:2424/2445; correction dispatch 11019/11477/11566).
`using ACharacter::SetBase;` keeps the UPrimitiveComponent* forwarder callable on
AUTCharacter*. ClientNoBaseAdjustPosition_Implementation migrated off deprecated
GetMovementBase(), and its `SetBase(NULL)` ambiguity resolved with the engine
static_cast idiom (CharacterMovementComponent.cpp:2472). Remaining UT-internal
RPC plumbing (ProcessServerMove / UTServerMoveHandleClientError) still uses the
deprecated UPrimitiveComponent MovementBaseUtility overloads — deprecated but
functional; churn only, not silent failure.

## `replay-checkpoint` — UT checkpoint-timing polish dropped. Tagged in UTDemoNetDriver.h.

4.15 overrode UDemoNetDriver::ShouldSaveCheckpoint() to defer replay checkpoint
saves while the local player was alive and mid-action (hitch avoidance) and force
them at intermission/death. 5.8 moved the policy into non-virtual
FReplayHelper::ShouldSaveCheckpoint (ReplayHelper.h:102, called at
DemoNetDriver.cpp:1776) with no delegate or virtual seam. Engine cadence
(`demo.CheckpointUploadDelayInSeconds`, default-driven) now applies. Cost: possible
hitches at checkpoint time mid-fight in replays; no gameplay impact. Revisit only
if replay UX matters.

## Build-infra incident 2026-07-19: 5h15m clang wedge on Module.UnrealTournamentEditor.gen.cpp

clang 20.1.8 spun at 99.7% CPU, flat 0.8GB RSS, for 5h15m on the 7-line unity
gen blob for UnrealTournamentEditor. Killed; hand-recompiled from its .rsp
afterwards: **7.4 seconds** (then a stale-generated-header error, separately
explained). Not reproducible with current inputs.

Root-cause hypothesis (high confidence): source files were being rewritten
in-place (truncate+write) by port scripts WHILE the build ran; other TUs in the
same window emitted "null character ignored" on files that are byte-clean on
disk now - i.e. compilers read zero pages of torn files. A torn header feeding
the lexer garbage fits tiny-input/flat-memory/unbounded-time exactly.

Mitigations: (1) never edit sources while a build is running (now policy),
(2) port scripts should write-to-temp+rename if concurrent editing is ever
needed again. Unity stays ON for the module; revisit only if a wedge recurs on
a quiescent tree.

## `modular-export` — UT subclasses of non-exported engine classes. Editor-only failures.

Monolithic targets (game/server) compile every module into one binary, so a
missing `*_API` export macro on an engine base class costs nothing. The MODULAR
editor target links each module as a .so, and symbols of non-exported bases
cannot cross the boundary. Two instances so far:
- Compat/Party*.h stubs declared PARTY_API (macro from a deleted module) — fixed,
  now UNREALTOURNAMENT_API.
- UTReplayStreamer subclasses FHttpNetworkReplayStreamer
  (HttpNetworkReplayStreaming.h:215, no export macro). **Excluded from editor
  builds** in UnrealTournament.Build.cs; replays still work in game/server
  targets. Proper fix: reimplement on INetworkReplayStreamer (exported) instead
  of the concrete HTTP streamer.

### modular-export round 2 (editor link, census11)

Six undefined symbols at editor link, all UT uses of engine symbols that
monolithic targets resolved for free. Zero engine files patched:
- FUniqueNetIdWrapper::ToString / FNetPropertyConditionManager::* were exported
  all along (COREONLINE_API/NETCORE_API) - the module just never linked
  CoreOnline/NetCore. Added as dependencies.
- FPlayerMuteList::IsPlayerMuted is unexported; routed through the exported
  APlayerController::IsPlayerMuted wrapper (PlayerController.h:1008).
- FEditorBuildUtils::bBuildingNavigationFromUserRequest is an unexported static
  read via an inline getter (EditorBuildUtils.h:202). The 4.27 port patched the
  engine for this; 5.8 stays clean: editor RebuildAll now assumes
  user-requested (GIsEditor), automatic dirty-rebuild detection in Tick loses
  the user-request distinction (minor editor-only behavior).
- UTextureRenderTarget2D::CalcTextureMemorySizeEnum is unexported but needed by
  UUTCanvasRenderTarget2D's vtable; replaced with a 4-bytes/pixel approximation
  (stat display only).

## Editor bring-up (M1/M2) - 2026-07-19

**M1 DONE:** UnrealTournamentEditor compiles (every TU, including the ~48k-line
Slate tail and both editor modules) and LINKS. Engine delta still ZERO.

**M2 DONE (with caveat):** the editor opens - full UE 5.8 UI, UT project loaded,
viewport rendering, PIE controls present. Screenshot captured. Caveat: this was
under gdb; without a debugger startup still aborts on one assert (below).

Environment fixes (config, not code):
- `r.WarnOfBadDrivers=0` - RADV 23.2.1 is deny-listed and the modal prompt blocks
  startup. This is the suppression the engine itself names (DynamicRHI.cpp:164).
  `-unattended` is NOT equivalent: it also sets FApp::IsUnattended(), which makes
  the same code path exit early - observed as the editor quitting instantly.
- `r.Vulkan.AllowDynamicRendering=0` - RADV 23.2.1 does not provide
  vkCmdBeginRendering; FVulkanCommandBuffer::BeginDynamicRendering
  (VulkanCommandBuffer.cpp:181) jumps through a null pointer and kills the RHI
  thread. NOTE: setting this in [SystemSettings] logs "deferred - dummy variable
  created" because VulkanRHI registers the CVar later; it needs a mechanism that
  applies after module load. Real fix is Mesa >= 25 on the box.
- `HttpConnectionTimeout` 0 -> 30 - UT used 0 for "no timeout"; 5.8 hard-asserts
  `check(HttpConnectionTimeout > 0)` (CurlHttp.cpp:1048), fatal on first request.
- `r.TranslucencyLightingVolumeDim` -> `r.TranslucencyLightingVolume.Dim` (5.7
  rename) - was firing a deprecation ensure on every startup.

Code fixes:
- UUTGameUserSettings: four `FindConsoleVariable` results were dereferenced
  unchecked. `r.PostProcessAAQuality` does not resolve when UT applies settings
  (renderer CVars register later) -> null deref, the first hard editor crash.
- UUTUnrealEdEngine::Init console sweep now skips deprecated CVar shadow objects
  via IsShadowObject()/IsDeprecated() (IConsoleManager.h:539/553) - APIs that did
  not exist in 4.15.
- UT_LOADMAP_DEFINITION and AUTWorldSettings::GetWorldSettings now use the
  unchecked `GetWorldSettings(false, false)`.

### `worldsettings-checked` - editor-startup assert. **RESOLVED 2026-07-20.**

The new ue58-editor:mesa image produced a full symbolized callstack without gdb:
the offender was `AddLevelSummaryAssetTags` (UnrealTournament.cpp:59), the
FWorldDelegates::GetAssetTagsWithContext static delegate. The Content Browser
tag cache (FAssetPropertyTagCache::TryCacheClass, AssetPropertyTagCache.cpp:98)
invokes GetAssetRegistryTags on the UWorld **CDO** (/Script/Engine.Default__World),
which has no PersistentLevel. In 4.15 the delegate never saw CDOs. Fixed that one
caller with unchecked `GetWorldSettings(false, false)` + the existing null check.
The other 76 checked call sites remain untouched by design. No sweep.

### M2 caveat retired 2026-07-20 - editor opens WITHOUT gdb

Root cause of the whole driver saga: the old container image was Ubuntu 22.04
with Mesa/RADV 23.2.1 - the HOST driver (Mesa 25.2.3) was never the problem.
New image `ue58-editor:mesa` (Ubuntu 24.04 + kisak-mesa PPA) ships
mesa-vulkan-drivers 26.1.5. On it, with the worldsettings fix above, the editor
starts clean in ~15s: no gdb, no crash, no driver prompt.

Both driver workarounds retired from DefaultEngine.ini [SystemSettings]:
- `r.WarnOfBadDrivers=0` - RADV 26.1.5 passes the denylist check honestly.
- `r.Vulkan.AllowDynamicRendering=0` - was never applying anyway (deferred dummy
  CVar); the successful runs used dynamic rendering on the new driver.
Also renamed 4x `r.TranslucencyVolumeBlur` -> `r.TranslucencyLightingVolume.Blur`
in DefaultScalability.ini (5.7 rename; was a handled ensure on every startup).

## Unverified-edit categories (no compiler has read these)

- ~18 files under `#if !UE_SERVER` edited by sweep, never compiled — the client
  target has never been built.
- Anything under `WITH_EDITOR`, and both editor modules.
- ~~Every engine call substituted for a raw member write whose 5.8 body was not
  read.~~ **Audit completed 2026-07-19 — see next section.**

## Desk audit of engine-call substitutions (2026-07-19)

Method: read the 5.8 body in `ue58-src`, grep every port call site, compare with
the 4.15 original. Verdicts:

| Engine call | 5.8 body | Sites | Verdict |
|---|---|---|---|
| `AActor::TearOff()` | net-mode gated, NotifyActorTearOff (Actor.cpp:3345) | 5 | **BROKEN in standalone — fixed, see section 1** |
| `MarkComponentsAsGarbage(bool)` | virtual (Actor.h:3291); OnComponentDestroyed + MarkAsGarbage, same shape as 4.15 MarkComponentsAsPendingKill | 1 override (UTWeaponAttachment.h:179), signature matches, calls Super | OK |
| `SetReplicatingMovement` | raw write + MARK_PROPERTY_DIRTY (Actor.cpp) | 0 yet; 11 raw `bReplicateMovement =` ctor writes still to port | safe substitution when census reaches them |
| `APlayerState::SetScore/SetIsInactive/SetIsSpectator/SetIsOnlyASpectator` | raw write + dirty-mark, no conditionals (PlayerState.cpp) | 7/2/0/3 | OK — faithful |
| `AWorldSettings::SetPauserPlayerState` | inline virtual raw write (WorldSettings.h:936) | 4 | OK — faithful to 4.15 `Pauser =` |
| `AActor::SetInstigator` | raw write + dirty-mark | 5 | OK |
| `SetRelativeRotation_Direct` / `SetRelativeScale3D_Direct` | raw field write, **no UpdateComponentToWorld** (SceneComponent.h) | 10 | OK — every site was a raw `RelativeRotation/Scale3D =` write in 4.15; where 4.15 relied on a later transform update the port preserves it (e.g. UTCarriedObject.cpp OnRep attach block keeps the explicit `UpdateComponentToWorld()`) |
| raw `RelativeLocation =` upgraded to full `SetRelativeLocation` | MoveComponent, sweep=false, overlap update | UTDroppedAmmoBox.h:22 (ctor), UTProjectile.cpp:143/157/501/506 (no-collision visual comp) | OK — no semantic change; UTCarriedObject.cpp:1055 switched to `_Direct` to exactly match 4.15 |
| `GetReplicatedMovement_Mutable()` | marks ReplicatedMovement dirty on every call (Actor.cpp:6963); unlike `SetReplicatedMovement` it does NOT call `UpdateReplicatePhysicsCondition()` on bRepPhysics change (Actor.cpp:6969) | 12 | 2 reader sites fixed to const `GetReplicatedMovement()`; bRepPhysics writes tagged `UE5-PORT-DEFERRED(repphysics)` — benign while these actors never simulate physics |

## `repphysics` — bRepPhysics writes skip UpdateReplicatePhysicsCondition. Benign, tagged.

`AUTCarriedObject::GatherCurrentMovement` and `AUTProjectile::OnRep_UTProjReplicatedMovement`
force `bRepPhysics = false` through `GetReplicatedMovement_Mutable()`. If either actor ever
gains a physics-simulating root, the replicate-physics custom condition will go stale on the
server. Tagged at both sites.

## M3 attempt 2026-07-20 - DM-Outpost23 loads and renders; editor then freezes

**What works.** With the content tree bind-mounted, the editor loads
`/Game/RestrictedAssets/Maps/DM-Outpost23` from the command line: **5832 actors**
in the Outliner, level geometry, lighting, character meshes and team colors all
render in the perspective viewport. Screenshots captured. Zero asserts, zero
fatals, no crash. The 4.15 package format is read by the 5.8 editor without a
conversion pass. Example_Map loads the same way.

Load errors are few and benign so far:
- Example_Map: 16 load errors, all `CreateExport: Failed to load Outer` for
  `MatineeActor_0` / `InterpData_0` - the expected Matinee casualty. The map
  loads without them.
- DM-Outpost23: **3** load errors (M_86D_Robot_* materials referencing
  /Game/EpicInternal/ textures that were never shipped in the extracted content).

### OPEN: `occlusion-query-deadlock` - render thread hangs on RADV

After the map loads, the editor stops advancing: log stops, viewport stops
repainting, main thread parks in a futex. gdb (attach with symbols) shows the
render thread deadlocked:

    RenderThread 0
      FGPUOcclusionSerial::AddPrimitives          SceneVisibility.cpp:3507
      FGPUOcclusionPacket::OcclusionCullPrimitive
      RHIGetRenderQueryResult(..., bWait=true)    DynamicRHI.h:1210
      FVulkanDynamicRHI::RHIGetRenderQueryResult  VulkanQuery.cpp:262
      FTaskBase::WaitWithNamedThreadsSupport      TaskPrivate.cpp:242   <- never returns

A blocking wait on a Vulkan occlusion query result that never completes on RADV
26.1.5 / Radeon 680M. Not a UT code path - this is engine renderer code, and
`r.HZBOcclusion=0` (which forces the hardware-query path over HZB) is the
**engine's own default** in BaseDeviceProfiles.ini:352, not a UT deviation. So
this is an engine/driver interaction, not port debt in the strict sense, but it
blocks M4.

Launching with `-ExecCmds="r.AllowOcclusionQueries 0"` gets visibly further -
materials resolve, characters render correctly team-colored red/blue, the
"Sky Light waiting on Shaders" banner clears, and the window still repaints on
resize minutes after the log goes quiet - but it still stalls. Note the ExecCmd
applies only after engine init, so occlusion queries are live during load;
setting it in [SystemSettings] instead is the next thing to try, then
`r.HZBOcclusion=1`.

Confounder to rule out first: this box is compiling ~23k assets for the first
time (last HUD read "Preparing Textures (710) / Animation Sequences (852) /
Static Meshes (111)") on a 6800U iGPU with no shared DDC. Some of the apparent
freeze is genuine work. The occlusion backtrace is real and independent of that,
but the two need separating before concluding.

**M4 (PIE a match) not reached.** Input automation now available on the box for
the next session: `wtype` and `xdotool` installed via nix profile;
`hyprctl dispatch focuswindow/fullscreen` works for window management. Slate
windows ignore WM close requests - move them offscreen with
`hyprctl dispatch movewindowpixel` instead.

### `occlusion-query-deadlock` update, same day - CVar applied properly, stall moved

Setting `r.AllowOcclusionQueries=0` in `[SystemSettings]` (not `-ExecCmds`, which
lands after engine init and so leaves queries live through the whole load) is a
clear improvement and is now committed to DefaultEngine.ini:

- Confirmed applied: `LogConfig: Set CVar [[r.AllowOcclusionQueries:0]]`.
- The editor then ran **continuously for minutes** with the map loaded - frame
  counter advancing in the log, successive screenshots differing.
- **DM-Outpost23 renders fully**: red/blue team characters with correct PBR
  materials, level signage and decals, the UT lineup marker, FlakAmmoPickup /
  LinkAmmoPickup actors listed in the Outliner, 5832 actors, "All Saved".
  This is the M3 screenshot.

It still eventually stalls, but in a **different place**. gdb (symbolized) on the
stalled process:

    RHIThread
      FVulkanContextCommon::FlushCommands        VulkanContext.cpp:153
      FBaseGraphTask::Wait                       TaskGraphInterfaces.h:576
      FTaskBase::WaitWithNamedThreadsSupport     TaskPrivate.cpp:242   <- parked

So the wait moved from "occlusion query result" to "command buffer flush" - both
are waits on GPU completion. Render thread and main thread park behind it.

**Do not call this a deadlock yet.** Evidence against:
- `journalctl -k` shows **no amdgpu resets, ring timeouts or GPU faults** over
  the whole session. A wedged GPU would normally log one.
- The viewport HUD at the last live frame read "LIGHTING NEEDS TO BE REBUILT
  (10309 unbuilt objects)" alongside thousands of assets still compiling, on a
  Radeon 680M iGPU with a cold DDC. Enormous genuine GPU work is in flight.

The honest reading is one of: (a) a real fence/submission deadlock in the 5.8
Vulkan RHI on RADV, or (b) the iGPU is simply saturated and progress is
pathological rather than stopped. Separating them is the first job next session.
Cheapest discriminators, in order:
1. Let one run sit for an hour untouched and diff frame counters - slowness
   shows progress, deadlock does not.
2. Warm the DDC first (`-run=DerivedDataCache -fill`) so the load is not
   competing with the compile.
3. Build lighting, or load a smaller map (DM-Chill) to cut GPU load, and see if
   the stall point moves with scene complexity - it should if this is (b).
4. Only then suspect the RHI.

**M4 (PIE a match) still not reached** - PIE could not be started while the
editor was in a stalled window. Both `xdotool key alt+p` and a direct click on
the toolbar Play button were delivered (X focus confirmed) with no effect.
