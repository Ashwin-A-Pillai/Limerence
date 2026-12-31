#!/usr/bin/env python3
"""Local GW02 review only. Never used to fit thresholds or generate the forward QP data."""
import sys, io, zipfile, csv, hashlib, json, math, statistics, re
from pathlib import Path

def require(test,reason):
    if not test: raise ValueError(reason)
def audit(archive, case):
    def read(name):return archive.read(case+'/'+name)
    solve=json.loads(read('solve.json'))
    if solve.get('status')!='SOLVED':
        return dict(case=case,status='INCOMPLETE',detail=solve.get('error','').splitlines()[-1:])
    result=json.loads(read('result.json'))
    n=solve['states']; m=solve['model']; nv=m['nv']; b0,b1=m['window']
    digest=hashlib.sha256(read('qp.csv')).hexdigest()
    require(solve['prediction_sha256']==digest==result['prediction_sha256'],'prediction identity mismatch')
    lim=result['comparison']['limits']
    def rows(name):
        table={}
        for r in csv.DictReader(io.StringIO(read(name).decode())):
            k=(int(r['k']),int(r['band']),int(r.get('spin',1)))
            require(k not in table,'duplicate state')
            table[k]={s:float(v) for s,v in r.items()}
            require(all(map(math.isfinite,table[k].values())),'nonfinite data')
        return table
    qp=rows('qp.csv'); c=rows('components.csv'); e=rows('errors.csv')
    expected={(i,j,1) for i in range(1,m['nk']+1) for j in range(b0,b1+1)}
    require(qp.keys()==c.keys()==e.keys()==expected and len(e)==n,'state coverage')
    detail=[]; violations=[]; z_miss=[]
    for key in sorted(qp):
        p=qp[key]; t=c[key]; f=e[key]
        z=complex(p['ReZ'],p['ImZ']); dz=complex(t['dReZ'],t['dImZ']); zr=z-dz
        sc=complex(p['ReSc_eV'],p['ImSc_eV']); sc1=complex(p['ReSc_h_eV'],p['ImSc_h_eV'])
        D=p['Sx_eV']-p['Vxc_eV']+sc
        dsc=complex(t['dReSc_meV'],t['dImSc_meV'])
        dD_components=(t['dSx_meV']-t['dVxc_meV']+dsc)*.001
        delta=complex(t['QP_Lime_eV']-t['QP_LUMEN_eV'],t['Im_Lime_eV']-t['Im_LUMEN_eV'])*1e3
        require(abs(z-1/(1-(sc1-sc)/.1))<1.e-9 and abs(z*D-complex(p['shift_eV'],p['ImQP_eV']))<1.e-9,'GW02 Newton mismatch')
        require(abs(p['QP_SAVE_eV']-t['QP_Lime_eV'])<1.e-9,'QP mismatch')
        require(abs(abs(dz)-f['Z'])<1e-10 and abs(abs(dsc)-f['sigma_meV'])<1e-6 and abs(delta-complex(f['real_meV'],f['imag_meV']))<1e-6,'component mismatch')
        # Exact symmetric attribution, not a re-evaluation of the reference self energy.
        # components.csv records real Sx and Vxc only. Use the full reported
        # complex correction for D_ref and check its real part independently.
        Dr=complex(t['QP_LUMEN_eV']-t['KS_SAVE_eV'],t['Im_LUMEN_eV'])/zr
        dD=D-Dr
        require(abs((dD-dD_components).real)<1.e-8,'real correction components disagree')
        zpart=1e3*dz*(D-.5*dD); rest=1e3*dD*(z-.5*dz)
        require(abs(zpart+rest-delta)<1e-5,'Newton difference does not close')
        bad=[i for i in ('Z','real_meV','imag_meV','sigma_meV') if abs(f[i])>lim[i]]
        if bad:violations.append(key)
        if 'Z' in bad:z_miss.append(key)
        detail.append(dict(state=key,dZ=abs(dz),dSlope_abs=abs(1/zr-1/z),
            signed_Z_part_meV=zpart.real,signed_remainder_meV=rest.real,real_meV=delta.real,imag_meV=delta.imag,
            failing=bad))
    def gaps(name):
        pairs=[]
        for k in range(1,m['nk']+1):
            v=max(c[k,b,1][name] for b in range(b0,nv+1))
            u=min(c[k,b,1][name] for b in range(nv+1,b1+1))
            pairs.append((v,u))
        return [min(u for v,u in pairs)-max(v for v,u in pairs),min(u-v for v,u in pairs)]
    l,r=gaps('QP_Lime_eV'),gaps('QP_LUMEN_eV')
    dif=[(a-b)*1e3 for a,b in zip(l,r)]
    require(abs(max(map(abs,dif))-result['comparison']['errors']['gap_meV']['max'])<1e-5,'gap mismatch')
    for metric in ('Z','real_meV','imag_meV','sigma_meV'):
        values=[abs(f[metric]) for f in e.values()]
        require(abs(max(values)-result['comparison']['errors'][metric]['max'])<1e-8,'maximum mismatch')
    # Each pair appears at one or more momentum transfers in a full regular grid.
    # Use only the IBZ pairs here. No multiplicity or momentum inference.
    vk=[k for k in e if k[1]<=nv]; ck=[k for k in e if k[1]>nv]
    def transitions(vertical):
        g=[(abs(e[b]['real_meV']-e[a]['real_meV']),a,b) for a in vk for b in ck if not vertical or a[0]==b[0]]
        mx,a,b=max(g)
        return dict(count=len(g),max_abs_meV=mx,from_state=a,to_state=b)
    worst=max(detail,key=lambda t:t['dZ'])
    highest=max(qp[k]['QP_SAVE_eV'] for k in vk)
    lowest=min(qp[k]['QP_SAVE_eV'] for k in ck)
    extreme=tuple(worst['state'])
    offset=qp[extreme]['QP_SAVE_eV']-(highest if extreme in vk else lowest)
    # GW02 packed Hermitian storage. One pole per lower triangle element
    # and irreducible momentum. Workers replicate this table.
    fallback=re.findall(r'pole fallbacks \(lower triangle\) (\d+)',read('sigma.log').decode(errors='replace'))
    count=m['nk']*m['nx']*(m['nx']+1)//2
    require(len(fallback)==1 and int(fallback[0])<=count,'unexpected pole count')
    screen=re.findall(r'rank (\d+) q (\d+) / \d+ [^\n]*?elapsed_s ([\d.]+)',read('screen.log').decode(errors='replace'))
    ends={}
    for rank,j,t in screen:ends[rank]=max(float(t),ends.get(rank,0))
    timing={k:v['wall_s'] for k,v in solve['stages'].items()}
    if len(screen)==len({int(j) for r,j,t in screen})==m['nk'] and len(ends)==m['nodes']:
        timing['screen_local_last_s']=ends
        timing['screen_local_max_minus_mean_s']=max(ends.values())-statistics.mean(ends.values())
    report=dict(case=case,status=result['status'],states=n,states_outside=len(violations),
        poles=dict(packed=count,fallback=int(fallback[0]),fraction=int(fallback[0])/count),
        timing=timing,
        Z_only=sum(t['failing']==['Z'] for t in detail),worst_Z_QP_minus_nearest_manifold_edge_eV=offset,
        frontier_band_Z_max=max(t['dZ'] for t in detail if t['state'][1] in (nv,nv+1)),
        limits=lim,Z_outside=len(z_miss),Z_rms=math.sqrt(statistics.mean(d['dZ']**2 for d in detail)),
        Z_max=worst,max_abs_real_meV=max(abs(a['real_meV']) for a in detail),
        max_abs_Sigma_difference_meV=max(t['sigma_meV'] for t in e.values()),
        sampled_gaps_eV=l,signed_gap_differences_meV=dif,
        same_k_diagonal=transitions(True),all_IBZ_label_pairs=transitions(False),
        qp_sha256=digest,wall_s=solve['wall_s'])
    return report
def main():
    with zipfile.ZipFile(sys.argv[1]) as z:
        require(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'corrupt or ambiguous ZIP')
        s=json.loads(z.read('summary.json'))
        print(json.dumps([audit(z,k) for k in s['cases']],allow_nan=False,indent=2))
if __name__=='__main__':main()
