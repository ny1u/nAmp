"""Audit Dense44100 input, reference Gain / Volume responses and transfer tables."""
from measure import *
import csv
def scan():
    s=Series("Dense44100")
    s.check()
    v=np.array(json.loads((s.folder/(s.key+'.json')).read_text())['sources'])
    assert len(v)==1716
    x=s.x.reshape(len(v),-1,2)
    assert np.array_equal(x[0],x[-1])
    rows=[]
    for i,name in enumerate(names):
        y=s.load(i).reshape(len(v),-1,2)
        r=y[:,7100:20100,:].reshape(len(v),-1)
        level=db(rms(r,1))
        corr=(r@r[0])/(np.linalg.norm(r,axis=1)*np.linalg.norm(r[0])+1e-14)
        print(name,'repeat db',np.round(level[[0,101,382,403,404,-1]],3),'corr',corr[[0,101,382,403,404,-1]].round(4),flush=True)
        for k,off in enumerate([1,202]):
            u=y[off:off+201]
            small=db(rms(u[:,3490:5800,0],1))
            signal=level[off:off+201]-level[0]
            print(('Gain','Vol')[k],'level',np.round(signal[[1,2,5,10,15,*range(20,201,10)]],2))
            jump=np.where(np.abs(np.diff(small))>1.5)[0]
            print('IR dB jumps',[(j/20,round(float(small[j+1]-small[j]),1)) for j in jump if j>12][:15],flush=True)
            for j in range(len(u)):
                rows.append([name,('Gain','Volume')[k],j*.05,small[j],signal[j],corr[off+j]])
    with (data/'Taper.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['model','knob','value','ir_dbfs','relative_db','r_to_center'])
        out.writerows(rows)
if __name__=='__main__': scan()
