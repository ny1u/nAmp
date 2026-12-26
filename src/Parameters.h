#pragma once
#include <array>
namespace na {
enum Param { Model, Gain, Bass, Middle, Treble, Presence, Volume, Mix, Output, Bypass, Count };
struct Spec { const char* id; const char* name; float max, initial; };
inline constexpr Spec spec[Count]={
    {"model","Amp Type",6,2}, {"gain","Gain",10,5}, {"bass","Bass",10,5},
    {"middle","Middle",10,5}, {"treble","Treble",10,5}, {"presence","Presence",10,5},
    {"volume","Volume",10,9}, {"mix","Dry/Wet",1,1}, {"output","Output",1,0},
    {"bypass","Bypass",1,0}
};
inline constexpr const char* names[]={"Clean","Boost","Blues","Rock","Lead","Heavy","Bass"};
using Params=std::array<float,Count>;
constexpr Params defaults(){
    Params p{};
    for(int i=0;i<Count;++i)p[i]=spec[i].initial;
    return p;
}
}
