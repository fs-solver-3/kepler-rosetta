import sys, time, numpy as np, pandas as pd
T='D:/0-Rosetta/tasks/rosetta/tier2/street-tree-inventory'
sys.path[:0]=[T+'/authoring/provenance', T+'/solution']
import design as d, analyze as a
f=pd.read_pickle('frame.pkl'); tr=pd.read_pickle('ftrees.pkl')
truth=np.array([d.census_values(tr)[q] for q in a.QUANTITIES])
def nta_only(frame, sb, trs):
    b=a.block_table(frame,sb,trs); cols=["live","gone","dbh_sum","dbh_n","large","plane","oak","rated","poor","manh"]
    cell=pd.factorize(b.nta)[0]; return a.point(b.base.to_numpy(float), b[cols].to_numpy(float), b.done.to_numpy(float), [(cell, cell.max()+1)])
R=int(sys.argv[1]); est=[];cov=[];hw=[];nv=[]
t0=time.time()
for r in range(R):
    rng=np.random.default_rng(1000+r); sb,trs=d.draw_sample(f,tr,rng)
    e=a.estimate(f,sb,trs); est.append(e.estimate.values); cov.append((e.ci_low.values<=truth)&(truth<=e.ci_high.values)); hw.append((e.ci_high-e.ci_low).values/2)
    nv.append(nta_only(f,sb,trs))
est=np.array(est); nv=np.array(nv); print(time.time()-t0)
se=est.std(0,ddof=1)
print(pd.DataFrame({'truth':truth,'bias%':100*(est.mean(0)-truth)/truth,'cv%':100*se/truth,'cover':np.mean(cov,0),'hw/1.96se':np.mean(hw,0)/(1.96*se),'maxerr/se':np.abs(est-truth).max(0)/se,'naive_bias/se':(nv.mean(0)-truth)/se, 'naive_min|err|/se':np.abs(nv-truth).min(0)/se},index=a.QUANTITIES).round(3).to_string())
print('all cover', np.all(cov,1).mean())
