#include "Processor.h"
#include <BinaryData.h>

namespace {
using namespace juce;
using Box=Rectangle<float>;
constexpr float W=510,H=276;
const Colour accent(0xffc43b87),ink(0xff1c171b),labels(0xffe6dae2),panel(0xff372f36),
             pink(0xffefb8d7),light(0xfff47ab8);
struct Theme final : LookAndFeel_V4 {
    Typeface::Ptr face=Typeface::createSystemTypefaceFor(BinaryData::Interface_ttf,BinaryData::Interface_ttfSize);
    Font font(float h) const {return Font(FontOptions(face).withHeight(h));}
};
class Editor final : public AudioProcessorEditor, private Timer {
    AmpProcessor& fx;
    Theme theme;
    TextEditor field;
    GlyphArrangement credit;
    Box creditBounds;
    bool creditHover=false,creditDown=false,restoring=false,moved=false;
    int applied=0,edit=-1,drag=-1,hover=-1;
    float lastAxis=0,unrounded=0;
    na::Params p;
    std::array<Box,na::Count> box{};
    static Box tab(int i){return {10+58.f*i,159,55,23};}
    float scale() const {return getWidth()/W;}
    void restore(){
        ScopedValueSetter<bool> guard(restoring,true);
        applied=fx.width.load();
        setSize(applied,roundToInt(applied*H/W));
    }
    void timerCallback() override {
        if(isVisible()&&applied!=fx.width.load()) restore();
        auto next=fx.snapshot();
        if(p!=next){p=next;repaint();}
    }
    int hit(Point<float> pt) const {
        for(int i=na::Gain;i<=na::Output;++i)if(box[i].contains(pt))return i;
        for(int i=0;i<7;++i)if(tab(i).contains(pt))return na::Count+i;
        return -1;
    }
    void label(Graphics& g,Box b,const String& s,float h,Colour c){
        g.setColour(c);g.setFont(theme.font(h));g.drawText(s,b,Justification::centred,false);
    }
    void drawControl(Graphics& g,int i){
        auto b=box[i];
        float x=b.getCentreX(),y=b.getY()+39;
        const float a=2.38f,r=18,theta=a*(2*fx.params[i]->getValue()-1);
        auto arc=[&](float end,Colour col){
            Path path;path.addCentredArc(x,y,r,r,0,-a,end,true);
            g.setColour(col);g.strokePath(path,PathStrokeType(2.6f,PathStrokeType::curved,PathStrokeType::rounded));
        };
        arc(a,ink);arc(theta,hover==i?light:accent);
        g.setColour(ink);g.drawLine(x+std::sin(theta)*4,y-std::cos(theta)*4,
                    x+std::sin(theta)*(r+3),y-std::cos(theta)*(r+3),2.6f);
        label(g,b.withHeight(17),na::spec[i].name,14.5f,labels);
        label(g,{b.getX(),y+17,b.getWidth(),20},formatValue(i,p[i]),13.8f,hover==i?Colours::white:labels);
    }
    void set(int i,float v){
        fx.params[i]->setValueNotifyingHost(jlimit(0.f,1.f,v));
        p=fx.snapshot();repaint();
    }
    void once(int i,float v){
        fx.params[i]->beginChangeGesture();set(i,v);fx.params[i]->endChangeGesture();
    }
    void finish(){if(drag>=0)fx.params[std::exchange(drag,-1)]->endChangeGesture();}
    void closeField(bool commit){
        int i=std::exchange(edit,-1);
        if(i<0)return;
        if(commit)once(i,fx.params[i]->convertTo0to1(parseValue(i,field.getText(),p[i])));
        field.setVisible(false);
    }
    void openField(int i){
        edit=i;
        field.setBounds(box[i].withTrimmedTop(54).reduced(3,0).transformedBy(AffineTransform::scale(scale())).toNearestInt());
        field.setFont(theme.font(14*scale()));
        field.setText(String(p[i]*(i==na::Mix?100.f:1.f),4).trimCharactersAtEnd("0").trimCharactersAtEnd("."),false);
        field.setVisible(true);field.grabKeyboardFocus();field.selectAll();
    }
public:
    explicit Editor(AmpProcessor& f):AudioProcessorEditor(f),fx(f),p(f.snapshot()){
        setOpaque(true);setLookAndFeel(&theme);
        field.setJustification(Justification::centred);
        field.setColour(TextEditor::backgroundColourId,ink);field.setColour(TextEditor::textColourId,labels);
        field.setColour(TextEditor::highlightColourId,accent);field.setColour(TextEditor::focusedOutlineColourId,accent);
        field.onReturnKey=[this]{closeField(true);};field.onEscapeKey=[this]{closeField(false);};
        field.onFocusLost=[this]{closeField(true);};addChildComponent(field);
        credit.addLineOfText(theme.font(15),"by ny1u",0,0);
        credit.justifyGlyphs(0,credit.getNumGlyphs(),W-116,0,106,28,Justification::centredRight);
        Path outline;credit.createPath(outline);creditBounds=outline.getBounds();
        for(int i=na::Gain;i<=na::Presence;++i)box[i]={7.f+81*(i-na::Gain),190,80,77};
        box[na::Volume]={421,106,81,77};box[na::Mix]={421,190,81,77};
        box[na::Output]={430,56,63,23};
        setResizable(true,true);setResizeLimits(fx.minWidth,roundToInt(fx.minWidth*H/W),fx.maxWidth,roundToInt(fx.maxWidth*H/W));
        if(auto* c=getConstrainer())c->setFixedAspectRatio(W/H);
        restore();startTimerHz(25);
    }
    ~Editor() override {stopTimer();finish();field.onFocusLost=nullptr;setLookAndFeel(nullptr);}
    void resized() override {
        closeField(false);
        int w=getWidth();
        if(restoring||!applied||w==applied||!isVisible()||w<fx.minWidth||w>fx.maxWidth||std::abs(getHeight()-w*H/W)>1.5f)return;
        if(auto* peer=getPeer();peer&&peer->isMinimised())return;
        int old=applied;
        if(fx.width.compare_exchange_strong(old,w)){
            applied=w;
            fx.updateHostDisplay(AudioProcessorListener::ChangeDetails{}.withNonParameterStateChanged(true));
        }
    }
    void visibilityChanged() override {if(isVisible()&&applied&&!restoring&&getWidth()!=fx.width.load())restore();}
    void paint(Graphics& g) override {
        g.fillAll(panel);g.addTransform(AffineTransform::scale(scale()));
        g.setColour(Colours::white);g.setFont(theme.font(18).boldened());g.drawText("nAmp",10,0,100,28,Justification::centredLeft);
        g.setColour(creditHover?pink.brighter(.45f):pink);credit.draw(g);
        auto model=jlimit(0,6,roundToInt(p[na::Model]));
        Box display{10,33,403,119};
        g.setColour(ink);g.fillRoundedRectangle(display,4);
        g.setFont(theme.font(45).boldened());g.setColour(pink);
        g.drawText(na::names[model],display,Justification::centred);
        for(int i=0;i<7;++i){
            auto b=tab(i);bool over=hover==na::Count+i;
            g.setColour(i==model?accent:ink);g.fillRoundedRectangle(b,3);
            label(g,b,na::names[i],14.5f,i==model?Colours::white:over?light:labels);
        }
        auto b=box[na::Output];
        label(g,b.translated(0,-23),"Output",14.5f,labels);
        g.setColour(ink);g.fillRoundedRectangle(b,3);
        label(g,b,p[na::Output]>.5f?"Dual":"Mono",14.5f,hover==na::Output?Colours::white:light);
        for(int i=na::Gain;i<=na::Mix;++i)drawControl(g,i);
    }
    void mouseDown(const MouseEvent& e) override {
        closeField(true);finish();
        auto pt=e.position/scale();
        creditDown=e.mods.isLeftButtonDown()&&!e.mods.isPopupMenu()&&creditBounds.contains(pt);
        if(creditDown)return;
        int i=hit(pt);if(i<0)return;
        if(i>=na::Count){once(na::Model,(i-na::Count)/6.f);return;}
        if(i==na::Output){once(i,1-p[i]);return;}
        if(e.mods.isPopupMenu()){openField(i);return;}
        drag=i;moved=false;lastAxis=-e.position.y;unrounded=fx.params[i]->getValue();fx.params[i]->beginChangeGesture();
    }
    void mouseDoubleClick(const MouseEvent& e) override {
        auto i=hit(e.position/scale());closeField(false);finish();
        if(i>=na::Gain&&i<=na::Mix)once(i,fx.params[i]->getDefaultValue());
    }
    void mouseUp(const MouseEvent& e) override {
        if(std::exchange(creditDown,false)){
            if(e.mouseWasClicked()&&creditBounds.contains(e.position/scale()))URL("https://t.me/ny1u2007").launchInDefaultBrowser();
            return;
        }
        int i=drag;finish();
        if(i>=0&&!moved&&e.getNumberOfClicks()==1&&e.position.y/scale()>=box[i].getBottom()-21)openField(i);
    }
    void mouseEnter(const MouseEvent& e) override {mouseMove(e);}
    void mouseMove(const MouseEvent& e) override {
        auto pt=e.position/scale();
        bool over=creditBounds.contains(pt);
        int i=hit(pt);
        if(over!=creditHover||hover!=i){
            hover=i;creditHover=over;
            setMouseCursor(over?MouseCursor::PointingHandCursor:MouseCursor::NormalCursor);repaint();
        }
    }
    void mouseExit(const MouseEvent&) override {creditHover=false;hover=-1;setMouseCursor(MouseCursor::NormalCursor);repaint();}
    void mouseDrag(const MouseEvent& e) override {
        if(drag<0)return;
        float axis=-e.position.y;
        if(!moved&&std::abs(axis-lastAxis)<2*scale())return;
        moved=true;
        unrounded=jlimit(0.f,1.f,unrounded+(axis-lastAxis)/(scale()*(e.mods.isShiftDown()?1800.f:160.f)));
        lastAxis=axis;set(drag,unrounded);
    }
    void mouseWheelMove(const MouseEvent& e,const MouseWheelDetails& w) override {
        int i=hit(e.position/scale());if(i<0||!w.deltaY)return;
        if(i>=na::Count)i=na::Model;
        float step=i==na::Model?1/6.f:i==na::Output?1.f:e.mods.isShiftDown()?.001f:.01f;
        once(i,fx.params[i]->getValue()+std::copysign(step,w.deltaY));
    }
};
}
juce::AudioProcessorEditor* AmpProcessor::createEditor(){return new Editor(*this);}

