from measure import *
from scipy import signal
def inspect(s):
    f=np.array([50,100,200,400,800,1600,3200,6400,12800,18000])
    sos=signal.ellip(9,.03465,73.60,.43076,output='sos')
    up=signal.sosfreqz(sos,worN=f*np.pi/44100)[1]**2
    for m in range(7):
        i=m*s.n
        try:
            a=s.load(i)
            H=np.fft.rfft(a[6615:11025,0]/1e-5)[f//10]/up
            print(names[m],'peak',round(abs(a).max(),2),'amp',np.round(db(H)).astype(int),'phase',np.round(np.angle(H),1))
            print('rms at 400 Hz',np.round([db(rms(a[round(s.fs*(4.1+.25*k)):round(s.fs*(4.2+.25*k)),0])) for k in range(6)],1))
            r=slice(44100,440000,8)
            u=a[r,0]
            print('gain0, volume0',abs(s.load(i+7)).max(),abs(s.load(i+31)).max())
            for k in [32,33,34,35,36]:
                b=s.load(i+k)[r,0];g=(u@b)/(u@u)
                print(round(g,4),round(db(rms(b-g*u)/max(1e-10,rms(b)))),end=' / ')
            print()
        except (RuntimeError,PermissionError):break
if __name__=='__main__': inspect(Series())
