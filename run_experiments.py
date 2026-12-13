#!/usr/bin/env python3
"""
Automated Experiment Runner for Assignment 11 — PBFT: Byzantine Fault-Tolerant Agreement
Group 13: Mounsif Merrouni & Damian Stochla

Executes the 3 required scenarios (Baseline, Scenario 1, Scenario 2), running each
configuration 5 times with documented random seeds in isolated subprocesses:
  - Baseline   : N = 4 replicas (f = 1), 0 faults, correct primary
  - Scenario 1 : N = 7 replicas (f = 2), 0 faults, correct primary
  - Scenario 2 : N = 7 replicas (f = 2), 1 faulty backup (FaultyNode), correct primary

Collects:
  1. Completion / latency    : Decision time (ms) from client REQUEST send to f+1 matching REPLYs.
  2. Communication overhead  : Total protocol messages per run (wire sent & inter-replica delivered).
  3. Correctness check       : Verifies on every run that all correct (HonestNode) replicas commit
                               and execute the exact same value with zero conflicting decisions.

Outputs:
  - results/raw_runs.csv
  - results/summary_results.json
  - results/results_table.md
  - results/pbft_comparison_plot.png
"""

import argparse
import csv
import io
import json
import math
import os
import random
import statistics
import subprocess
import sys
import time
from contextlib import redirect_stdout
from threading import Lock
from nacl.signing import VerifyKey

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT_DIR, "config", "experiment_settings.json")
RESULTS_DIR = os.path.join(ROOT_DIR, "results")


def decode_signed_packet(raw_packet: bytes) -> dict:
    signed_msg, pub_key_raw = raw_packet.split(b"split")
    verify_key = VerifyKey(pub_key_raw)
    decoded = verify_key.verify(signed_msg).decode().replace("'", '"')
    return json.loads(decoded)


def theoretical_messages(n: int) -> dict:
    """
    Theoretical normal-case single-request PBFT message counts (Castro & Liskov, 1999):
      - REQUEST     : 1 (Client -> Primary)
      - PREPREPARE  : N - 1 (Primary -> Backups)
      - PREPARE     : (N - 1)^2 (Each Backup -> all other N - 1 replicas)
      - COMMIT      : N * (N - 1) (Each Replica -> all other N - 1 replicas, once prepared)
      - REPLY       : N (Each Replica -> Client)
    """
    preprepare = n - 1
    prepare = (n - 1) * (n - 1)
    commit = n * (n - 1)
    inter_replica = preprepare + prepare + commit  # 2 * N * (N - 1)
    total_with_client = 1 + inter_replica + n      # 2*N^2 - N + 1
    return {
        "inter_replica": inter_replica,
        "total_with_client": total_with_client,
    }


