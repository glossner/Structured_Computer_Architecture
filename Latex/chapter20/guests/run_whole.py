"""Regenerate the Cairn10 whole-program logs from the verified input directory."""
from pathlib import Path
import os
import subprocess
import sys

from scan import COMMON, build, digest, images, read, require


def run(sim, inputs, logs):
    src = images()
    clean = {k: v for k, v in os.environ.items() if not k.startswith(('SUMMIT_', 'TERRACE_'))}
    for name in sorted(src):
        folder = inputs / name
        elf, ref = folder / 'code.elf', folder / 'ref'
        require(digest(elf) == src[name]['image'] and digest(ref) == src[name]['reference'],
                'input digests')
        for p, writer in enumerate(('First', 'Miss')):
            dest = logs / writer / name
            if not dest.exists():
                dest.mkdir(parents=True)
                cfg = {'SUMMIT_' + k: str(v) for k, v in dict(COMMON, PREFER_ERROR=p).items()}
                lines = [str(sim)] + [k+'='+v for k, v in cfg.items()]
                (dest/'config').write_text('\n'.join(lines) + '\n')
                (dest/'reference').write_text(src[name]['reference'] + '\n')
                with (dest/'rtl.log').open('x') as output:
                    subprocess.run([sim, '--elf', elf, '--spike', ref, '--cycles', '25000000'],
                                   env={**clean, **cfg}, stdout=output, stderr=subprocess.STDOUT,
                                   check=True, timeout=86400)
                (dest/'pass.rc').write_text('0\n')
            old, data = read(dest, name, p, src)
            require(old == str(sim), 'same simulator path')
            print(name, writer, data['retired'], data['cycles'], flush=True)
    build(logs, inputs)


if __name__ == '__main__':
    run(*(Path(p).resolve() for p in sys.argv[1:]))
