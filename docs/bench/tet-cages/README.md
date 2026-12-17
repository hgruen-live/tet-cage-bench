# GPU-resident tet cages

This experimental branch adds two optional ways to generate the geometry metadata used by animated tetrahedral cages. The original CPU path remains the default. The branch starts at 7e31888e58e86981abd18fd517e1f246bcd7fa17.

## Running the renderer experiment

Build a Windows Release template with the standard Berlenga dependencies. For these measurements the build command was

```powershell
python -m SCons platform=windows target=template_release optimize=speed module_godot_physx_enabled=no use_streamline=no d3d12=no accesskit=no angle=no -j12
```

Set `$env:BERLENGA_GPU_ROWS="2"` before launching the grass benchmark. Use 0 for CPU generation, 1 for GPU expansion, or 2 for shader lookup. Restart the process between runs. Keep `--tet-cages` enabled in all three modes. The renderer switch controls metadata generation independently of the animation policy.

The measurements below used a separate instrumented build, a packed grass scene with the PhysX reference resolved dynamically and bilinear scaling, and the following arguments after the executable name.

```text
--verbose --rendering-driver vulkan --fixed-fps 60 -- --bamboo --bamboo-shot --realtime=1 --frames=60 --time-frames=120 --tet-cages --out=view.png
```

The branch omits local Vulkan tracing tools and profiling prints. The CSV files report measurements from the instrumented builds. Internal timing counters are in milliseconds where labeled, and upload sizes are in bytes unless labeled MiB.

## CPU versus GPU generation

In the first pair of runs, GPU expansion reduced median frame time from 149.20 to 70.71 ms. Dynamic geometry and motion uploads including group descriptors fell from 342.48 to 5.12 MiB per frame. GPU TLAS time increased from 5.84 to 9.92 ms. Dynamic updates differed slightly and the mean absolute RGB difference was 3.04/255, so exact output equivalence remains unresolved. See [CPU versus GPU measurements](cpu-vs-gpu.csv). For the GPU path add gpu_upload and gpu_templates in bytes to the dynamic row volume reported in row_MiB after converting units.

## Design

A 48-byte group description drives the existing GPU cage transform dispatch. Instead of storing 160 bytes of geometry and four bytes of motion index per logical tet, mode 2 emits one descriptor in a geometry slot per 64 consecutive tets within a group. It copies each unique cached template once per frame on the GPU into the same shader-visible buffer. The template source remains resident. No full per-instance tet table is created. The hit shader combines the page's material, flags, instance data, layers and uniforms with the matching template. Reads of material indices, layers, uniforms and motion can skip the second fetch.

Bit 23 of the custom index marks an indirect page. Bits 6–22 identify its absolute slot, and bits 0–5 select the tet. This experimental ABI limits ordinary indices to 23 bits in all modes and requires the ordinary prefix plus pages to fit in 131,072 slots in mode 2. Overflow rejects the view. A production version needs a fallback. Only the explicit meadow was exercised. Debug views, strict validation, other scenes and other devices are untested.

## Measurement

RTX 5090 Laptop GPU, Vulkan Release, no PhysX or DLSS, 96 m meadow, 640×360, fixed simulation step, 120 timed frames per run, default capture budget. The first pair ran indirect first and the second reversed the order. Both paths use the same shader binary including the index tag test. The timer in the benchmark uses the sorted midpoint while stages.csv uses the average of both middle values. Timings can overlap. Table capacity counts geometry and motion index allocations only. It excludes the separate template cache, descriptors, acceleration structures, instance records and allocator overhead. Dynamic upload covers geometry, motion indices and group descriptors only.


## Separate evidence on animation

The matched-first and matched-reverse audits are from the earlier fd7d944 meadow branch using a conventional TLAS and generous dynamic budgets. Both animated 7,298 near and 5,156 middle surface copies and kept the 12,218 far copies at rest. The 10–15 m band alone switched from full capture and refit to cage animation. The number of refitted triangles fell from 78.02 million to 45.91 million. Median callback time fell from 71.80 and 72.14 ms to 50.30 and 50.13 ms. Peak whole-device memory sampled across startup and rendering fell from 18,526 and 19,870 MiB to 12,382 and 12,381 MiB. This experiment measured equivalent animation coverage. Approximate deformation quality still needs validation. The frame times are independent of the current explicit-cages test and cannot be combined into a single speedup.

## Results

See summary.csv in run order. Both pairs saved 352.94 MiB of geometry and motion capacity and about 319 MiB of peak process-local GPU memory. The cage transform pass dropped from 1.06 to 0.34 ms. Median frame time was 72.78 vs 67.47 ms in the first pair and 67.63 vs 67.55 ms in the reverse pair (indirect vs expanded). The first run spent 4.3 ms more gathering on CPU. No consistent end-to-end speedup. All 480 measured frames had device-local nonempty TLAS inputs. No timed errors or template uploads. Each run logged 16 null-mesh errors during startup and one invalid ID at shutdown.

Capture mean absolute RGB differences were 0.161 and 0.102 on a 0–255 scale, within the variation of repeat runs (0.118 and 0.200). Individual pixels differed by up to 226. Temporal equivalence remains unverified.
## Running the matched animation comparison

Use a separate checkout for the historical experiment. From the root of this branch, run the following in PowerShell with Python 3.10+, SCons, the Windows toolchain and nvidia-smi available. The runner samples device memory and stops at 93% usage. A large allocation can cross that threshold between samples.

```powershell
git clone https://github.com/pcanilho/berlenga.git berlenga
git -C berlenga checkout fd7d944c16d82b0b1ad429c0d5d6165300669b59
git -C berlenga apply ../docs/bench/tet-cages/matched/meadow-engine.patch
Push-Location berlenga
foreach ($target in 'editor','template_release') {
    python -m SCons platform=windows target=$target optimize=speed module_godot_physx_enabled=no use_streamline=no d3d12=no accesskit=no angle=no -j12
}
Pop-Location
python docs/bench/tet-cages/matched/run_pairs.py berlenga/bin/godot.windows.template_release.x86_64.exe meadow-results --bands 10 15 --pairs 2
python docs/bench/tet-cages/matched/analyze_bands.py meadow-results
```

The matched patch belongs only on the historical checkout. Leave its changes uncommitted because the runner checks the base revision. See [first audit](matched-first.json) and [reverse audit](matched-reverse.json).