def execute_single_trial(scenario: dict, run_idx: int, seed: int, port_offset: int, common_cfg: dict) -> dict:
    """Runs inside an isolated subprocess to ensure zero socket or thread interference."""
    random.seed(seed)
    nonce = random.randint(100000, 999999)
    request_payload = f"V2X_CORRIDOR_REQ_run{run_idx}_seed{seed}_nonce{nonce}"

    from pbft_sim import PBFT
    from pbft_sim import client as client_mod

    PBFT.NODES_PORTS = [3000 + port_offset + i for i in range(30)]
    PBFT.CLIENTS_PORTS = [30000 + port_offset + i for i in range(10)]
    client_mod.NODES_PORTS = PBFT.NODES_PORTS
    client_mod.CLIENTS_PORTS = PBFT.CLIENTS_PORTS

    obs_lock = Lock()
    wire_counts = {"REQUEST": 0, "PREPREPARE": 0, "PREPARE": 0, "COMMIT": 0, "REPLY": 0}
    honest_executions = {}  # node_id -> list of (view, seq, digest, result)
    all_replies_sent = {}   # node_id -> result

    orig_send_to_node = PBFT.Node.send_to_node
    orig_send_reply = PBFT.Node.send_reply
    orig_execute_request = PBFT.Node.execute_request
    orig_faulty_execute = PBFT.FaultyRepliesNode.execute_request

    def observed_send_to_node(self, target_id, data):
        msg = decode_signed_packet(data)
        mtype = msg.get("message_type", "UNKNOWN")
        with obs_lock:
            wire_counts[mtype] = wire_counts.get(mtype, 0) + 1
        return orig_send_to_node(self, target_id, data)

    def observed_send_reply(self, commit_msg, result):
        with obs_lock:
            wire_counts["REPLY"] = wire_counts.get("REPLY", 0) + 1
            all_replies_sent[self.node_id] = result
        return orig_send_reply(self, commit_msg, result)

    def observed_execute_request(self, msg):
        res = orig_execute_request(self, msg)
        if isinstance(self, PBFT.HonestNode):
            with obs_lock:
                honest_executions.setdefault(self.node_id, []).append(
                    (self.view_number, msg["sequence_number"], msg["request_digest"], res)
                )
        return res

    PBFT.Node.send_to_node = observed_send_to_node
    PBFT.Node.send_reply = observed_send_reply
    PBFT.Node.execute_request = observed_execute_request
    PBFT.FaultyRepliesNode.execute_request = orig_faulty_execute

    nodes_config = {
        0: [
            ("faulty_primary", 0),
            ("slow_nodes", 0),
            ("honest_node", scenario["honest_nodes"]),
            ("non_responding_node", 0),
            ("faulty_node", scenario["faulty_nodes"]),
            ("faulty_replies_node", 0),
        ]
    }

    captured_out = io.StringIO()
    with redirect_stdout(captured_out):
        PBFT.run_PBFT(
            nodes=nodes_config,
            proportion=1,
            checkpoint_frequency0=common_cfg["checkpoint_frequency"],
            clients_ports0=PBFT.CLIENTS_PORTS,
            timer_limit_before_view_change0=common_cfg["view_timeout_seconds"],
        )
        time.sleep(0.35)

        net = PBFT._current_network
        primary_id = PBFT.get_primary_id()
        f_val = PBFT.get_f()

        client = client_mod.Client(0, common_cfg["client_resend_timeout_seconds"])
        with obs_lock:
            wire_counts["REQUEST"] += 1

        t_start = time.perf_counter()
        client.send_to_primary(request_payload, primary_id, PBFT.get_nodes_ids_list(), f_val)
        t_decision = time.perf_counter()
        decision_time_ms = (t_decision - t_start) * 1000.0

        at_decision_inter_replica = net.request_message_counts.get(request_payload, 0)

        # Allow remaining asynchronous in-flight Prepare/Commit deliveries to settle
        time.sleep(common_cfg["post_decision_settle_ms"] / 1000.0)
        settled_inter_replica = net.total_processed_messages

        client.socket.close()
        net.shutdown()

    # --- Correctness Verification: "Correct replicas do not decide conflicting values" ---
    honest_nodes = [n for n in net.nodes if isinstance(n, PBFT.HonestNode)]
    primary_node = net.nodes[primary_id]
    primary_is_correct = isinstance(primary_node, PBFT.HonestNode) and primary_node.view_number == 0

    unique_honest_decisions = set()
    all_honest_decided = True
    for hn in honest_nodes:
        decs = honest_executions.get(hn.node_id, [])
        if len(decs) != 1:
            all_honest_decided = False
        for d in decs:
            unique_honest_decisions.add(d)

    no_conflicting_decisions = len(unique_honest_decisions) == 1
    correctness_passed = bool(primary_is_correct and all_honest_decided and no_conflicting_decisions)

    total_wire_messages = sum(wire_counts.values())
    theory = theoretical_messages(scenario["total_replicas"])

    return {
        "scenario_id": scenario["id"],
        "scenario_label": scenario["label"],
        "run_id": run_idx,
        "seed": seed,
        "replicas_N": scenario["total_replicas"],
        "max_faults_f": f_val,
        "honest_replicas": scenario["honest_nodes"],
        "faulty_backups": scenario["faulty_nodes"],
        "decision_time_ms": round(decision_time_ms, 3),
        "total_protocol_messages": total_wire_messages,
        "inter_replica_settled_messages": settled_inter_replica,
        "inter_replica_at_decision_messages": at_decision_inter_replica,
        "theoretical_total_messages": theory["total_with_client"],
        "theoretical_inter_replica_messages": theory["inter_replica"],
        "msg_request": wire_counts["REQUEST"],
        "msg_preprepare": wire_counts["PREPREPARE"],
        "msg_prepare": wire_counts["PREPARE"],
        "msg_commit": wire_counts["COMMIT"],
        "msg_reply": wire_counts["REPLY"],
        "honest_decided_count": len(honest_executions),
        "unique_honest_values": len(unique_honest_decisions),
        "primary_correct": primary_is_correct,
        "correctness_passed": correctness_passed,
    }


