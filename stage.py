#!/usr/bin/env python3
"""Validate one archived GW02 prediction and its exact SAVE provenance, without opening a reference."""
import argparse, csv, hashlib, json, math, os
from pathlib import Path
from time import monotonic
PINS = {
 'solve.json':'53fcbf5361bb1d5402236895183c125d2dc05efe09030b8cda498725cc915657',
 'inputs.json':'bd3bd37711b98e47f4730787aea6dbc2102f3adb5754fe8485f8be3607cd7799',
 'qp.csv':'8366ce869e9b78d70780af426181442f3e6e53adc90512c4ee9350f6269baad9'
}
# Case-specific provenance for an experiment, never a tuning rule or energy target.
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()
def mark(p):
    s=p.stat();return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def inspect_blocks(src):
    # Never consume a matrix in the optical diagnostic. Matching the old file
    # only proves identity, not the BSE normalization or Coulomb convention.
    p=src/'screening.json'
    if not p.is_file():return dict(status='NO_MANIFEST_AT_PREDICTION_PATH')
    if sha(p)!='f34f6e639294d70f8792c5ae4fc341d70d504ed0611e05921a51135b1b0e751e':
        return dict(status='UNKNOWN_MANIFEST')
    expected=json.loads(p.read_text());retained=[];missing=[];bad=[]
    for key,digest in sorted(expected.items()):
        b=src/key
        if not b.is_file():missing.append(key)
        elif b.is_symlink() or sha(b)!=digest:bad.append(key)
        else:retained.append(key)
    return dict(status='IDENTITY_ONLY' if not (missing or bad) else 'UNAVAILABLE_OR_PARTIAL',
                expected=len(expected),retained=len(retained),missing=missing,mismatch=bad)
def stage(src,save,out):
    t0=monotonic()
    for file,pin in PINS.items():require(sha(src/file)==pin,'Unexpected GW02 file '+file)
    meta=json.loads((src/'solve.json').read_text())
    manifest=json.loads((src/'inputs.json').read_text())
    require(meta['status']=='SOLVED' and meta['prediction_sha256']==PINS['qp.csv'],'Inconsistent prediction')
    m=meta['model']; n=m['nk']; lo,hi=m['window']; last=m['nv']
    require(lo<=last<hi and meta['nq']==24*24 and m['spinors']==2 and m['channels']==1,'Wrong scope')
    digest=hashlib.sha256(''.join(k+' '+v+'\n' for k,v in sorted(manifest.items())).encode()).hexdigest()
    require(meta['input_sha256']==digest==m['ns_sha256'] and len(manifest)==2*n+3,'Input identity')
    records={}
    with (src/'qp.csv').open() as f:
        for r in csv.DictReader(f):
            key=int(r['k']),int(r['band'])
            require(key not in records and int(r['serial'])==m['serial'] and int(r['nq'])==meta['nq']
                and int(r['nb'])==m['nb'] and int(r['ng'])==m['nx'],'State label or run identity')
            a={k:float(v) for k,v in r.items()}
            require(all(map(math.isfinite,a.values())),'Nonfinite data')
            z=complex(a['ReZ'],a['ImZ']); sc=complex(a['ReSc_eV'],a['ImSc_eV'])
            plus=complex(a['ReSc_h_eV'],a['ImSc_h_eV'])
            require(abs(z-1/(1-(plus-sc)/.1))<1.e-9,'Stored slope')
            shift=z*(a['Sx_eV']-a['Vxc_eV']+sc)
            require(abs(complex(a['shift_eV'],a['ImQP_eV'])-shift)<1.e-9 and
                    abs(a['KS_SAVE_eV']+shift.real-a['QP_SAVE_eV'])<1.e-9,'Bad QP correction')
            records[key]=(a['KS_SAVE_eV'],a['QP_SAVE_eV'])
    require(set(records)=={(i,b) for i in range(1,n+1) for b in range(lo,hi+1)},'Unexpected state set')
    require(sha(src/'qp.csv')==meta['prediction_sha256'],'QP table changed')
    stamps={}
    if save is not None:
        for name,digest in manifest.items():
            require(Path(name).name==name and name.startswith('ns.'),'Invalid manifest path')
            p=save/name; stamps[name]=mark(p)
            require(sha(p)==digest and mark(p)==stamps[name],'SAVE mismatch '+name)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'checked.dat').open('x') as f:
        print(m['serial'],m['nx'],lo,hi,last,m['nb'],n,m['spinors'],24,24,1,file=f)
        for key,row in sorted(records.items()):print(*key,*row,file=f)
    inventory=inspect_blocks(src)
    print('Optional dielectric inventory',inventory)
    report=dict(phase='INPUT_VERIFIED' if save else 'OFFLINE_PREDICTION_ONLY',states=len(records),screens=inventory,
                source=str(src),save=str(save) if save else None,marks=stamps,elapsed_s=monotonic()-t0,
                upstream_wall_s=meta['wall_s'],gaps=meta['sampled_gaps_eV'],status='EXPERIMENTAL_Z_REVIEW')
    (out/'stage.json').write_text(json.dumps(report,indent=2))
    print(report['phase'],len(records),'states;',len(stamps),'SAVE files verified')
def finish(out):
    report=json.loads((out/'stage.json').read_text())
    require(report['phase']=='INPUT_VERIFIED','Unverified input')
    for name,ref in report['marks'].items():
        require(mark(Path(report['save'])/name)==ref,'SAVE changed during run')
    def rows(name):
        with (out/name).open() as f:return list(csv.DictReader(f))
    q=rows('edges.csv');a=rows('vertical.csv')
    require(len(q)==576 and len(a)==36864,'Incomplete optical or momentum outputs')
    e=min(float(r['independent_pair_edge_eV']) for r in q)
    d=min(float(r['qp_delta_eV']) for r in a)
    require(all(abs(x-y)<1.e-8 for x,y in zip((e,d),report['gaps'])),'Wrong gaps')
    require(any(float(r['y_head_abs2_over_qopt2'])>0 for r in a),'No optical signal')
    report.update(phase='DIAGONAL_CHECKED',Q=len(q),pairs_Q0=len(a),indirect_eV=e,direct_eV=d,
        outputs={k:sha(out/k) for k in ('vertical.csv','edges.csv')},interacting_BSE=False)
    report.pop('marks')
    (out/'summary.json').write_text(json.dumps(report,indent=2))
    print('Verified full-mesh diagonal only. Upstream GW stays under review.')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',nargs='?',type=Path)
    p.add_argument('--save',type=Path);p.add_argument('--out',type=Path,default=Path('.'))
    p.add_argument('--finish',action='store_true')
    a=p.parse_args()
    if a.finish:finish(a.out)
    elif a.source:stage(a.source,a.save,a.out)
    else:p.error('Supply the prediction directory or --finish')
