import sys, subprocess, re
sys.path.insert(0,'tools/antt-rattle'); import probe
from pathlib import Path
pk,out=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
b=probe.Build(pk,out)
for c in probe.crates():
    for step in ('expand','lint'):
        have=[d for d in c.deps if b.files(d,'rti').is_file()]
        p=subprocess.run(['timeout','300',pk/'rattle',step,'--library-crates',probe.LIBRARIES,'--crate-name',c.name,'--output','/tmp/o',*b.interfaces(have),c.root],capture_output=True,text=True)
        t=p.stdout+p.stderr
        (out/'log'/f'{c.name}.ahead-{step}').write_text(t)
        es=[l for l in t.splitlines() if l.startswith('error')]
        print('##',c.package,step,p.returncode,len(es),'errors', t.count('warning'),'warnings')
        for l in t.splitlines()[:14 if es else 0]: print('   ',l[:200])
