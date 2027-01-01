import ast,sys
from pathlib import Path
from tempfile import TemporaryDirectory

import random


class Probe:
    def poll_log(self) -> list[str]:
        if not self.log_path or not self.log_path.exists():
            return []
        with self.log_path.open("r", encoding="utf-8", errors="replace") as f:
            f.seek(self._log_pos)
            chunk = f.read()
            self._log_pos = f.tell()
        if not chunk:
            return []
        buf = self._partial + chunk
        if buf.endswith("\n"):
            new_lines = buf.splitlines()
            self._partial = ""
        else:
            parts = buf.splitlines()
            if len(parts) > 1:
                new_lines = parts[:-1]
                self._partial = parts[-1]
            else:
                new_lines = []
                self._partial = parts[0] if parts else ""
        if new_lines:
            self._lines.extend(new_lines)
        return new_lines

def verify(s):
    tree=ast.parse(Path(s).read_text(encoding="utf-8-sig"))
    fn,=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=="poll_log"]
    return ast.dump(fn)

if verify(__file__)!=verify(sys.argv[1]):raise ValueError("collector changed")
if len(sys.argv)<3:raise ValueError('supply collector path and source logs')
with TemporaryDirectory() as d:
    for stamp,path in enumerate(sys.argv[2:],1):
        lines=[q for q in Path(path).read_bytes().splitlines() if b'[SCRIPT SV] [info] PP_M90 ' in q]
        if not lines:raise ValueError('empty telemetry')
        ref=[q.decode() for q in lines]
        for sep in (b'\n',b'\r\n'):
            body=sep.join(lines)+sep
            for size in [23,61,251,4096,0]:
                rng=random.Random(16)
                obj=Probe()
                obj.log_path=Path(d)/"scratch"
                obj._log_pos=0
                obj._lines=[]
                obj._partial=''
                offset=0
                with obj.log_path.open('wb') as out:
                    while offset<len(body):
                        n=size or rng.randint(1,613)
                        out.write(body[offset:offset+n])
                        out.flush()
                        offset+=n
                        obj.poll_log()
                if [x for x in obj._lines if x]!=ref:raise ValueError("split mismatch")
                if obj._partial:raise ValueError("unconsumed data")
        print(stamp,len(lines),'passed 10 splits')
