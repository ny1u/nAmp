"""Estimate a common resampler from high-frequency roll-off, independent of drive."""
from measure import Series,db
import numpy as np
from scipy import optimize,signal
def estimate(fs=44100):
    s=Series("Verify48000" if fs==48000 else "Train44100")
    ratio=44100/fs
    h=s.load(0)[round(fs*.15):round(fs*.25),0]/1e-5
    w=np.linspace(.32,.969,400)*np.pi*ratio
    H=signal.freqz(h,worN=w)[1]
    def objective(x):
        up=signal.sosfreqz(signal.ellip(9,*x,output='sos'),worN=w/2)[1]**2
        y=np.stack([db(H/up),np.unwrap(np.angle(H/up))*8.68]).T
        return (y-np.polynomial.polynomial.polyval(w,np.polynomial.polynomial.polyfit(w,y,5)).T).flatten()
    sol=optimize.least_squares(objective,[.085,80,.433*ratio],bounds=([.005,60,.412*ratio],[.5,110,.45*ratio]))
    print(sol.x,sol.cost)
if __name__=='__main__':estimate();estimate(48000)

