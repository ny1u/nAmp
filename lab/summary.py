"""Print per-model validation medians, from published CSV only."""
from pathlib import Path
from statistics import median
import csv

docs = Path(__file__).resolve().parents[1] / 'docs'
for key, count in [('Drive44100', 6), ('Blind44100',10), ('Train44100', 5), ('Verify48000', 2)]:
    with (docs / (key + '-final.csv')).open(newline='') as f:
        rows = list(csv.DictReader(f))
    print(key)
    excerpt='loud_corr' if key=='Drive44100' else 'music_corr'
    for name in ('Clean', 'Boost', 'Blues', 'Rock', 'Lead', 'Heavy', 'Bass'):
        subset = [r for r in rows if r['model'] == name]
        central, = [r for r in subset if r['set'] == 'default']
        hold = [r for r in subset if r['group'] == 'test']
        assert len(hold) == count
        def med(field):
            return median(float(r[field]) for r in hold)
        print(f"| {name} | {float(central['corr']):.3f} | {med('corr'):.3f} | "
              f"{med('residual'):.2f} | {med('delta'):+.2f} | {med(excerpt):.3f} | "
              f"{med('fr_rmse'):.2f} |")
    cases = [r for r in rows if r['group'] == 'test']
    worst = max(cases, key=lambda r: abs(float(r['delta'])))
    print('Max absolute level error', worst['model'], worst['index'], worst['delta'])
    print('Median absolute error', median(abs(float(r['delta'])) for r in cases))
    print('Median residual', median(float(r['residual']) for r in cases))
    print('Worst residual', max(float(r['residual']) for r in cases))
