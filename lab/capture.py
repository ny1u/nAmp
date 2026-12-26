"""Build local-only Amp measurement sets from the user's own Live installation."""
from pathlib import Path
from copy import deepcopy
import argparse, gzip, itertools, json, xml.etree.ElementTree as ET
import numpy as np
from scipy import signal
import soundfile as sf

data=Path(__file__).resolve().parent/'data'
params='Gain Bass Middle Treble Presence Volume'.split()
names='Clean Boost Blues Rock Lead Heavy Bass'.split()
default=[5,5,5,5,5,9]

def probe(root,fs):
    rng=np.random.default_rng(16733)
    x=np.zeros((fs*14,2))
    t=np.arange(fs)/fs
    def insert(sec,a):
        j=round(sec*fs)
        x[j:j+len(a)]=a[:,None] if a.ndim==1 else a
    for j,p in enumerate([(1e-5,0),(0,1e-3),(.08,.08),(.6,-.6)]):
        x[round(fs*(.15+.2*j))]=p
    for i,lev in enumerate([1e-5,.01,.3]):
        insert(1+i,lev*signal.chirp(t,22,1,fs*.46,method='logarithmic'))
    for i,lev in enumerate([.0001,.001,.01,.05,.2,.9]):
        u=t[:fs//4]
        insert(4+i*.25,lev*np.array([np.sin(2*np.pi*f*u) for f in (400,88)]).T)
    insert(5.5,.1*(np.sin(2*np.pi*700*t)+np.sin(2*np.pi*940*t)))
    insert(6.5,np.where(t<.2,.1,np.where(t<.4,-.1,0)))
    for i in range(10):
        w=rng.normal(size=(fs//4,2))
        w[:,1]=np.fft.irfft(np.fft.rfft(w[:,1])/np.sqrt(np.arange(len(w)//2+1)+1),len(w))
        w/=w.std(axis=0)
        insert(7+.25*i,w*[.0002,.001,.006,.02,.08,.23,.004,.03,.13,.04][i])
    insert(9.5,np.stack([signal.sawtooth(2*np.pi*129*t)*.22*t,
                         np.sin(2*np.pi*67*t)*.3*np.exp(-4*(t%.25))],1))
    # Hold these out of training. Local recordings can replace library examples.
    samples=root/'Core Library/Samples'
    sources=[]
    for i,file in enumerate(['Electric Guitar Muffled C# Minor 96 bpm.wav','Bass Guitar Feel.wav',
                              '80s Drum Machine Wingman 120 bpm.wav','Drum and Bass Rolling 170 bpm.wav']):
        path=data/('guitarDI.wav' if i==0 else 'bassDI.wav' if i==1 else file)
        if not path.exists(): path=next(samples.rglob(file))
        sources.append(path.name)
        a,sr=sf.read(path,always_2d=True)
        a=signal.resample_poly(a,fs,sr,axis=0)
        j=int(np.clip(np.argmax(abs(a[:,0]))-fs//6,0,max(0,len(a)-fs//2)))
        insert(10.5+.5*i,.28*a[j:j+fs//2,:2])
    w=rng.normal(0,.1,fs)
    insert(12.5,np.stack([w,-w],1))
    return x,sources

def matrix(smoke):
    rng=np.random.default_rng(33413)
    cases=[]
    for m in range(7):
        def add(group='train',v=default,dual=True,mix=1):
            cases.append(dict(group=group,AmpType=m,DualMono=dual,DryWet=mix,**dict(zip(params,v))))
        add()
        add('mono',dual=False)
        for level in ([.5] if smoke else [0,.25,.5,.75]): add('mix',dual=False,mix=level)
        if not smoke:
            add('repeat')
            for k in range(6):
                for value in ([0,1,2.5,4,6,7.5,9,10] if k==0 else [0,1,2.5,5,7.5,10] if k==5 else [0,2.5,7.5,10]):
                    v=default.copy()
                    v[k]=value
                    add(v=v)
            for _ in range(10): add(v=np.round(rng.uniform(.25,10,6),3))
        for _ in range(2 if smoke else 5): add('test',np.round(rng.uniform(.5,9.95,6),3))
    return cases+[None]

def read(p):
    with gzip.open(p) as f: return ET.parse(f).getroot()

def put(n,k,v):
    n.find(k).set('Value',str(v).lower() if isinstance(v,bool) else str(v))

def generate(root,fs,short,auto=False,prefix=None,stimulus=None,settings=None):
    folder=data/'Seed Project'
    seed=read(folder/'Seed.als')
    key=(prefix or ('Move' if auto else 'Check' if short else 'Train'))+str(fs)
    dst=folder/(key+'.als')
    if dst.exists(): raise FileExistsError(dst)
    if auto:
        from automation import movement,envelopes
        x,values=(stimulus or movement)(fs)
        sources=values.tolist()
    else:x,sources=(stimulus or probe)(root,fs)
    wav=folder/(key+'.wav')
    sf.write(wav,x,fs,subtype='FLOAT')
    d=read(root/'Core Library/Defaults/Creating Tracks/Audio Track/Default Audio Track.als')
    demo=read(next((root/'Core Library/Lessons/Demo Songs').glob('*Intro Demo*.als')))
    assert d.get('MinorVersion')==seed.get('MinorVersion')==demo.get('MinorVersion')
    device=seed.find('.//Amp')
    tracks=d.find('LiveSet/Tracks')
    track=tracks.find('AudioTrack')
    clip=demo.find('.//AudioTrack/DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events/AudioClip')
    clip.attrib.update(Id='0',Time='0')
    sec=len(x)/fs
    for k,v in {'Name':'Probe','CurrentStart':0,'CurrentEnd':sec*2,'Loop/LoopEnd':sec,'Loop/OutMarker':sec,'Loop/HiddenLoopEnd':sec,'Fade':'false','TakeId':-1,'SampleRef/DefaultDuration':len(x),'SampleRef/DefaultSampleRate':fs,'SampleRef/LastModDate':int(wav.stat().st_mtime)}.items(): put(clip,k,v)
    for k,v in dict(RelativePathType=1,RelativePath=wav.name,Path=wav.as_posix(),LivePackName='',LivePackId='',OriginalFileSize=wav.stat().st_size,OriginalCrc=0).items(): put(clip,'SampleRef/FileRef/'+k,v)
    clip.find('WarpMarkers')[1].attrib.update(SecTime='0.5',BeatTime='1')
    track.find('DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events').append(clip)
    for a in list(tracks):
        if a.tag!='ReturnTrack': tracks.remove(a)
    ids=itertools.count(100000)
    cases=settings if settings is not None else matrix(short)
    if auto:cases=[c for c in matrix(True) if c is None or c['group']=='train']
    for i,c in enumerate(cases):
        a=deepcopy(track)
        a.set('Id',str(i+100))
        for k in ['UserName','EffectiveName']: put(a,'Name/'+k,key+f'-{i:03}')
        if c:
            fx=deepcopy(device)
            fx.set('Id','0')
            for k,v in c.items():
                if k!='group': put(fx,k+'/Manual',v)
            a.find('DeviceChain/DeviceChain/Devices').append(fx)
        for h in a.iter():
            if h.tag=='Pointee' or (h.tag.endswith('Target') and 'Id' in h.attrib): h.set('Id',str(next(ids)))
        if auto and c:envelopes(a,demo,values)
        tracks.insert(i,a)
    put(d,'LiveSet/NextPointeeId',next(ids))
    put(d,'LiveSet/SelectedDocumentViewInMainWindow',1)
    put(d,'LiveSet/MainTrack/DeviceChain/Mixer/Volume/Manual',0)
    dst.with_suffix('.json').write_text(json.dumps(dict(sources=sources,cases=cases),indent=1))
    with gzip.open(dst,'wb') as f: f.write(ET.tostring(d,encoding='UTF-8',xml_declaration=True))
    print(len(cases),sec,fs,seed.get('Creator'),dst)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--resources',type=Path,default=Path('C:/ProgramData/Ableton/Live 12 Suite/Resources'))
    p.add_argument('--fs',type=int,default=44100)
    p.add_argument('--short',action='store_true')
    p.add_argument('--prefix')
    a=p.parse_args()
    generate(a.resources,a.fs,a.short,prefix=a.prefix)


