"""Generate dense control sweeps and previously unseen, static verification cases."""
from capture import *
from scipy.stats import qmc
library=Path('C:/ProgramData/Ableton/Live 12 Suite/Resources')
def dense(fs):
    values=np.tile(np.array(default,float),(405,1))
    values[1:202,0]=np.arange(201)/20
    values[202:403,5]=np.arange(201)/20
    pairs=np.array([[g,5,5,5,5,v] for g in [.08,.25,.5,1,1.9,3,4.7,5.2,5.9,7.3,9.3,10]
                    for v in [.08,.25,.5,1,1.5,2.4,4,5.6,6.1,6.6,8.4,9.7,10]])
    controls=qmc.LatinHypercube(6,seed=532).random(1152)
    controls[:384,[0,5]] **= 2
    controls=.05+9.95*controls
    values=np.vstack([values,pairs,controls,np.tile(default,(3,1))]).round(4)
    t=np.arange(fs//2)/fs
    rng=np.random.default_rng(550)
    # Stimulus held constant across parameter changes, with silence at both ends.
    x=np.zeros((len(t),2))
    x[round(.082*fs),0]=1e-5
    x[round(.082*fs),1]=.4
    for ch in range(2):
        noise=rng.normal(size=len(t))
        pink=signal.lfilter([1],[1,-.986],noise)
        wave=.38*noise+.54*pink/np.std(pink)+.62*signal.sawtooth(2*np.pi*119*t)
        for i,lev in enumerate([[.0008,.022,.18,.49],[.23,.009,.075,.29]][ch]):
            start=.145+.081*i
            r=(t>=start)&(t<start+.081)
            x[r,ch]=lev*wave[r]
        if ch:x[(t>=.307)&(t<.388),ch]=.14*np.sin(2*np.pi*372*t[(t>=.307)&(t<.388)])
    return np.tile(x,(len(values),1)),values

def verify():
    cases=[]
    r=qmc.LatinHypercube(6,seed=8026).random(10)
    for m in range(7):
        def add(group,v):
            cases.append(dict(group=group,AmpType=m,DualMono=True,DryWet=1,**dict(zip(params,v))))
        add('center',default)
        for g,v in [(.3,9),(.75,9),(3.75,9),(5.5,9),(8.2,9),(5,.4),(5,1.25),(5,6.25),(5,9.85),(9.2,.65)]:
            add('edge',[g,5,5,5,5,v])
        for a in r:add('test',(.3+9.65*a).round(3))
    return cases+[None]
if __name__=='__main__':
    generate(library,44100,False,True,'Dense',dense)
    generate(library,44100,False,prefix='Blind',settings=verify())

