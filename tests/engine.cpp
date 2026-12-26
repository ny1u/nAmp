#include "Engine.h"
#include <iostream>
#include <random>
#include <string>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
static void memory(){
    PROCESS_MEMORY_COUNTERS_EX m{};
    if(GetProcessMemoryInfo(GetCurrentProcess(),reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&m),sizeof(m)))
        std::cout<<"Working set "<<m.WorkingSetSize<<" bytes, private "<<m.PrivateUsage<<" bytes"<<std::endl;
}
#else
static void memory(){}
#endif
#include <chrono>
#include <vector>
#if defined(__SSE__) || defined(_M_X64)
#include <xmmintrin.h>
#endif
#define CHECK(test) if(!(test)){std::cerr<<"Failed at "<<__LINE__<<std::endl;return 1;}
int main(int argc,char** argv){
#if defined(__SSE__) || defined(_M_X64)
    _MM_SET_FLUSH_ZERO_MODE(_MM_FLUSH_ZERO_ON);
#endif
    using namespace na;
    constexpr int n=2048;
    float x[n],y[n],a[n],b[n];
    for(int i=0;i<n;++i)x[i]=.15f*std::sin(.041f*i),y[i]=-x[i];
    Engine e;
    std::mt19937 rng(521);
    float peak=0;
    for(int sr:{22050,32000,44100,48000,88200,96000,176400,192000,384000}){
        e.prepare(sr);
        for(int m=0;m<7;++m){
            Params p=defaults();p[Model]=float(m);
            std::copy_n(x,n,a);std::copy_n(y,n,b);
            e.reset();e.process(a,b,n,p);
            for(float q:a)CHECK(q==0);
            p[Output]=1;
            std::copy_n(x,n,a);std::fill_n(b,n,0.f);
            e.reset();e.process(a,b,n,p);
            for(float q:b)CHECK(q==0);
            e.reset();std::copy_n(x,n,b);
            for(int i=0;i<n;i+=17)e.process(b+i,nullptr,std::min(17,n-i),p);
            for(int i=0;i<n;++i)CHECK(b[i]==a[i]);
            for(int control:{Gain,Volume}){
                Params silent=p;silent[control]=0.f;
                e.reset();std::copy_n(x,n,b);e.process(b,nullptr,n,silent);
                for(float q:b)CHECK(q==0);
            }
            if(m==0||m==1||m==3||m==4){
                // RMS-independent scalar post level on the three measured segments.
                constexpr float levels[]={1.f,5.5f,6.f,6.5f,7.f,9.f,10.f};
                constexpr float factors[]={1.f/24,5.5f/24,11.f/36,7.f/18,.5f,1.f,1.25f};
                for(int j=0;j<7;++j){
                    Params q=p;q[Volume]=levels[j];
                    e.reset();std::copy_n(x,n,b);e.process(b,nullptr,n,q);
                    for(int i=0;i<n;++i)CHECK(std::abs(a[i]*factors[j]-b[i])<.00005f);
                }
            }
            for(int key:{Mix,Bypass}){
                p[Mix]=key==Mix?0.f:1.f;
                if(key==Bypass)p[Bypass]=1;else p[Bypass]=0;
                e.reset();std::copy_n(x,n,a);std::copy_n(y,n,b);e.process(a,b,n,p);
                for(int i=0;i<n;++i)CHECK(x[i]==a[i]&&y[i]==b[i]);
            }
        }
        for(int i=0;i<500;++i){
            Params p=defaults();
            for(int j=0;j<Bypass;++j)p[j]=spec[j].max*(rng()%1001)/1000;
            int samples=std::array{1,7,32,63,128,255,512,1024,2048}[rng()%9];
            std::copy_n(x,samples,a);std::copy_n(y,samples,b);
            if(i%11==0)a[0]=NAN;
            if(i%13==0)b[0]=INFINITY;
            e.process(a,b,samples,p);
            for(int j=0;j<samples;++j){
                CHECK(std::isfinite(a[j]+b[j]));
                peak=std::max({peak,std::abs(a[j]),std::abs(b[j])});
            }
        }
    }
    // Exercise the new curvature and input history across the Boost Gain
    // knee, including updates arriving before the previous ramp ends.
    for(int sr:{44100,48000,96000}){
        Params p=defaults();p[Model]=1;
        Engine one,split;
        one.prepare(sr);split.prepare(sr);
        int start=0;
        for(float g:{.23f,.49f,.5f,.51f,1.f,2.7f,9.9f,.3f,0.f}){
            p[Gain]=g;
            p[Bass]=10-g;
            for(int i=0;i<127;++i)a[i]=b[i]=.99f*std::sin(tau*433*(start+i)/sr);
            one.process(a,nullptr,127,p);
            for(int i=0;i<127;i+=13)split.process(b+i,nullptr,std::min(13,127-i),p);
            for(int i=0;i<127;++i)CHECK(std::isfinite(a[i])&&a[i]==b[i]);
            start+=127;
        }
    }
    // The low-Volume region must change drive but not the Heavy voicing.
    for(float level:{.025f,.05f,.075f,.125f,.2f,.249f}){
        Params p=defaults();p[Model]=5;p[Volume]=.25f;
        Coeff ref,test;ref.set(5,p);
        p[Volume]=level;test.set(5,p);
        for(int k=0;k<4;++k)for(int j=0;j<19;++j){
            float factor=k==2?level*4:1;
            CHECK(std::abs(test.w[k][j]-factor*ref.w[k][j])<1e-5f);
            if(k<3)CHECK(std::abs(test.side[k][j]-factor*ref.side[k][j])<1e-5f);
        }
    }
    // Overdriven passages excite long filter tails. A stopped input must
    // settle, and reset must discard the two new Boost envelope states.
    for(int sr:{44100,48000,96000}){
        e.prepare(sr);
        for(int m:{1,2,5}){
            Params p=defaults();p[Model]=float(m);p[Output]=1;
            p[Gain]=m==1?9.85f:m==5?5.93f:5.f;
            p[Volume]=m==2?6.25f:9.f;
            e.reset();
            for(int j=0;j<4;++j){
                for(int i=0;i<n;++i)a[i]=(i%3==0)?1.f:-.85f;
                std::fill_n(b,n,0.f);
                e.process(a,b,n,p);
                for(int i=0;i<n;++i)CHECK(std::isfinite(a[i])&&b[i]==0.f);
            }
            for(int j=0;j<sr/n+2;++j){
                std::fill_n(a,n,0.f);
                e.process(a,nullptr,n,p);
            }
            for(float q:a)CHECK(std::abs(q)<1.e-6f);
            std::copy_n(x,n,a);e.process(a,nullptr,n,p);
            e.reset();std::fill_n(a,n,0.f);e.process(a,nullptr,n,p);
            for(float q:a)CHECK(q==0.f);
        }
    }
    std::cout<<"Stress peak "<<peak<<", bytes per engine "<<sizeof(e)<<std::endl;
    if(argc==1)return 0;
    int seconds=std::stoi(argv[1]);
    memory();
    for(int mode:{0,1,2})for(int dual:{0,1}){
        int count=mode==2?8:1;
        std::vector<Engine> instances(count);
        for(auto& inst:instances)inst.prepare(48000);
        double check=0;
        auto start=std::chrono::steady_clock::now();
        for(int i=0;i<seconds*48000/256;++i)for(int j=0;j<count;++j){
            Params p=defaults();p[Output]=float(dual);p[Model]=float(mode==1?1:j%7);
            std::copy_n(x,256,a);std::copy_n(x+21,256,b);
            instances[j].process(a,b,256,p);
            check+=a[123]+b[42];
        }
        auto elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
        std::cout<<count<<" x "<<(mode==0?"Clean ":mode==1?"Boost ":"Mixed ")<<(dual?"Dual":"Mono")<<" "<<elapsed*100/seconds<<"% of one core, sum "<<check<<std::endl;
        CHECK(std::isfinite(check));memory();
    }
}

