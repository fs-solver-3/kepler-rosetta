"""eval_prog.py <program.py> <outdir> [timeout_s] [workers]: run a program on every hidden season and score it."""
import sys, os, json, subprocess, time, glob
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
HERE=os.path.dirname(os.path.abspath(__file__))
prog=os.path.abspath(sys.argv[1]); out=os.path.abspath(sys.argv[2]); tmo=int(sys.argv[3]) if len(sys.argv)>3 else 300; workers=int(sys.argv[4]) if len(sys.argv)>4 else 2
os.makedirs(out,exist_ok=True)
truth=pd.Series(json.load(open(f'{HERE}/truth.json'))); Q=list(truth.index)
meta=json.load(open(f'{HERE}/hidden/meta.json'))
seasons=sorted(glob.glob(f'{HERE}/hidden/s*'))
def run(d):
    name=os.path.basename(d); o=f'{out}/{name}.csv'; t0=time.time()
    if os.path.exists(o) and os.path.exists(o+'.time'): return name, float(open(o+'.time').read()), 'cached'
    if os.path.exists(o): os.remove(o)
    try:
        r=subprocess.run(['python3',prog,d,o],cwd='/tmp',capture_output=True,text=True,timeout=tmo,env=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2'))
        st='ok' if r.returncode==0 else 'exit%d: %s'%(r.returncode,(r.stderr or '').strip().splitlines()[-1][:200] if (r.stderr or '').strip() else '')
    except subprocess.TimeoutExpired: st='timeout'
    dt=time.time()-t0; open(o+'.time','w').write(str(dt)) if st=='ok' else None
    return name, dt, st
with ThreadPoolExecutor(workers) as ex: results=list(ex.map(run,seasons))
rel=np.full((len(seasons),len(Q)),1.0); cov=np.zeros((len(seasons),len(Q)),bool); half=np.full((len(seasons),len(Q)),np.nan); bad=[]
for i,(name,dt,st) in enumerate(results):
    o=f'{out}/{name}.csv'
    try:
        d=pd.read_csv(o).set_index('quantity').reindex(Q)
        assert d.notna().all().all() and np.isfinite(d.to_numpy(float)).all() and (d.ci_low<=d.estimate).all() and (d.estimate<=d.ci_high).all()
        rel[i]=(d.estimate/truth-1).to_numpy(); cov[i]=((d.ci_low<=truth)&(truth<=d.ci_high)).to_numpy(); half[i]=((d.ci_high-d.ci_low)/2/truth).to_numpy()
    except Exception as e:
        bad.append((name,st,repr(e)[:80]))
times=np.array([r[1] for r in results])
print('program',prog); print('seasons',len(seasons),'invalid/missing',len(bad),bad[:6]); print('runtime s: median %.1f max %.1f'%(np.median(times),times.max()))
tab=pd.DataFrame({'mean_err%':100*rel.mean(0),'rms_err%':100*np.sqrt((rel**2).mean(0)),'coverage':cov.mean(0),'mean_half%':100*np.nanmean(half,0),'max|err|%':100*np.abs(rel).max(0)},index=Q)
print(tab.round(2).to_string())
np.savez(f'{out}/score.npz',rel=rel,cov=cov,half=half,names=[r[0] for r in results])
# worst seasons
w=np.argsort(-np.abs(rel[:,0]))[:6]
for i in w:
    m=meta[results[i][0][1:]]
    print(results[i][0],'live err %+.1f%%'%(100*rel[i,0]),'dbh %+.1f%% large %+.1f%% poor %+.1f%%'%(100*rel[i,2],100*rel[i,3],100*rel[i,4]),{k:m[k] for k in ('stage1','dev_share','dev_offset','skip_share','skip_scale','q','n_circ','n_cm','dup_share','rate_step')})
