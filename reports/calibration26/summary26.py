"""Validate the development ledger and count paired threshold crossings."""
from pathlib import Path
import json
import math
from collections import Counter
from statistics import mean,median

here=Path(__file__).resolve().parent


def compare(rows):
    ledger={}
    for name in ('development','confirmation'):
        ledger.update(json.loads((here.parent/'calibration22'/(name+'.json')).read_text()))
    expected={k:{s:v['after'] for s,v in row.items() if s in ('sprint','brake','freefall','wall_run')}
              for k,row in ledger.items()}
    if set(expected)!=set(rows) or len(rows)!=90:
        raise ValueError('wrong sessions')
    for k,row in rows.items():
        if set(row)!=set(expected[k]):
            raise ValueError(k)
        for s,v in row.items():
            ref=expected[k][s]
            if ref is None and v=={'unverified':True}:
                continue
            if not math.isclose(v['base']['score'] if s=='wall_run' else v['base'],ref,abs_tol=1e-10,rel_tol=0):
                raise ValueError((k,s,ref))
    for skill in ('sprint','brake','freefall','wall_run'):
        data={k:r[skill] for k,r in rows.items() if skill in r and not r[skill].get('unverified')}
        wall=skill=='wall_run'
        base={k:(v['base']['score'] if wall else v['base']) for k,v in data.items()}
        print(skill,len(data),sum(s>=.9 for s in base.values()))
        if not wall:
            print(Counter(tuple(v.get('reason',[v['method']])) for v in data.values()))
        for tag in (list(next(iter(data.values()))) if wall else ['alt']):
            alt={k:(v[tag]['score'] if wall else v[tag]) for k,v in data.items()}
            lost=[k for k in alt if alt[k]<.9<=base[k]]
            gained=[k for k in alt if base[k]<.9<=alt[k]]
            print(tag,'lost',len(lost),'gained',gained,'changed',sum(abs(alt[k]-base[k])>1e-8 for k in alt))
            if wall:
                err=[v[tag]['speed_error'] for v in data.values()]
                print('speed',round(mean(err),4),round(median(err),4),sum(x>0 for x in err))
        if wall:
            print('axes',Counter(v['base']['input_different'] for v in data.values()))
        if skill=='freefall':
            print('bounds',Counter((t[0],t[2]) for v in data.values() for t in v['bounds']))
            print('outside ms',[(k,round(t[1],3),round(t[3],3)) for k,v in data.items() for t in v['bounds'] if t[0]=='outside'])


if __name__=='__main__':
    compare(json.loads((here/'results.json').read_text()))
