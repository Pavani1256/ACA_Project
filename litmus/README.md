# Litmus tests: legal vs. buggy outcomes

Hartbreaker turns each simulated trace into a litmus test and asks a memory-model
solver whether the observed load values are reachable under RVWMO. These small
tests show that decision in isolation (herd7, RISC-V model).

| Test | Outcome asked | RVWMO says | Meaning if a CPU shows it |
|---|---|---|---|
| SB | both loads read 0 | legal | store buffering, fine |
| SB+fences | both loads read 0 | forbidden | fence not honoured: bug |
| MP | flag=1, data=0 | legal | reordering, fine |
| MP+fences | flag=1, data=0 | forbidden | fence not honoured: bug |
| LB | both loads read 1 | legal | fine |
| CoRR | x=1 then x=0 | forbidden (PPO rule 1) | the B1/N1 bug class |

Run: `./run_litmus.sh` (needs `herd7`). Not run yet; expected results are derived
from the RVWMO rules and must be confirmed on first run.
