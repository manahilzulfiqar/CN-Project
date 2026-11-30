<div align="center">

# 🌐 DNS Resolution Analyzer
### Iterative Wire-Level Mechanics & Encrypted Transport Trade-offs (Do53, DoT, and DoH)

[![Course](https://img.shields.io/badge/Course-CS3001%20Computer%20Networks-1b365d?style=for-the-badge)](https://github.com)
[![Platform](https://img.shields.io/badge/Platform-Ubuntu%2024.04%20LTS%20%7C%20Linux%20netns-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://ubuntu.com)
[![Python](https://img.shields.io/badge/Python-3.12%20%7C%20Raw%20Sockets-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Protocols](https://img.shields.io/badge/Protocols-Do53%20%7C%20DoT%20%7C%20DoH-2e7d32?style=for-the-badge)](https://datatracker.ietf.org/doc/html/rfc8484)

**Authors:** **Laiba Ashfaq Adamji** (`24K-0840`) & **Manahil Zulfiqar** (`24K-0675`)  
**Institution:** National University of Computer and Emerging Sciences (FAST-NUCES)

</div>

---

## 📖 1. Overview

This repository houses a self-contained, reproducible Linux virtual network testbed and custom Python DNS protocol suite built to empirically analyze both hierarchical DNS delegation and encrypted transport trade-offs:

* **⚙️ Custom Iterative DNS Engine (`src/dns_wire.py` & `src/resolver.py`):** A raw-packet **RFC 1035** and **RFC 6891 (EDNS0)** binary encoder, parser (featuring recursive `0xC0` label decompression with cycle detection), and iterative state machine written from scratch without stub-resolver libraries. Supports in-bailiwick glue records, out-of-bailiwick glueless NS sub-lookups, CNAME alias chasing, `NXDOMAIN` handling, and automatic `TC=1` truncation fallback over TCP port 53.
* **📊 Encrypted Transport Benchmarking Suite (`src/dnsbench.py`):** Quantitative evaluation comparing plaintext **Do53** (UDP/53), **DoT** (DNS over TLS, TCP/853, RFC 7858), and **DoH** (DNS over HTTPS, HTTP/2 over TCP/443, RFC 8484) across `new` (cold handshake per query) vs. `reused` (persistent connection/stream) modes under controlled WAN latency (`20 ms`, `100 ms`, `200 ms` RTT) and packet loss (`0%`, `2%`, `5%`) injected via `tc netem`.

---

## 🏗️ 2. Virtual Testbed Topology

All experiments execute inside an isolated **8-namespace Linux network topology** (`netns`) routed across three IPv4 subnets (`10.10.1.0/24`, `10.10.2.0/24`, `10.10.3.0/24`) via a `10.10.0.0/30` transit link where `tc netem` applies symmetric delay and packet loss:

```text
[client: 10.10.1.10] ──► [R1: 10.10.0.1] ══(tc netem RTT/Loss)══ [R2: 10.10.0.2]
                                                                       │
                        ┌──────────────────────────────────────────────┴──────────────────────────────────────────────┐
                        ▼                                                                                             ▼
       [unbound: 10.10.2.53 (Do53/DoT/DoH)]                                                    [Bridge br-c: 10.10.3.0/24 (NSD)]
                                                                                                ├── ns_root  (10.10.3.11) -> "."
                                                                                                ├── ns_tld   (10.10.3.12) -> ".lab"
                                                                                                ├── ns_auth1 (10.10.3.21) -> popular, cdn, big
                                                                                                └── ns_auth2 (10.10.3.22) -> hosting, longtail
```

> Full addressing tables, port bindings, and packet sequence diagrams are documented in [`ARCHITECTURE.md`](./ARCHITECTURE.md).

---

## 📂 3. Repository Structure

```text
cn-project-p17/
├── ARCHITECTURE.md                                # Topology diagram, IPv4 addressing plan, ports & flows
├── README.md                                      # Setup, reproducibility instructions & AI-use disclosure
├── Technical_Report.pdf                           # Final technical report with methodology, tables & plots
├── CS3001_P17_Proposal_24K-0840_24K-0675.pdf      # Approved project proposal
├── src/
│   ├── dns_wire.py                                # Raw binary DNS packet builder/parser (struct + EDNS0 + 0xC0)
│   ├── resolver.py                                # Custom iterative resolver (Glue, Glueless, CNAME, TC=1 TCP)
│   ├── dnsbench.py                                # Benchmarking suite for Do53, DoT (:853), and DoH (:443)
│   ├── workload_200.txt                           # Stratified 200-domain workload (popular, longtail, CNAME, NX)
│   ├── capture_pcaps.sh                           # Automated tcpdump packet capture script
│   ├── run_experiments.py                         # Automated tc netem experiment runner (3 runs per condition)
│   └── plot_results.py                            # Generates summary CSVs and matplotlib figures
├── pcaps/
│   ├── 01_udp_iterative_glue.pcapng               # Trace: RD=0 referral + Additional glue A record
│   ├── 02_tcp_fallback_tc1.pcapng                 # Trace: Truncated UDP reply (TC=1) -> TCP/53 fallback
│   ├── 03_dot_session_853.pcapng                  # Trace: TLS 1.3 encrypted DoT session on port 853
│   ├── 04_doh_session_443.pcapng                  # Trace: TLS 1.3 encrypted DoH HTTP/2 session on port 443
│   ├── 01_udp_glue.png                            # Annotated Wireshark capture: UDP glue referral
│   ├── 02_tcp_fallback.png                        # Annotated Wireshark capture: TC=1 & TCP retry
│   ├── 03_dot_handshake.png                       # Annotated Wireshark capture: DoT port 853
│   └── 04_doh_session.png                         # Annotated Wireshark capture: DoH port 443
└── results/
    ├── exp_a_iterative.csv                        # Raw iterative latency measurements (RTT 20/100/200 ms)
    ├── exp_b_transports.csv                       # Raw Do53/DoT/DoH latency (new vs reused)
    ├── exp_c_loss.csv                           # Raw latency & reliability under 0%/2%/5% packet loss
    ├── summary_exp_a.csv                          # Aggregated mean ± SD for Experiment A
    ├── summary_exp_b.csv                          # Aggregated mean, SD, p95 & wire bytes for Experiment B
    ├── summary_exp_c.csv                          # Aggregated success %, mean, SD & p95 for Experiment C
    ├── fig_exp_a.png                              # Plot: Iterative resolution time vs. RTT
    ├── fig_exp_b.png                              # Plot: Cold vs. reused encrypted transport overhead
    └── fig_exp_c.png                              # Plot: Latency & reliability under packet loss
```

---

## 🛠️ 4. Prerequisites & Environment Setup

Tested on **Ubuntu 24.04 LTS** with `sudo` privileges for Linux network namespaces and `tc netem`:

```bash
sudo apt update && sudo apt install -y \
  iproute2 iputils-ping dnsutils tcpdump wireshark \
  nsd unbound openssl python3 python3-pip \
  python3-pandas python3-matplotlib python3-numpy \
  python3-httpx python3-h2 python3-dnspython
```

---

## 🚀 5. Reproducibility & Execution Guide

### Step 1: Verify Virtual Topology & DNS Daemons
Confirm that all 8 network namespaces and DNS listeners (`Do53`, `DoT`, `DoH`) are active:
```bash
ip netns list
sudo ip netns exec client dig @10.10.2.53 www.popular.lab +short
```

### Step 2: Run Custom Iterative Resolver Proof-of-Concept (`src/resolver.py`)
Demonstrate iterative resolution starting from Root (`10.10.3.11`) with `RD=0`:
```bash
# 1. Standard in-bailiwick glued delegation (3 hops)
sudo ip netns exec client python3 src/resolver.py www.popular.lab

# 2. Out-of-bailiwick glueless referral (triggers recursive NS sub-lookup)
sudo ip netns exec client python3 src/resolver.py www.longtail.lab

# 3. Cross-zone CNAME alias chasing
sudo ip netns exec client python3 src/resolver.py cname1.cdn.lab

# 4. Non-existent domain (NXDOMAIN / RCODE=3)
sudo ip netns exec client python3 src/resolver.py missing1.popular.lab

# 5. Truncated UDP response (TC=1) triggering automatic TCP/53 fallback
sed -i 's/1232/512/g' src/dns_wire.py
sudo ip netns exec client python3 src/resolver.py huge.big.lab --type TXT
sed -i 's/512/1232/g' src/dns_wire.py
```

### Step 3: Run Transport Benchmark & Full Automated Experiments
```bash
# Quick single-run transport comparison (Do53 vs DoT vs DoH)
sudo ip netns exec client python3 src/dnsbench.py --limit 20 --out /tmp/quick_bench.csv

# Full 3-run automated evaluation across RTTs (20/100/200 ms) & loss (0%/2%/5%)
sudo ip netns exec client python3 src/run_experiments.py

# Regenerate summary tables and matplotlib figures in results/
python3 src/plot_results.py
```

### Step 4: Capture Packet Traces (`pcaps/`)
```bash
sudo bash src/capture_pcaps.sh
```

---

## 📈 6. Key Experimental Findings

| Experiment | Metric / Condition | Key Quantitative Result | Architectural Takeaway |
| :--- | :--- | :--- | :--- |
| **Exp A: Iterative RTT** | `20 ms` $\rightarrow$ `200 ms` RTT | `65.72 ms` $\rightarrow$ `605.02 ms` | Uncached resolution scales linearly ($T \approx 3 \times \text{RTT}$ across Root $\rightarrow$ TLD $\rightarrow$ Auth). |
| **Exp B: Cold (`new`)** | `200 ms` RTT (`Do53` / `DoH` / `DoT`) | `201.92 ms` / `621.79 ms` / `1059.01 ms` | Per-query TCP + TLS 1.3 handshakes incur a $3\times$–$5\times$ latency penalty. |
| **Exp B: Persistent (`reused`)** | `200 ms` RTT (`Do53` / `DoH` / `DoT`) | `201.94 ms` / `208.70 ms` / `206.47 ms` | Session reuse amortizes handshake setup, matching plaintext Do53 within ~`2–3%`. |
| **Exp C: Packet Loss** | `5%` Loss at `20 ms` base RTT | Do53: `95.0%` ok (`717.72 ms` p95)<br>DoT/DoH: `100.0%` ok | TCP fast retransmission preserves 100% reliability where UDP datagrams time out. |

---

## 🤖 7. AI-Use Disclosure

AI assistance (Google Gemini) was utilized during development for troubleshooting Linux network namespace routing rules, debugging NSD/Unbound configuration syntax, structuring `matplotlib` plotting scripts, and formatting documentation/report layouts. All core wire-level DNS framing (`dns_wire.py`, `resolver.py`), benchmarking execution, Wireshark packet captures, and experimental validation were executed and verified directly by the group members.