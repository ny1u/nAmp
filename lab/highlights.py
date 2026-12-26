"""Print paired per-model metrics and remaining errors for release review."""
from validate import docs,models,read
from statistics import median,mean
import sys
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
def select(key,group,model=None):
    path=key+'-final.csv'
    def pick(folder):
        return [r for r in read(folder/path) if (group is None or r.get('group')==group)
                and model in (None,r['model'])]
    return pick(docs/'v040'),pick(docs)

def summarize(rows,field='residual'):
    return [median(float(r[k]) for r in rows) for k in (field,'corr')]+[mean(abs(float(r['delta'])) for r in rows)]

def score(rows,field='residual'):
    return ' '.join(f'{v:.4f}' for v in summarize(rows,field))

def review():
    for key,group in [('Limits','test'),('Limits','high'),('Limits','low'),('Limits','volume'),('Drive44100','test'),('Drive44100','focus'),('Blind44100','test'),
                      ('Verify48000','test'),('Train44100','test'),('Coverage',None)]:
        print(key,group)
        for name in (models if key in ('Limits','Drive44100') and group=='test' else ['Boost','Blues','Heavy'])+[None]:
            print(name or 'all',*[score(rows) for rows in select(key,group,name)])
    for key,ids in [('Drive44100',[12,13,17,18,19,27,28,29,57,58,59]),('Blind44100',[35,50,117,118,123])]:
        a,b=select(key,None)
        for i in ids:
            print(key,i,*[' '.join(f'{float(r[k]):.4f}' for k in ['residual','delta','corr','fr_rmse',
                  'loud_residual' if key=='Drive44100' else 'music_residual']) for r in (a[i],b[i])])
    for key in ['Limits','Drive44100','Blind44100','Train44100','Verify48000']:
        a,b=select(key,'test')
        for metric in ('residual','delta'):
            worst=max(b,key=lambda r:abs(float(r[metric])) if metric=='delta' else float(r[metric]))
            print('Worst',key,metric,worst['model'],worst['index'],worst[metric])
    for m in ['Boost','Blues','Heavy']:
        for freq in ['103','433']:
            for rows in select('Harmonics',None,m):
                subset=[x for x in rows if x['Hz']==freq]
                print(m,freq,'median |fund,phase,THD|, harmonic error',
                      *[round(median(abs(float(r[k])) for r in subset),3)
                        for k in ('fund_delta_dB','phase_delta_deg','thd_delta_dB')],
                      round(median(float(r['harmonic_error_dB']) for r in subset),3))
    for knob in ['Gain','Volume']:
        for rows in select('Sweeps',None):
            sub=[r for r in rows if r['knob']==knob]
            print(knob,score(sub))
            if knob=='Volume':
                blue=[r for r in sub if r['model']=='Blues' and 5.75<=float(r['value'])<=6.7]
                print('Blues 5.75-6.70',score(blue),'max',max(float(r['residual']) for r in blue))
if __name__=='__main__':review()
