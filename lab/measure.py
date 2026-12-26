from capture import data,names,params
import json
import numpy as np
import soundfile as sf

def db(x): return 20*np.log10(np.maximum(1e-14,np.abs(x)))
def rms(x,axis=None):return np.sqrt(np.mean(np.square(x,dtype=np.float64),axis=axis))
class Series:
    def __init__(self,key='Train44100'):
        self.folder=data/'Seed Project'
        self.key=key
        self.cases=json.loads((self.folder/(key+'.json')).read_text())['cases']
        self.x,self.fs=sf.read(self.folder/(key+'.wav'),dtype='float32')
        self.files={}
        for p in (self.folder/'Samples/Processed/Freeze').glob('Freeze '+key+'-*.wav'):
            i=int(p.name.split('-')[1].split(' ')[0])
            if i not in self.files or self.files[i].stat().st_size<p.stat().st_size:self.files[i]=p
        assert len(self.files)==len(self.cases)
        self.n=10 if key.startswith("Drive") else (len(self.cases)-1)//7
    def load(self,i):
        p=self.files[i]
        with sf.SoundFile(p) as f:
            assert f.samplerate==self.fs and f.subtype=='FLOAT' and len(f)>=len(self.x)
            y=f.read(len(self.x),dtype='float32')
            assert y.shape==self.x.shape and np.isfinite(y).all()
        return y
    def check(self):
        diff=np.abs(self.load(len(self.cases)-1)-self.x).max()
        print('dry max diff',diff,flush=True)
        assert diff<1e-6
        if self.key.startswith(('Train','Check','Verify','Blind','Drive')):
            signatures={self.load(i*self.n)[round(self.fs*.15):round(self.fs*.15)+64,0].tobytes() for i in range(7)}
            assert len(signatures)==7, 'Model signatures repeat. Set sample rate before opening the set.'

def diagnose(s):
    s.check()
    fs=s.fs
    def sl(t,d=.1):return slice(round(t*fs),round((t+d)*fs))
    def fmt(x):return np.round(x,3).tolist()
    for m in range(7):
        i=m*s.n
        a,b=s.load(i),s.load(i+1)
        h=a[sl(.15),0]/1e-5
        print(names[m], 'noise',abs(a[sl(0)]).max(),'impulse',fmt(h[:14]),'max',abs(a).max())
        print('gain',fmt([db(rms(a[sl(4.1+j*.25),0])) for j in range(6)]),
              'mono diff',abs(b[:,0]-b[:,1]).max(),'anti',rms(b[sl(13)]),'dualLeak',rms(a[sl(.15),1]))
        r=sl(7,2)
        dry=s.load(i+2) if s.n>10 else s.x
        for k in range(2,6 if s.n>10 else 3):
            y=s.load(i+k)
            coef=np.linalg.lstsq(np.stack([dry[r].flatten(),b[r].flatten()],1),y[r].flatten(),rcond=None)[0]
            print(fmt(coef),round(db(rms(y[r]-coef[0]*dry[r]-coef[1]*b[r])),2),end=' ')
        if s.n>10:
            print('repeat',abs(a-s.load(i+6)).max(),'mono/d',fmt([rms(b[sl(j)])/max(1e-12,rms(a[sl(j)])) for j in [.15,1.1,4.7]]))
            print('sweep',fmt([db(rms(s.load(i+k)[sl(8.28)])) for k in range(7,37)]))
        print(flush=True)
if __name__=='__main__': diagnose(Series())

