"""Recreate and verify the pre-registered motion round 2 plan. No game input."""
from pathlib import Path
from hashlib import sha256
import sys
import json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'tools/headless_arena'))
import live_gate_runner11 as runner

REVISION='72da1cceee9a9ea9cafaebb3dbb3a0b4047438c5'
SEED=2026123124
PREFIX='m90r2'
METHOD='observation22'


def plan(index=0):
    prefix=PREFIX if not index else f'{PREFIX}a{index}'
    d=runner.build_frozen_motion_90_plan(REVISION,seed=SEED+index,prefix=prefix,reviewed=False)
    sessions=d['manifest']['sessions']
    if not (len(sessions)==len(set(sessions))==46 and [j['session'] for j in d['plans']]==sessions):
        raise ValueError('session count or order')
    if any(len(j['order'])!=9 or set(j['order'])!=set(runner.TRIAL_SLOTS) for j in d['plans']):
        raise ValueError('incomplete trial order')
    if set(sessions).intersection(d['manifest']['excluded']):
        raise ValueError('excluded session')
    return d


def digest(doc):
    return sha256(json.dumps(doc,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()


def first_clear():
    arena=runner.Arena(runner.Geometry(runner.DEFAULT_ANGEL_CITY_ROOT),runner.DEFAULT_CANDIDATE_CONFIG)
    rejected=[]
    for i in range(100):
        d=plan(i)
        try:
            runner.preflight_motion_origins(arena,d['plans'])
        except ValueError as exc:
            if not str(exc).startswith('standing hull intersects geometry'):
                raise
            rejected.append(dict(seed=SEED+i,plan_digest=digest(d),reason=str(exc)))
            continue
        return d,rejected
    raise ValueError('no clear plan')


def verify():
    d,rejected=first_clear()
    payload=json.loads((HERE/'round2.json').read_bytes())
    if rejected!=payload['rejected']:
        raise ValueError('preflight history mismatch')
    if payload['plan']!=json.loads(json.dumps(d)) or payload['observation']!=METHOD:
        raise ValueError('plan mismatch')
    if payload['config_sha256']!=sha256((ROOT/d['config']).read_bytes().replace(b'\r\n',b'\n')).hexdigest():
        raise ValueError('config mismatch')
    print('46 sessions, 414 origins verified',d['seed'],digest(payload))
    return d


if __name__=='__main__':
    if sys.argv[1:]==['--create']:
        d,rejected=first_clear()
        data=dict(plan=d,observation=METHOD,rejected=rejected,
                  config_sha256=sha256((ROOT/d['config']).read_bytes().replace(b'\r\n',b'\n')).hexdigest())
        with (HERE/'round2.json').open('x',encoding='utf8',newline='\n') as f:
            f.write(json.dumps(data,indent=2,allow_nan=False)+'\n')
    verify()
