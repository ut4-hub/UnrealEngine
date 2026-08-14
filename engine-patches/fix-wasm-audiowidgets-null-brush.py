import io, sys
F = "/mnt/vms/ss-build/UnrealEngine/Engine/Plugins/Runtime/AudioWidgets/Source/AudioWidgets/Private/AudioWidgetsStyle.cpp"
s = io.open(F, encoding="utf-8").read()
old = ('void FAudioWidgetsStyle::SetResources()\n'
       '{\n'
       '\tSet(AudioWidgetsStylePrivate::ScrubHandleBrushName, new FSlateBoxBrush(LoadObject<UTexture2D>(nullptr, TEXT("/AudioWidgets/Resources/ScrubHandleDown_Clamped.ScrubHandleDown_Clamped")), FMargin(6.f / 13.f, 3.f / 12.f, 6.f / 13.f, 7.f / 12.f)));\n'
       '}\n')
new = ('void FAudioWidgetsStyle::SetResources()\n'
       '{\n'
       '\t// WebGPU bring-up: guard the null texture. If the resource is missing (menu-subset\n'
       '\t// cook), LoadObject returns null and FSlateBoxBrush(null) crashes Slate when drawn.\n'
       '\tif (UTexture2D* ScrubTex = LoadObject<UTexture2D>(nullptr, TEXT("/AudioWidgets/Resources/ScrubHandleDown_Clamped.ScrubHandleDown_Clamped")))\n'
       '\t{\n'
       '\t\tSet(AudioWidgetsStylePrivate::ScrubHandleBrushName, new FSlateBoxBrush(ScrubTex, FMargin(6.f / 13.f, 3.f / 12.f, 6.f / 13.f, 7.f / 12.f)));\n'
       '\t}\n'
       '}\n')
if "WebGPU bring-up: guard the null texture" in s:
    print("already patched"); sys.exit(0)
if old not in s:
    print("anchor not found", file=sys.stderr); sys.exit(1)
io.open(F, "w", encoding="utf-8").write(s.replace(old, new, 1))
print("patched AudioWidgetsStyle: guard null ScrubHandle texture")
