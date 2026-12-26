"""Differentiable cascade identification. Only runs in the lab."""
from measure import Series,params,data
import time,sys,math,argparse
import numpy as np
import torch

def collect(s):
    assert len(s.files)==365
    s.check()
    dest=data/'fitdata.npy'
    idx=[i for i,c in enumerate(s.cases[:s.n]) if c['group']=='train']
    # Cycling through short excerpts avoids repeatedly decoding WAVs.
    N=int(10.5*s.fs)
    if not dest.exists():
        a=np.lib.format.open_memmap(data/'tempfit.npy','w+',np.float32,(7,len(idx),2,N))
        for m in range(7):
            for j,i in enumerate(idx):
                for retry in range(600):
                    try:
                        a[m,j]=s.load(i+m*s.n)[:N].T
                        break
                    except (RuntimeError,PermissionError):
                        time.sleep(2)
                        s=Series()
                else: raise TimeoutError(i)
            print('read',m,flush=True)
        del a
        (data/'tempfit.npy').replace(dest)

    y=torch.from_numpy(np.load(dest,mmap_mode='c')).to('cuda')
    x=torch.tensor(s.x[:N].T,device='cuda')
    c=torch.tensor([[[s.cases[i+m*s.n][p] for p in params] for i in idx] for m in range(7)],device='cuda')
    return x,y,c



from scipy import signal
from pathlib import Path
CUTOFF=[27,56,115,235,480,980,2000,4050,8100,16200]
TAPS=6
# Each row represents independent dynamics. Low-frequency peaks vary by circuit.
RESONANCE=[120,120,99,94,105,105,90]
RATE=88200
def sos():
    return signal.ellip(9,.0346535,73.60022,.43076131,output='sos')