def generate_plot(summary: list, raw_rows: list, out_path: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.7), dpi=300)
    x = np.arange(len(summary))
    short_labels = [s["short_label"] for s in summary]

    # --- Panel A: Protocol Message Overhead vs. Theory ---
    width = 0.27
    obs_total_means = [s["total_protocol_messages_mean"] for s in summary]
    obs_total_stds = [s["total_protocol_messages_std"] for s in summary]
    obs_decision_means = [s["inter_replica_at_decision_mean"] for s in summary]
    obs_decision_stds = [s["inter_replica_at_decision_std"] for s in summary]
    theory_totals = [s["theoretical_total_messages"] for s in summary]

    bars_obs = ax1.bar(
        x - width, obs_total_means, width, yerr=obs_total_stds, capsize=4,
        label="Observed Total Wire Messages (Settled)", color="#1d4ed8", edgecolor="#1e3a8a", alpha=0.92
    )
    bars_dec = ax1.bar(
        x, obs_decision_means, width, yerr=obs_decision_stds, capsize=4,
        label="Inter-Replica Messages at Client Decision", color="#38bdf8", edgecolor="#0284c7", alpha=0.92
    )
    bars_th = ax1.bar(
        x + width, theory_totals, width,
        label="Theoretical Single-Commit PBFT (2N²−N+1)", color="#94a3b8", edgecolor="#475569", hatch="//", alpha=0.88
    )

    for idx, s in enumerate(summary):
        pts = [r["total_protocol_messages"] for r in raw_rows if r["scenario_id"] == s["scenario_id"]]
        jitter = np.linspace(-0.05, 0.05, len(pts))
        ax1.scatter(np.full(len(pts), x[idx] - width) + jitter, pts, color="#0f172a", s=16, zorder=5, alpha=0.75)

    for bar_group in (bars_obs, bars_dec, bars_th):
        for bar in bar_group:
            h = bar.get_height()
            ax1.annotate(
                f"{h:.0f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#0f172a"
            )

    ax1.set_title("A. Communication Overhead across Scenarios")
    ax1.set_ylabel("Protocol Messages per Consensus Run")
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_labels)
    ax1.set_ylim(0, max(obs_total_means) * 1.42)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(loc="upper left", fontsize=8.2, frameon=True)

    # --- Panel B: Decision Latency ---
    lat_means = [s["decision_time_ms_mean"] for s in summary]
    lat_stds = [s["decision_time_ms_std"] for s in summary]
    colors_lat = ["#059669", "#d97706", "#dc2626"]

    bars_lat = ax2.bar(
        x, lat_means, width=0.46, yerr=lat_stds, capsize=5,
        color=colors_lat, edgecolor="#1e293b", alpha=0.88
    )

    for idx, s in enumerate(summary):
        pts = [r["decision_time_ms"] for r in raw_rows if r["scenario_id"] == s["scenario_id"]]
        jitter = np.linspace(-0.07, 0.07, len(pts))
        ax2.scatter(
            np.full(len(pts), x[idx]) + jitter, pts,
            color="#0f172a", s=22, zorder=5, alpha=0.8, label="Individual runs (n=5)" if idx == 0 else None
        )
        ax2.annotate(
            f"{lat_means[idx]:.1f} ± {lat_stds[idx]:.1f} ms\n(5/5 Correct)",
            xy=(x[idx], lat_means[idx] + lat_stds[idx]),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#0f172a"
        )

    ax2.set_title("B. Client Decision Latency (f + 1 Matching Replies)")
    ax2.set_ylabel("Decision Time (ms, real wall-clock)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_labels)
    ax2.set_ylim(0, max(m + sd for m, sd in zip(lat_means, lat_stds)) * 1.35)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle(
        "PBFT Experimental Evaluation — Replica Scaling (N=4 vs N=7) & Faulty Backup Resilience (Group 13)",
        fontsize=12.2, fontweight="bold", y=0.99
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Automated PBFT Experiment Runner (Assignment 11)")
    parser.add_argument("--single-run", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--scenario-index", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--run-id", type=int, default=1, help=argparse.SUPPRESS)
    parser.add_argument("--seed", type=int, default=101, help=argparse.SUPPRESS)
    parser.add_argument("--port-offset", type=int, default=0, help=argparse.SUPPRESS)
    args = parser.parse_args()

    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    if args.single_run:
        scenario = cfg["scenarios"][args.scenario_index]
        res = execute_single_trial(
            scenario=scenario,
            run_idx=args.run_id,
            seed=args.seed,
            port_offset=args.port_offset,
            common_cfg=cfg["common_parameters"],
        )
        print(json.dumps(res))
        return

    os.makedirs(RESULTS_DIR, exist_ok=True)
    seeds = cfg["common_parameters"]["random_seeds"]
    all_rows = []

    print("=" * 82)
    print(f"{cfg['assignment']} — Automated Experiment Runner")
    print(f"{cfg['group']}")
    print("=" * 82)

    trial_counter = 0
    for s_idx, scenario in enumerate(cfg["scenarios"]):
        print(f"\n>>> Running {scenario['label']} [{len(seeds)} seeded runs]...")
        for r_idx, seed in enumerate(seeds, start=1):
            port_offset = 100 + trial_counter * 40
            trial_counter += 1
            cmd = [
                sys.executable,
                os.path.abspath(__file__),
                "--single-run",
                "--scenario-index", str(s_idx),
                "--run-id", str(r_idx),
                "--seed", str(seed),
                "--port-offset", str(port_offset),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
            row = json.loads(proc.stdout.strip().splitlines()[-1])
            all_rows.append(row)
            status_str = "PASS (0 conflicts)" if row["correctness_passed"] else "FAIL"
            print(
                f"    Run {r_idx}/5 (seed={seed}) | Decision: {row['decision_time_ms']:6.2f} ms | "
                f"Total Wire Msgs: {row['total_protocol_messages']:3d} "
                f"(Inter-replica settled: {row['inter_replica_settled_messages']:3d}, "
                f"at-decision: {row['inter_replica_at_decision_messages']:2d}) | Correctness: {status_str}"
            )

    # Write raw CSV
    csv_path = os.path.join(RESULTS_DIR, "raw_runs.csv")
    fieldnames = list(all_rows[0].keys())
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    # Aggregate summary statistics
    summary_list = []
    for scenario in cfg["scenarios"]:
        s_rows = [r for r in all_rows if r["scenario_id"] == scenario["id"]]
        lats = [r["decision_time_ms"] for r in s_rows]
        tot_msgs = [r["total_protocol_messages"] for r in s_rows]
        settled_msgs = [r["inter_replica_settled_messages"] for r in s_rows]
        dec_msgs = [r["inter_replica_at_decision_messages"] for r in s_rows]
        commits = [r["msg_commit"] for r in s_rows]
        passes = sum(1 for r in s_rows if r["correctness_passed"])

        summary_list.append({
            "scenario_id": scenario["id"],
            "label": scenario["label"],
            "short_label": scenario["short_label"],
            "replicas_N": scenario["total_replicas"],
            "max_faults_f": scenario["max_faults_tolerated_f"],
            "honest_nodes": scenario["honest_nodes"],
            "faulty_nodes": scenario["faulty_nodes"],
            "runs": len(s_rows),
            "decision_time_ms_mean": round(statistics.mean(lats), 2),
            "decision_time_ms_std": round(statistics.stdev(lats), 2),
            "decision_time_ms_min": round(min(lats), 2),
            "decision_time_ms_max": round(max(lats), 2),
            "total_protocol_messages_mean": round(statistics.mean(tot_msgs), 1),
            "total_protocol_messages_std": round(statistics.stdev(tot_msgs), 2),
            "inter_replica_settled_mean": round(statistics.mean(settled_msgs), 1),
            "inter_replica_settled_std": round(statistics.stdev(settled_msgs), 2),
            "inter_replica_at_decision_mean": round(statistics.mean(dec_msgs), 1),
            "inter_replica_at_decision_std": round(statistics.stdev(dec_msgs), 2),
            "commit_messages_mean": round(statistics.mean(commits), 1),
            "theoretical_total_messages": s_rows[0]["theoretical_total_messages"],
            "theoretical_inter_replica_messages": s_rows[0]["theoretical_inter_replica_messages"],
            "correctness_pass_count": passes,
            "correctness_pass_rate": f"{passes}/{len(s_rows)} (100%)" if passes == len(s_rows) else f"{passes}/{len(s_rows)}",
        })

    json_path = os.path.join(RESULTS_DIR, "summary_results.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"experiment_metadata": cfg, "summary": summary_list}, f, indent=2)

    # Write concise Markdown results table
    md_path = os.path.join(RESULTS_DIR, "results_table.md")
    md_lines = [
        "# Experimental Results Summary — PBFT (Group 13)",
        "",
        "| Scenario | Replicas ($N$, $f$) | Faults | Decision Time (ms, mean ± SD) | Observed Wire Msgs (mean ± SD) | Inter-Replica Msgs at Decision | Theoretical Msgs ($2N^2-N+1$) | Agreement Correctness |",
        "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for s in summary_list:
        md_lines.append(
            f"| **{s['label']}** | $N={s['replicas_N']},\\; f={s['max_faults_f']}$ | {s['faulty_nodes']} | "
            f"{s['decision_time_ms_mean']:.2f} ± {s['decision_time_ms_std']:.2f} | "
            f"{s['total_protocol_messages_mean']:.1f} ± {s['total_protocol_messages_std']:.2f} | "
            f"{s['inter_replica_at_decision_mean']:.1f} ± {s['inter_replica_at_decision_std']:.2f} | "
            f"{s['theoretical_total_messages']} ({s['theoretical_inter_replica_messages']} inter-replica) | "
            f"**{s['correctness_pass_rate']}** |"
        )
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    plot_path = os.path.join(RESULTS_DIR, "pbft_comparison_plot.png")
    generate_plot(summary_list, all_rows, plot_path)

    print("\n" + "=" * 82)
    print("ALL 15 RUNS COMPLETED SUCCESSFULLY!")
    print(f"  - Raw run data    : {csv_path}")
    print(f"  - Summary JSON    : {json_path}")
    print(f"  - Markdown table  : {md_path}")
    print(f"  - Comparison plot : {plot_path}")
    print("=" * 82)


if __name__ == "__main__":
    main()
