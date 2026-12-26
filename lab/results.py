"""Compare archived release exports and create Markdown tables from the CSVs."""
from score import *
from statistics import median,mean
docs=root/'docs'
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
def data(key,tag):
    name=f'{key}-{tag}.csv'
    p=docs/'v040'/(key+'-final.csv') if tag=='v040' else docs/name
    with p.open(newline='') as f:return list(csv.DictReader(f))

def report(key,group,tag='final'):
    labels={'high':'высокий Gain','low':'низкий Gain','volume':'контрольные положения Volume','joint':'совместное изменение шести ручек','focus':'целевые точки','test':'случайные настройки','edge':'краевые и промежуточные положения','gain':'проход Gain','vol':'проход Volume','default':'центр, Dual','Gain':'проход Gain','Volume':'проход Volume'}
    def choose(rows):
        if key=='Limits':return [r for r in rows if r['group']==group]
        if key=='Coverage':return rows
        if key=='Sweeps':return [r for r in rows if r['knob']==group]
        if group=='default':return [r for r in rows if r['set']=='default']
        ids=dict(groups(key,{int(r['index']):r for r in rows}))[group]
        return [r for r in rows if int(r['index']) in ids]
    old=choose(data(key,'v040'))
    new=choose(data(key,tag))
    assert len(old)==len(new)>0
    for a,b in zip(old,new):
        for k in ('model','reference','index','knob','value','Gain','Bass','Middle','Treble','Presence','Volume'):
            assert a.get(k)==b.get(k),(key,k,a[k],b[k])
    n=len(new)
    unit='пар' if 11<=n%100<=14 else 'пара' if n%10==1 else 'пары' if 2<=n%10<=4 else 'пар'
    print(f'\n### {key} · {labels[group]} · {n} {unit}\n')
    drive=key=='Drive44100'
    limits=key=='Limits'
    extra=' Громкие участки, дБ | Отдельный сигнал, дБ |' if drive else (
          ' Сильный синус, остаток, дБ | Тихий синус, ошибка уровня, дБ |' if limits else '')
    print('| Модель | r | Остаток, дБ | Ошибка уровня, дБ |'+extra)
    print('|---|---:|---:|---:|'+('---:|---:|' if extra else ''))
    for name in ['Clean','Boost','Blues','Rock','Lead','Heavy','Bass','Все']:
        def scores(rows):
            r=[x for x in rows if name=='Все' or x['model']==name]
            assert r
            return [median(float(x['corr']) for x in r),median(float(x['residual']) for x in r),
                    mean(abs(float(x['delta'])) for x in r)]+(
                        [median(float(x[k+'_residual']) for x in r) for k in ('loud','probe')] if drive else
                        [median(float(x['sine_residual']) for x in r),
                         mean(abs(float(x['quiet_delta'])) for x in r)] if limits else [])
        fields=[f'{a:.{p}f} → {b:.{p}f}' for p,a,b in zip([3,2,3,2,3 if limits else 2],scores(old),scores(new))]
        print('| '+name+' | '+' | '.join(fields)+' |')
def low_gain():
    print('\n### Boost · громкий вход при низком Gain\n')
    print('В каждой строке по восемь настроек. Указаны медианы остатка на участке 0,52–0,94 с, остатка на громком синусе и ошибки гармоник 2–12 относительно первой гармоники эталона. Все значения в дБ.\n')
    print('| Gain | Весь участок | Синус | Гармоники 103 Гц | Гармоники 433 Гц |')
    print('|---|---:|---:|---:|---:|')
    def measure(tag,start):
        low=[r for r in data('Limits',tag) if r['model']=='Boost' and r['group']=='low'][start:start+8]
        idx={r['index'] for r in low}
        h=[r for r in data('Harmonics',tag) if r['model']=='Boost' and r['index'] in idx]
        assert len(h)==16 and len(idx)==8
        return [median(float(r[k]) for r in low) for k in ('residual','sine_residual')]+[
            median(float(r['harmonic_error_dB']) for r in h if r['Hz']==hz) for hz in ('103','433')]
    for start in range(0,24,8):
        old,new=(measure(tag,start) for tag in ('v040','final'))
        band=[float(r['Gain']) for r in data('Limits','final') if r['model']=='Boost' and r['group']=='low'][start:start+8]
        print(f'| {min(band):.2f}–{max(band):.2f} | '+' | '.join(f'{a:.2f} → {b:.2f}' for a,b in zip(old,new))+' |')

if __name__=='__main__':
    print('# nAmp 0.4.0 → 0.5.0\n')
    print('В ячейках указаны значения старого и нового релиза на одних и тех же входах. '
          'Для корреляции r и относительного остатка взяты медианы, для ошибки уровня — среднее абсолютное отклонение RMS. '
          'Более отрицательный остаток означает меньше ошибки. Строка «Все» рассчитана по всем точкам сразу. '
          'В Limits для каждой модели есть 56 случайных настроек, 24 позиции высокого Gain, 24 низкого и 24 позиции Volume. Остаток измерен на сильном входе. '
          'В Drive44100 сравниваются 42 случайные и 21 целевая точка, ещё семь центральных настроек вынесены отдельно. '
          'В таблицах Drive44100 два последних столбца содержат медиану остатка на громких фрагментах и на сигнале от 10,5 до 12,5 с. '
          'Серия Coverage основана на Move44100. Эти данные участвовали в калибровке ранних версий и в дополнительной настройке изменённых моделей для 0.5.0. '
          'Sweeps измеряет установившийся участок после шага автоматизации в Live. '
          'На нулевых положениях ручек уровень близок к нулю, эти точки исключены из относительных метрик.')
    for key,group_list in [('Limits',('test','high','low','volume')),('Drive44100',('test','focus','default')),('Blind44100',('test','edge')),('Train44100',('test','default','gain','vol')),
                           ('Verify48000',('test',)),('Sweeps',('Gain','Volume')),('Coverage',('joint',))]:
        for g in group_list:report(key,g)
        if key=='Limits':low_gain()
