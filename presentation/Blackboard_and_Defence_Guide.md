# 15-Minute Presentation & Individual Defence Guide — Group 13 (PBFT)

**Team:** Group 13 — **Mounsif Merrouni** & **Damian Stochla**  
**Total Time:** 15 Minutes (~5.5 min Blackboard [NO SLIDES] + ~4.5 min Slides + ~5 min Q&A Defence)

> **CRITICAL RULE FROM ASSIGNMENT PDF:**  
> Keep the projector **OFF / blank** during **Part 1 (Blackboard Explanation)**. Do **NOT** show slides until Part 2 (Experimental Results). Both Mounsif and Damian must actively speak in both parts!

---

## PART 1: Blackboard Explanation (~5.5 Minutes — NO SLIDES!)

### What to Draw on the Blackboard (Takes ~30 seconds as you speak)

```text
   [ GOLDEN FORMULA ]                   [ WORKED EXAMPLE: N = 4, f = 1 ]
   N = 3f + 1
   If f = 1 liar -> N = 4         Client (C)
   If f = 2 liars -> N = 7            | (1) REQUEST
   Quorum = 2f + 1 = 3                v
                                    ( N0 )  <-- Primary (View 0, Honest)
   Why 3f + 1?                     /  |   \
   1) Wait for N - f = 3          /   |    \  (2) PRE-PREPARE (3 msgs: 1-to-all)
      (1 node might stay silent) v    v     v
   2) 1 of those 3 might lie!  (N1)  (N2)  (N3*) <-- *Suppose N3 is Byzantine!
   3) Left with 2 honest > 1 liar
                                 <--- (3) PREPARE (all-to-all: 3x3 = 9 msgs) --->
   Complexity: O(N^2)            <--- (4) COMMIT  (all-to-all: 4x3 = 12 msgs) -->
   (All-to-all Prepare & Commit)      |
                                      v (5) REPLY to Client (needs f+1 = 2 matching!)

   [ V2X EMERGENCY CORRIDOR: N = 4 RSU CLUSTER ]
   Ambulance (veh-005) ---> { RSU-1 (Tunnel), RSU-2 (Bridge), RSU-3, Edge-0 }
                            Agree on "Clear Lane 2" even if 1 RSU is compromised!
```

---

### Speaker Split for Part 1 (Blackboard)

#### Speaker A — Mounsif (~2 min 45 sec): *Problem, Assumptions, and Worked Example ($N=4, f=1$)*
1. **The Problem (30s):**
   - *"Good morning. We are Group 13, Mounsif and Damian, presenting PBFT — Practical Byzantine Fault Tolerance by Castro and Liskov."*
   - *"Unlike Raft or Paxos, which only handle crash failures, PBFT solves consensus when up to $f$ replicas are **Byzantine** — meaning a faulty node can drop messages, corrupt data, or lie differently to different nodes."*
2. **Assumptions (30s):**
   - *"PBFT assumes a permissioned network of $N = 3f + 1$ known nodes. For **Safety** (never deciding conflicting values), it needs **authenticated channels** — digital signatures (Ed25519 in our simulator) and SHA-256 digests — and works even asynchronously. For **Liveness** (eventually deciding), it assumes bounded message delays (partial synchrony)."*
3. **Worked Example on the Board ($N = 4, f = 1$) (1 min 45s):**
   - *(Draw `C`, `N0`, `N1`, `N2`, `N3`)* *"Let's trace 1 request with $N = 4$ nodes, tolerating $f = 1$ faulty backup (`N3`), with a correct Primary (`N0`) in View 0:"*
   - **Step 1 (`REQUEST`):** *"Client `C` sends a signed request (e.g., 'Open Lane 2') to Primary `N0` (1 message)."*
   - **Step 2 (`PRE-PREPARE`):** *"`N0` assigns sequence number `seq = 1`, hashes the request, and broadcasts `PRE-PREPARE` to `N1, N2, N3` (3 messages)."*
   - **Step 3 (`PREPARE`):** *"Backups check the hash and broadcast `PREPARE` to everyone ($3 \times 3 = 9$ messages). Even if `N3` sends a corrupted digest, `N0, N1, N2` each collect `PRE-PREPARE` + $2f = 2$ valid `PREPARE`s — so 3 nodes agree on the order!"*
   - **Step 4 & 5 (`COMMIT` & `REPLY`):** *"Prepared nodes broadcast `COMMIT` to all peers ($4 \times 3 = 12$ theoretical messages). Once each honest node gets $2f + 1 = 3$ matching `COMMIT`s, it executes the request and sends `REPLY` to the client. As soon as the client receives $f + 1 = 2$ identical replies, consensus is final — because at most 1 reply could come from the liar `N3`!"*

