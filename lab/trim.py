"""Fit static output calibration in dB. Only use calibration tracks."""
from measure import Series,params,data,names,rms,db,json,np
from fit import grid
from scipy.interpolate import interp1d
import subprocess,sys,soundfile as sf

def calibrate(tag,program,output):
    table=dict(np.load(data/(tag+'.npz')))
    assert 'trimDb' not in table
    knots=grid(True)
    interpolation=interp1d(knots,np.eye(len(knots)),axis=0)
    trim=np.zeros((7,len(knots)),np.float32)
    dense=Series('Dense44100')
    train=Series()
    from limits import load
    lim,rows=load()
    reference=np.array(json.loads((dense.folder/(dense.key+'.json')).read_text())['sources'])
    ids=np.arange(203,403)
    controls=reference[ids]
    center=np.array([[5,5,5,5,5,9.]])
    extra=np.array([i for i,(group,v) in enumerate(rows) if group=='fit' and np.all(v[:5]==5)])
    extra_ctrl=np.array([rows[i][1] for i in extra])
    assert len(extra)==61
    def measure(m,x,ctrl,ref,begin,end):
        jobs=data/'trim.jobs'
        source=data/'trim.f32'
        result=data/'trim.out'
        x.tofile(source)
        with jobs.open('w') as f:
            for v in ctrl:print(44100,m,*v,1,1,0,file=f)
        subprocess.run([program,source,jobs,result,'127'],check=True)
        y=np.fromfile(result,np.float32).reshape(len(ctrl),len(x),2)
        def energy(a):return db(rms(a[:,begin:end],(1,2)))
        return energy(ref)-energy(y)

    for m in (1,2,5):
        def basis(v):return interpolation(np.maximum(v,.25) if m==5 else v)
        with sf.SoundFile(dense.files[m]) as ref:
            ref.seek(203*22050)
            curves=ref.read(len(ids)*22050,dtype='float32').reshape(-1,22050,2)
        d=measure(m,dense.x[:22050],controls,curves,11025,20300)
        # Exclude all recordings reserved for validation, including the
        # last two seconds of the original calibration probe.
        central=measure(m,train.x[:463050],center,train.load(m*train.n)[None,:463050],0,463050)[0]
        assert np.all(np.diff(extra)==1)
        with sf.SoundFile(lim.files[m]) as ref:
            ref.seek(int(extra[0])*44100)
            lv=ref.read(len(extra)*44100,dtype='float32').reshape(-1,44100,2)
        e=measure(m,lim.x.reshape(-1,44100,2)[extra[0]],extra_ctrl,lv,22932,41454 if 'detail' in table else 43218)
        if table['post'][m,0]>.5:
            # Scalar only. Preserve the measured three-segment post taper.
            trim[m]=np.clip(.45*np.median(d)+.35*central+.2*np.median(e),-.35,.35)
        else:
            # Regularized interpolation. Treat discrepancies between the two
            # probes conservatively and shrink isolated features at low level.
            X=np.vstack([basis(controls[:,5]),basis(extra_ctrl[:,5]),basis(9.)])
            target=np.r_[d,e,central]
            w=np.r_[np.ones(len(d)),np.full(len(e),1.25),3.]
            eye=np.eye(len(knots))
            smooth=np.diff(eye,n=1,axis=0)
            penalty=.52*eye+.48*smooth.T@smooth
            penalty[:3,:3]*=.12
            trim[m]=np.linalg.solve(X.T@(X*w[:,None])+penalty,X.T@(target*w))
            if m==5:trim[m,knots<.25]=trim[m,knots==.25][0]
        print(names[m], 'dense/limits/train dB before and after',
              np.round([abs(d).mean(),abs(d-basis(controls[:,5])@trim[m]).mean(),
                      abs(e).mean(),abs(e-basis(extra_ctrl[:,5])@trim[m]).mean(),
                      central,central-basis(9.)@trim[m]],4),
              'range',trim[m].min(),trim[m].max(),flush=True)
    table['trimDb']=trim
    np.savez(data/(output+'.npz'),**table)
if __name__=='__main__':calibrate(*sys.argv[1:])
