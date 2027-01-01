"""One-factor release experiment. No production config updates."""
from audit import l,here,Path,sys,json,mean,patch
sys.path.insert(0,str(here.parent/'calibration34'))
from replay import evaluate
import substep11


def run(root):
    arena=l.Arena(l.Geometry(l.DEFAULT_ANGEL_CITY_ROOT),l.DEFAULT_CANDIDATE_CONFIG)
    base=substep11.wall_step_substep
    def horizontal(*args,**kwargs):
        if kwargs.get('release_at_end'):
            kwargs['idle_vertical']='decay'
        return base(*args,**kwargs)
    out={}
    for n,sizes in [(19,[3]*6),(20,[3]*4),(21,[12]*3),(22,[3]*4),(23,[3]*4),(27,[3,6,6]),(35,[3,6])]:
        for batch,size in enumerate(sizes,1):
            pre=f'dev{n}b{batch}'
            for i in range(1,size+1):
                sid=f'{pre}_s{i:02}'
                lines=(root/pre/(sid+'.log')).read_text().splitlines()
                tr,=[t for t in l.parse_m90_log(lines).values() if t['skill']=='wall_run']
                a,p=evaluate(arena,tr,False)
                b,q=evaluate(arena,tr,True)
                with patch.object(substep11,'wall_step_substep',horizontal):
                    c,r=evaluate(arena,tr,True)
                assert p[:-1]==q[:-1]==r[:-1] and p[-1].t==q[-1].t==r[-1].t
                assert abs(c[1]-b[1])<1e-7 and abs(c[3]-a[3])<1e-7 and abs(c[4]-a[4])<1e-7
                out[sid]=[a,b,c]
    return out


def report(data):
    for name,rows in [('previous',[v for k,v in data.items() if not k.startswith('dev35')]),
                      ('dev35',[v for k,v in data.items() if k.startswith('dev35')]),('all',list(data.values()))]:
        for i in range(3):
            print(name,i,sum(r[i][0]>=.9 for r in rows),sum(r[0][0]>=.9>r[i][0] for r in rows),
                  *[round(mean(abs(r[i][j]) for r in rows),4) for j in range(1,5)])


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
    else:
        report(json.loads((here/'wall.json').read_bytes()))
