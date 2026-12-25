import pandas as pd, numpy as np, glob
from scipy.spatial import cKDTree
t15 = pd.concat([pd.read_csv(f, dtype={'nta':str}) for f in sorted(glob.glob('raw/t15_*.csv'))], ignore_index=True)
t05 = pd.concat([pd.read_csv(f, dtype={'nta':str}) for f in sorted(glob.glob('raw/t05_*.csv'))], ignore_index=True)
t15['date']=pd.to_datetime(t15.created_at)
print(t15.date.min(), t15.date.max())
t15['ym']=t15.date.dt.to_period('Q')
print(pd.crosstab(t15.ym,t15.borocode))
g=t15.groupby('block_id').date.agg(['min','max'])
print('block span days', ((g['max']-g['min']).dt.days).describe(), (((g['max']-g['min']).dt.days)>30).mean())
ok=(t05.x_sp>900000)&(t05.y_sp>100000)
print('valid05',ok.mean())
tree=cKDTree(t15[['x_sp','y_sp']].values)
d,i=tree.query(t05.loc[ok,['x_sp','y_sp']].values)
print(pd.Series(d).describe(), np.quantile(d,[.5,.9,.95,.99]))
m=d<=150
blk=t15.block_id.values[i[m]]
x=pd.Series(blk).value_counts()
b=t15.groupby('block_id').agg(n=('tree_id','size'), alive=('status',lambda s:(s=='Alive').sum()))
b['x']=x.reindex(b.index).fillna(0)
print(b.describe()); print(np.corrcoef(b.x,b.alive)); print((b.x==0).mean())
print(b.groupby(pd.cut(b.x,[-1,0,2,5,10,20,1000])).agg(nb=('n','size'),alive=('alive','mean')))
b.to_pickle('blocks_tmp.pkl')
