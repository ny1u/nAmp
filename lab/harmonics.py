"""Separate changes to tone level, distortion and phase on held-out loud sines."""
import csv, subprocess, sys
import numpy as np
import soundfile as sf
from limits import load, data, names

def analyze(tag, program):
    s,rows=load()
    points=[(i,v) for i,(group,v) in enumerate(rows) if group=='low']
    assert len(points)==24
    fs=s.fs
    t=np.arange(round(.55*fs),round(.65*fs))/fs
    # Fit DC and 20 harmonics jointly. The measurement window does not
    # contain an integer number of cycles. Use the same basis on both signals.
    def projector(freq):
        a=2*np.pi*freq*t[:,None]*np.arange(1,21)
        return np.linalg.pinv(np.column_stack([np.ones(len(t)),np.cos(a),np.sin(a)]))
    basis=[projector(f) for f in (103,433)]
    sig=data/'harm.f32'
    jobs=data/'harm.jobs'
    result=data/'harm-out.f32'
    count=round(.65*fs)
    s.x[:count].tofile(sig)
    def db(x):return 20*np.log10(np.maximum(1e-12,x))
    def metrics(x,ch):
        a=x[:,round(.55*fs):count,ch]@basis[ch].T
        z=a[:,1:21]-1j*a[:,21:]
        fundamental=np.abs(z[:,0])
        distortion=np.linalg.norm(z[:,1:12],axis=1)
        return z,db(fundamental),db(distortion/fundamental)
    with (data.parents[1]/'docs'/('Harmonics-'+tag+'.csv')).open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['model','index','Gain','Hz','fund_ref_dBFS','fund_delta_dB',
                         'phase_delta_deg','thd_ref_dB','thd_delta_dB','harmonic_error_dB'])
        for m,name in enumerate(names):
            with jobs.open('w') as f:
                for i,v in points:print(fs,m,*v,1,1,0,file=f)
            subprocess.run([program,sig,jobs,result,'127'],check=True)
            out=np.fromfile(result,np.float32).reshape(len(points),count,2)
            with sf.SoundFile(s.files[m]) as ref:
                ref.seek(points[0][0]*fs)
                assert [i for i,v in points]==list(range(points[0][0],points[0][0]+len(points)))
                target=ref.read(len(points)*fs,dtype='float32').reshape(-1,fs,2)
            for ch,hz in enumerate((103,433)):
                a,level,thd=metrics(target,ch)
                b,actual,ratio=metrics(out,ch)
                phase=np.angle(b[:,0]*a[:,0].conj(),deg=True)
                err=db(np.linalg.norm((b-a)[:,1:12],axis=1))-level
                for j,(index,v) in enumerate(points):
                    writer.writerow([name,index,v[0],hz,*[round(float(x[j]),6) for x in
                                      (level,actual-level,phase,thd,ratio-thd,err)]])
                print(name,hz,'median absolute dB/deg/THD dB, median harmonic error dB',
                      np.round([np.median(abs(actual-level)),np.median(abs(phase)),
                                np.median(abs(ratio-thd)),np.median(err)],3))
if __name__=='__main__':analyze(*sys.argv[1:])
