import io, sys
F = "/mnt/vms/ss-build/UnrealEngine/Engine/Plugins/Runtime/Synthesis/Source/Synthesis/Private/UI/SynthKnobStyle.cpp"
s = io.open(F, encoding="utf-8").read()
old = '\t\t\tFString SynthesisPluginBaseDir = IPluginManager::Get().FindPlugin(TEXT("Synthesis"))->GetBaseDir();\n'
new = ('\t\t\t// WebGPU bring-up: guard null FindPlugin (plugin not registered at runtime).\n'
       '\t\t\tTSharedPtr<IPlugin> SynthPlugin = IPluginManager::Get().FindPlugin(TEXT("Synthesis"));\n'
       '\t\t\tif (!SynthPlugin.IsValid()) { return; }\n'
       '\t\t\tFString SynthesisPluginBaseDir = SynthPlugin->GetBaseDir();\n')
if "WebGPU bring-up: guard null FindPlugin" in s:
    print("already patched"); sys.exit(0)
if old not in s:
    print("anchor not found", file=sys.stderr); sys.exit(1)
io.open(F,"w",encoding="utf-8").write(s.replace(old,new,1))
print("patched SynthKnobStyle LoadImages: guard null FindPlugin")
