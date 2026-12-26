"""Compare host exports against C++ on the corresponding probe."""
from measure import *
import subprocess, csv
root=data.parents[1]
def compare(fl,folder=data/'fltest'):
    if fl:
        dry,fs=sf.read(folder/'amp7.wav',dtype='float32')
        assert fs==44100 and abs(dry).max()>.01
        paths=[folder/f'amp{i}.wav' for i in range(7)]
        tag='FL'
    else:
        s=Series()
        dry,fs=s.x,s.fs
        paths=[max((s.folder/'Samples/Processed/Freeze').glob(f'Freeze Host{i} *.wav'),key=lambda p:p.stat().st_size) for i in range(7)]
        tag='Live'
    dry.tofile(data/(tag+'in.f32'))
    (data/'host.jobs').write_text(''.join(f'{fs} {i} 5 5 5 5 5 9 1 1 0\n' for i in range(7)))
    subprocess.run([root/'build/Release/render.exe',data/(tag+'in.f32'),data/'host.jobs',data/(tag+'out.f32'),'255'],check=True)
    ref=np.fromfile(data/(tag+'out.f32'),np.float32).reshape(7,-1,2)
    result=[]
    for i,path in enumerate(paths):
        v,sr=sf.read(path,dtype='float32',frames=len(dry))
        assert sr==fs and len(v)==len(dry) and abs(v).max()>.0001
        e=v-ref[i]
        result.append([names[i],db(rms(v)),abs(v).max(),abs(e).max(),db(rms(e)),np.corrcoef(ref[i].flatten(),v.flatten())[0,1]])
        print(tag,names[i],np.round(result[-1][1:],6))
    with open(root/'docs'/(tag+'-final.csv'),'w',newline='') as f:
        csv.writer(f).writerows([['model','rms_dbfs','peak','max_error','null_dbfs','correlation'],*result])
if __name__=='__main__':
    import sys
    for target in sys.argv[1:]:
        if target.startswith('fl='):compare(True,data/target[3:])
        elif target in ('fl','live'):compare(target=='fl')
        else:raise ValueError('Expected fl, fl=folder or live')
