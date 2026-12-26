"""Static calibration and disjoint validation under strong drive, Live 12."""
from precision import library
from capture import *
from scipy.stats import qmc

def drive(_,fs):
    # Synthetic stereo probes only. The last two seconds are held out for every model.
    x=np.zeros((14*fs,2))
    t=np.arange(fs)/fs
    rng=np.random.default_rng(6253)
    for i,peak in enumerate([(1e-5,0),(0,1e-3),(.08,.08),(.95,-.95)]):
        x[round(fs*(.15+.2*i))]=peak
    for ch in range(2):
        for i,amp in enumerate([.003,.16,.95]):
            x[(1+i)*fs:(2+i)*fs,ch]=amp*signal.chirp(t,27 if not ch else 11800,1,16000 if not ch else 39,method='logarithmic')
        for j,amp in enumerate([.002,.02,.08,.23,.55,.97]):
            start=4*fs+j*(fs//4)
            x[start:start+fs//4,ch]=amp*np.sin(2*np.pi*(400 if not ch else 103)*t[:fs//4])
        x[11*fs//2:13*fs//2,ch]=.46*(np.sin(2*np.pi*700*t)+np.sin(2*np.pi*940*t+.42*ch))
        for i in range(6):
            a=13*fs//2+i*(fs//2)
            w=rng.standard_normal(fs//2)
            if (i+ch)%2:w=signal.lfilter([1],[1,-.974],w)
            x[a:a+fs//2,ch]=np.tanh(w/w.std()*[.006,.095,.24,.47,.77,1.3][i])
        x[19*fs//2:21*fs//2,ch]=.94*signal.sawtooth(2*np.pi*(93+98*ch)*t)*np.exp(-7*(t%.25))
        u=np.arange(fs*2)/fs
        phase=2*np.pi*((71+69*ch)*u+4*u**2)
        y=.63*np.sin(phase)+.35*np.sin(2.011*phase)+.19*np.sin(5.007*phase)
        x[21*fs//2:25*fs//2,ch]=np.tanh(2.1*y)*np.exp(-8*(u%.317))
    w=.35*rng.normal(size=fs)
    x[25*fs//2:27*fs//2]=np.stack([w,-w],-1)
    return x,['artificial test signals']

def cases():
    rows=[]
    def add(m,group,v):
        rows.append(dict(group=group,AmpType=m,DualMono=True,DryWet=1,**dict(zip(params,np.array(v,float).round(4)))))
    original=.35+9.6*qmc.LatinHypercube(6,seed=3003).random(6)
    for m in range(7):
        add(m,'center',default)
        for v in original:add(m,'test',v)
        focus={1:[[9.85,5,5,5,5,9],[8.95,8.3,6.1,4,8.7,9.3],[7.25,4,7,9,3,7.75]],
               2:[[5,5,5,5,5,6.25],[8.75,6,3,5,8,6.43],[3.25,6,8,3,4,6.58]],
               5:[[5.93,8,2,7,3,3.8],[.72,6,8,4,9,1.34],[9.1,9,7,1.3,8.1,9.4]]}
        for v in focus.get(m,[[9.85,5,5,5,5,9],[8.75,6,3,5,8,6.43],[.72,6,8,4,9,1.34]]):add(m,'focus',v)
    for m in (1,2,5):
        points=.25+9.65*qmc.LatinHypercube(6,seed=3900+m).random(18)
        if m==1:
            points[:,0]=np.linspace(5.7,10,18)
            points[:6,1]=np.linspace(7.5,10,6)
        if m==2:
            points[:,5]=np.linspace(5.78,6.66,18)
            points[::3,:5]=5
        if m==5:
            points[:8,0]=[.32,.6,3.95,4.92,5.04,5.86,6.06,9.94]
            points[:8,5]=[.82,1.4,2.4,3.5,4.6,5.5,7.45,8.6]
        for v in points:add(m,'fit',v)
    return rows+[None]

if __name__=='__main__':generate(library,44100,False,prefix='Drive',stimulus=drive,settings=cases())

