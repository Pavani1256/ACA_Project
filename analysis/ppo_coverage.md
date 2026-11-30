# PPO-rule coverage (Fig. 8)

Upstream already ships this measurement; we do not reimplement it.

```bash
source scripts/env.sh
export HARTATTACK_NUM_PROGRAMS=2000          # upstream default 10000
hartbreaker/artifact_reproduction/figure_8.sh   # dualrocket, writes figures/figure_8.pdf
```

Compare with the paper's Fig. 8: all 13 rules covered except rule 8 (LR/SC, excluded by design).
