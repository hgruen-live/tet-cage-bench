"""Run from the workspace. Requires Python 3.10+ and a built Berlenga executable."""
import os, argparse, csv, json, math, statistics, subprocess
from pathlib import Path

REV = "fd7d944c16d82b0b1ad429c0d5d6165300669b59"
FIELDS = "index callback_us gpu_frame pairs samples trace_ns pending instances builds refits updated held limited".split()

def summarize(log, count):
    rows = [list(map(int, line[8:].split(","))) for line in log.splitlines() if line.startswith("TET_ROW ")]
    if len(rows) != count or any(len(r) != len(FIELDS) or r[0] != i or r[1] <= 0 or r[3] != 1 or min(r[4:6]) <= 0 or r[6] for i,r in enumerate(rows)):
        raise ValueError("Incomplete frames, ambiguous GPU markers or pending surfaces. Inspect log.")
    if any(b[2] != a[2]+1 for a,b in zip(rows,rows[1:])) or len({r[4] for r in rows}) != 1:
        raise ValueError("GPU frame gap or variable sample count")
    result = {"samples":rows[0][4]}
    for key, col, divisor in [("callback",1,1000),("trace",5,1e6)]:
        values = sorted(r[col]/divisor for r in rows)
        result[key+"_median_ms"] = statistics.median(values)
        result[key+"_p95_ms"] = values[math.ceil(.95*count)-1]
    return rows, result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exe",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--repo",type=Path,default=Path("berlenga"))
    parser.add_argument("--pairs",type=int,default=3)
    parser.add_argument("--frames",type=int,default=120)
    parser.add_argument("--metrics-only", action="store_true")
    parser.add_argument("--compact",action="store_true")
    parser.add_argument("--medium",action="store_true")
    parser.add_argument("--width",type=int,choices=range(64,97))
    parser.add_argument("--conventional",action="store_true")
    parser.add_argument("--meadow-ab",action="store_true")
    parser.add_argument("--bands",type=float,nargs=2,metavar=("NEAR","FAR"))
    parser.add_argument('--cages-first',action='store_true')
    args = parser.parse_args()
    if args.bands:
        if not 0 < args.bands[0] < args.bands[1] <= 1000:parser.error("Expect 0 < NEAR < FAR <= 1000")
        args.meadow_ab=True
        os.environ.update(BERLENGA_BAND_NEAR=str(args.bands[0]),BERLENGA_BAND_FAR=str(args.bands[1]))
    else:
        for key in ["BERLENGA_BAND_NEAR","BERLENGA_BAND_FAR"]:os.environ.pop(key,None)
    if args.meadow_ab:
        if not (args.bands or args.width or args.compact or args.medium): parser.error("Choose --compact, --medium or --width")
        args.metrics_only=args.conventional=True
        os.environ["BERLENGA_CAGE_COUNTS"]="1"
        for key in ["BERLENGA_BENCH_ALL_CAGES","BERLENGA_TET_PROFILE","BERLENGA_BENCH_BLAS","BERLENGA_TIGHT_TLAS"]:
            os.environ.pop(key,None)
    if args.medium and args.compact:
        parser.error("Choose one size")
    exe = args.exe.resolve(strict=True)
    root = args.output.resolve()
    repo = args.repo.resolve()
    if min(args.frames,args.pairs)<1:
        parser.error("Positive counts required")
    def git(*cmd):
        return subprocess.check_output(["git","-C",str(repo),*cmd])
    if git("rev-parse","HEAD").decode().strip()!=REV:
        parser.error("Expected pinned checkout")
    root.mkdir(parents=True,exist_ok=False)
    (root/"changes.patch").write_bytes(git("diff","HEAD"))
    cache = repo.parent/"work"/"release-cache"
    cache.mkdir(parents=True,exist_ok=True)
    expected = None
    for mode in (["metrics"] if args.metrics_only else ["baseline","metrics"]):
        project = root/mode
        project.mkdir()
        for name in ["project.godot","main.tscn","main.gd"]:
            rel = "docs/bench/grass/"+name
            (project/name).write_bytes(git("show",REV+":"+rel) if mode=="baseline" else (repo/rel).read_bytes())
        if args.conventional:
            config=project/"project.godot"
            config.write_bytes(config.read_bytes()+b"\npathtracing/partitioned_tlas=false\n")
        if args.meadow_ab:
            with config.open('a') as f:
                f.write("pathtracing/cluster_acceleration_structures=false\npathtracing/mesh_lod=false\npathtracing/vertex_capture_mode=0\n")
                if args.bands:f.write("pathtracing/multimesh_merged_blas_max_triangles=0\n")
        script = project/"main.gd"
        script.write_bytes(script.read_bytes().replace(b"var r := PhysXRiver3D.new()", b'var r = ClassDB.instantiate("PhysXRiver3D")'))
        script.write_bytes(script.read_bytes().replace(b"Viewport.SCALING_3D_MODE_DLSS", b"Viewport.SCALING_3D_MODE_BILINEAR"))
        if args.compact:
            script.write_bytes(script.read_bytes().replace(b"var SIZE := 96.0",b"var SIZE := 40.0").replace(b"GROUND = 176.0",b"GROUND = 88.0").replace(b"func _ready() -> void:",b"func _ready() -> void:\n\tseed(42)"))
        if args.medium:
            script.write_bytes(script.read_bytes().replace(b"var SIZE := 96.0",b"var SIZE := 64.0").replace(b"GROUND = 176.0",b"GROUND = 120.0").replace(b"func _ready() -> void:",b"func _ready() -> void:\n\tseed(42)"))
        if args.width:
            script.write_bytes(script.read_bytes().replace(b"var SIZE := 96.0",f"var SIZE := {args.width}.0".encode()).replace(b"GROUND = 176.0",b"GROUND = 120.0").replace(b"func _ready() -> void:",b"func _ready() -> void:\n\tseed(42)"))
        if args.bands and not (args.width or args.medium or args.compact):
            script.write_bytes(script.read_bytes().replace(b"func _ready() -> void:",b"func _ready() -> void:\n\tseed(42)"))
        if args.meadow_ab:
            script.write_bytes(script.read_bytes().replace(b"Viewport.RENDER_INFO_RT_DYNAMIC_BUDGET_LIMITED]:", b"Viewport.RENDER_INFO_RT_DYNAMIC_BUDGET_LIMITED,Viewport.RENDER_INFO_RT_TRIANGLES_BUILT,Viewport.RENDER_INFO_RT_TRIANGLES_REFIT,Viewport.RENDER_INFO_RT_CAPTURED_VERTICES,Viewport.RENDER_INFO_RT_CAPTURE_ARENA_USED_KB]:"))
            if len(FIELDS)==13:FIELDS.extend(["built_tris","refit_tris","vertices","arena_kb"])
        binary = exe
        if "template_release" in exe.name:
            binary = project/exe.name
            import shutil
            shutil.copy2(exe, binary)
            editor = exe.with_name(exe.name.replace("template_release","editor"))
            packer = Path(__file__).with_name("pack_animation.gd" if args.meadow_ab else "pack.gd").resolve()
            subprocess.run([str(editor),"--headless","--path",str(project),"--script",str(packer),"--",str(project/exe.with_suffix(".pck").name)],env=dict(os.environ,APPDATA=str(cache)),check=True,timeout=60)
        for pair in range(1 if mode=="baseline" else args.pairs):
            for cages in ([True,False] if (pair+args.cages_first)%2 else [False,True]):
                run = root/f"{mode}-{pair+1}-{'on' if cages else 'off'}"
                run.mkdir()
                cmd = [str(binary),"--verbose","--rendering-driver","vulkan","--fixed-fps","60","--","--bamboo","--bamboo-shot","--realtime=1","--frames=60",f"--time-frames={args.frames}","--out="+(run/"view.png").as_posix()]
                if args.meadow_ab:
                    if args.bands:
                        cmd[cmd.index("--frames=60")]="--frames=180"
                        cmd.extend(["--set=rendering/pathtracing/dynamic_blas_max_operations:100000","--set=rendering/pathtracing/dynamic_blas_build_triangle_budget:3000000","--set=rendering/pathtracing/dynamic_blas_update_triangle_budget:100000000"])
                    else:cmd.append("--rt-unbudgeted")
                    if args.bands:
                        (run/"bands.json").write_text(json.dumps(dict(near=args.bands[0],far=args.bands[1],cages=cages)))
                    elif cages:os.environ["BERLENGA_BENCH_ALL_CAGES"]="1"
                    else:
                        os.environ.pop("BERLENGA_BENCH_ALL_CAGES",None)
                        cmd.append("--set=rendering/pathtracing/vertex_capture_rest_distance:0.0")
                if cages:
                    cmd.append("--tet-cages")
                if mode=="metrics":
                    cmd.append("--tet-metrics")
                (run/"command.json").write_text(json.dumps(cmd,indent=2))
                print(run,flush=True)
                with (run/"run.log").open("wb") as stream:
                    if not args.width and not args.meadow_ab:
                        subprocess.run(cmd,cwd=project,env=dict(os.environ, APPDATA=str(cache)),stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=1200)
                    else:
                        import time
                        with (run/"memory.csv").open("w") as mem, subprocess.Popen(cmd,cwd=project,env=dict(os.environ,APPDATA=str(cache)),stdout=stream,stderr=subprocess.STDOUT) as proc:
                            start=time.monotonic()
                            print("seconds,used_mib,total_mib",file=mem)
                            try:
                                while proc.poll() is None:
                                    used,total=map(int,subprocess.check_output(["nvidia-smi","-i","0","--query-gpu=memory.used,memory.total","--format=csv,noheader,nounits"],timeout=10).split(b","))
                                    t=time.monotonic()-start
                                    print(f"{t:.2f},{used},{total}",file=mem,flush=True)
                                    if used>=total*(.93 if args.bands else .95) or t>1200:
                                        raise RuntimeError(f"Stopped at {used}/{total} MiB after {t:.1f}s")
                                    time.sleep(.25 if args.bands else 1)
                            finally:
                                if proc.poll() is None:
                                    proc.kill()
                            if proc.returncode:
                                raise RuntimeError(f"Exit {proc.returncode} in {run}")
                log = (run/"run.log").read_text(errors="replace")
                if args.conventional and ("TET_BUILD partitioned=0" not in log or "TET_BUILD partitioned=1" in log):
                    raise RuntimeError(f"Conventional TLAS unverified in {run}. Enable BERLENGA_CAGE_COUNTS.")
                if "GRASS_REALTIME " not in log or "SCRIPT ERROR" in log or not (run/"view.png").is_file():
                    raise RuntimeError(f"Missing timing or image, or script error in {run}")
                if mode=="metrics":
                    rows, stats = summarize(log,args.frames)
                    with (run/"frames.csv").open("w",newline="") as stream:
                        writer = csv.writer(stream)
                        writer.writerow(FIELDS)
                        writer.writerows(rows)
                    (run/"summary.json").write_text(json.dumps(stats,indent=2))
                    if args.meadow_ab and not args.bands and any(r[11] or r[12] for r in rows):
                        raise RuntimeError("Held or budget-limited surfaces. Exclude these results.")
                    if expected is not None and stats["samples"] != expected:
                        raise ValueError("Sample counts differ across runs")
                    expected = stats["samples"]

    if args.bands:
        from analyze_bands import audit
        audit(root)

if __name__ == "__main__":
    main()












