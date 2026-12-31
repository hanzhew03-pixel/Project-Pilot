"""Check all wall splits and diagnostic residuals against the previous A/B."""
import json
from pathlib import Path
from statistics import mean

here=Path(__file__).resolve().parent


def verify(base,study,tag):
    rows=study['rows']
    if rows.keys()!=base.keys() or len(rows)!=90:
        raise ValueError('missing wall trials')
    for name,years in [('fit',(19,20)),('check',(21,22,23))]:
        pairs=[(base[k]['wall_run']['base'],r[tag]) for k,r in rows.items() if int(k[3:5]) in years]
        print(name,tag,len(pairs))
        for lo,hi in ((0,.25),(.25,.45),(.45,1.)):
            for field in ('profile','shifted_profile' if tag=='candidate' else tag.replace('candidate','profile')):
                errors=[v for k,r in rows.items() if int(k[3:5]) in years for t,v in r[field] if lo<=t<hi]
                print(lo,field,len(errors),round(mean(errors),3),round(mean(map(abs,errors)),3))
        for field in ('score','speed_error','dz_error','distance_error'):
            print(field,*(round(mean(abs(x[j][field]) for x in pairs),5) for j in (0,1)),
                  'worse',sum((b[field]<a[field]-1e-8 if field=='score' else abs(b[field])>abs(a[field])+1e-8)
                              for a,b in pairs))
        print('pass',*(sum(x[j]['score']>=.90 for x in pairs) for j in (0,1)))
        print('distance >10%',*(sum(abs(x[j]['distance_error'])>.1 for x in pairs) for j in (0,1)))
        if any(a['score']>=.9>b['score'] for a,b in pairs):
            raise ValueError('regression')
    for k,r in rows.items():
        if abs(r['release_after_step_start_ms']-1000/60)>.01:
            raise ValueError(k)
        if abs(base[k]['wall_run']['base']['distance_error'])<=.1<abs(r[tag]['distance_error']):
            print('new distance miss',k)
    print('interior',sum(v['samples'] for v in rows.values()),mean(v['v'] for v in rows.values()))


if __name__=='__main__':
    for tag in ('candidate','decay_candidate','coast_candidate'):
        verify(*(json.loads((here/n).read_text()) for n in ('results.json','wall.json')),tag)
