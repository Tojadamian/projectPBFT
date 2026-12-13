# PBFT: Byzantine Fault-Tolerant Agreement — Simulation & Evaluation

**Course:** Master in Telecommunication Engineering — Distributed Systems (SDIS 2026/2027)  
**Assignment:** Assignment 11 — PBFT: Byzantine Fault-Tolerant Agreement  
**Group 13:** Mounsif Merrouni, Damian Stochla  


- **AI Assistance:** Generative AI (Google Gemini) was used to assist in structuring the automated experiment runner (`run_experiments.py`, `run_worked_example.py`). All experimental runs, measurements, and protocol analyses were executed locally and verified against the reference implementation.
---

## 1. Overview & Reused Reference Implementation

This project evaluates **Practical Byzantine Fault Tolerance (PBFT)** ([Castro & Liskov, OSDI 1999](https://pmg.csail.mit.edu/papers/osdi99.pdf)) using an existing open-source Python 3 reference simulator:

- **Reference Source:** Rebwar Ebrahimi (`rebvar-ebra`), [`https://github.com/rebvar-ebra/PBFT`](https://github.com/rebvar-ebra/PBFT) (commit `b60019473f85f610c0af470e6a54e10900418db8`).
- **Core Assumptions & Scope:** Permissioned replica set of size $N = 3f + 1$ tolerating up to $f = \lfloor (N - 1)/3 \rfloor$ Byzantine replicas; authenticated channels via Ed25519 signatures (`PyNaCl`) and SHA-256 digests over reliable local TCP loopback sockets; normal-case single-view operation (`view = 0`) with a correct primary (`Node 0`). View changes, faulty primaries, custom cryptographic changes, and writing Byzantine behaviors from scratch are excluded per the assignment specification.
- **Minimal Environment Adaptations (`pbft_sim/`):** Protocol handlers, quorum rules ($2f$ Prepare, $2f+1$ Commit, $f+1$ Client Reply), and the built-in `FaultyNode` Byzantine backup subclass are preserved unchanged. Only host binding (`127.0.0.1` instead of `socket.gethostname()` for offline local execution), package-relative `ports.json` resolution, and clean socket shutdown (`PBFTNetwork.shutdown()`) were added for automated repeatability.

---

## 2. Repository Structure

```text
projectPBFT/
├── README.md                              # Instructions to reproduce all runs and deliverables
├── requirements.txt                       # Runtime dependencies (pynacl, matplotlib)
├── config/
│   └── experiment_settings.json           # Documented settings & seeds for all 3 scenarios
├── pbft_sim/                              # Adapted reference implementation (rebvar-ebra/PBFT)
│   ├── PBFT.py                            # Core PBFT state machine & node behavior classes
│   ├── client.py                          # Client request sender & f+1 reply collector
│   ├── ecc.py                             # Ed25519 signing & SHA-256 hashing helpers
│   ├── main.py                            # Original CLI / interactive entry point
│   ├── output.py                          # Console logging helpers
│   └── ports.json                         # Base TCP port ranges for replicas and clients
├── run_worked_example.py                  # Runs & traces 1 worked example (N=4, f=1, 0 faults)
├── run_experiments.py                     # Automated runner: 3 scenarios x 5 seeded runs + plot
├── results/
│   ├── raw_runs.csv                       # Raw per-run measurements (15 runs)
│   ├── summary_results.json               # Aggregated statistics & theoretical comparison
│   ├── results_table.md                   # Short summary results table
│   └── pbft_comparison_plot.png           # Comparison plot (message overhead & decision latency)
├── report/
│   ├── PBFT_Report_Group13.html           # 5-page report HTML source
│   └── PBFT_Report_Group13.pdf            # 5-page report rendered to PDF
└── presentation/
    ├── PBFT_Slides_Group13.html           # Experimental results slides HTML source
    ├── PBFT_Slides_Group13.pdf            # Experimental results slides rendered to PDF
    └── Blackboard_and_Defence_Guide.md    # No-slides blackboard script & Q&A prep for Group 13
```

---

## 3. How to Repeat the Runs

### Prerequisites
Python 3.9+ on Linux/macOS/Windows. Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
```

### Step 1: Run the Single Worked Example ($N = 4, f = 1$, 0 faults)
Prints all participating processes, chronological protocol messages (`REQUEST`, `PREPREPARE`, `PREPARE`, `COMMIT`, `REPLY`), phase counts, decision time, and replica agreement verification:

```bash
./.venv/bin/python run_worked_example.py
```

### Step 2: Reproduce All Three Experimental Scenarios (5 Seeded Runs Each)
Reads [`config/experiment_settings.json`](config/experiment_settings.json) and executes 15 isolated runs across:
1. **Baseline:** $N = 4$ replicas ($f = 1$), `0` faults, correct primary (`Node 0`).
2. **Scenario 1:** $N = 7$ replicas ($f = 2$), `0` faults, correct primary (`Node 0`).
3. **Scenario 2:** $N = 7$ replicas ($f = 2$), `1` faulty backup (`Node 6 = FaultyNode`, corrupting `PREPARE` digests with `"_bad"`), correct primary (`Node 0`).

```bash
./.venv/bin/python run_experiments.py
```

This command regenerates:
- `results/raw_runs.csv`
- `results/summary_results.json`
- `results/results_table.md`
- `results/pbft_comparison_plot.png`

### Optional: Run the Reference Simulator Directly via CLI
```bash
./.venv/bin/python -m pbft_sim.main --honest 4 --requests 1
./.venv/bin/python -m pbft_sim.main --honest 6 --faulty 1 --requests 1
```

---

## 4. Code Reuse Declaration

- **Reused Code:** `pbft_sim/` is adapted from [`rebvar-ebra/PBFT`](https://github.com/rebvar-ebra/PBFT) by Rebwar Ebrahimi.
- **V2X Context Reference:** Section 6 of the report proposes a Byzantine-resilient RSU corridor-consensus application for the team's earlier V2X project, [`Tojadamian/v2x-emergency-corridor`](https://github.com/Tojadamian/v2x-emergency-corridor).
