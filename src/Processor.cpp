#include "Processor.h"

juce::String formatValue(int i,float v){
    if(i==na::Mix) return juce::String(juce::roundToInt(v*100))+"%";
    return juce::String(v,v>=9.995f?1:2);
}
float parseValue(int i,juce::String text,float fallback){
    auto s=text.trim().replaceCharacter(',','.').trimCharactersAtEnd("%").trim();
    if(!s.containsOnly("0123456789.+-")||!s.containsAnyOf("0123456789")
        ||s.substring(1).containsAnyOf("+-")||s.fromFirstOccurrenceOf(".",false,false).contains("."))return fallback;
    return std::clamp(s.getFloatValue()/(i==na::Mix?100.f:1.f),0.f,na::spec[i].max);
}
static juce::AudioProcessorValueTreeState::ParameterLayout layout(){
    juce::AudioProcessorValueTreeState::ParameterLayout list;
    for(int i=0;i<na::Count;++i){
        auto d=na::spec[i];
        juce::ParameterID id{d.id,1};
        if(i==na::Model||i==na::Output){
            juce::StringArray choices;
            if(i==na::Model)for(auto* name:na::names)choices.add(name);
            else choices={"Mono","Dual"};
            list.add(std::make_unique<juce::AudioParameterChoice>(id,d.name,choices,int(d.initial)));
        }else if(i==na::Bypass)list.add(std::make_unique<juce::AudioParameterBool>(id,d.name,false));
        else list.add(std::make_unique<juce::AudioParameterFloat>(id,d.name,
            juce::NormalisableRange<float>(0.f,d.max),d.initial,
            juce::AudioParameterFloatAttributes().withStringFromValueFunction(
                [i](float v,int){return formatValue(i,v);}).withValueFromStringFunction(
                [i,d](const juce::String& s){return parseValue(i,s,d.initial);})));
    }
    return list;
}
AmpProcessor::AmpProcessor()
    :AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true)
                                     .withOutput("Output",juce::AudioChannelSet::stereo(),true)),
     state(*this,nullptr,"nAmp",layout()) {
    for(int i=0;i<na::Count;++i){
        params[i]=state.getParameter(na::spec[i].id);
        raw[i]=state.getRawParameterValue(na::spec[i].id);
    }
    setLatencySamples(na::Engine::latency);
}
bool AmpProcessor::isBusesLayoutSupported(const BusesLayout& b) const{
    auto c=b.getMainInputChannelSet();
    return c==b.getMainOutputChannelSet() && (c==juce::AudioChannelSet::mono()||c==juce::AudioChannelSet::stereo());
}
na::Params AmpProcessor::snapshot() const{
    na::Params p;
    for(int i=0;i<na::Count;++i)p[i]=raw[i]->load(std::memory_order_relaxed);
    return p;
}
void AmpProcessor::prepareToPlay(double sr,int){engine.prepare(sr);}
double AmpProcessor::getTailLengthSeconds() const{return .5;}
void AmpProcessor::run(juce::AudioBuffer<float>& b,juce::MidiBuffer&,bool bypassed){
    juce::ScopedNoDenormals noDenormals;
    auto p=snapshot();
    if(bypassed)p[na::Bypass]=1;
    if(b.getNumChannels()>0)engine.process(b.getWritePointer(0),b.getNumChannels()>1?b.getWritePointer(1):nullptr,b.getNumSamples(),p);
}
void AmpProcessor::processBlock(juce::AudioBuffer<float>& b,juce::MidiBuffer& m){run(b,m,false);}
void AmpProcessor::processBlockBypassed(juce::AudioBuffer<float>& b,juce::MidiBuffer& m){run(b,m,true);}
void AmpProcessor::getStateInformation(juce::MemoryBlock& b){
    auto copy=state.copyState();
    copy.setProperty("uiWidth",width.load(),nullptr);
    if(auto xml=copy.createXml())copyXmlToBinary(*xml,b);
}
void AmpProcessor::setStateInformation(const void* data,int n){
    if(auto xml=getXmlFromBinary(data,n);xml&&xml->hasTagName("nAmp")){
        width.store(std::clamp(xml->getIntAttribute("uiWidth",defaultWidth),minWidth,maxWidth));
        state.replaceState(juce::ValueTree::fromXml(*xml));
    }
}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new AmpProcessor;}
