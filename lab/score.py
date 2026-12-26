"""Paired release comparison, with explicit control sweep and edge subsets."""
from pathlib import Path
import numpy as np
import csv,sys
root=Path(__file__).resolve().parents[1]
def read(src):
    with open(src,newline='') as f:return {int(a['index']):a for a in csv.DictReader(f)}
def groups(key,rows):
    if key=='Drive44100':
        yield 'focus',[k for k,a in rows.items() if a['group']=='focus']
    if key=='Blind44100':
        yield 'edge',[k for k,a in rows.items() if a['group']=='edge']
    if key=='Train44100':
        for name,ids in [('gain',range(8,15)),('vol',range(32,37)),('tone',range(15,31))]:
            yield name,[k for k in rows if k%52 in ids]
    yield 'test',[k for k,a in rows.items() if a['group']=='test']
def score(key,tag,baseline):
    old=read(baseline)
    now=read(root/'docs'/(key+'-'+tag+'.csv'))
    for i,x in now.items():
        assert all(x[k]==old[i][k] for k in list(x)[:13])
        assert x['reference']==old[i]['reference']
    for group,ids in groups(key,now):
        if not ids:continue
        print(key,group,'residual mean, median, |level| mean, median corr, FR RMS mean, mean excerpt residual')
        for model in list(dict.fromkeys(r['model'] for r in now.values()))+['ALL']:
            sel=[i for i in ids if model=='ALL' or now[i]['model']==model]
            if not sel:continue
            def values(rows):
                def metric(field):return np.array([float(rows[i][field]) for i in sel])
                return [metric('residual').mean(),np.median(metric('residual')),abs(metric('delta')).mean(),
                  np.median(metric('corr')),metric('fr_rmse').mean(),metric('loud_residual' if key=='Drive44100' else 'music_residual').mean()]
            print(model,len(sel),' '.join(f'{a:.3f}/{b:.3f}' for a,b in zip(values(old),values(now))))
if __name__=='__main__':
    key,tag=sys.argv[1:3]
    score(key,tag,Path(sys.argv[3]) if len(sys.argv)>3 else root/'docs/v040'/(key+'-final.csv'))

