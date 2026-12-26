"""Evaluate settled bursts over a broad set of joint control settings."""
import csv, subprocess, sys
from measure import Series,params,data,names,db,rms,np,json

def run(tag,program,models):
    s=Series("Move44100")
    s.check()
    v=np.array(json.loads((s.folder/(s.key+'.json')).read_text())['sources'])
    assert len(v)==384 and len(s.x)==384*22050
    ids=range(32,384)
    prefix=data/('move-'+tag)
    probe=prefix.with_suffix('.f32')
    jobs=prefix.with_suffix('.jobs')
    out=prefix.with_suffix('.out')
    s.x[:22050].tofile(probe)
    dest=data.parents[1]/'docs'/('Coverage-'+tag+'.csv')
    with dest.open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['model','index',*params,'reference','delta','residual','corr'])
        for m,name in enumerate(names):
            if models and name not in models:continue
            y=s.load(m).reshape(384,22050,2)
            with jobs.open('w') as f:
                for i in ids:print(s.fs,m,*v[i],1,1,0,file=f)
            subprocess.run([program,probe,jobs,out,'127'],check=True)
            generated=np.fromfile(out,np.float32).reshape(len(ids),22050,2)
            def window(a):return a[:,15876:19404].reshape(len(ids),-1).astype(float)
            ref,est=window(y[32:]),window(generated)
            level=db(rms(ref,1))
            delta=db(rms(est,1))-level
            residual=db(rms(ref-est,1))-level
            ref-=ref.mean(1,keepdims=True)
            est-=est.mean(1,keepdims=True)
            corr=np.mean(ref*est,1)/(rms(ref,1)*rms(est,1))
            assert np.isfinite(corr).all()
            for j,i in enumerate(ids):
                writer.writerow([name,i,*v[i],*[round(float(x[j]),6) for x in (level,delta,residual,corr)]])
            stream.flush()
            print(name,np.round([abs(delta).mean(),np.median(residual),np.median(corr),np.percentile(residual,90)],3),flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2],sys.argv[3:])
