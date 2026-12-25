"""Reconcile complete ACT3 trees independently of job summaries and resume markers."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from evidence import check, save

PRESETS = ('Protected','W320','Six','Flight','Paired','Split','Guarded')
VM = 'rv64i_m_vm_sv39'


def collect(spike, sail, designs):
    buckets = defaultdict(list)
    for sig in sorted(spike.rglob('test.signature')):
        rel = sig.parent.relative_to(spike)
        check(sig.stat().st_size and (sig.parent/'test.elf').is_file(),rel)
        buckets[rel.parts[0]].append(rel)
    check(sum(map(len,buckets.values()))==1272 and len(buckets[VM])==36, spike)
    rows = []
    for key,paths in sorted(buckets.items()):
        row = dict(bucket=key, programs=len(paths))
        digest = sha256()
        for path in paths:
            data = (spike/path/'test.signature').read_bytes()
            check((sail/path/'sail.sig').read_bytes()==data, ('Sail',path))
            digest.update(path.as_posix().encode()+b'\0')
            digest.update(sha256((spike/path/'test.elf').read_bytes()).digest())
            digest.update(sha256(data).digest())
        row.update(sail=len(paths), corpus_sha256=digest.hexdigest())
        for design,dirs in designs.items():
            for wait in [0,5]:
                col = f'{design}_{wait}'
                if key==VM and design not in ('Guarded','Protected'):
                    row[col] = ''
                    continue
                for path in paths:
                    files = [d/path/f'wait{wait}.sig' for d in dirs]
                    present = [f for f in files if f.is_file()]
                    check(present, (design,path,wait,'missing'))
                    expected = (spike/path/'test.signature').read_bytes()
                    check(all(f.read_bytes()==expected for f in present), (design,path,wait))
                row[col] = len(paths)
        print(key,len(paths),flush=True)
        rows.append(row)
    return rows


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('spike',type=Path)
    p.add_argument('sail',type=Path)
    for name in PRESETS:
        p.add_argument('--'+name,type=Path,nargs='+',required=True)
    args=p.parse_args()
    tables=collect(args.spike,args.sail,{k:getattr(args,k) for k in PRESETS})
    save('signatures.csv',tables)