def bank(n):
    w=np.arange(n//2+1)*2*np.pi/n
    z=np.exp(-1j*w)
    filters=[]
    p=np.exp(-2*np.pi*np.array(CUTOFF)/RATE)[:,None]
    low=(1-p)/(1-p*z)
    bands=np.diff(np.vstack([np.zeros_like(z),low,np.ones_like(z)]),axis=0)
    # A damped resonant pair, two quadratures, and a short correction of phase.
    for f in RESONANCE:
        r=np.exp((-1/6+1j)*2*np.pi*f/RATE)
        a=(1-abs(r))/(1-r*z)
        b=(1-abs(r))/(1-r.conjugate()*z)
        filters.append(np.vstack([bands,a+b,(a-b)/1j,*[z**k for k in range(1,TAPS+1)]]))
    up=signal.sosfreqz(sos(),worN=w)[1]
    hp=lambda f:(1-z)/(1-np.exp(-2*np.pi*f/RATE)*z)
    return np.stack(filters),np.stack([up*hp(15)*2,hp(9),hp(12),up*hp(16)])

def grid(dense):
    knots=list(np.arange(41)/4)
    if dense:
        knots+=[.1,.35,.45,.6,.85,.88,.95,1.05,1.15,1.35,1.45,
                4.65,4.85,4.95,5.05,5.15,5.9,6.035,6.1,6.2,6.4,6.55,6.65,6.7,6.9,9.6,9.85,9.95]
    return np.array(sorted(knots),np.float32)

def features(c,refine,extended=False,dense=False):
    # Piecewise-linear residuals share knots with the single-control experiments.
    u=c/5-1
    v=u.clone()
    v[...,5]-=.8
    knots=torch.tensor([-.5,0,.5],device=c.device)
    a=torch.relu(u.unsqueeze(-1)-knots)-torch.relu((u-v).unsqueeze(-1)-knots)
    blocks=[torch.ones_like(v[...,:1]),v,a.flatten(-2)*1.6]
    if refine:
        blocks.append(.19*torch.stack([v[...,i]*v[...,j] for i in range(6) for j in range(i+1,6)],dim=-1))
    if extended:
        # Local corrections to stage gains and spectra. Width is specified in panel units.
        for i in (0,5):
            knots=torch.tensor(grid(dense),device=c.device)
            right=torch.searchsorted(knots,c[...,i].contiguous()).clamp(1,len(knots)-1)
            t=(c[...,i]-knots[right-1])/(knots[right]-knots[right-1])
            eye=torch.eye(len(knots),device=c.device)
            blocks.append(.52*torch.lerp(eye[right-1],eye[right],t.unsqueeze(-1)))
    return torch.cat(blocks,dim=-1)

def calibrate(args):
    torch.manual_seed(3765)
    print(torch.__version__,torch.cuda.get_device_name(0),flush=True)
    x,y,c=collect(Series())
    device='cuda'
    N=args.length
    B=args.batch
    def t(v):return torch.as_tensor(v,dtype=torch.float32,device=device)
    bank0,base=bank(2*N)
    fixed=torch.tensor(base,dtype=torch.complex64,device=device)
    if args.rock:
        w=np.arange(N+1)*np.pi/N
        z=np.exp(-1j*w)
        up=signal.sosfreqz(sos(),worN=w)[1]
        fixed=fixed.unsqueeze(0).repeat(7,1,1)
        fixed[3]=torch.tensor(np.stack([2*up,np.ones_like(w),np.ones_like(w),up]),device=device)
        fixed=fixed.unsqueeze(1)
        low=torch.tensor(1-(1-z)/(1-np.exp(-2*np.pi*32/RATE)*z),device=device,dtype=torch.complex64)
        cross=t([5.95,1.4])
    basis=torch.view_as_real(torch.tensor(bank0,dtype=torch.complex64,device=device)).flatten(2).contiguous()
    physical=c.clone()
    if args.extended:
        c[[0,1,3,4],:,5]=9
    F=features(c,args.refine,args.extended,args.dense)
    M,K,Fc=F.shape
    L=len(CUTOFF)+1
    D=bank0.shape[1]
    P=torch.zeros((M,Fc,4,D+1),device=device)
    P[:,0,:,:L]=1
    P[:,0,0,:4]=.65
    P[:,0,1,:5]=.8
    P[:,0,2,:5]=.8
    P[:,0,3,:5]=.55
    P[:,0,3,7:11]=1.7
    P[1,0,3]*=-1
    bias=t([[.15,-.25,.04]]*7)
    weights=t([1.]+[.55]*6+[.6]*(Fc-7)).view(1,-1,1)
    scale=t([1]*L+[1,1]+[.20]*TAPS+[.75])
    # Post-level-only models use measured volume taper; others learn power-stage drive.
    post=t([1,1,0,1,1,0,0]).reshape(7,1)
    initial=t([[3,1,1,.65],[4,1.3,1,.55],[4,1,1,.45],[16,1.2,1.1,.45],
               [35,2.5,1.5,.4],[35,2.5,1.5,.4],[6,1.1,1,.5]])
    shape=t([[0.,0.,0.]]*7)
    curve=t([[[0.,0.,0.,.45,1.4,0.,-.45,1.4]]*3]*7)
    hidden=.44*torch.randn((M,25,24),device=device) if args.joint else None
    correction=torch.zeros((M,24,4,D+1),device=device) if args.joint else None
    if args.resume:
        a=np.load(data/(args.resume+'.npz'))
        if args.rock and 'cross' in a:cross.copy_(t(a['cross']))
        prev=t(a['w'])
        if args.dense and prev.shape[1]==122:
            from scipy.interpolate import interp1d
            expanded=interp1d(grid(False),a['w'][:,40:].reshape(7,2,41,4,20),axis=2)(grid(True))
            prev=torch.cat([prev[:,:40],t(expanded).flatten(1,2)],dim=1)
        P[:,:prev.shape[1]].copy_(prev);bias.copy_(t(a['b']))
        if 'shape' in a:shape.copy_(t(a['shape']))
        if 'curve' in a:curve.copy_(t(a['curve']))
        if args.joint and 'hidden' in a:
            hidden.copy_(t(a['hidden']))
            correction.copy_(t(a['correction']))
    if args.extra:
        import json
        series=Series("Dense44100" if args.dense else "Move44100")
        series.check()
        values=t(json.loads((series.folder/(series.key+".json")).read_text())["sources"])
        auto=torch.empty((7,len(values),2,22050),device=device)
        for i in ([1,2,5] if args.drive else [1] if args.boost else range(7)):
            auto[i].copy_(t(series.load(i).reshape(len(values),22050,2).transpose(0,2,1)))
        burst=t(series.x[:22050].T)
        Fx=features(values,args.refine,args.extended,args.dense)
        if args.extended:
            cx=values.unsqueeze(0).repeat(7,1,1)
            cx[[0,1,3,4],:,5]=9
            Fx=features(cx,args.refine,True,args.dense)
    if args.boost:
        # Separate fine-tuning of the asymmetric, history-dependent Boost response.
        assert args.joint and args.dense and not args.rock
        M=1
        P,bias,curve,shape,hidden,correction,initial,post,basis,F,Fx,auto,physical,y=(
            q[1:2].contiguous() for q in (P,bias,curve,shape,hidden,correction,initial,post,basis,F,Fx,auto,physical,y))
        dynamic=t([[[.6,1.3,1.,-.3,.5,0.],[-.8,2.,-.3,.5,-1.,0.]]]*3)
    if args.drive:
        assert args.resume and args.joint and args.dense and not (args.boost or args.rock)
        selection=[1,2,5]
        M=3
        P,bias,curve,shape,hidden,correction,initial,post,basis,F,Fx,auto,physical,y=(
            q[selection].contiguous() for q in (P,bias,curve,shape,hidden,correction,initial,post,basis,F,Fx,auto,physical,y))
        dynamic=t(a['dynamic'])
        if dynamic.shape[1]==2:
            # Two more asymmetric branches. The final two inputs track the slow
            # and fast moving operating point of the preamp.
            dynamic=torch.cat([torch.nn.functional.pad(dynamic,(0,2)),
                t([[[.4,.95,-.5,.4,.6,0.,-.7,.45],[-.65,-1.2,1.3,-1.,-.35,0.,1.4,-.9]]]*3)],1)
        w=np.arange(N+1)*np.pi/N
        z=np.exp(-1j*w)
        poles=np.exp(-2*np.pi*np.array([175,2500])/RATE)[:,None]
        memory=torch.tensor((1-poles)/(1-poles*z),device=device,dtype=torch.complex64)
        # Interpolate between full DC rejection and DC coupling at each
        # interstage boundary. First high-pass is always active.
        direct=torch.ones_like(fixed)
        direct[3]=torch.tensor(signal.sosfreqz(sos(),worN=w)[1],device=device)
        coupling=t(a.get('coupling',[[0,0,.4],[.4,.55,.3],[0,0,0]]))
        if len(coupling)==7:coupling=coupling[selection]
    if args.drive and not args.warm:
        d=Series('Drive44100')
        d.check()
        ids=[[i for i,cfg in enumerate(d.cases[:-1]) if cfg['group']=='fit' and cfg['AmpType']==m] for m in selection]
        assert list(map(len,ids))==[18]*3
        xd=t(d.x[:x.shape[-1]].T)
        yd=t(np.stack([[d.load(i)[:x.shape[-1]].T for i in row] for row in ids]))
        cd=t([[[d.cases[i][p] for p in params] for i in row] for row in ids])
        cd0=cd.clone()
        cd0[0,:,5]=9
        fd=features(cd0,True,True,True)
    if args.settled:
        move=Series('Move44100')
        move.check()
        mv=t(json.loads((move.folder/(move.key+".json")).read_text())["sources"])
        ym=t(np.stack([move.load(i).reshape(len(mv),22050,2).transpose(0,2,1) for i in selection]))
        xm=t(move.x[:22050].T)
        cm=mv.unsqueeze(0).repeat(3,1,1)
        cm[0,:,5]=9
        fm=features(cm,True,True,True)
    if args.limits and not args.pretrain:
        from limits import load
        series,rows=load()
        ids=[i for i,(group,v) in enumerate(rows) if group=='fit']
        assert len(ids)==413 and min(ids)==129
        xx=t(series.x.reshape(-1,44100,2)[ids[0]].T)
        yy=t(np.stack([series.load(i).reshape(-1,44100,2)[ids].transpose(0,2,1) for i in selection]))
        cv=t(np.array([rows[i][1] for i in ids]))
        cp=cv.unsqueeze(0).repeat(3,1,1)
        cp[0,:,5]=9
        # A near-linear low-Volume response in Heavy: hold the spectral
        # coefficients at .25 while using the true control to drive stage 3.
        def heavy_floor(table):
            c=table.clone()
            c[2,:,5].clamp_(min=.25)
            c[0,:,5]=9.
            return features(c,True,True,True)
        ff=heavy_floor(cp)
        F=heavy_floor(physical)
        Fx=heavy_floor(values.unsqueeze(0).repeat(3,1,1))
        fd=heavy_floor(cd)
        fm=heavy_floor(cm)
    if args.limits:
        # Reuse the accumulated band states for a second, differently voiced
        # branch per nonlinear stage. Input/volume trim still precedes it.
        side=torch.zeros((3,7,3,19),device=device)
        side[:,0,:,:]=.27*torch.randn((3,3,19),device=device)
        side[:,0,:,10]=.9
        parallel=t([[[.35,.8,0.],[-.65,-1.2,0.],[.2,.45,0.]]]*3)
        if 'side' in a:
            side=t(a['side'])[selection]
            parallel=t(a['parallel'])[selection]
        # Fixed antialias section at the input, without any stage DC blockers.
        initial_filter=torch.tensor(signal.sosfreqz(sos(),worN=w)[1]*2,device=device,dtype=torch.complex64)
        if dynamic.shape[-1]==8:dynamic=torch.nn.functional.pad(dynamic,(0,3))
    if args.focus:
        if dynamic.shape[-1]==11:dynamic=torch.nn.functional.pad(dynamic,(0,2))
        strength=t(a.get('strength',np.zeros((10,3,4))))
        detail=t(a.get('detail',np.zeros((7,17,4,20))))[selection]
        lowvolume=torch.where(cv[:256,5]<2.7)[0]
    P.requires_grad_()
    bias.requires_grad_()
    rate=t(args.lr)
    shape.requires_grad_()
    opt=[P,bias,shape] if args.refine else [P,bias]
    if args.extended:
        curve.requires_grad_()
        opt.append(curve)
    if args.joint:
        opt.extend([hidden.requires_grad_(),correction.requires_grad_()])
    if args.rock:opt.append(cross.requires_grad_())
    if args.boost:opt.append(dynamic.requires_grad_())
    if args.drive:opt.extend([dynamic.requires_grad_(),coupling.requires_grad_()])
    if args.limits:opt.extend([side.requires_grad_(),parallel.requires_grad_()])
    if args.focus:opt.extend([detail.requires_grad_(),strength.requires_grad_()])
    optimizer=torch.optim.Adam(opt,lr=rate,fused=True,capturable=True)
    timeidx=torch.arange(N,device=device)
    midx=torch.arange(M,device=device)[:,None]

    def step():
        optimizer.zero_grad(set_to_none=True)
        j=torch.randint(0,K,(M,B),device=device)
        j[:,-2:]=0
        if args.focus:j[0,-4:-2]=torch.randint(2,4,(2,),device=device)
        # Gain or volume at the stops is tested separately.
        j=torch.where((j==1)|(j==25),0,j)
        ix=torch.randint(0,2,(M,B),device=device)
        start=torch.randint(0,x.shape[-1]-N,(M,B,1),device=device)
        start[:,:B//3]=torch.randint(7*44100,int(9.5*44100)-N,(M,B//3,1),device=device)
        if args.rock:
            start[3,-4:-2]=torch.randint(282000,308600-N,(2,1),device=device)
        if args.focus:start[0,-4]=torch.randint(int(5.25*44100),int(6.5*44100)-N,(1,),device=device)
        ind=start+timeidx
        ref=y[midx[...,None],j[...,None],ix[...,None],ind]
        raw=x[ix[...,None],ind]
        f=F[midx,j]
        controls=physical[midx,j]
        if args.extra:
            h=B//2
            jj=torch.randint(0,len(values),(M,h),device=device)
            if args.dense:
                # Force coverage of both sweeps and the low-control grid.
                jj[:,:h//3]=torch.randint(0,561,(M,h//3),device=device)
                jj=torch.where((jj==1)|(jj==202),0,jj)
            if args.drive:
                jj[1,:2]=torch.randint(316,338,(2,),device=device)
                jj[2,:2]=torch.randint(405,561,(2,),device=device)
            if args.balance:
                # Reserve examples with low gain/volume and clean excitation.
                # Dense44100 has 384 random combinations skewed to the lower stops.
                jj[2,1:4]=torch.randint(561,945,(3,),device=device)
                ix[2,1:4]=0
            ii=ix[:,:h,None]
            sample=torch.randint(4800 if args.dense else 5600,20400-N,(M,h,1),device=device)+timeidx
            if args.balance:
                sample[2,1:3]=timeidx+int(.211*44100)-N
            ref[:,:h]=auto[midx[...,None],jj[...,None],ii,sample]
            raw[:,:h]=burst[ii,sample]
            f[:,:h]=Fx[midx,jj] if args.extended else Fx[jj]
            controls[:,:h]=values[jj]
        if args.drive and not args.warm:
            n=B//4
            region=slice(h,h+n)
            jd=torch.randint(18,(M,n),device=device)
            sample=torch.randint(2*44100,xd.shape[1]-N,(M,n,1),device=device)
            sample[0,:2]=torch.randint(int(5.25*44100),int(6.5*44100)-N,(2,1),device=device)
            sample=sample+timeidx
            ii=ix[:,region,None]
            raw[:,region]=xd[ii,sample]
            ref[:,region]=yd[midx[...,None],jd[...,None],ii,sample]
            f[:,region]=fd[midx,jd]
            controls[:,region]=cd[midx,jd]
        if args.settled:
            # Supervise only the late burst after large automation jumps.
            reg=slice(h-4,h)
            jm=torch.randint(32,len(mv),(M,4),device=device)
            im=ix[:,reg,None]
            ind=torch.randint(19000-N,20400-N,(M,4,1),device=device)+timeidx
            raw[:,reg]=xm[im,ind]
            ref[:,reg]=ym[midx[...,None],jm[...,None],im,ind]
            f[:,reg]=fm[midx,jm]
            controls[:,reg]=mv[jm]
        if args.limits and not args.pretrain:
            n=B//4
            region=slice(h+n-2,h+2*n-2)
            jl=torch.randint(0,len(ids),(M,n),device=device)
            jl[2,:2]=torch.randint(352,len(ids),(2,),device=device)
            if args.focus:
                region=slice(h+n-4,h+2*n-4)
                jl[0,:3]=torch.randint(256,304,(3,),device=device)
                jl[1:,2:4]=lowvolume[torch.randint(len(lowvolume),(2,2),device=device)]
            ii=ix[:,region,None]
            sample=torch.randint(17400,(41500 if args.focus else 42900)-N,(M,n,1),device=device)+timeidx
            if args.focus:sample[0,:2]=timeidx+int(.645*44100)-N
            raw[:,region]=xx[ii,sample]
            ref[:,region]=yy[midx[...,None],jl[...,None],ii,sample]
            f[:,region]=ff[midx,jl]
            controls[:,region]=cv[jl]
        v=controls[...,5]
        g=controls[...,0]
        coeff=(f@((P*scale).flatten(2)*weights)).view(M,B,4,-1)
        if args.joint:
            z=torch.tanh(f[:,:,:25]@hidden)-torch.tanh(hidden[:,:1])
            coeff=coeff+(.052*(z@(correction*scale).flatten(2))).view(M,B,4,-1)
        if args.focus:
            # Local changes to the tone stack near the ends of Gain/Volume.
            tone=f[:,:,2:6]
            low=torch.relu(-f[:,:,1:2])
            high=torch.relu(f[:,:,1:2])
            quiet=torch.relu(-f[:,:,6:7]-.8)
            near=torch.relu(1-(f[:,:,6:7]+.55).abs()*4)
            terms=torch.cat([tone*low,tone*high,f[:,:,1:6]*quiet,tone*near],-1)
            coeff=coeff+(.095*(terms@(detail*scale).flatten(2))).view(M,B,4,-1)
            # Vary curvature while preserving the linearized gain of each branch.
            context=torch.cat([f[:1,:,:6],low[:1],low[:1].square(),low[:1]*tone[:1,:,:2]],-1)
            slope=(.35*(context@strength.flatten(1))).clamp(-1.6,1.6).exp().view(1,B,3,4,1)
        level=initial[:,None,:]*torch.exp(coeff[...,D].clamp(-5,5))
        vol=torch.maximum(v/24,(v-5)*.25)
        gain=(g/5).clamp(min=0)**1.5
        if args.dense:
            vol=torch.maximum(vol,(v-25/6)/6)
            gain=(g/5)*(g/5).clamp(min=.2).sqrt()
            front=1 if args.drive else 2
            gain[:front]*=(.2+1.8*g[:front]).clamp(max=1)
        adjust=torch.stack([gain,torch.ones_like(v),post+(1-post)*v/9,1-post+post*vol],dim=-1)
        filt=((coeff[...,:D]*(level*adjust).unsqueeze(-1)).flatten(1,2)@basis)
        filt=torch.view_as_complex(filt.view(M,B,4,-1,2))
        if args.drive:
            mix=torch.nn.functional.pad(coupling.clamp(-.25,1.2),(1,0))[:,None,:,None]
            filt=filt*(fixed+mix*(direct-fixed))
        else:filt=filt*fixed
        if args.rock:
            # At high Bass, Rock preserves the absolute low frequency level.
            highpass=torch.sigmoid((cross[0]-controls[3,:,1])*cross[1].clamp(.3,4).exp())
            rock=filt[3,:,0]*(1-highpass[:,None]*low)
            filt=filt.clone()
            filt[3,:,0]=rock
        if args.limits:
            aux=(f[:,:,:7]@(side*scale[:19]).flatten(2)).view(M,B,3,19)
            aux=(aux*adjust[:,:,:3,None]).flatten(1,2)@basis
            aux=torch.view_as_complex(aux.view(M,B,3,-1,2))
        u=torch.stack([raw,torch.zeros_like(raw)],dim=-1).flatten(-2)
        for k in range(4):
            source=u
            spectrum=torch.fft.rfft(u)
            u=torch.fft.irfft(spectrum*filt[:,:,k])
            if k<3:
                b=bias[:,None,k,None]
                drive=u
                z=torch.tanh(u+b)
                z0=torch.tanh(b)
                u=z-z0
                if args.refine:
                    u=u+shape[:,None,k,None]*(z**3-z0**3)
                if args.extended:
                    c2,c5,a1,h1,w1,a2,h2,w2=curve[:,None,k,None].unbind(-1)
                    u=u+c2*(z*z-z0*z0)+c5*(z**5-z0**5)
                    for amp,center,width in ((a1,h1,w1),(a2,h2,w2)):
                        inv=width.clamp(-2,5).exp()
                        u=u+amp*((1+((drive-center)*inv).square()).reciprocal()
                                 -(1+(center*inv).square()).reciprocal())
                if args.drive:
                    main=drive[:1]
                    history=torch.fft.irfft(torch.fft.rfft(main).unsqueeze(2)*memory)
                    d1=main-torch.roll(main,1,-1)
                    d2=torch.roll(d1,1,-1)
                    src=source[:1] if k else source[:1]*(2*g[:1,:,None]).clamp(max=1)
                    bump=u[:1]
                    if args.limits:
                        recent=torch.roll(src,1,-1)
                        older=torch.roll(src,2,-1)
                        oldest=torch.roll(src,3,-1)
                    if args.focus and not k:
                        raw_history=torch.fft.irfft(torch.fft.rfft(src).unsqueeze(2)*memory)
                    for q in range(4):
                        b0,w0,w1,w2,w3,mix,slow,fast=dynamic[k,q,:8].unbind()
                        signal_in=w0*main+w1*d1+w2*d2+w3*src+slow*history[:,:,0]+fast*history[:,:,1]
                        if args.limits:
                            lag1,lag2,lag3=dynamic[k,q,8:11].unbind()
                            signal_in=signal_in+lag1*recent+lag2*older+lag3*oldest
                        if args.focus:
                            if not k:
                                signal_in=signal_in+dynamic[k,q,11]*raw_history[:,:,0]+dynamic[k,q,12]*raw_history[:,:,1]
                            s=slope[:,:,k,q]
                            bump=bump+mix*(torch.tanh(b0+s*signal_in)-torch.tanh(b0))/s
                        else:bump=bump+mix*(torch.tanh(b0+signal_in)-torch.tanh(b0))
                    u=torch.cat((bump,u[1:]))
                if args.limits:
                    path=aux[:,:,k]*spectrum
                    second=torch.fft.irfft(path*initial_filter if k==0 else path)
                    offset,local,amount=parallel[:,None,k,None].unbind(-1)
                    u=u+amount*(torch.tanh(second+local*drive+offset)-torch.tanh(offset))
                if args.boost:
                    d1=drive-torch.roll(drive,1,-1)
                    d2=torch.roll(d1,1,-1)
                    for q in range(2):
                        b0,w0,w1,w2,w3,mix=dynamic[k,q].unbind()
                        u=u+mix*(torch.tanh(b0+w0*drive+w1*d1+w2*d2+w3*source)-torch.tanh(b0))
        pred=u[...,N::2]
        target=ref[...,N//2:]
        denom=target.square().mean(-1)+.0001**2
        ratio=(pred-target).square().mean(-1)/denom
        loss=(ratio+.00015).log().mean()+.00004*P.square().mean()
        if args.extra:loss=loss+.38*torch.sqrt(ratio+.0004).mean()
        if args.refine:loss=loss+.6*torch.log(.005+ratio.mean(-1)).mean()
        if args.extended:
            power=target.square().mean(-1)
            emphasis=(power+.00002).pow(.28)
            loss=(.55*torch.log(.0007+ratio).mean()+.98*torch.log(
                  .0007+(emphasis*ratio).sum(-1)/emphasis.sum(-1)).mean()
                  +.0005*P.square().mean())
        if args.joint:
            # Avoid the systematic low bias of squared error when phase is imperfect.
            magnitude=(pred.square().mean(-1)+1e-8)/denom
            gain_error=(magnitude.sqrt()-1).square()
            score=ratio+.4*gain_error
            loss=(.44*torch.log(.0005+score).mean()+torch.log(
                  .00015+(power*score).sum(-1)/power.sum(-1).clamp(min=1e-8)).mean()
                  +.001*correction.square().mean()+.0005*hidden.square().mean())
        if args.drive:
            # Weight weaker passages while keeping loud material in the objective.
            mass=(power+1e-8).pow(.62)
            score=ratio+.8*gain_error
            loss=(.48*torch.log(.0005+score).mean()+torch.log(
                .00025+(mass*score).sum(-1)/mass.sum(-1)).mean()
                +.001*correction.square().mean()+.0005*hidden.square().mean())
        if args.balance:
            # Energy-normalized pre-emphasis exposes phase/response errors
            # otherwise hidden by the large low-frequency components.
            def high(x):return x[...,1:]-.94*x[...,:-1]
            def energy(x):return x.square().mean(-1)
            err=energy(pred-target)/(power+1e-11)
            bright=energy(high(pred-target))/(energy(high(target))+1e-11)
            level=(torch.log(energy(pred)+1e-11)-torch.log(power+1e-11))*.5
            metric=err+.24*bright+.72*level.square()
            weight=(power+1e-9).pow(.48)
            # Do not amplify silence, DC-only stretches or numerical noise.
            active=power/(power+1e-9)
            loss=(.67*(active*torch.log(.00035+metric)).mean()
                  +torch.log(.0003+(weight*active*metric).sum(-1)/weight.sum(-1)).mean()
                  +.001*correction.square().mean()+.0005*hidden.square().mean())
        if args.settled:
            level=(torch.log(pred.square().mean(-1)+1e-10)-torch.log(power+1e-10))*.5
            metric=ratio+1.6*level.square()
            weight=(power+1e-8).pow(.42)
            # Ignore low-energy decays in which signal from earlier automation dominates.
            active=power/(power+1e-7)
            loss=(.94*(active*torch.log(.0005+metric)).mean()
                  +torch.log(.00025+(weight*active*metric).sum(-1)/weight.sum(-1)).mean()
                  +.001*correction.square().mean()+.0005*hidden.square().mean())
        if args.limits:
            # Combine normalized amplitude, overall energy and waveform errors.
            level=.5*(torch.log(pred.square().mean(-1)+1e-10)-torch.log(power+1e-10))
            metric=ratio+1.15*level.square()
            weight=(power+1e-9).pow(.40 if args.focus else .55)
            active=power/(power+1e-8)
            loss=(.73*(active*torch.log(.0004+metric)).mean()
                  +torch.log(.0002+(weight*active*metric).sum(-1)/weight.sum(-1)).mean()
                  +.001*correction.square().mean()+.0005*hidden.square().mean()+.002*side[:,1:].square().mean())
        if args.focus:loss=loss+.003*detail.square().mean()+.0004*strength.square().mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(opt,3.)
        optimizer.step()
        return ratio.detach()
    stream=torch.cuda.Stream()
    stream.wait_stream(torch.cuda.current_stream())
    with torch.cuda.stream(stream):
        for _ in range(5): step()
    torch.cuda.current_stream().wait_stream(stream)
    graph=torch.cuda.CUDAGraph()
    with torch.cuda.graph(graph): err=step()
    t0=time.time()
    print('training',N,B,args.steps,flush=True)
    stats=[]
    for i in range(args.steps):
        if i%100==0:rate.fill_(args.lr*(.05+.95*math.cos(i/args.steps*math.pi/2)**2))
        graph.replay()
        if i%10==0:stats.append(err.clone())
        if (i+1)%500==0 or i+1==args.steps:
            r=10*torch.stack(stats).clamp(min=1e-10).log10().mean((0,2))
            print(i+1,round(time.time()-t0,1),r.cpu().numpy().round(1),flush=True)
            stats=[]
            joint=dict(hidden=hidden.detach().cpu().numpy(),correction=correction.detach().cpu().numpy()) if args.joint else {}
            if args.boost:joint['dynamic']=dynamic.detach().cpu().numpy()
            if args.drive:
                joint.update(dynamic=dynamic.detach().cpu().numpy(),coupling=coupling.detach().cpu().numpy())
            if args.limits:
                joint.update(side=side.detach().cpu().numpy(),parallel=parallel.detach().cpu().numpy())
            if args.focus:
                joint.update(strength=strength.detach().cpu().numpy(),detail=detail.detach().cpu().numpy())
            if args.rock:joint['cross']=cross.detach().cpu().numpy()
            np.savez(data/(args.tag+'.npz'),**joint,w=P.detach().cpu().numpy(),b=bias.detach().cpu().numpy(),curve=curve.detach().cpu().numpy(),
                     shape=shape.detach().cpu().numpy(),coeff=((P.detach()*scale)*weights.unsqueeze(-1)).cpu().numpy(),init=initial.cpu().numpy(),post=post.cpu().numpy())
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--extra',action='store_true')
    a.add_argument('--refine',action='store_true')
    a.add_argument('--extended',action='store_true')
    a.add_argument('--dense',action='store_true')
    a.add_argument('--joint',action='store_true')
    a.add_argument('--rock',action='store_true')
    a.add_argument('--pretrain',action='store_true')
    a.add_argument('--focus',action='store_true')
    a.add_argument('--limits',action='store_true')
    a.add_argument('--settled',action='store_true')
    a.add_argument('--balance',action='store_true')
    a.add_argument('--warm',action='store_true')
    a.add_argument('--drive',action='store_true')
    a.add_argument('--boost',action='store_true')
    a.add_argument('--tag',default='model')
    a.add_argument('--resume')
    a.add_argument('--length',type=int,default=3072)
    a.add_argument('--batch',type=int,default=16)
    a.add_argument('--lr',type=float,default=.025)
    a.add_argument('--steps',type=int,default=16000)
    args=a.parse_args()
    if args.warm or args.balance:assert args.drive
    if args.drive:assert args.batch>=12 and args.extra and args.extended and args.refine
    if args.balance:assert args.length<=8192
    if args.settled:assert args.drive and not args.balance and not args.warm and args.batch>=24
    if args.focus:assert args.limits and not args.pretrain
    if args.pretrain:assert args.limits
    if args.limits:assert args.settled and args.batch%4==0
    calibrate(args)




