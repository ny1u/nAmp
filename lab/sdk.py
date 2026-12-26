"""Bitwise comparison of a real loaded VST3 with the offline reference executable."""
from pathlib import Path
import numpy as np
from capture import data,names
import csv
with (data/'host.f32').open('rb') as actual,(data/'Train44100-final.f32').open('rb') as ref, (data.parents[1]/'docs/SDK-final.csv').open('w',newline='') as f:
    out=csv.writer(f)
    out.writerow(['model','routing','train_index','frames','max_abs_error','bit_equal'])
    n=44100*14
    for i in [105]+[m*52 for m in range(7)]:
        ref.seek(n*8*i)
        x=ref.read(n*8)
        y=actual.read(n*8)
        assert len(y)==len(x)==n*8
        delta=np.max(abs(np.frombuffer(x,np.float32)-np.frombuffer(y,np.float32)))
        out.writerow([names[i//52],'Mono' if i==105 else 'Dual',i,n,delta,int(x==y)])
        print(i,delta,x==y)
        assert delta<1e-5
    assert not actual.read(1)
