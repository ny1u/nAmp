"""Paired, absolute-level comparisons. No delay search and no level alignment of the primary metric."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from measure import Series,params,data,names,db,rms
import argparse, csv, subprocess
from pathlib import Path
root=data.parents[1]
def pair(a,b):
    a,b=a.astype(float).flatten(),b.astype(float).flatten()
    ra,rb=rms(a),rms(b)
    def div(x,y):return float(x)/max(float(y),1e-14)
    d=dict(reference=db(ra),candidate=db(rb),delta=db(div(rb,ra)),peak=db(abs(b).max()),reference_peak=db(abs(a).max()),
           null=db(rms(b-a)),residual=db(div(rms(b-a),ra)),corr=div(np.mean((a-a.mean())*(b-b.mean())),a.std()*b.std()),
           level_matched=db(div(rms(b*div(ra,rb)-a),ra)))
    return d

def detail(y,fs):
    def seg(t,n):return y[round(t*fs):round((t+n)*fs),0].astype(float)
    def spectrum(t,n):return np.abs(np.fft.rfft(seg(t,n)))
    spec=spectrum(4.8,.1)
    harm=spec[40:801:40]
    im=spectrum(5.7,.5)
    ir=seg(.15,.15)
    f=np.array([50,80,120,200,400,800,1600,3200,6400,10000,15000,18000])
    H=np.fft.rfft(ir,n=fs)[f]/1.e-5
    noise=spectrum(8.27,.2)
    bands=np.array([rms(noise[l:r]) for l,r in zip([6,20,60,200,600,2000],[20,60,200,600,2000,3800])])
    thd=db(np.linalg.norm(harm[1:])/max(1e-12,harm[0]))
    imd=db(np.linalg.norm(im[[230,590,120,820]])/max(1e-12,np.linalg.norm(im[[350,470]])))
    levels=np.array([db(rms(seg(4.1+j*.25,.1))) for j in range(6)])
    return dict(thd=thd,imd=imd,range400=levels[-1]-levels[0],impulse_peak=db(abs(seg(.55,.02)).max()),
                noise_floor=db(rms(seg(0,.1))),leak=db(rms(y[round(.15*fs):round(.25*fs),1])),
                **{f'h{k+1}':db(v/max(harm[0],1e-12)) for k,v in enumerate(harm[:8])},
                **{f'tone{j}':v for j,v in enumerate(levels)}),H,db(bands)

def run(key,tag,full=False,program=None,quick=False,model=None,targets=False):
    s=Series(key);s.check()
    ids=[i for i,c in enumerate(s.cases[:-1]) if full or i%s.n==0 or c['group'] in ('test','mono','mix')]
    drive=key.startswith('Drive')
    if drive:
        ids=[i for i in ids if s.cases[i]['group']!='fit']
    if quick:
        assert key=='Train44100'
        ids=[i for i,c in enumerate(s.cases[:-1]) if i%s.n in (0,8,9,10,11,12,13,14,32,33,34,35,36) or c['group']=='test']
    if targets:ids=[i for i in ids if s.cases[i]['AmpType'] in (1,2,5)]
    if model is not None:ids=[i for i in ids if s.cases[i]['AmpType']==names.index(model)]
    xfile=data/(key+'.f32')
    s.x.tofile(xfile)
    jobs=data/(key+'.jobs')
    with open(jobs,'w') as f:
        for i in ids:
            c=s.cases[i]
            print(s.fs,c['AmpType'],*[c[p] for p in params],c['DryWet'],int(c['DualMono']),0,file=f)
    out=data/(key+'-'+tag+'.f32')
    exe=program or root/'build/Release/render.exe'
    subprocess.run([exe,xfile,jobs,out,'127'],check=True)
    y=np.memmap(out,np.float32,'r',shape=(len(ids),len(s.x),2))
    csvpath=root/'docs'/(key+'-'+tag+'.csv')
    summary=[]
    def sec(t,end):return slice(round(s.fs*t),round(s.fs*end))
    sections=[('music',sec(10.5,12.5)),('guitar',sec(10.5,11)),('bass',sec(11,11.5)),('drums',sec(11.5,12)),('loop',sec(12,12.5))]
    if drive:
        sections=[('probe',sec(10.5,12.5)),('loud',np.r_[sec(3,4),sec(5.25,6.5),sec(8.5,10.5)])]
    sections.extend([('anti',sec(12.5,13.5)),('attack',sec(.55,.58))])
    with open(csvpath,'w',newline='') as f:
        for j,i in enumerate(ids):
            c=s.cases[i]
            a=s.load(i);b=y[j]
            assert np.isfinite(b).all()
            d={'index':i,'model':names[c['AmpType']],'set':'default' if i%s.n==0 else c['group'],**c}
            # Live Freeze can truncate the dry anti-phase tail. Evaluate it separately.
            d.update(pair(a[:round(12.5*s.fs)],b[:round(12.5*s.fs)]))
            for k,sl in sections:
                e=pair(a[sl],b[sl])
                d.update({k+'_'+v:e[v] for v in ['residual','corr','delta']})
            da,ha,ba=detail(a,s.fs);dbb,hb,bb=detail(b,s.fs)
            d['fr_rmse']=rms(db(ha)-db(hb))
            d['phase_deg']=rms(np.angle(ha*np.conj(hb)))*180/np.pi
            d['band_rmse']=rms(ba-bb)
            d.update({'ref_'+k:v for k,v in da.items()});d.update(dbb)
            if not j:
                writer=csv.DictWriter(f,fieldnames=list(d));writer.writeheader()
            writer.writerow({k:round(float(v),6) if isinstance(v,(float,np.floating)) else v for k,v in d.items()})
            summary.append(d)
    for name in names if model is None else [model]:
        a=next((d for d in summary if d['model']==name),None)
        if a is None:continue
        tests=[d for d in summary if d['model']==name and d['group']=='test']
        probe='loud' if drive else 'music'
        print(name,'defaults / test median',np.round([a['residual'],a['corr'],a['delta'],a[probe+'_residual'],a[probe+'_corr'],*[np.median([d[k] for d in tests]) for k in ('residual','corr','delta',probe+'_residual',probe+'_corr')]],3))
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--key',default='Train44100')
    a.add_argument('--tag',default='final')
    a.add_argument('--full',action='store_true')
    a.add_argument('--targets',action='store_true')
    a.add_argument('--quick',action='store_true')
    a.add_argument('--program')
    a.add_argument('--model',choices=names)
    run(**vars(a.parse_args()))
