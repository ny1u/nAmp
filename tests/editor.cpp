#include "Processor.h"
#include <iostream>

#define CHECK(test) if(!(test)){std::cerr<<"Failed at "<<__LINE__<<std::endl;return 1;}
int main(int argc,char** argv){
    juce::ScopedJuceInitialiser_GUI gui;
    auto p=std::make_unique<AmpProcessor>();
    p->prepareToPlay(48000,512);
    juce::AudioBuffer<float> audio(2,512);
    audio.clear();audio.setSample(0,0,.2f);audio.setSample(1,0,.2f);
    juce::MidiBuffer midi;
    p->processBlock(audio,midi);
    auto open=[](auto& processor){return std::unique_ptr<juce::AudioProcessorEditor>(processor->createEditor());};
    auto ed=open(p);
    ed->setVisible(true);
    CHECK(ed->getWidth()==432&&ed->getHeight()==234);
    auto save=[](auto& editor,const char* name){
        auto im=editor->createComponentSnapshot(editor->getLocalBounds());
        juce::FileOutputStream stream(juce::File::getCurrentWorkingDirectory().getChildFile(name));
        stream.setPosition(0);stream.truncate();
        return juce::PNGImageFormat().writeImageToStream(im,stream);
    };
    CHECK(save(ed,"editor.png"));
    ed->setSize(510,276);
    // The title contains just the name. The space after it stays empty.
    auto snapshot=ed->createComponentSnapshot(ed->getLocalBounds());
    for(int y=3;y<26;++y)for(int x=64;x<144;++x)
        CHECK(snapshot.getPixelAt(x,y)==snapshot.getPixelAt(150,y));
    const bool launch=argc==2&&std::string(argv[1])=="--link";
    for(int w:{432,510,640,1020,1530}){
        ed->setSize(w,juce::roundToInt(w*276./510));
        auto probe=[&](float x,float y,bool click=false){
            juce::Point<float> pt{x*w/510.f,y*w/510.f};
            juce::MouseEvent ev(juce::Desktop::getInstance().getMainMouseSource(),pt,
                juce::ModifierKeys::leftButtonModifier,1,0,0,0,0,ed.get(),ed.get(),juce::Time::getCurrentTime(),
                pt,juce::Time::getCurrentTime(),1,false);
            ed->mouseMove(ev);
            if(click){ed->mouseDown(ev);ed->mouseUp(ev);}
            return ed->getMouseCursor()==juce::MouseCursor::PointingHandCursor;
        };
        CHECK(!probe(425,14)&&!probe(505,14)&&!probe(478,2)&&!probe(478,26));
        CHECK(probe(478,14,launch&&w==510));
        CHECK(!probe(300,14));
    }
    ed->setSize(510,276);
    using namespace na;
    auto drag=[&](float x,float y,float dx,float dy){
        auto event=[&](float a,float b){
            return juce::MouseEvent(juce::Desktop::getInstance().getMainMouseSource(),{a,b},
                juce::ModifierKeys::leftButtonModifier,1,0,0,0,0,ed.get(),ed.get(),juce::Time::getCurrentTime(),
                {x,y},juce::Time::getCurrentTime(),1,true);
        };
        ed->mouseDown(event(x,y));ed->mouseDrag(event(x+dx,y+dy));ed->mouseUp(event(x+dx,y+dy));
    };
    auto enter=[&](float x,float y,const juce::String& text){
        juce::MouseEvent e(juce::Desktop::getInstance().getMainMouseSource(),{x,y},
            juce::ModifierKeys::rightButtonModifier,1,0,0,0,0,ed.get(),ed.get(),juce::Time::getCurrentTime(),
            {x,y},juce::Time::getCurrentTime(),1,false);
        ed->mouseDown(e);
        for(auto* child:ed->getChildren())if(auto* input=dynamic_cast<juce::TextEditor*>(child)){
            if(!input->isVisible())return false;
            input->setText(text,false);
            input->onReturnKey();
            return !input->isVisible();
        }
        return false;
    };

    CHECK(p->snapshot()==defaults());
    CHECK(enter(47,229,"6,57")&&std::abs(p->snapshot()[Gain]-6.57f)<1e-5);
    CHECK(enter(463,229,"75%")&&p->snapshot()[Mix]==.75f);
    drag(128,229,0,-16);
    CHECK(std::abs(p->snapshot()[Bass]-6)<1e-5);
    drag(325,168,0,0);
    CHECK(p->snapshot()[Model]==5&&p->snapshot()[Gain]>6.56f);
    drag(462,68,0,0);
    CHECK(p->snapshot()[Output]==1);
    ed->setSize(1020,552);
    ed->setVisible(false);ed->setSize(510,276);ed->setVisible(true);
    CHECK(ed->getWidth()==1020);
    ed.reset();ed=open(p);
    CHECK(ed->getWidth()==1020);
    ed.reset();
    juce::MemoryBlock state;
    p->getStateInformation(state);
    auto q=std::make_unique<AmpProcessor>();
    q->setStateInformation(state.getData(),int(state.getSize()));
    CHECK(q->snapshot()==p->snapshot()&&q->width==1020);
    auto eq=open(q);
    CHECK(eq->getWidth()==1020);
    q->prepareToPlay(48000,512);
    for(int i=0;i<100;++i){
        audio.clear();audio.setSample(0,0,.1f);
        p->processBlock(audio,midi);
        CHECK(std::isfinite(audio.getMagnitude(0,512)));
    }
    for(int i=0;i<Count;++i)CHECK(p->params[i]->isAutomatable());
    std::cout<<"Editor, text entry, scaling, hidden resize, reload, state OK\n";
}
