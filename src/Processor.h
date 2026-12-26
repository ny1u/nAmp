#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include "Engine.h"

class AmpProcessor final : public juce::AudioProcessor {
public:
    AmpProcessor();
    const juce::String getName() const override { return "nAmp"; }
    void prepareToPlay(double,int) override;
    void releaseResources() override {}
    void reset() override { engine.reset(); }
    bool isBusesLayoutSupported(const BusesLayout&) const override;
    void processBlock(juce::AudioBuffer<float>&,juce::MidiBuffer&) override;
    void processBlockBypassed(juce::AudioBuffer<float>&,juce::MidiBuffer&) override;
    juce::AudioProcessorParameter* getBypassParameter() const override { return params[na::Bypass]; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override;
    bool hasEditor() const override { return true; }
    juce::AudioProcessorEditor* createEditor() override;
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    const juce::String getProgramName(int) override { return "Default"; }
    void changeProgramName(int,const juce::String&) override {}
    void setCurrentProgram(int) override {}
    void getStateInformation(juce::MemoryBlock&) override;
    void setStateInformation(const void*,int) override;
    na::Params snapshot() const;
    static constexpr int minWidth=432, defaultWidth=minWidth, maxWidth=1530;
    std::atomic<int> width{defaultWidth};
    std::array<juce::RangedAudioParameter*,na::Count> params{};
private:
    void run(juce::AudioBuffer<float>&,juce::MidiBuffer&,bool);
    juce::AudioProcessorValueTreeState state;
    std::array<std::atomic<float>*,na::Count> raw{};
    na::Engine engine;
};
juce::String formatValue(int,float);
float parseValue(int,juce::String,float);

