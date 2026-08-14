#!/usr/bin/env python3
# SM5 MATERIAL-SURVIVAL FIX (2026-08-13): disable Nanite for SP_WEBGPU_SM5.
#
# After pivoting the cook to SM5 (to match the closed RHI), WorldGridMaterial
# failed again -- but on Nanite this time. The SM5 DDPI had bSupportsNanite=true
# (an incomplete "Nanite Phase 2/3" WIP with emulated 64-bit image atomics), so
# every material compiled Nanite shaders (FMicropolyRasterizeCS), which fail on
# WebGPU: NaniteWritePixel.ush hits UNKNOWN_ATOMIC_PLATFORM and Tint ICEs on the
# image-atomic SPIR-V ops (opcode 60, 617x). Those failures sink WorldGridMaterial
# (uexp 358 bytes, no inline shaders) and balloon cook time.
#
# WebGPU can't do the 64-bit image atomics Nanite needs, and the menu doesn't use
# Nanite, so disable it: bSupportsNanite=false + bSupportsUInt64ImageAtomics=false
# for SP_WEBGPU_SM5. Materials then compile only their non-Nanite shaders (already
# DDC-cached) -> WorldGridMaterial's shader map assembles -> inline shaders present.
#
# Config-only (DataDrivenPlatformInfo.ini) -> recook (DDC-served, fast) + regen the
# bootstrap so the wasm runtime sees the same Nanite-off DDPI. No rebuild.
import io, sys

F = "/mnt/vms/ss-build/UnrealEngine/Engine/Platforms/SimplyStream/Config/DataDrivenPlatformInfo.ini"
s = io.open(F, encoding="utf-8").read()
n = 0
if "bSupportsNanite=true" in s:
    s = s.replace("bSupportsNanite=true", "bSupportsNanite=false", 1); n += 1
if "bSupportsUInt64ImageAtomics = true" in s:
    s = s.replace("bSupportsUInt64ImageAtomics = true", "bSupportsUInt64ImageAtomics = false", 1); n += 1
io.open(F, "w", encoding="utf-8").write(s)
print(f"disabled Nanite + UInt64 image atomics for SP_WEBGPU_SM5 ({n} flags flipped)")
if n == 0:
    print("(note: already flipped or flags not found)", file=sys.stderr)
