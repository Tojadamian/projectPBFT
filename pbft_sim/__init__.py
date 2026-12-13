"""
Adapted PBFT simulation package based on:
Rebwar Ebrahimi (rebvar-ebra), "Practical Byzantine Fault Tolerance (PBFT)",
https://github.com/rebvar-ebra/PBFT (commit b60019473f85f610c0af470e6a54e10900418db8).

Protocol logic, quorum thresholds, cryptographic Ed25519 signing, and node fault
subclasses are preserved unchanged from the reference implementation. Minimal
adaptations were applied strictly for local loopback execution (127.0.0.1 instead
of socket.gethostname()), package-relative path loading for ports.json, and clean
socket shutdown between automated experiment runs.
"""
