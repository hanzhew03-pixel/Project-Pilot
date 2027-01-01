"""Read-only comparison with source rows. Outputs counts only."""
import argparse
from collections import Counter
from pathlib import Path
from evidence16 import validate,verified_sources
from replay16 import expected


def compare(source,folder,mode):
    run='dryrun_v2_'+mode[0]
    order=expected(mode)
    [(frame_count,records)]=verified_sources([(source,order,run)])
    print('source',len(order),'trials',frame_count,'frames')
    width=9 if mode=='motion' else 2
    passed=True
    for i in range(0,len(order),width):
        block=order[i:i+width]
        ids={t for t,_ in block}
        key=block[0][0].split('_t')[0] if mode=='motion' else 'dryrun_v2_stim01'
        full=[r for r in records if r[2] in ids]
        validate(full,block,run)
        file=folder/(key+'.log')
        if not file.is_file():
            print(key,'absent')
            passed=False
            continue
        tag=b'[SCRIPT SV] [info] PP_M90 '
        raw=file.read_bytes().splitlines()
        copied=[row.split(tag,1)[1].decode('utf8').split() for row in raw if tag in row]
        missing=Counter(map(tuple,full))-Counter(map(tuple,copied))
        extra=Counter(map(tuple,copied))-Counter(map(tuple,full))
        ok=full==copied and len(copied)==len(raw)
        print(key,'matched',ok,'missing',sum(missing.values()),'extra',sum(extra.values()),
              'unrecognized',len(raw)-len(copied))
        passed=passed and ok
    return passed


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=('motion','stim'))
    ap.add_argument('source',type=Path)
    ap.add_argument('folder',type=Path)
    args=ap.parse_args()
    raise SystemExit(0 if compare(args.source,args.folder,args.mode) else 1)
