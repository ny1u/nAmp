#pragma once
#include "Parameters.h"
#include "Model.h"
#include <algorithm>
#include <cmath>
#include <numbers>

namespace na {
// Four independent linear systems per model, separated by biased nonlinear
// stages. The basis is fixed so automation cannot move a pole outside the unit circle.
constexpr float tau=2*std::numbers::pi_v<float>;
struct Tuning {
    int kernel=0, factor=2;

    float rockPole=0,slowPole=0,fastPole=0;
    float pole[10],dc[4],real[7],imag[7],drive[7];
    void setup(float sr) noexcept {
        factor=sr>=80000?1:2;
        float rate=sr*factor;
        kernel=rate>92000?1:0;

        float step=tau/rate;
        rockPole=1-std::exp(-step*32);
        slowPole=1-std::exp(-step*175);
        fastPole=1-std::exp(-step*2500);
        for(int i=0;i<10;++i)pole[i]=1-std::exp(-step*fit::hz[i]);
        for(int i=0;i<4;++i)dc[i]=1-std::exp(-step*std::array{15,9,12,16}[i]);
        for(int i=0;i<7;++i){
            float a=step*fit::peak[i],r=std::exp(-a/6);
            real[i]=r*std::cos(a);imag[i]=r*std::sin(a);drive[i]=2*(1-r);
        }
    }
};
struct Coeff {
    float w[4][19]{},side[3][19]{};
    float strength[3][4]{};
    float rockCut=0,boostInput=0;
    void set(int m,const Params& p) noexcept {
        // Measured on Rock only. Vary low-frequency attenuation as Bass moves.
        rockCut=m==3?1.f/(1.f+std::exp(std::clamp((p[Bass]-fit::cross[0])*fit::cross[1],-50.f,50.f))):0.f;
        boostInput=std::min(1.f,p[Gain]*2.f);
        // Heavy is nearly linear in Volume below .25. Freeze only the
        // voicing here. Stage 3 still uses the true value down to silence.
        float voicing=m==5?std::max(.25f,p[Volume]):p[Volume];
        float f[40]={1};
        const bool post=fit::post[m]>.5f;
        for(int i=0;i<6;++i){
            if(i==5&&post)continue;
            float u=(i==5?voicing:p[Gain+i])*.2f-1,offset=i==5?.8f:0;
            f[i+1]=u-offset;
            for(int j=0;j<3;++j){
                float k=(j-1)*.5f;
                f[7+i*3+j]=1.6f*(std::max(0.f,u-k)-std::max(0.f,offset-k));
            }
        }
        const bool layered=m==1 || m==2 || m==5;
        float detail[17]{};
        if(layered){
            float low=std::max(0.f,-f[1]),high=std::max(0.f,f[1]);
            float quiet=std::max(0.f,-f[6]-.8f),nearBreak=std::max(0.f,1-4*std::abs(f[6]+.55f));
            for(int j=0;j<4;++j){
                detail[j]=low*f[2+j];
                detail[4+j]=high*f[2+j];
                detail[13+j]=nearBreak*f[2+j];
            }
            for(int j=0;j<5;++j)detail[8+j]=quiet*f[1+j];
            if(m==1){
                const float context[]={1,f[1],f[2],f[3],f[4],f[5],low,low*low,detail[0],detail[1]};
                for(int k=0;k<3;++k)for(int h=0;h<4;++h){
                    float amount=0;
                    for(int j=0;j<10;++j)amount+=fit::strength[j][k][h]*context[j];
                    strength[k][h]=std::exp(std::clamp(amount,-1.6f,1.6f));
                }
            }
        }
        int term=25;
        for(int i=1;i<=6;++i)for(int j=i+1;j<=6;++j)f[term++]=f[i]*f[j];
        float v=p[Volume],g=.2f*p[Gain];
        float pre=g*std::sqrt(g),out=std::max(v/24,(v-5)*.25f);
        if constexpr(fit::dense){
            pre=g*std::sqrt(std::max(g,.2f));
            if(m<2)pre*=std::min(1.f,.2f+1.8f*p[Gain]);
            out=std::max(out,(v-25.f/6)/6);
        }
        const float trim[4]={pre,1,post?1:v/9,post?out:1};
        float residual[24]{};
        for(int h=0;h<24;++h){
            float b=fit::hidden[m][0][h],u=b;
            for(int j=1;j<25;++j)u+=f[j]*fit::hidden[m][j][h];
            residual[h]=std::tanh(u)-std::tanh(b);
        }
        constexpr int count=int(std::size(fit::knots));
        int base[2];
        float fraction[2];
        for(int d=0;d<2;++d){
            float pos=d?(post?9.f:voicing):p[Gain];
            const float* k=fit::knots;
            int j=int(std::lower_bound(k+1,k+count,pos)-k)-1;
            base[d]=40+count*d+j;
            fraction[d]=(pos-k[j])/(k[j+1]-k[j]);
        }
        // Regularized residual level calibration. Post-volume models use a
        // scalar, so their measured three-segment taper is unchanged.
        int jv=base[1]-40-count;
        auto& table=fit::trimDb[m];
        float db=table[jv]+(table[jv+1]-table[jv])*fraction[1];
        float outputScale=std::exp(db*0.11512925465f);
        for(int i=0;i<4;++i){
            float a[20]{};
            for(int k=0;k<40;++k)if(f[k]!=0){
                const auto& row=fit::matrix[m][k][i];
                for(int j=0;j<20;++j)a[j]+=f[k]*row[j];
            }
            for(int d=0;d<2;++d){
                const auto& lo=fit::matrix[m][base[d]][i];
                const auto& hi=fit::matrix[m][base[d]+1][i];
                for(int j=0;j<20;++j)a[j]+=lo[j]+(hi[j]-lo[j])*fraction[d];
            }
            for(int h=0;h<24;++h){
                const auto& row=fit::joint[m][h][i];
                for(int j=0;j<20;++j)a[j]+=residual[h]*row[j];
            }
            if(layered)for(int h=0;h<17;++h)if(detail[h]!=0){
                const auto& row=fit::detail[m][h][i];
                for(int j=0;j<20;++j)a[j]+=detail[h]*row[j];
            }
            float gain=trim[i]*fit::level[m][i]*std::exp(std::clamp(a[19],-5.f,5.f));
            if(i==3)gain*=outputScale;
            for(int j=0;j<19;++j)w[i][j]=(j<10?a[j]-a[j+1]:a[j])*gain;
            if(i<3 && (m==1 || m==2 || m==5)){
                float b[19]{};
                for(int k=0;k<7;++k)for(int j=0;j<19;++j)b[j]+=f[k]*fit::side[m][k][i][j];
                for(int j=0;j<19;++j)side[i][j]=(j<10?b[j]-b[j+1]:b[j])*trim[i];
            }
        }
    }
};
struct Linear {
    float state[10]{},re=0,im=0,history[6]{},mean=0;
    float run(float x,const Tuning& t,const float* w,int m,int k,float rockCut,const float* side=nullptr,float* out=nullptr) noexcept {
        float y=x*w[10];
        for(int i=0;i<10;++i){
            state[i]+=t.pole[i]*(x-state[i]);
            y+=w[i]*state[i];
        }
        float next=t.real[m]*re-t.imag[m]*im+t.drive[m]*x;
        im=t.imag[m]*re+t.real[m]*im;re=next;
        y+=w[11]*re+w[12]*im;
        // Both voicings see identical pole and delay states, before the
        // delay line advances. The auxiliary branch has no separate feedback.
        if(side){
            float z=x*side[10]+re*side[11]+im*side[12];
            for(int i=0;i<10;++i)z+=state[i]*side[i];
            for(int i=0;i<6;++i)z+=history[i]*side[13+i];
            *out=z;
        }
        for(int i=5;i>=0;--i){
            y+=history[i]*w[i+13];
            history[i]=i?history[i-1]:x;
        }
        if(m==3 && fit::cross[0]>0){
            if(k!=0)return y;
            float hp=y-rockCut*mean;
            mean+=t.rockPole*(y-mean);
            return hp;
        }
        float hp=y-mean;
        // A fraction of the slowly varying bias reaches the next stage.
        float coupled=k?fit::coupling[m][k-1]*mean:0.f;
        mean+=t.dc[k]*hp;
        return hp+coupled;
    }
};
struct Resampler {
    // Cascaded biquads, transposed DF-II. Their phase is part of the measured response.
    float z[5][2]{};
    float run(float x,int kernel) noexcept {
        for(int i=0;i<5;++i){
            const auto& a=fit::aa[kernel][i];
            float y=a[0]*x+z[i][0];
            z[i][0]=a[1]*x-a[4]*y+z[i][1];
            z[i][1]=a[2]*x-a[5]*y;
            x=y;
        }
        return x;
    }
};
// Compute the change from the operating point without subtracting nearly
// equal transfer values. Small-signal impulses can be below -100 dBFS.
inline float bend(float x,float z0) noexcept {
    float t=std::tanh(x);
    return t*(1-z0*z0)/(1+z0*t);
}
inline float transfer(float x,int m,int k,const float* zero) noexcept {
    const auto& p=fit::curve[m][k];
    float z0=zero[k],dz=bend(x,z0),z=z0+dz;
    float d2=dz*(z+z0),d3=dz*z*z+d2*z0;
    float d5=d3*z*z+d2*z0*z0*z0;
    float a=(x-p[3])*p[4],b=(x-p[6])*p[7];
    return dz+p[0]*d2+fit::shape[m][k]*d3+p[1]*d5+
           zero[15+2*k]*x*(2*p[3]-x)/(1+a*a)+zero[16+2*k]*x*(2*p[6]-x)/(1+b*b);
}
struct Channel {
    Linear filter[4];
    Resampler up,down;
    float delayed[3][3]{},rawSlow=0,rawFast=0;
    float previous[3]{},slope[3]{},slow[3]{},fast[3]{};
    float tick(float x,int m,const Tuning& t,const Coeff& c,const float* zero) noexcept {
        float y=0;
        for(int phase=0;phase<t.factor;++phase){
            float v=up.run(phase?0:t.factor*x,t.kernel);
            for(int k=0;k<3;++k){
                bool layered=m==1 || m==2 || m==5;
                float second=0;
                float drive=filter[k].run(v,t,c.w[k],m,k,c.rockCut,layered?c.side[k]:nullptr,&second);
                float y0=transfer(drive,m,k,zero);
                if(m==1){
                    float diff=drive-previous[k];
                    // Stage zero sees the same impulse train as the fitted
                    // branch, before the oversampling filter. Keep its mean at 1x.
                    float source=k==0?(phase?0:c.boostInput*x*(.5f*t.factor)):v;
                    if(!k){
                        rawSlow+=t.slowPole*(source-rawSlow);
                        rawFast+=t.fastPole*(source-rawFast);
                    }
                    auto& lag=delayed[k];
                    slow[k]+=t.slowPole*(drive-slow[k]);
                    fast[k]+=t.fastPole*(drive-fast[k]);
                    for(int h=0;h<4;++h){
                        const auto& q=fit::dynamic[k][h];
                        float x0=q[1]*drive+q[2]*diff+q[3]*slope[k]+q[4]*source
                                +q[6]*slow[k]+q[7]*fast[k]+q[8]*lag[0]+q[9]*lag[1]+q[10]*lag[2];
                        if(!k)x0+=q[11]*rawSlow+q[12]*rawFast;
                        float s=c.strength[k][h];
                        y0+=q[5]*bend(s*x0,zero[3+4*k+h])/s;
                    }
                    previous[k]=drive;slope[k]=diff;
                    lag[2]=lag[1];lag[1]=lag[0];lag[0]=source;
                }
                if(layered){
                    const auto& p=fit::parallel[m][k];
                    y0+=p[2]*bend(second+p[1]*drive,zero[21+k]);
                }
                v=y0;
            }
            v=down.run(filter[3].run(v,t,c.w[3],m,3,c.rockCut),t.kernel);
            if(!phase)y=v;
        }
        if(!std::isfinite(y)){*this={};return 0;}
        return y;
    }
};
struct Stereo {float l,r;};
struct Path {
    int model=0;
    bool dual=false;
    float zero[24]{};
    Channel l,r;
    Coeff current,delta;
    int ramp=0;
    void start(int m,bool stereo,const Params& p) noexcept {
        model=m;dual=stereo;l={};r={};ramp=0;
        current.set(model,p);
        for(int i=0;i<3;++i){
            zero[i]=std::tanh(fit::bias[m][i]);
            zero[21+i]=std::tanh(fit::parallel[m][i][0]);
            for(int j=0;j<2;++j){
                const auto* p=fit::curve[m][i]+2+j*3;
                float a=p[1]*p[2];
                zero[15+2*i+j]=p[0]*p[2]*p[2]/(1+a*a);
            }
            if(m==1)for(int h=0;h<4;++h)zero[3+4*i+h]=std::tanh(fit::dynamic[i][h][0]);
        }
    }
    void update(const Params& p,int steps) noexcept {
        Coeff dest;dest.set(model,p);
        for(int k=0;k<4;++k)for(int j=0;j<19;++j)
            delta.w[k][j]=(dest.w[k][j]-current.w[k][j])/steps;
        if(model==1 || model==2 || model==5)
            for(int k=0;k<3;++k)for(int j=0;j<19;++j)
                delta.side[k][j]=(dest.side[k][j]-current.side[k][j])/steps;
        if(model==1)for(int k=0;k<3;++k)for(int h=0;h<4;++h)
            delta.strength[k][h]=(dest.strength[k][h]-current.strength[k][h])/steps;
        delta.boostInput=(dest.boostInput-current.boostInput)/steps;
        delta.rockCut=(dest.rockCut-current.rockCut)/steps;
        ramp=steps;
    }
    Stereo run(float a,float b,const Tuning& t) noexcept {
        if(ramp){
            for(int k=0;k<4;++k)for(int j=0;j<19;++j)current.w[k][j]+=delta.w[k][j];
            if(model==1 || model==2 || model==5)
                for(int k=0;k<3;++k)for(int j=0;j<19;++j)current.side[k][j]+=delta.side[k][j];
            if(model==1)for(int k=0;k<3;++k)for(int h=0;h<4;++h)
                current.strength[k][h]+=delta.strength[k][h];
            current.boostInput+=delta.boostInput;
            current.rockCut+=delta.rockCut;
            --ramp;
        }
        float left=l.tick(dual?a:(a+b)*.5f,model,t,current,zero);
        return {left,dual?r.tick(b,model,t,current,zero):left};
    }
};
class Engine {
    Path path[2];
    Tuning tuning{};
    int active=0,fade=0,slew=128;
    int mixRamp=0;
    float dry=0,wet=1,dDry=0,dWet=0,goalDry=0,goalWet=1;
    Params last{};
    bool fresh=true;
    static float safe(float a){return std::isfinite(a)?std::clamp(a,-128.f,128.f):0.f;}
public:
    static constexpr int latency=0;
    void reset() noexcept {fresh=true;fade=mixRamp=0;}
    void prepare(double sr) noexcept {
        float rate=std::clamp(float(sr),8000.f,768000.f);
        tuning.setup(rate);
        slew=std::max(16,int(.004f*rate));
        reset();
    }
    void process(float* l,float* r,int n,Params p) noexcept {
        if(n<=0)return;
        for(int i=0;i<Count;++i)p[i]=std::isfinite(p[i])?std::clamp(p[i],0.f,spec[i].max):spec[i].initial;
        int m=int(p[Model]+.5f);
        bool dual=r&&p[Output]>=.5f;
        bool change=path[active].model!=m||path[active].dual!=dual;
        if(fresh||change){
            if(!fresh){active^=1;fade=slew;}
            path[active].start(m,dual,p);
        }else if(!std::equal(p.begin()+Gain,p.begin()+Mix,last.begin()+Gain)){
            path[active].update(p,slew);
        }
        if(fresh||last[Mix]!=p[Mix]||last[Bypass]!=p[Bypass]){
            float v=p[Bypass]>=.5f?0:p[Mix];
            goalDry=v==1?0:std::cos(tau*.25f*v);
            goalWet=v==0?0:std::sin(tau*.25f*v);
            if(fresh){dry=goalDry;wet=goalWet;}
            else {dDry=(goalDry-dry)/slew;dWet=(goalWet-wet)/slew;mixRamp=slew;}
        }
        last=p;fresh=false;
        for(int i=0;i<n;++i){
            float a=safe(l[i]),b=r?safe(r[i]):a;
            Stereo y=path[active].run(a,b,tuning);
            if(fade){
                auto old=path[active^1].run(a,b,tuning);
                float t=float(fade--)/slew;
                y.l+=t*(old.l-y.l);y.r+=t*(old.r-y.r);
            }
            if(mixRamp){
                wet+=dWet;dry+=dDry;
                if(!--mixRamp){wet=goalWet;dry=goalDry;}
            }
            l[i]=dry*a+wet*y.l;
            if(r)r[i]=dry*b+wet*y.r;
        }
    }
};
}



