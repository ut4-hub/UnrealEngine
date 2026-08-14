import io, sys
F = "/mnt/vms/ss-build/UnrealEngine/Engine/Source/Runtime/DawnRHI/Private/DawnDynamicRHI.cpp"
s = io.open(F, encoding="utf-8").read()
if "emscripten_webgpu_get_device" in s:
    print("already patched"); sys.exit(0)

# 1) forward-decl emscripten_webgpu_get_device (wasm)
anchor_init = "void FDawnDynamicRHI::InitDawnDevice()\n{\n"
fwd = ('#if DAWNRHI_WASM\n'
       'extern "C" WGPUDevice emscripten_webgpu_get_device(void);\n'
       '#endif\n\n'
       'void FDawnDynamicRHI::InitDawnDevice()\n{\n')
if anchor_init not in s: print("init anchor missing", file=sys.stderr); sys.exit(1)
s = s.replace(anchor_init, fwd, 1)

# 2) wasm instance/device path
inst_old = ('\tWGPUInstanceFeatureName RequiredFeatures[] = { WGPUInstanceFeatureName_TimedWaitAny };\n'
            '\tWGPUInstanceDescriptor InstanceDesc = {};\n'
            '\tInstanceDesc.requiredFeatureCount = 1;\n'
            '\tInstanceDesc.requiredFeatures = RequiredFeatures;\n'
            '\tInstance = wgpuCreateInstance(&InstanceDesc);\n'
            '\tcheckf(Instance, TEXT("DawnRHI: wgpuCreateInstance failed"));\n')
inst_new = ('#if DAWNRHI_WASM\n'
            '\t// wasm/emdawnwebgpu, non-PROXY_TO_PTHREAD build: emdawnwebgpu rejects the\n'
            '\t// TimedWaitAny instance feature (-> null instance), and a blocking waitAny on\n'
            '\t// the main thread would deadlock the browser event loop. Use the device the page\n'
            '\t// pre-acquired in JS (Module.preinitializedWebGPUDevice -> emscripten_webgpu_get_device),\n'
            '\t// skipping instance-feature/adapter/requestDevice entirely.\n'
            '\t{\n'
            '\t\tWGPUInstanceDescriptor InstanceDesc = {};\n'
            '\t\tInstance = wgpuCreateInstance(&InstanceDesc);\n'
            '\t\tcheckf(Instance, TEXT("DawnRHI: wgpuCreateInstance failed"));\n'
            '\t\tDevice = emscripten_webgpu_get_device();\n'
            '\t\tcheckf(Device, TEXT("DawnRHI: emscripten_webgpu_get_device null (Module.preinitializedWebGPUDevice unset?)"));\n'
            '\t\tQueue = wgpuDeviceGetQueue(Device);\n'
            '\t\treturn;\n'
            '\t}\n'
            '#else\n'
            '\tWGPUInstanceFeatureName RequiredFeatures[] = { WGPUInstanceFeatureName_TimedWaitAny };\n'
            '\tWGPUInstanceDescriptor InstanceDesc = {};\n'
            '\tInstanceDesc.requiredFeatureCount = 1;\n'
            '\tInstanceDesc.requiredFeatures = RequiredFeatures;\n'
            '\tInstance = wgpuCreateInstance(&InstanceDesc);\n'
            '\tcheckf(Instance, TEXT("DawnRHI: wgpuCreateInstance failed"));\n'
            '#endif\n')
if inst_old not in s: print("instance block missing", file=sys.stderr); sys.exit(1)
s = s.replace(inst_old, inst_new, 1)

# 3) shader platform in Init()
plat_old = '\tGMaxRHIShaderPlatform = SP_NumPlatforms; // Stage 1: no engine shader-platform mapping yet.\n'
plat_new = '\tGMaxRHIShaderPlatform = (EShaderPlatform)42; // SP_WEBGPU_SM5 (the game\'s SM5 cook platform) so cooked shaders resolve\n'
if plat_old not in s: print("platform line missing", file=sys.stderr); sys.exit(1)
s = s.replace(plat_old, plat_new, 1)

io.open(F, "w", encoding="utf-8").write(s)
print("patched DawnDynamicRHI.cpp: wasm pre-initialized device + SP_WEBGPU_SM5")