#### Speaker B — Damian (~2 min 45 sec): *Intuition of Correctness ($3f+1$), Complexity ($O(N^2)$), and V2X Application*
1. **Why $N = 3f + 1$ & Quorum Intersection (1 min):**
   - *(Point to formula box)* *"Why do we need 4 nodes for 1 fault ($3f + 1$) instead of 3? Because 1 faulty node might **stay completely silent**, so we can never wait for more than $N - f$ responses (otherwise we freeze). Out of those $N - f$ responses, the silent node might actually have been a slow honest node — meaning $f$ of the responses we got could be liars! To guarantee honest votes outnumber liars, we need $(N - f) - f > f$, which gives **$N \ge 3f + 1$**."*
   - *"Also, any two quorums of size $2f + 1$ (size 3 out of 4) overlap in at least $f + 1 = 2$ nodes — guaranteeing **at least 1 honest node** is in both quorums, so two conflicting values can never both commit."*
2. **Message Complexity $O(N^2)$ (45s):**
   - *"Because both `PREPARE` and `COMMIT` are **all-to-all broadcasts**, inter-replica messages equal $(N-1) + (N-1)^2 + N(N-1) = 2N(N-1)$, which is **$O(N^2)$** (24 inter-replica / 29 total at $N=4$, jumping to 84 inter-replica / 92 total at $N=7$). That quadratic cost is PBFT's main trade-off."*
3. **V2X Emergency Corridor Application (1 min):**
   - *(Point to V2X sketch)* *"In our earlier **V2X Emergency Corridor** system (`rsu-1` at `sector-A12-tunnel`, `rsu-2` at `sector-B04-bridge`), an ambulance (`veh-005`) triggers lane-2 clearance across highway sectors."*
   - *"If highway sectors are run by different operators or disconnected from the AWS cloud, 1 compromised RSU could fake a lane-clearance alert in a tunnel or block an ambulance handoff. Grouping **4 neighboring RSUs ($N=4, f=1$)** into a local PBFT cluster lets them agree on **cross-sector corridor activation and revocation** in ~16 ms (~32 messages) while surviving 1 Byzantine RSU — whereas high-frequency routine `traffic_telemetry` and sub-10 ms local `sudden_braking` stay off PBFT to avoid $O(N^2)$ congestion."*

---

## PART 2: Experimental Results (~4.5 Minutes — TURN SLIDES ON!)

Open [`presentation/PBFT_Slides_Group13.pdf`](PBFT_Slides_Group13.pdf).

- **Slide 1 & Slide 2 (Mounsif — ~1.5 min):**
  - Introduce the reused Python 3 simulator (`rebvar-ebra/PBFT`, using real TCP loopback sockets + Ed25519 signatures, unmodified protocol logic).
  - State the Research Question (*"How do replica count and one faulty backup change agreement overhead?"*), Hypothesis, and the **3 Scenarios** (5 isolated seeded runs each, seeds `101..105`):
    - **Baseline:** $N=4$ ($f=1$), 0 faults, `Node 0` correct primary.
    - **Scenario 1:** $N=7$ ($f=2$), 0 faults, `Node 0` correct primary.
    - **Scenario 2:** $N=7$ ($f=2$), 1 built-in Byzantine backup (`Node 6 = FaultyNode`, which appends `"_bad"` to its `PREPARE` digest), `Node 0` correct primary.
