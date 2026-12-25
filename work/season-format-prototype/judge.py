"""judge.py <outdir> [ref_outdir]: apply candidate pass limits to a scored program."""
import sys, json, numpy as np, pandas as pd
Q=["live_trees","dead_and_stumps","mean_dbh_in","large_trees","poor_condition_pct","planetree_live","manhattan_live","oak_pct"]
ref=np.load((sys.argv[2] if len(sys.argv)>2 else 'out_refv2')+'/score.npz'); z=np.load(sys.argv[1]+'/score.npz')
rr=np.sqrt((ref['rel']**2).mean(0)); rh=np.nanmean(ref['half'],0)
rel,cov,half=z['rel'],z['cov'],z['half']; K=len(rel)
bias=rel.mean(0); rms=np.sqrt((rel**2).mean(0)); c=cov.mean(0); h=np.nanmean(half,0)
COV_MIN=0.90; BIAS_MAX=0.5; RMS_MAX=1.3; HALF_MAX=1.3; HALF_MIN=1.0
t=pd.DataFrame({'bias/refRMS':bias/rr,'rms/refRMS':rms/rr,'coverage':c,'half/refhalf':h/rh,'half/ownRMS':h/rms},index=Q)
t['ok_bias']=np.abs(bias)<=BIAS_MAX*rr; t['ok_rms']=rms<=RMS_MAX*rr; t['ok_cov']=c>=COV_MIN; t['ok_width']=(h<=HALF_MAX*rh)&(h>=HALF_MIN*rr)
print(sys.argv[1],'K=%d'%K); print(t.round(2).to_string())
fails=[f'{q}:{k[3:]}' for q in Q for k in ('ok_bias','ok_rms','ok_cov','ok_width') if not t.loc[q,k]]
print('VERDICT:','PASS' if not fails else 'FAIL  '+' '.join(fails))
