import io, sys
F = "/mnt/vms/ss-build/UnrealEngine/Engine/Plugins/Runtime/Synthesis/Source/Synthesis/Private/UI/SynthSlateStyle.cpp"
s = io.open(F, encoding="utf-8").read()
if "STILL create" in s:
    print("already create+register variant"); sys.exit(0)
old = ('''		TSharedPtr<IPlugin> SynthPlugin = IPluginManager::Get().FindPlugin(TEXT("Synthesis"));
		if (!SynthPlugin.IsValid())
		{
			return;
		}
		StyleInstance = MakeShareable(new FSlateStyleSet("SynthesisStyle"));
		StyleInstance->SetContentRoot(SynthPlugin->GetBaseDir() / TEXT("Resources"));

		FSlateStyleRegistry::RegisterSlateStyle(*StyleInstance);''')
new = ('''		// WebGPU: plugin statically linked but not registered -> FindPlugin null. STILL create
		// and register the (empty) set so GetWidgetStyle<> resolves to defaults; skip content root.
		StyleInstance = MakeShareable(new FSlateStyleSet("SynthesisStyle"));
		TSharedPtr<IPlugin> SynthPlugin = IPluginManager::Get().FindPlugin(TEXT("Synthesis"));
		if (SynthPlugin.IsValid())
		{
			StyleInstance->SetContentRoot(SynthPlugin->GetBaseDir() / TEXT("Resources"));
		}

		FSlateStyleRegistry::RegisterSlateStyle(*StyleInstance);''')
if old not in s:
    print("anchor not found", file=sys.stderr); sys.exit(1)
io.open(F,"w",encoding="utf-8").write(s.replace(old,new,1))
print("re-patched: create+register empty set")
