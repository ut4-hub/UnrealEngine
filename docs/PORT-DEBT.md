# Port debt ledger

Grep tag: `UE5-PORT-DEFERRED`. Anything that COMPILES but is wrong at runtime
goes here. The census loop cannot see these — that is the whole point.

## 1. `tearoff` — TearOff() is net-mode gated. **5 sites. Highest severity.**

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

## 2. `movementbase` — AUTCharacter::SetBase is dead. 52 sites.

5.8 routes base changes through the `FMovementBaseInterfaceData*` overload; the
`UPrimitiveComponent*` form UT4 overrides is a deprecated forwarder the engine
never calls. Lifts and elevators break silently.

## 3. `movementbase` — ClientAdjustPosition_Implementation is dead.

Same cause. Client-side movement correction silently stops arriving; manifests as
desync, not as an error. Tagged at UTCharacterMovement.h:705.

## Unverified-edit categories (no compiler has read these)

- ~18 files under `#if !UE_SERVER` edited by sweep, never compiled — the client
  target has never been built.
- Anything under `WITH_EDITOR`, and both editor modules.
- Every engine call substituted for a raw member write whose 5.8 *body* was not
  read. TearOff proves this audit was not done. Re-check: MarkComponentsAsGarbage,
  SetReplicatingMovement, SetIsInactive, SetPauserPlayerState, SetScore, and the
  `_Direct` family.
