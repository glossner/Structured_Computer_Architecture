"""Replay the textbook scalar cores on the Chapter 19 RV32I and separate Zmmul inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

SCALARS = dict(fe="rv32i_unpipelined", nofwd="rv32i_pipelined_nofwd", pipe="rv32i_pipelined",
               btfn="rv32i_pipelined_btfn", gshare="rv32i_pipelined_gshare")
ZMMUL = dict(zfe="zmmul_unpipelined", znofwd="zmmul_pipelined_pipemul_nofwd",
             zmul="zmmul_pipelined", zmulfix="zmmul_pipelined",
             zpipe="zmmul_pipelined_pipemul",
             zbtfn="zmmul_pipelined_pipemul_btfn", zgshare="zmmul_pipelined_pipemul_gshare")
DSP = dict(sha256="927f904a5a9e15c8fc420fbf59dd4172973ae6136b9a30e5259e3695042556cb",
           tohost=0x80001000, expected=1809, retired=804, limit=500000)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(rtl):
    files = sorted(rtl.glob("*.sv"), key=lambda p: p.name)
    require([p.name for p in files] == sorted((rtl / "filelist.f").read_text().split()),
            f"Unexpected RTL inputs at {rtl}")
    lines = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files)
    return sha256(lines.encode()).hexdigest()


def directory(args, design):
    root = args.repaired_synth if design == "zmulfix" else args.synth
    return root / (SCALARS | ZMMUL)[design]


def build(args, design):
    rtl = directory(args, design)
    expected = (args.code / "physical_design/asap7/inputs.sha256").read_text().splitlines()
    if design in SCALARS:
        require(f"{fingerprint(rtl)}  {design}" in expected, f"Unmatched mapped RTL for {design}")
    src = args.code / "tests/sim/issue_study"
    driver = (src / "gshare.cpp").read_text()
    require(sha256(driver.encode()).hexdigest() ==
            "911b530487c227b280aac035d78d87e041b19996c74c397f105da335db31ccdc",
            "Use the documented KryptoNyte revision")
    # Give an exhausted cycle budget a unique exit status. A crash, missing
    # file or any other simulator failure must still fail the replay.
    driver = driver.replace('throw std::runtime_error("Gshare timeout");', 'return 124;')
    top = "RiscvPipelined"
    if design in ("fe", "zfe"):
        # The single-cycle core accepts every fetch and has neither signal.
        # Only the passive cache monitor uses this condition in the driver.
        top = "RiscvFetchExecute"
        condition = "if (!cpu.io_isStall && !cpu.io_isFlush) "
        require(driver.count(condition) == 1, "Unexpected cache monitor")
        driver = driver.replace(condition, "")
    obj = args.out / design
    obj.mkdir(parents=True)
    cpp = obj / "replay.cpp"
    cpp.write_text(driver)
    exe = obj / "simulate"
    subprocess.run(["verilator", "--cc", "--exe", "--build", "-j", "4", "-O3",
                    "--Mdir", obj, "--top-module", top, "--prefix", "VRiscvPipelined",
                    "-f", "filelist.f", "-CFLAGS", f"-I{src}", cpp, "-o", exe],
                   cwd=rtl, check=True)
    return exe


def check_multiply(sims, out):
    # lui x4,0x80001 / li x1,6 / li x2,7 / mul x3,x1,x2 / [nops] /
    # addi x3,x3,1 / sw x3,0(x4) / j .  Add one to expose a zero product.
    for gap in (0, 4):
        program = ([0x80001237, 0x00600093, 0x00700113, 0x022081b3] +
                   [0x00000013] * gap + [0x00118193, 0x00322023, 0x0000006f])
        image = out / f"mul-{gap}.bin"
        image.write_bytes(struct.pack(f"<{len(program)}I", *program))
        for design in ZMMUL:
            text = subprocess.check_output([sims[design], image, str(DSP["tohost"]), "1000"], text=True)
            result = int(dict(field.split("=") for field in text.split())["result"])
            print("mul probe", design, gap, result, flush=True)
            require(result == (1 if design == "zmul" else 43),
                    f"Changed multiply evidence for {design}. Recheck the source revision.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("synth", "repaired-synth", "code", "study", "images", "out"):
        parser.add_argument("--" + name, type=lambda p: Path(p).absolute(), required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    manifest = json.loads((args.study / "manifest.json").read_text())
    require(len(manifest) == 22, "Incomplete workload manifest")
    manifest["dsp_bench"] = DSP
    inputs = {}
    for name, ref in manifest.items():
        binary = (args.images if name in ("rv32i_bench", "dsp_bench") else args.study) / (name + ".bin")
        require(sha256(binary.read_bytes()).hexdigest() == ref["sha256"], f"Image mismatch for {name}")
        inputs[name] = binary
    # Match all shared controls before comparing the proposed revision.
    for key in ("fe", "nofwd", "pipe", "btfn", "gshare", "zfe", "zpipe", "zbtfn", "zgshare"):
        control = (SCALARS | ZMMUL)[key]
        require(fingerprint(args.synth / control) == fingerprint(args.repaired_synth / control),
                f"Changed control RTL: {key}")
    require(fingerprint(directory(args, "zmul")) != fingerprint(directory(args, "zmulfix")),
            "Use separate original and repaired one-step elaborations")
    sims = {key: build(args, key) for key in SCALARS | ZMMUL}

    check_multiply(sims, args.out)

    def run(job):
        name, design = job
        ref = manifest[name]
        run = subprocess.run([sims[design], inputs[name], str(ref["tohost"]), str(ref["limit"])],
                             stdout=subprocess.PIPE, text=True)
        if design == "zmul":
            require(run.returncode == 124 and not run.stdout,
                    "One-step multiply outcome changed. Recheck the DSP configuration.")
            print(name, design, "excluded after timeout", flush=True)
            return name, design, {"timeout": ref["limit"]}
        run.check_returncode()
        metrics = {k: int(v) for k, v in (field.split("=") for field in run.stdout.split())}
        require(metrics["result"] == ref["expected"] and metrics["retired"] == ref["retired"]
                and 0 < metrics["cycles"] <= ref["limit"], f"Mismatch for {job}: {metrics}")
        print(name, design, metrics["cycles"], metrics["retired"], metrics["result"], flush=True)
        return name, design, metrics

    results = {k: {} for k in sims}
    jobs = [(n, d) for n in sorted(manifest, key=lambda n: -manifest[n]["retired"]) for d in (ZMMUL if n == "dsp_bench" else SCALARS)]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for name, design, metrics in pool.map(run, jobs):
            results[design][name] = metrics
    for design, rows in results.items():
        (args.out / design / "rtl.sha256").write_text(fingerprint(directory(args, design)) + "\n")
        (args.out / (design + ".json")).write_text(json.dumps(rows, sort_keys=True, indent=2) + "\n")
    print(f"Verified {len(jobs)-1} completed runs and reproduced one timeout.")


if __name__ == "__main__":
    main()
