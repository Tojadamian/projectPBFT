# Experimental Results Summary — PBFT (Group 13)

| Scenario | Replicas ($N$, $f$) | Faults | Decision Time (ms, mean ± SD) | Observed Wire Msgs (mean ± SD) | Inter-Replica Msgs at Decision | Theoretical Msgs ($2N^2-N+1$) | Agreement Correctness |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline (N=4, 0 faults)** | $N=4,\; f=1$ | 0 | 16.21 ± 0.60 | 32.0 ± 0.00 | 26.6 ± 0.55 | 29 (24 inter-replica) | **5/5 (100%)** |
| **Scenario 1 (N=7, 0 faults)** | $N=7,\; f=2$ | 0 | 35.91 ± 3.40 | 140.0 ± 0.00 | 84.0 ± 8.46 | 92 (84 inter-replica) | **5/5 (100%)** |
| **Scenario 2 (N=7, 1 faulty backup)** | $N=7,\; f=2$ | 1 | 33.22 ± 2.00 | 104.0 ± 0.00 | 88.0 ± 3.16 | 92 (84 inter-replica) | **5/5 (100%)** |
