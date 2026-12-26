"""Longer settling interval and high-level signals for Amp, 44.1 kHz."""
from capture import generate,data,default,names,params
from precision import library
from scipy import signal
from scipy.stats import qmc
import numpy as np
import soundfile as sf
import csv,sys,subprocess
from measure import Series,db,rms,json

def matrix():
    rows=[]
    def add(key,values):
        rows.extend((key,np.round(v,4)) for v in values)
    def random(n,seed):
        return .25+9.7*qmc.LatinHypercube(6,seed=seed).random(n)
    add('center',[default])
    add('test',random(56,40401))
    for group,lim,seed in [('high',(7.1,10),40402),('low',(.23,3.2),40403)]:
        v=random(24,seed)
        v[:,0]=np.linspace(*lim,len(v))
        v[:,5]=np.linspace(9.9,5.7,len(v))
        add(group,v)
    add('volume',[[*default[:5],v] for v in [.05,.075,.125,.18,.32,.72,1.3,1.75,2.38,3.7,4.8,5.15,5.82,6.12,6.26,6.45,6.59,6.68,6.79,7.35,7.95,8.75,9.2,9.9]])
    add('fit',random(256,40404))
    for seed,lo,hi in [(40405,.15,3.6),(40406,7,10)]:
        v=random(48,seed)
        v[:,0]=np.linspace(lo,hi,len(v))
        v[:,5]=np.linspace(8,10,len(v))
        add('fit',v)
    add('fit',[[*default[:5],v] for v in [*np.arange(.025,.25,.025),*np.arange(.25,10.01,.25),*np.arange(5.65,6.85,.1)]])
    return rows

def stimulus(fs):
    rows=matrix()
    controls=np.repeat([v for _,v in rows],2,axis=0)
    rng=np.random.default_rng(4110)
    # New input is held out for every verification point.
    def probe(test):
        a=np.zeros((fs,2))
        def put(ch,start,stop,fun):
            i,j=round(fs*start),round(fs*stop)
            a[i:j,ch]=fun(np.arange(j-i)/fs)
        for ch in range(2):
            f=(103 if test else 83) if not ch else (433 if test else 379)
            put(ch,.4,.52,lambda t:.018*np.sin(2*np.pi*f*t))
            put(ch,.52,.65,lambda t:.99*np.sin(2*np.pi*f*t))
            put(ch,.65,.78,lambda t:signal.chirp(t,41 if test else 27,.13,13500 if test else 17500,method='logarithmic')*.97)
            def noise(t):
                w=rng.standard_normal(len(t))
                if ch:w=signal.lfilter([1],[1,-.988],w)
                return np.tanh(1.05*w/np.std(w))
            put(ch,.78,.88,noise)
            put(ch,.88,.98,lambda t:.49*(np.sin(2*np.pi*f*t)+np.sin(2*np.pi*(f*1.73+51)*t)))
        return a
    test,train=probe(True),probe(False)
    return np.concatenate([train if g=='fit' else test for g,_ in rows]),controls

def load():
    s=Series('Limits44100')
    s.check()
    rows=matrix()
    values=np.asarray(json.loads((s.folder/(s.key+'.json')).read_text())['sources'])
    assert np.array_equal(values,np.repeat([v for _,v in rows],2,axis=0))
    assert len(rows)*s.fs==len(s.x)
    sig=set()
    for m in range(7):
        with sf.SoundFile(s.files[m]) as f:
            assert f.samplerate==s.fs and f.subtype=='FLOAT' and len(f)>=len(s.x)
            f.seek(int(.4*s.fs))
            sig.add(f.read(int(.04*s.fs),dtype='float32').tobytes())
    assert len(sig)==7
    return s,rows

def evaluate(tag,program,models):
    s,rows=load()
    points=[(i,g,v) for i,(g,v) in enumerate(rows) if g!='fit']
    probe=data/'limits.f32'
    jobs=data/'limits.jobs'
    result=data/'limits-out.f32'
    s.x[:s.fs].tofile(probe)
    with (data.parents[1]/'docs'/('Limits-'+tag+'.csv')).open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['model','index','group',*params,'reference','delta','residual','corr','sine_residual','quiet_delta','through980_delta','through980_residual'])
        for m,name in enumerate(names):
            if models and name not in models:continue
            with sf.SoundFile(s.files[m]) as f:
                y=f.read(len(points)*s.fs,dtype='float32').reshape(-1,s.fs,2)
            with jobs.open('w') as f:
                for i,g,v in points:print(s.fs,m,*v,1,1,0,file=f)
            subprocess.run([program,probe,jobs,result,'127'],check=True)
            generated=np.fromfile(result,np.float32).reshape(len(points),s.fs,2)
            def window(z,a,b):return z[:,round(s.fs*a):round(s.fs*b)].reshape(len(z),-1).astype(float)
            ref=y[:len(points)]
            assert all(i==j for j,(i,_,_) in enumerate(points))
            def pair(a,b):
                u=window(ref,a,b)
                v=window(generated,a,b)
                lev=db(rms(u,1))
                return lev,db(rms(v,1))-lev,db(rms(v-u,1))-lev,u,v
            # Live can start moving towards the next step up to a buffer
            # before 1 s. Retain the original window as a diagnostic only.
            _,tail_delta,tail_error,_,_=pair(.52,.98)
            level,delta,residual,u,v=pair(.52,.94)
            sine=pair(.55,.65)[2]
            quiet=pair(.44,.51)[1]
            u-=u.mean(1,keepdims=True)
            v-=v.mean(1,keepdims=True)
            corr=np.mean(u*v,1)/(rms(u,1)*rms(v,1))
            assert np.isfinite(corr).all()
            for i,g,c in points:
                writer.writerow([name,i,g,*c,*[round(float(x[i]),6) for x in (level,delta,residual,corr,sine,quiet,tail_delta,tail_error)]])
            stream.flush()
            print(name,np.round([np.median(residual),np.median(corr),abs(delta).mean()],3),flush=True)

if __name__=='__main__':
    if len(sys.argv)==1:generate(library,44100,False,True,'Limits',stimulus)
    else:evaluate(sys.argv[1],sys.argv[2],sys.argv[3:])

