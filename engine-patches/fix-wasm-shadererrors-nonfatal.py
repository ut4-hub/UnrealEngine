import io, sys
F = "/mnt/vms/ss-build/UnrealEngine/Engine/Source/Runtime/Engine/Private/ShaderCompiler/ShaderCompiler.cpp"
s = io.open(F, encoding="utf-8").read()
old = ("bool AreShaderErrorsFatal()\n"
       "{\n"
       "\treturn CVarAreShaderErrorsFatal.GetValueOnAnyThread();\n"
       "}\n")
new = ("bool AreShaderErrorsFatal()\n"
       "{\n"
       "#if PLATFORM_WASM\n"
       "\t// WebGPU bring-up: the SM5 material cook can't complete every default-material\n"
       "\t// permutation (Nanite/VSM/VS-UAV shaders are WGSL-incompatible). Never fatal on a\n"
       "\t// shader error -> the engine boots with a degraded default material and the Slate\n"
       "\t// menu renders via global shaders. Covers Material.cpp:2779 et al.\n"
       "\treturn false;\n"
       "#else\n"
       "\treturn CVarAreShaderErrorsFatal.GetValueOnAnyThread();\n"
       "#endif\n"
       "}\n")
if "WebGPU bring-up: the SM5 material cook can't complete" in s:
    print("already patched"); sys.exit(0)
if old not in s:
    print("anchor not found", file=sys.stderr); sys.exit(1)
s = s.replace(old, new, 1)
io.open(F, "w", encoding="utf-8").write(s)
print("patched AreShaderErrorsFatal -> false on wasm")
