import io, sys
F = "/mnt/vms/ss-build/UnrealEngine/Engine/Plugins/Runtime/Synthesis/Source/Synthesis/Private/UI/SynthSlateStyle.cpp"
s = io.open(F, encoding="utf-8").read()
old = ('''	if (!StyleInstance.IsValid())
	{
		StyleInstance = MakeShareable(new FSlateStyleSet("SynthesisStyle"));
		StyleInstance->SetContentRoot(IPluginManager::Get().FindPlugin(TEXT("Synthesis"))->GetBaseDir() / TEXT("Resources"));

		FSlateStyleRegistry::RegisterSlateStyle(*StyleInstance);
	}''')
new = ('''	if (!StyleInstance.IsValid())
	{
		// WebGPU bring-up: the plugin's code is statically linked (CDOs construct) but the
		// plugin may not be registered with the manager at runtime, so FindPlugin returns
		// null and ->GetBaseDir() null-derefs (out-of-bounds crash). Guard it.
		TSharedPtr<IPlugin> SynthPlugin = IPluginManager::Get().FindPlugin(TEXT("Synthesis"));
		if (!SynthPlugin.IsValid())
		{
			return;
		}
		StyleInstance = MakeShareable(new FSlateStyleSet("SynthesisStyle"));
		StyleInstance->SetContentRoot(SynthPlugin->GetBaseDir() / TEXT("Resources"));

		FSlateStyleRegistry::RegisterSlateStyle(*StyleInstance);
	}''')
if "WebGPU bring-up: the plugin's code is statically linked" in s:
    print("already patched"); sys.exit(0)
if old not in s:
    print("anchor not found", file=sys.stderr); sys.exit(1)
io.open(F,"w",encoding="utf-8").write(s.replace(old,new,1))
print("patched FSynthSlateStyleSet::Initialize: guard null FindPlugin")
