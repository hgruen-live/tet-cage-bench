import csv,json,re,statistics,sys
from pathlib import Path

def audit(root):
    results={}
    for off in sorted(root.glob("metrics-*-off")):
        reference=None
        for enabled,d in enumerate([off,off.with_name(off.name[:-3]+"on")]):
            log=(d/"run.log").read_text(errors="replace").splitlines()
            frames={}
            current=None
            for line in log:
                if line.startswith("MEADOW_BANDS "):
                    _,i,*groups=line.split()
                    current=int(i)
                    frames[current]=([tuple(map(int,g.split(","))) for g in groups],[])
                if current is not None and line.startswith("TET_BUILD "):
                    frames[current][1].append(dict((k,int(v)) for k,v in re.findall(r"(\w+)=(\d+)",line)))
            rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader((d/"frames.csv").open())]
            config=json.loads((d/"bands.json").read_text())
            camera=[s for s in log if s.startswith("GRASS_BAMBOO_VIEW")]
            if not camera or config.pop("cages")!=bool(enabled) or not rows: raise ValueError(d)
            signature=[camera,config]
            records=[]
            for r in rows:
                i=r["gpu_frame"]
                groups,builds=frames[i]
                counts=[g[0] for g in groups]
                n,m,f=counts
                jobs=m*enabled
                if (min(counts)<=0 or [g[2:4] for g in groups]!=[(n,0),(m-jobs,jobs),(0,0)]
                    or not builds or any(b["partitioned"] or b["jobs"]!=jobs or bool(b["gpu_records"])!=bool(jobs) for b in builds)
                    or any(r[k] for k in ("pending","held","limited"))):
                    raise ValueError((d,i,groups,builds,r))
                signature.append((i,r["samples"],[g[:2]+g[4:] for g in groups]))
                records.append(builds[-1]["gpu_records"])
            if reference and reference!=signature: raise ValueError("Unmatched camera, bands, frame tags, samples or geometry signatures")
            reference=signature
            results[d.name]=dict(json.loads((d/"summary.json").read_text()),frames=len(rows),copies_by_band=counts,
                median_records=statistics.median(records),median_refit_triangles=statistics.median(r["refit_tris"] for r in rows),
                peak_device_mib=max(int(r["used_mib"]) for r in csv.DictReader((d/"memory.csv").open())))
    if not results: raise ValueError("No pairs")
    (root/"audit.json").write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2))

if __name__=="__main__": audit(Path(sys.argv[1]))
