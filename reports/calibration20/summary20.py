"""Summarize redacted observations without altering any trial score."""
import json
from pathlib import Path
from statistics import median


def summarize(records):
    def ok(item):
        return item.get('match') and item['direction'] and item['score'] >= .90
    rows = list(records.values())
    print('sessions',len(rows),'joint',sum(all(map(ok,r.values())) for r in rows))
    print('items',sum(bool(ok(v)) for r in rows for v in r.values()),
          'of',sum(len(r) for r in rows))
    print('failures',[(k,skill,round(v.get('score',-1),4)) for k,r in records.items()
                      for skill,v in r.items() if not ok(v)])
    for skill in ('double_jump','wall_kick'):
        data = [r[skill] for r in rows if 'real' in r[skill]]
        print(skill, len(data))
        for key in ('local','alternative'):
            errors = [100*abs(v['sim'][key]/v['real'][key]-1) for v in data]
            if not errors:
                continue
            print(key, 'absolute relative error % median/max/above 10%',
                  round(median(errors),3),round(max(errors),3),sum(x>10 for x in errors))
    brakes = [r['brake'] for r in rows if 'gap' in r['brake']]
    if brakes:
        print('brakes',len(brakes),'positive gaps',sum(v['gap']>0 for v in brakes),
              'max gap ms',round(1000*max(v['gap'] for v in brakes),3),
              'max distance residual HU',round(max(abs(v['distance_error']) for v in brakes),4))
        for v in brakes:
            if not ok(v):
                print(v)


if __name__ == '__main__':
    for series in (19,20):
        p = Path(__file__).with_name(f'dev{series}.json')
        if p.exists():
            print(series)
            summarize(json.loads(p.read_bytes()))
