#!/usr/bin/env python3
"""Patch upstream hartattack/rtlsim/fuzzsim.py so the NaxRiscv simulation can run under
Singularity instead of Docker (Turing has no Docker).

Activated only when HARTATTACK_CONTAINER_RUNTIME=singularity; otherwise upstream's
`docker run` is used unchanged. Env vars:
  HARTATTACK_NAX_SIF       path to naxriscv.sif
  HARTATTACK_OVERLAY_TMP   node-local dir for per-run writable overlays (default /tmp);
                           must NOT be on NFS (overlay upper dirs need a local filesystem)
Idempotent: running it twice is a no-op.
Usage: python3 patch_fuzzsim.py <hartbreaker>/hartattack/hartattack/rtlsim/fuzzsim.py
"""
import sys

path = sys.argv[1]
src = open(path).read()
MARK = "# [ACA-singularity-patch]"
if MARK in src:
    print("already patched")
    sys.exit(0)

old = '''        docker_cmd = [
            "docker", "run", "--rm",
            "-v", f"{elf_dir}:/elf:Z",
            "-v", f"{tmp_dir}:/output:Z",
            "naxriscv:v1",
            "bash", "-c", script_or_command,
        ]
'''
new = '''        docker_cmd = [
            "docker", "run", "--rm",
            "-v", f"{elf_dir}:/elf:Z",
            "-v", f"{tmp_dir}:/output:Z",
            "naxriscv:v1",
            "bash", "-c", script_or_command,
        ]
        ''' + MARK + '''
        _ovl = None
        if os.environ.get("HARTATTACK_CONTAINER_RUNTIME") == "singularity":
            _ovl = tempfile.mkdtemp(prefix="naxovl_",
                                    dir=os.environ.get("HARTATTACK_OVERLAY_TMP", "/tmp"))
            docker_cmd = [
                "singularity", "exec", "--cleanenv", "--containall", "--no-home",
                "--env", "HOME=/root", "--pwd", "/NaxRiscv",
                "--overlay", _ovl,
                "-B", f"{elf_dir}:/elf",
                "-B", f"{tmp_dir}:/output",
                os.environ["HARTATTACK_NAX_SIF"],
                "bash", "-c", script_or_command,
            ]
'''
assert src.count(old) == 1, "upstream fuzzsim.py changed; patch anchor not found"
src = src.replace(old, new)

# remove the overlay after the run (both success and timeout paths return later)
old2 = '''        if timed_out:
            return False, f"simulation timed out\\n{log_output}"
'''
new2 = '''        if _ovl is not None:
            import shutil
            shutil.rmtree(_ovl, ignore_errors=True)
        if timed_out:
            return False, f"simulation timed out\\n{log_output}"
'''
assert src.count(old2) == 1, "timeout anchor not found"
src = src.replace(old2, new2)
open(path, "w").write(src)
print("patched", path)
