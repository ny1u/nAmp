"""Paired steady-window measurements on 200 nonzero positions per knob."""
from measure import *
import subprocess,sys,csv
def run(tag,program):
    s=Series("Dense44100")
    v=np.array(json.loads((s.folder/(s.key+'.json')).read_text())['sources'])
    assert len(v)==1716
    probe=data/'sweep.f32'
    jobs=data/'sweep.jobs'
    result=data/'sweep-out.f32'
    s.x[:22050].tofile(probe)
    ids=[*range(2,202),*range(203,403)]
    path=data.parents[1]/'docs'/('Sweeps-'+tag+'.csv')
    with path.open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['model','knob','value','reference','delta','residual','corr'])
        for m,name in enumerate(names):
            with sf.SoundFile(s.files[m]) as ref:
                y=ref.read(403*22050,dtype='float32').reshape(403,22050,2)
            with jobs.open('w') as stream:
                for i in ids:print(s.fs,m,*v[i],1,1,0,file=stream)
            subprocess.run([program,probe,jobs,result,'127'],check=True)
            a=np.fromfile(result,np.float32).reshape(len(ids),22050,2)
            def window(a):return a[:,11025:20300,:].reshape(len(ids),-1).astype(float)
            # Static C++ renders vs settled section after a 0.05 step in Live.
            u,b=window(y[ids]),window(a)
            level=db(rms(u,1))
            delta=db(rms(b,1))-level
            residual=db(rms(u-b,1))-level
            corr=np.mean((u-u.mean(1,keepdims=True))*(b-b.mean(1,keepdims=True)),1)/(u.std(1)*b.std(1))
            assert np.isfinite(corr).all()
            for j,i in enumerate(ids):
                knob='Gain' if j<200 else 'Volume'
                out.writerow([name,knob,round((j%200+1)*.05,2),*[round(float(x[j]),6) for x in (level,delta,residual,corr)]])
            print(name,'mean |dB| / residual / r',np.round([x.reshape(2,-1).mean(1) for x in (abs(delta),residual,corr)],3).T.flatten(),flush=True)
if __name__=='__main__': run(*sys.argv[1:])
