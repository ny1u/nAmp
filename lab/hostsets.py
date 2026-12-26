"""Create new, local DAW test documents from user-owned empty test fixtures. Never ship the fixtures."""
import struct,sys
from capture import *
root=data.parents[1]
def state(m,mix=1):
    p=dict(model=m,gain=5,bass=5,middle=5,treble=5,presence=5,volume=9,mix=mix,output=1,bypass=0)
    return ('<nAmp uiWidth="510">'+''.join(f'<PARAM id="{k}" value="{float(v)}"/>' for k,v in p.items())+'</nAmp>').encode()

def live(source):
    d=read(source)
    model=d.find('.//PluginDevice')
    assert model is not None
    tracks=d.find('LiveSet/Tracks')
    track=tracks.find('AudioTrack')
    wav=data/'Seed Project/Train44100.wav'
    for node in list(tracks):
        if node.tag!='ReturnTrack':tracks.remove(node)
    ids=itertools.count(100000)
    for i in range(7):
        a=deepcopy(track);a.set('Id',str(200+i))
        for key in ['UserName','EffectiveName']:put(a,'Name/'+key,f'Host{i}')
        clip=a.find('.//AudioClip')
        for k,v in dict(RelativePathType=1,RelativePath=wav.name,Path=wav.as_posix(),OriginalFileSize=wav.stat().st_size,OriginalCrc=0).items():put(clip,'SampleRef/FileRef/'+k,v)
        for k,v in {'CurrentStart':0,'CurrentEnd':28,'Loop/LoopEnd':14,'Loop/OutMarker':14,'Loop/HiddenLoopEnd':14,'SampleRef/DefaultDuration':617400,'SampleRef/DefaultSampleRate':44100,'SampleRef/LastModDate':int(wav.stat().st_mtime)}.items():put(clip,k,v)
        fx=a.find('DeviceChain/DeviceChain/Devices')
        fx.clear()
        if a.find('AutomationEnvelopes/Envelopes') is not None:a.find('AutomationEnvelopes/Envelopes').clear()
        plugin=deepcopy(model)
        plugin.find('ParameterList').clear()
        for e in plugin.iter():
            if e.tag=='Uid':
                for f,v in zip(e,struct.unpack('>4i',bytes.fromhex('ABCDEF019182FAEB4E7931754E614D31'))):f.set('Value',str(v))
            if 'nCorpus' in e.get('Value',''):e.set('Value',e.get('Value').replace('nCorpus','nAmp'))
        proc=plugin.find('.//ProcessorState')
        b=bytes.fromhex(proc.text)
        n=struct.unpack('<I',b[4:8])[0]
        xml=state(i)
        proc.text=(b[:4]+struct.pack('<I',len(xml))+xml+b[n+8:]).hex().upper()
        fx.append(plugin)
        for h in a.iter():
            if h.tag=='Pointee' or (h.tag.endswith('Target') and 'Id' in h.attrib):h.set('Id',str(next(ids)))
        tracks.insert(i,a)
    put(d,'LiveSet/NextPointeeId',next(ids))
    put(d,'LiveSet/MainTrack/DeviceChain/Mixer/Volume/Manual',0)
    with gzip.open(data/'Seed Project/Host.als','xb') as f:f.write(ET.tostring(d,encoding='utf-8',xml_declaration=True))

def fl(source):
    folder=data/'fltest'
    folder.mkdir(exist_ok=True)
    binary=root/'dist/nAmp.vst3/Contents/x86_64-win/nAmp.vst3'
    source=Path(source).read_bytes()
    assert source.count(b'<nCorpus ')==source.count(b'Ny1uNcR1')==1
    assert source[14:18]==b'FLdt'
    def pack(n):
        return bytes([n]) if n<128 else bytes([128+(n&127)])+pack(n>>7)
    # Preserve opaque FL chunks, including the extended channel records.
    head=source.rindex(bytes.fromhex("d5d5510c000000"),0,source.index(b"Ny1uNcR1"))
    tail=head+3+10453
    assert source[tail:tail+6]==bytes.fromhex("620000620100")
    for m in range(8):
        part=source[head+3:tail].replace(b'Ny1uNcR1',b'Ny1uNaM1')
        for key,val in [(54,b'nAmp'),(55,str(binary).encode())]:
            j=part.index(struct.pack('<I',key),part.index(b'Ny1uNaM1'))
            size=struct.unpack_from('<Q',part,j+4)[0]
            part=part[:j+4]+struct.pack('<Q',len(val))+val+part[j+12+size:]
        first=part.index(b'<nCorpus ')
        last=part.index(b'</nCorpus>')+10
        xml=state(m%7,int(m!=7))
        part=part[:first]+xml.ljust(last-first)+part[last:]
        out=bytearray(source[:head+1]+pack(len(part))+part+source[tail:])
        struct.pack_into('<I',out,18,len(out)-22)
        assert b'nCorpus' not in out
        (folder/f'amp{m}.flp').write_bytes(out)

if __name__=='__main__':
    if sys.argv[1]=='fl':fl(sys.argv[2])
    else:live(sys.argv[2])
