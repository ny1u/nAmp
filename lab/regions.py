"""Identify the largest contributions to the time-domain error."""
from measure import *
import sys
def regions(key,tag):
    s=Series(key)
    a=np.memmap(data/(key+'-'+tag+'.f32'),np.float32,'r',shape=(7*s.n,len(s.x),2))
    bounds=np.array([0,1,2,3,4,4.75,5,5.25,5.5,6.5,7,9.5,10.5,12.5])
    print(bounds)
    for m in range(7):
        idx=m*s.n
        target=s.load(idx)
        e=a[idx]-target
        def segments(z):
            return np.array([np.sum(z[int(i*s.fs):int(j*s.fs)]**2) for i,j in zip(bounds,bounds[1:])])
        err=segments(e);ref=segments(target)
        print(names[m], 'dB', (10*np.log10(err/ref)).round().astype(int),'share',(100*err/err.sum()).round().astype(int))
if __name__=='__main__':regions(*sys.argv[1:])
