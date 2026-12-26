// Offline integration test for the Windows VST3 bundle. Uses only public SDK interfaces.
#define NOMINMAX
#include "Parameters.h"
#include "Engine.h"
#include <windows.h>
#include <psapi.h>
#pragma comment(lib,"psapi.lib")
#include "pluginterfaces/base/ipluginbase.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/ivstmessage.h"
#include "pluginterfaces/vst/ivstevents.h"
#include <iostream>
#include <vector>
#include <fstream>
#include <cmath>
#include <cstring>
#include <algorithm>
using namespace Steinberg;
using namespace Steinberg::Vst;
#define CHECK(x) do { if(!(x)){std::cerr<<"failed: "<<#x<<" at "<<__LINE__<<"\n";return 1;} }while(false)
#define LOCAL_OBJECT \
    tresult PLUGIN_API queryInterface(const TUID,void** out) override { *out=nullptr;return kNoInterface;} \
    uint32 PLUGIN_API addRef() override {return 1;} \
    uint32 PLUGIN_API release() override {return 1;}
struct Value : IParamValueQueue {
    LOCAL_OBJECT
    ParamID id=0;
    ParamValue v=0;
    ParamID PLUGIN_API getParameterId() override{return id;}
    int32 PLUGIN_API getPointCount() override{return 1;}
    tresult PLUGIN_API getPoint(int32 index,int32& offset,ParamValue& value) override{
        offset=0;value=v;return index==0?kResultOk:kResultFalse;
    }
    tresult PLUGIN_API addPoint(int32,ParamValue,int32&) override{return kNotImplemented;}
};
struct Changes : IParameterChanges {
    LOCAL_OBJECT
    Value q[na::Count];
    int32 PLUGIN_API getParameterCount() override{return na::Count;}
    IParamValueQueue* PLUGIN_API getParameterData(int32 i) override{return i>=0&&i<na::Count?q+i:nullptr;}
    IParamValueQueue* PLUGIN_API addParameterData(const ParamID&,int32&) override{return nullptr;}
};
static void memory(int seconds){
    PROCESS_MEMORY_COUNTERS_EX c{};
    c.cb=sizeof(c);
    if(GetProcessMemoryInfo(GetCurrentProcess(),reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&c),sizeof(c)))
        std::cout<<"audio_s "<<seconds<<" working_set "<<c.WorkingSetSize<<" private "<<c.PrivateUsage<<std::endl;
}
int wmain(int argc,wchar_t**argv){
    CHECK(argc==4||argc==5);
    int minutes=argc==5?_wtoi(argv[4]):0;
    CHECK(minutes>=0&&minutes<=1440);
    constexpr int renderRate=44100;
    memory(-1);
    auto dll=LoadLibraryW(argv[1]);CHECK(dll);
    auto init=(bool(PLUGIN_API*)())GetProcAddress(dll,"InitDll");
    auto stop=(bool(PLUGIN_API*)())GetProcAddress(dll,"ExitDll");
    auto get=(IPluginFactory*(PLUGIN_API*)())GetProcAddress(dll,"GetPluginFactory");
    CHECK(init&&stop&&get&&init());
    auto factory=get();CHECK(factory);
    PClassInfo ci{};
    CHECK(factory->getClassInfo(0,&ci)==kResultOk);
    CHECK(std::strcmp(ci.name,"nAmp")==0);
    IComponent* component=nullptr;
    CHECK(factory->createInstance(ci.cid,IComponent_iid,(void**)&component)==kResultOk);
    CHECK(component->initialize(nullptr)==kResultOk);
    IAudioProcessor* proc=nullptr;
    CHECK(component->queryInterface(IAudioProcessor_iid,(void**)&proc)==kResultOk);
    TUID cid{};
    CHECK(component->getControllerClassId(cid)==kResultOk);
    IEditController* ctrl=nullptr;
    CHECK(factory->createInstance(cid,IEditController_iid,(void**)&ctrl)==kResultOk);
    CHECK(ctrl->initialize(nullptr)==kResultOk);
    IConnectionPoint *a=nullptr,*b=nullptr;
    CHECK(component->queryInterface(IConnectionPoint_iid,(void**)&a)==kResultOk);
    CHECK(ctrl->queryInterface(IConnectionPoint_iid,(void**)&b)==kResultOk);
    a->connect(b);b->connect(a);
    Changes changes;
    for(int i=0;i<na::Count;++i){
        ParameterInfo info{};
        CHECK(ctrl->getParameterInfo(i,info)==kResultOk);
        if(i==na::Bypass) CHECK(info.flags&ParameterInfo::kIsBypass);
        changes.q[i].id=info.id;
        changes.q[i].v=i==na::Mix?1.:info.defaultNormalizedValue;
    }
    CHECK(component->getBusCount(kEvent,kInput)==0);
    std::ifstream in(argv[2],std::ios::binary);
    std::ofstream out(argv[3],std::ios::binary);
    CHECK(in&&out);
    constexpr int rates[]={48000,88200,96000,176400,192000};
    // Append seven default Dual renders after the original Blues Mono baseline.
    for(int pass=-6;pass<7;++pass){
        const int sr=pass<-1?rates[pass+6]:renderRate;
        if(pass>=0){
            in.clear();in.seekg(0);CHECK(in);
            changes.q[na::Model].v=pass/6.;
            changes.q[na::Output].v=1.;
        }
        double saved[na::Count];
        for(int i=0;i<na::Count;++i)saved[i]=changes.q[i].v;
        SpeakerArrangement arr=SpeakerArr::kStereo;
        CHECK(proc->setBusArrangements(&arr,1,&arr,1)==kResultOk);
        ProcessSetup setup{kOffline,kSample32,1024,double(sr)};
        CHECK(proc->setupProcessing(setup)==kResultOk);
        component->activateBus(kAudio,kInput,0,true);component->activateBus(kAudio,kOutput,0,true);
        CHECK(component->setActive(true)==kResultOk);
        CHECK(proc->setProcessing(true)==kResultOk);
        std::cout<<sr<<" Hz latency "<<proc->getLatencySamples()<<std::endl;
        constexpr int latency=na::Engine::latency;
        CHECK(proc->getLatencySamples()==latency);
        int skip=latency;
        bool flushed=false;
        
        float packet[2048]{},l[1024]{},r[1024]{};
        float* channels[2]={l,r};
        AudioBusBuffers bus;bus.numChannels=2;bus.channelBuffers32=channels;
        ProcessData data;data.numInputs=data.numOutputs=1;data.inputs=data.outputs=&bus;
        data.processMode=kOffline;data.inputParameterChanges=&changes;
        for(int block=0;;block++){
            int n=(block%3==0)?1024:(block%3==1?127:64);
            if(sr==renderRate){
                in.read((char*)packet,8*n);n=int(in.gcount()/8);
                if(!n){
                    if(flushed)break;
                    flushed=true;n=latency;
                    std::fill_n(packet,2*n,0.f);
                }
            }else {
                if(block==250)break;
                for(int i=0;i<n;++i){
                    packet[2*i]=.25f*std::sin(float(i)*.27f);
                    packet[2*i+1]=.19f*std::cos(float(i)*.133f);
                }
            }
            for(int i=0;i<n;++i){l[i]=packet[i*2];r[i]=packet[i*2+1];}
            bus.silenceFlags=0;data.numSamples=n;
            changes.q[na::Bypass].v=(sr!=renderRate && block>=75 && block<120)?1.:0.;
            if(sr!=renderRate && block>=150)
                for(int i=0;i<na::Count;++i)changes.q[i].v=((block+i*17)%100)/99.;
            CHECK(proc->process(data)==kResultOk);
            if(sr!=renderRate && block==119){
                for(int i=latency;i<n;++i){CHECK(l[i]==packet[2*(i-latency)] && r[i]==packet[2*(i-latency)+1]);}
            }
            if(sr!=renderRate && block==144){CHECK(std::abs(l[50]-packet[100])>.00001f);}

            float peak=0;
            for(int i=0;i<n;++i){
                CHECK(std::isfinite(l[i]+r[i]));
                peak=std::max(peak,std::abs(l[i])+std::abs(r[i]));
                packet[2*i]=l[i];packet[2*i+1]=r[i];
            }
            if(sr!=renderRate) CHECK(peak<64.f);
            if(sr==renderRate){
                int trim=std::min(n,skip);skip-=trim;
                out.write((char*)(packet+2*trim),8*(n-trim));
            }
        }
        if(minutes&&sr==48000){
            // Real VST3 processor without a view. Sample memory at minute boundaries.
            constexpr int perMinute=48000*60/256;
            memory(0);
            data.numSamples=256;
            for(int block=0;block<minutes*perMinute;++block){
                for(int i=0;i<256;++i){l[i]=.15f*std::sin(.27f*i);r[i]=.2f*std::cos(.133f*i);}
                bus.silenceFlags=0;
                for(int i=na::Gain;i<=na::Mix;++i)changes.q[i].v=((block+113*i)%1001)/1000.;
                changes.q[na::Model].v=((block/79)%7)/6.;
                changes.q[na::Output].v=(block/203)%2;
                changes.q[na::Bypass].v=(block%911)<5?1.:0.;
                CHECK(proc->process(data)==kResultOk);
                for(int i=0;i<256;++i)CHECK(std::isfinite(l[i])&&std::isfinite(r[i]));
                if((block+1)%perMinute==0)memory(60*((block+1)/perMinute));
            }
        }
        proc->setProcessing(false);component->setActive(false);
        for(int i=0;i<na::Count;++i)changes.q[i].v=saved[i];
    }
    a->disconnect(b);b->disconnect(a);a->release();b->release();
    ctrl->terminate();ctrl->release();proc->release();component->terminate();component->release();
    factory->release();stop();FreeLibrary(dll);
    memory(-2);
}



