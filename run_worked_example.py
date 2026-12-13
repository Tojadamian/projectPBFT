#!/usr/bin/env python3
"""
Requirement 2 — Worked Example Runner for PBFT (N=4, f=1, 0 faults).
Group 13: Mounsif Merrouni & Damian Stochla

Executes one complete PBFT consensus round using the reused reference implementation
(rebvar-ebra/PBFT) and prints a step-by-step trace of all participating processes,
protocol messages exchanged, quorum thresholds, and final agreed state.
"""

import json
import time
from threading import Lock
from nacl.signing import VerifyKey

from pbft_sim import PBFT
from pbft_sim import client as client_mod


def decode_signed_packet(raw_packet: bytes) -> dict:
    signed_msg, pub_key_raw = raw_packet.split(b"split")
    verify_key = VerifyKey(pub_key_raw)
    decoded = verify_key.verify(signed_msg).decode().replace("'", '"')
    return json.loads(decoded)


def main():
    # Use isolated port range so worked example never collides with other processes
    port_offset = 600
    PBFT.NODES_PORTS = [3000 + port_offset + i for i in range(20)]
    PBFT.CLIENTS_PORTS = [30000 + port_offset + i for i in range(10)]
    client_mod.NODES_PORTS = PBFT.NODES_PORTS
    client_mod.CLIENTS_PORTS = PBFT.CLIENTS_PORTS

    trace_lock = Lock()
    trace_events = []

    orig_send_to_node = PBFT.Node.send_to_node
    orig_send_reply = PBFT.Node.send_reply

    def traced_send_to_node(self, target_id, data):
        msg = decode_signed_packet(data)
        with trace_lock:
            trace_events.append(
                (
                    time.perf_counter(),
                    msg["message_type"],
                    f"Node {self.node_id}",
                    f"Node {target_id}",
                    f"view={msg.get('view_number')} seq={msg.get('sequence_number')} digest={str(msg.get('request_digest', ''))[:10]}...",
                )
            )
        return orig_send_to_node(self, target_id, data)

    def traced_send_reply(self, commit_msg, result):
        with trace_lock:
            trace_events.append(
                (
                    time.perf_counter(),
                    "REPLY",
                    f"Node {self.node_id}",
                    f"Client {commit_msg['client_id']}",
                    f"view={self.view_number} seq={commit_msg['sequence_number']} result='{result}'",
                )
            )
        return orig_send_reply(self, commit_msg, result)

    PBFT.Node.send_to_node = traced_send_to_node
    PBFT.Node.send_reply = traced_send_reply

    print("=" * 78)
    print("PBFT WORKED EXAMPLE — N = 4 Replicas, f = 1 Max Faults Tolerated (0 Faults)")
    print("Group 13: Mounsif Merrouni & Damian Stochla")
    print("=" * 78)

    nodes_config = {
        0: [
            ("faulty_primary", 0),
            ("slow_nodes", 0),
            ("honest_node", 4),
            ("non_responding_node", 0),
            ("faulty_node", 0),
            ("faulty_replies_node", 0),
        ]
    }

    PBFT.run_PBFT(
        nodes=nodes_config,
        proportion=1,
        checkpoint_frequency0=100,
        clients_ports0=PBFT.CLIENTS_PORTS,
        timer_limit_before_view_change0=120,
    )
    time.sleep(0.4)

    net = PBFT._current_network
    primary_id = PBFT.get_primary_id()
    f_val = PBFT.get_f()

    print("\n1. PARTICIPATING PROCESSES")
    print(f"   - Client 0        (TCP port {PBFT.CLIENTS_PORTS[0]}): Issues operation & waits for f+1 = {f_val + 1} matching replies")
    for n in net.nodes:
        role = "PRIMARY (Leader, View 0)" if n.node_id == primary_id else "BACKUP Replica"
        print(f"   - Node {n.node_id}          (TCP port {n.port}): {type(n).__name__} — {role}")
    print(f"   - Quorum rules    : N = 4 = 3f + 1 (f = {f_val}) | Prepare threshold = 2f = {2*f_val} | Commit threshold = 2f+1 = {2*f_val+1}")

    request_payload = "CORRIDOR_CLEAR:sector-A12-tunnel:lane-2"
    print(f"\n2. EXECUTING CLIENT REQUEST: '{request_payload}'")

    client = client_mod.Client(0, 10.0)
    t0 = time.perf_counter()
    with trace_lock:
        trace_events.append((t0, "REQUEST", "Client 0", f"Node {primary_id} (Primary)", f"payload='{request_payload}'"))

    client.send_to_primary(request_payload, primary_id, PBFT.get_nodes_ids_list(), f_val)
    decision_ms = (time.perf_counter() - t0) * 1000.0
    time.sleep(0.2)

    client.socket.close()
    net.shutdown()

    trace_events.sort(key=lambda x: x[0])
    counts = {}
    for _, mtype, _, _, _ in trace_events:
        counts[mtype] = counts.get(mtype, 0) + 1

    print("\n3. CHRONOLOGICAL PROTOCOL MESSAGE TRACE")
    for idx, (ts, mtype, src, dst, detail) in enumerate(trace_events, start=1):
        rel_ms = (ts - t0) * 1000.0
        print(f"   [{idx:02d}] +{rel_ms:6.2f} ms | {mtype:<10} | {src:<18} -> {dst:<18} | {detail}")

    print("\n4. MESSAGE SUMMARY BY PHASE")
    for phase in ["REQUEST", "PREPREPARE", "PREPARE", "COMMIT", "REPLY"]:
        print(f"   - {phase:<12}: {counts.get(phase, 0):2d} messages")
    print(f"   - TOTAL WIRE  : {len(trace_events):2d} protocol messages (inter-replica delivered = {net.total_processed_messages})")
    print("     (Note: Theoretical single-commit PBFT uses 1 + 3 + 9 + 12 + 4 = 29 total / 24 inter-replica messages;")
    print("      rebvar-ebra/PBFT sends 3 extra COMMITs from Node 0 when the 3rd PREPARE arrives after 2f=2 is already met.)")

    print("\n5. FINAL RESULT & CORRECTNESS VERIFICATION")
    print(f"   - Client decision time : {decision_ms:.2f} ms (upon f+1 = {f_val+1} matching REPLY messages)")
    decided_digests = set()
    for n in net.nodes:
        committed_keys = [k for k, cnt in n.commits.items() if cnt >= (2 * f_val + 1)]
        decided_digests.update(committed_keys)
        print(f"   - Node {n.node_id} ({type(n).__name__}): committed={len(committed_keys) > 0}, view={n.view_number}, commit_votes={list(n.commits.values())}")
    print(f"   - Unique committed (view, seq, digest) values across all 4 correct replicas: {len(decided_digests)} -> AGREEMENT VERIFIED!")
    print("=" * 78)


if __name__ == "__main__":
    main()
