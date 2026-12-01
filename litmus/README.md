# Litmus tests: legal vs. buggy outcomes

Hartbreaker turns each simulated trace into a litmus test and asks a memory-model
solver whether the observed load values are reachable under RVWMO. These small
tests show that decision in isolation (herd7 7.58, `riscv.cat` model).

| Test | Outcome asked | RVWMO says | herd7 result | Meaning if a CPU shows it |
|---|---|---|---|---|
| SB | both loads read 0 | legal | Sometimes | store buffering, fine |
| SB+fences | both loads read 0 | forbidden | **Never** | fence not honoured: bug |
| MP | flag=1, data=0 | legal | Sometimes | reordering, fine |
| MP+fences | flag=1, data=0 | forbidden | **Never** | fence not honoured: bug |
| LB | both loads read 1 | legal | Sometimes | fine |
| CoRR | x=1 then x=0 | forbidden (PPO rule 1) | **Never** | the B1/N1 bug class |
| N1 | read hart 1's x=2, then own older x=1 | forbidden | **Never** (3 reachable states, not this one) | exact pattern of NaxRiscv issue #147 |

All results match the expectations derived from the RVWMO rules (run on 2026-12-01).

Takeaway: the same reordering is legal or a bug depending on whether ordering is
required (fences, same-address coherence). The fuzzer cannot just compare against
one golden run; it must ask whether the observed outcome is *in the allowed set*,
which is what herd7 (here) and Dartagnan / the custom solver (in Hartbreaker) do.

Run: `./run_litmus.sh`. Uses a local `herd7` if installed, else the Docker image
`herd7:local` (`docker build -t herd7:local -f ../../tools/Dockerfile.herd7 .`).
