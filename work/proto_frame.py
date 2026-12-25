import pandas as pd, numpy as np, glob
from scipy.spatial import cKDTree
t15 = pd.concat([pd.read_csv(f, dtype={'nta':str}) for f in sorted(glob.glob('raw/t15_*.csv'))], ignore_index=True)
t05 = pd.concat([pd.read_csv(f, dtype={'nta':str}) for f in sorted(glob.glob('raw/t05_*.csv'))], ignore_index=True)
t15['date']=pd.to_datetime(t15.created_at)
ok=(t05.x_sp>900000)&(t05.y_sp>100000)
tree=cKDTree(t15[['x_sp','y_sp']].values)
d,i=tree.query(t05.loc[ok,['x_sp','y_sp']].values)
x=pd.Series(t15.block_id.values[i[d<=150]]).value_counts()
mode=lambda s:s.value_counts().index[0]
b=t15.groupby('block_id').agg(first=('date','min'), boro=('borocode',mode), nta=('nta',mode), n=('tree_id','size'))
b['x05']=x.reindex(b.index).fillna(0).astype(int)
f=b[b['first']<='2015-12-31'].copy()
print(len(b),len(f), f.groupby('boro').agg(M=('n','size'),ntas=('nta','nunique'),x=('x05','sum'),n=('n','sum')))
p=f.groupby(['boro','nta']).agg(M=('n','size'),S=('x05','sum'),n=('n','sum')).reset_index()
print(p.M.describe(), p.S.describe()); print(p.sort_values('M').head(25)); print(np.corrcoef(p.S,p.n))
f.to_pickle('frame.pkl'); t15.to_pickle('t15.pkl')
