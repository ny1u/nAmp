"""Audit paired exports and numerical regression against the 0.4.0 release."""
import csv,math
from pathlib import Path
from statistics import median
docs=Path(__file__).resolve().parents[1]/'docs'
models='Clean Boost Blues Rock Lead Heavy Bass'.split()
targets={'Boost','Blues','Heavy'}
def read(path):
    with path.open(newline='') as f:return list(csv.DictReader(f))

def value(rows,name,metric):
    return median(float(r[metric]) for r in rows if r['model']==name)

def validate():
    for key,count in [('Train44100',52),('Blind44100',21),('Drive44100',10),('Verify48000',5),
                      ('Sweeps',400),('Coverage',352),('Limits',129)]:
        path=key+'-final.csv'
        old,new=read(docs/'v040'/path),read(docs/path)
        assert len(old)==len(new)==7*count
        assert all(sum(x['model']==m for x in new)==count for m in models)
        for i,(a,b) in enumerate(zip(old,new)):
            for field in ('index','model','reference','group','knob','value','Gain','Bass','Middle',
                          'Treble','Presence','Volume','DryWet','DualMono'):
                assert a.get(field)==b.get(field),(key,i,field)
            assert all(math.isfinite(float(b[k])) for k in ('corr','residual','delta'))
            if b['model'] not in targets:assert a==b,(key,i)
        print(key,len(new),'paired and unchanged controls OK')
        if key=='Drive44100':
            assert new[27]['model']=='Blues' and float(new[27]['Volume'])==6.25
            # Retain the previous calibration in Blues at Volume 6.25.
            assert float(new[27]['residual'])<-19
            tests=lambda rows:[r for r in rows if r['group']=='test']
            assert value(tests(new),'Boost','residual')<value(tests(old),'Boost','residual')
        if key=='Sweeps':
            def error(rows):
                return sum(abs(float(r['delta'])) for r in rows if r['knob']=='Volume')
            assert error(new)/(200*7)<.1
            assert all(abs(float(r['delta']))<.5 for r in new if r['model']=='Heavy'
                       and r['knob']=='Volume' and float(r['value'])<=.25)
        if key=='Limits':
            assert all(len([x for x in new if x['group']==g])==count*7
                       for g,count in [('high',24),('low',24),('test',56),('volume',24),('center',1)])
            assert not any(x['group']=='fit' for x in new)
            low=lambda rows:[r for r in rows if r['group']=='low']
            for metric in ('residual','sine_residual'):
                assert value(low(new),'Boost',metric)<value(low(old),'Boost',metric)
    old,new=[read(folder/'Harmonics-final.csv') for folder in (docs/'v040',docs)]
    assert len(old)==len(new)==7*24*2
    for a,b in zip(old,new):
        for k in ('model','index','Gain','Hz','fund_ref_dBFS','thd_ref_dB'):
            assert a[k]==b[k]
        if b['model'] not in targets:assert a==b
        for k in ('fund_delta_dB','phase_delta_deg','thd_delta_dB','harmonic_error_dB'):
            assert math.isfinite(float(b[k]))
    print('Harmonics',len(new),'paired channels OK')
    sdk=read(docs/'SDK-final.csv')
    assert len(sdk)==8 and all(x['bit_equal']=='1' for x in sdk)
    assert [r['model'] for r in sdk if r['routing']=='Dual']==models
    print('VST3 SDK bitwise comparison OK')

if __name__=='__main__':validate()