- **Slide 3 (Damian — ~1.5 min):**
  - Walk through the **2-panel Comparison Plot**:
    - **Left panel (Messages):** Scaling $N=4 \to 7$ drives a massive $O(N^2)$ jump: inter-replica messages delivered by client decision grow **$3.16\times$** (`26.6 -> 84.0`, matching theory's `24 -> 84`), and total settled wire messages grow **$4.38\times$** (`32 -> 140`).
    - **Right panel (Latency):** Mean decision time more than doubles (**$2.22\times$**) from **`16.21 ± 0.60 ms`** ($N=4$) to **`35.91 ± 3.40 ms`** ($N=7$).
- **Slide 4 & Slide 5 (Mounsif & Damian — ~1.5 min):**
  - **Mounsif (Slide 4 — Table & Nuance):** Point out **100% agreement correctness (5/5 runs in every scenario — zero conflicts across correct nodes)**, and explain the two sharp insights in the bottom boxes:
    1. Why settled wire messages (`32` and `140`) exceed textbook single-commit theory (`29` and `92`): `rebvar-ebra/PBFT` checks `len(prepares) >= 2f` without a `sent_commit` boolean flag, so extra honest `PREPARE` arrivals trigger duplicate `COMMIT` broadcasts (`15` vs `12` at $N=4$; `90` vs `42` at $N=7$).
    2. Why Scenario 2 (`1` faulty backup) processes *more* messages before client decision (`88.0` vs `84.0` — because 6 corrupted `_bad` prepares are wasted and honest nodes wait for all 4 remaining honest peers) yet sends *fewer* total settled wire messages (`104` vs `140`, latency `33.22 ms`) — because rejecting the faulty prepare prevents the redundant 5th-prepare `COMMIT` wave!
  - **Damian (Slide 5 — Main Conclusion):** Wrap up the 3 conclusions in 25 seconds: $O(N^2)$ confirmed, 1 faulty backup handled with 100% safety, and $N=4$ RSU quorums fit cross-sector V2X corridor control.

---

## PART 3: Individual Defence — Top 8 Questions & Crisp Answers (~5 Minutes)

Be ready for the professor to point specifically to **Mounsif** or **Damian**!

1. **Q: Why does PBFT need *three* phases (Pre-Prepare, Prepare, Commit) instead of two phases like Paxos/Raft?**
   - **Answer:** In Paxos/Raft, nodes don't lie. In PBFT, `PRE-PREPARE + PREPARE` only proves that a quorum agrees on the sequence number *inside the current view*. A replica still doesn't know if *enough other honest replicas* are also prepared to survive a future view change. The third phase (`COMMIT`) guarantees that at least $f + 1$ honest nodes are prepared, locking the value across views (though view changes were excluded in our experiments).

2. **Q: Why does the Client only wait for $f + 1$ matching `REPLY` messages instead of $2f + 1$?**
   - **Answer:** Because at most $f$ nodes in the entire network are Byzantine! So if the client receives **$f + 1$ identical replies**, at least **1 of them MUST come from an honest replica** that already verified a full $2f + 1$ commit quorum. Waiting for $2f + 1$ replies works too, but $f + 1$ gives faster finality with identical safety.

3. **Q: Why did your settled message count at $N=7$ reach `140` when the theoretical formula $2N^2 - N + 1$ gives `92`?**
   - **Answer:** Per the assignment rules, we did not modify the reference protocol logic in `rebvar-ebra/PBFT`. In `PBFT.py` line 303, `handle_prepare()` triggers `broadcast_commit()` whenever `len(prepares) >= 2f` (`>= 4`) without a `sent_commit` latch. With 7 honest nodes, backups receive 5 `PREPARE`s (hitting `4` and `5` $\to$ broadcasting `COMMIT` twice) and the Primary receives 6 `PREPARE`s (hitting `4, 5, 6` $\to$ broadcasting `COMMIT` three times), sending `90` commits instead of `42` (`90 - 42 = +48`, and `92 + 48 = 140`!).

4. **Q: Why did Scenario 2 (7 replicas, 1 faulty backup) have *fewer* settled messages (`104`) and slightly lower latency (`33.2 ms`) than Scenario 1 (`140` messages, `35.9 ms`)?**
   - **Answer:** Two things happened! First, *before client decision*, Scenario 2 actually required slightly *more* inter-replica deliveries (`88.0` vs `84.0`) because `Node 6`'s 6 corrupted `_bad` `PREPARE`s didn't count toward the valid quorum, removing quorum slack. Second, because `_bad` was rejected from the valid prepare set, honest backups only reached `len == 4` once (never `5`), eliminating 36 redundant Ed25519-signed `COMMIT` messages (`90 -> 54` commits) and reducing CPU signature overhead on our single test host.

5. **Q: What happens in Scenario 2 if TWO backups are faulty at $N = 7$? What if THREE backups are faulty at $N = 7$?**
   - **Answer:** At $N = 7$, $f = \lfloor (7-1)/3 \rfloor = 2$. With **2 faulty backups**, there are still 5 honest nodes (Primary + 4 honest backups $\to$ $2f = 4$ valid `PREPARE`s and $2f+1 = 5$ valid `COMMIT`s), so PBFT **still succeeds**! With **3 faulty backups**, honest backups only receive 3 valid `PREPARE`s ($< 2f = 4$), so consensus **stalls** (safety isn't broken, or if they collude with a bad primary, safety breaks) because $3 > f$.

6. **Q: How were timing and messages counted in your experiments — simulated or real time, sent or delivered?**
   - **Answer:** **Real wall-clock time** (`time.perf_counter()` in milliseconds) from client `REQUEST` transmission to receiving the $(f+1)$-th matching `REPLY`, because `rebvar-ebra/PBFT` runs real OS threads, TCP sockets, and Ed25519 signatures. Over reliable local TCP loopback (`127.0.0.1`), zero packets are dropped, so **sent equals settled delivered** (`32`, `140`, `104` total wire messages); we also recorded the simulator's built-in inter-replica delivered counter at the exact moment of client decision (`26.6`, `84.0`, `88.0`).

7. **Q: What would happen if `Node 0` (the Primary) was the faulty node instead of Backup `Node 6`?**
   - **Answer:** Faulty primaries and view changes were excluded by Assignment 11, so we kept `Node 0` honest. Theoretically in PBFT, if the Primary is silent or sends bad digests, backups' request timers expire and they broadcast `VIEW-CHANGE` for `view = 1`, rotating leadership to `Node 1 = 1 mod N` once $2f$ view-change proofs are collected.

8. **Q: Why wouldn't you run *every* V2X message in `v2x-emergency-corridor` through PBFT?**
   - **Answer:** Two reasons directly from our measurements: (1) **$O(N^2)$ message explosion** — high-frequency `traffic_telemetry` would flood wireless/edge RSU channels; and (2) **Latency** — immediate single-sector `sudden_braking` alerts target `< 10 ms` on the local RSU fast loop, whereas multi-phase PBFT takes `16–36 ms` even on localhost plus WAN RTTs. So PBFT should only govern **low-frequency, safety-critical cross-sector corridor state changes** across a small $N = 4$ RSU consortium.
