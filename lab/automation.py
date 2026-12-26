"""Eight tracks, 384 timed control changes per model. Requires the same local templates as capture.py."""
from capture import *
from scipy.stats import qmc
def movement(fs):
    rng=np.random.default_rng(2160)
    # Pairs of identical bursts at different controls. First 32 events check the taper.
    values=np.vstack([default,np.tile(default,(31,1)),.2+9.8*qmc.LatinHypercube(6,seed=2145).random(352)])
    values[1:21,-1]=np.arange(1,21)*.5
    values[21:31,0]=np.arange(1,11)
    x=np.zeros((fs//2,2))
    t=np.arange(len(x))/fs
    for ch in range(2):
        a=rng.standard_normal(len(t))
        if ch:a=signal.lfilter([1],[1,-.988],a)
        a/=np.std(a)
        x[:,ch]=a*.12*np.exp(-6*((t*9)%1))+.1*signal.sawtooth(2*np.pi*t*112)*np.sin(2*np.pi*4*t)
    x[:fs//9]=0
    x[-fs//30:]=0
    return np.tile(x,(len(values),1)),values.round(4)

def envelopes(a,demo,values):
    envs=a.find('AutomationEnvelopes/Envelopes')
    assert envs is not None
    for j,key in enumerate(params):
        e=deepcopy(demo.find('.//AudioTrack/AutomationEnvelopes/Envelopes/AutomationEnvelope'))
        e.set('Id',str(j))
        put(e,'EnvelopeTarget/PointeeId',a.find('.//Amp/'+key+'/AutomationTarget').get('Id'))
        ev=e.find('Automation/Events')
        ev.clear()
        for i,v in enumerate(values[:,j]):
            if i:
                ET.SubElement(ev,'FloatEvent',Id=str(2*i),Time=str(i),Value=str(values[i-1,j]))
            ET.SubElement(ev,'FloatEvent',Id=str(2*i+1),Time=str(i if i else -63072000),Value=str(v))
        envs.append(e)
if __name__=='__main__':
    generate(Path('C:/ProgramData/Ableton/Live 12 Suite/Resources'),44100,False,True)
