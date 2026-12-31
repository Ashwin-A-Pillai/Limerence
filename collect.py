"""Small trace only. Full tables, wavefunctions and binary databases stay under runs/."""
from pathlib import Path
import zipfile,sys,os
p=Path(sys.argv[1]).resolve()
dest=p.parent/('Review_Beta01_'+p.name+'.zip')
files=['manifest.txt','job.id','mode','outcome.txt','timing.tsv','resources.log','queue.log','partitions.log',
       'modules.log','bbar.log','stage.log','external.log','build.log','bridge.log','summary.json','edges.csv','versions.txt',
       'water.out','markers.txt','example-inputs.sha256']
files+=list(x.name for x in p.glob('slurm-*.out'))
files+=list(str(x.relative_to(p)) for x in p.glob('DFT/*/*/*') if x.name in ('sigma_hp.log','epsilon.out','sigma.out','kernel.out','absorption.out','eqp1.dat'))
files+=list(str(x.relative_to(p)) for x in p.glob("DFT/*/ESPRESSO/*/*.out") if x.name in ("pw.out","pp.out"))
files+=list(str(x.relative_to(p)) for x in p.glob("DFT/*/10-absorption/absorption*.dat"))
tmp=dest.with_suffix('.zip.'+str(os.getpid()))
with zipfile.ZipFile(tmp,'x',zipfile.ZIP_DEFLATED) as z:
    for name in sorted(set(files)):
        f=p/name
        if not f.is_file() or f.is_symlink():continue
        with f.open('rb') as s:
            length=f.stat().st_size
            limit=7000 if name.endswith(("pw.out","pp.out")) else 80000
            if length>limit:s.seek(-limit,2);name+='.tail'
            z.writestr(name,s.read())
with zipfile.ZipFile(tmp) as z:
    if z.testzip() is not None:raise ValueError('Bad review archive')
tmp.replace(dest);print(dest)
