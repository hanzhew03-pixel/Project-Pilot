import json
from statistics import mean
from pathlib import Path
here=Path(__file__).resolve().parent


def verify():
    rows,release,split=[json.loads((here/(name+'.json')).read_text()) for name in ('results','release','split')]
    old=json.loads((here.parent/'calibration26/results.json').read_text())
    assert len(rows)==15 and len(old)==90
    for name,group in [('old',old),('new',rows)]:
        assert group.keys()==split[name].keys()==release[name].keys()
        for k,(a,b) in split[name].items():
            base=group[k]['wall_run']
            assert abs((base['base']['score'] if name=='old' else base)-a[0])<1e-9
            assert not a[0]>=.90>b[0]
    check=[v for k,v in release['new'].items() if k.startswith('dev27b3_')]
    assert len(check)==6
    for tag in ('held','release'):
        a,b,c=[mean(abs(v[tag][i][0]) for v in check) for i in range(3)]
        print(tag,a,b,c)
        assert (b<min(a,c,1.)) if tag=='release' else (a<min(b,c))
    for tag in ('wall_run','sprint','brake','freefall','coast_score'):
        print(tag,[(k,round(v[tag],4)) for k,v in rows.items() if v[tag]<.9])
    for tag in ('base_profile','coast_profile'):
        vals=[abs(x) for r in rows.values() for x in r[tag]]
        print(tag,len(vals),mean(vals))
    print('ties',[(k,round(v['to_next_hu'],3)) for k,v in rows.items() if v['after_ms']==0])
    print('gap counts', {g:sum(r[t+'_gaps'].get(g,0) for r in rows.values() for t in ('wall_run','sprint_brake','freefall')) for g in set().union(*(v for r in rows.values() for k,v in r.items() if k.endswith('_gaps')))})
    print('wall failures',[(k,r['height_abs_error'],r['end_error'],r['first_v']) for k,r in rows.items() if r['wall_run']<.9])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    verify()
