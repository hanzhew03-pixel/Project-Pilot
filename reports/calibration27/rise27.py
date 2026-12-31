"""Fit rise rate from the velocity-height relationship on dev19/20 only."""
from split27 import compare,here,l,math,json,sys,Path,patch,mean
from statistics import median


def area(a,b,sink):
    return a-b-sink*math.log((a+sink)/(b+sink))


def estimate(a,b,dz,cut,sink,rate):
    if not (a>cut and 0<b<a and dz>0):
        return None
    remaining=dz-(area(cut,b,sink)/rate if b<cut else 0.)
    return area(a,max(cut,b),sink)/remaining if remaining>0 else None


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    cfg=arena.cfg
    level=cfg['level_wall']
    groups=json.loads((here/'split.json').read_text())
    trials={}
    fits=[]
    for group in groups.values():
        for sid in group:
            if not sid.startswith(('dev19b','dev20b','dev21b','dev22b','dev23b','dev27b')):
                raise ValueError('development only')
            path=root/sid.split('_')[0]/(sid+'.log')
            tr,=[t for t in l.parse_m90_log(path.read_text().splitlines()).values() if t['skill']=='wall_run']
            trials[sid]=tr
            if sid.startswith(('dev19','dev20')):
                a,b=[x for x in tr['frames'] if x.wall_running][:2]
                value=estimate(a.vel[2],b.vel[2],b.pos[2]-a.pos[2],level['rise_cutoff'],level['sink'],cfg['wall_vertical_decay'])
                if value is not None:
                    fits.append(value)
    k=median(fits)
    print('fit',len(fits),min(fits),k,max(fits),file=sys.stderr)
    with patch.dict(level,rise_decay=k):
        rows={sid:compare(arena,tr)[1] for sid,tr in trials.items()}
    for group in groups.values():
        pairs=[(v[0],rows[sid]) for sid,v in group.items()]
        print(len(pairs),sum(a[0]>=.9>b[0] for a,b in pairs),sum(b[0]>=.9>a[0] for a,b in pairs),
              *[round(mean(abs(p[i][j]) for p in pairs),4) for j in (3,4) for i in (0,1)],file=sys.stderr)
    return dict(rate=k,rows=rows)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
