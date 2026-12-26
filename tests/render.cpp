#include "Engine.h"
#include <fstream>
#include <string>
#include <vector>
#include <thread>
#include <array>
#if defined(__SSE__) || defined(_M_X64)
#include <xmmintrin.h>
#endif

int main(int argc,char** argv){
    if(argc!=5)return 1;
    std::ifstream input(argv[1],std::ios::binary|std::ios::ate), jobs(argv[2]);
    std::ofstream out(argv[3],std::ios::binary);
    if(!input||!out||!jobs)return 2;
    int n=int(input.tellg()/8);
    std::vector<float> x(n*2);
    if(n<=0||!input.seekg(0).read((char*)x.data(),n*8))return 3;
    int frames=std::stoi(argv[4]);
    if(frames<1)return 4;
    struct Job { int fs; na::Params p; std::vector<float> output; };
    std::array<Job,4> batch;
    auto run=[&](Job& job){
#if defined(__SSE__) || defined(_M_X64)
        _MM_SET_FLUSH_ZERO_MODE(_MM_FLUSH_ZERO_ON);
#endif
        na::Engine engine;
        engine.prepare(job.fs);
        std::vector<float> a(n),b(n);
        for(int i=0;i<n;++i){a[i]=x[i*2];b[i]=x[i*2+1];}
        for(int i=0;i<n;i+=frames)engine.process(a.data()+i,b.data()+i,std::min(frames,n-i),job.p);
        job.output.resize(2*n);
        for(int i=0;i<n;++i){job.output[i*2]=a[i];job.output[i*2+1]=b[i];}
    };
    for(;;){
        int count=0;
        for(auto& job:batch){
            if(!(jobs>>job.fs))break;
            for(auto& k:job.p)if(!(jobs>>k))return 5;
            ++count;
        }
        if(!count)return jobs.eof()?0:5;
        {
            std::vector<std::jthread> workers;
            for(int i=1;i<count;++i)workers.emplace_back(run,std::ref(batch[i]));
            run(batch[0]);
        }
        for(int i=0;i<count;++i)
            if(!out.write((char*)batch[i].output.data(),8*n))return 6;
    }
}
