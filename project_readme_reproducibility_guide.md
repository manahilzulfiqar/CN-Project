# Project 17: DNS Resolution Analyzer (Iterative Wire Mechanics & Do53/DoT/DoH Trade-offs)

**Course:** CS3001 Computer Networks  
**Group Members:**
* **Laiba Ashfaq Adamji** (`24K-0840`)
* **Manahil Zulfiqar** (`24K-0675`)

---

## 1. Overview

This repository contains a reproducible, isolated Linux network testbed and custom Python DNS protocol suite built to evaluate:
1. **Iterative DNS Wire Mechanics (`src/dns_wire.py` & `src/resolver.py`):** A raw-packet RFC 1035 / RFC 6891 DNS encoder, parser (with recursive `0xC0` label decompression and cycle detection), and iterative resolver supporting glue records, glueless NS sub-lookups, CNAME chasing, `NXDOMAIN` handling, and automatic `TC=1` truncation fallback over TCP/53.
2. **Encrypted DNS Transport Benchmarking (`src/dnsbench.py`):** Quantitative comparison of plaintext **Do53** (UDP/53), **DoT** (DNS over TLS, TCP/853, RFC 7858), and **DoH** (DNS over HTTPS, HTTP/2 over TCP/443, RFC 8484) across `new` (cold connection) vs. `reused` (persistent session) modes under controlled RTT delays (20 ms, 100 ms, 200 ms) and packet loss (0%, 2%, 5%) injected via `tc netem`.

---

## 2. Repository Structure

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
    ├── exp_c_loss.csv                             # Raw latency & reliability under 0%/2%/5% packet loss
    ├── summary_exp_a.csv                          # Aggregated mean ± SD for Experiment A
    ├── summary_exp_b.csv                          # Aggregated mean, SD, p95 & wire bytes for Experiment B
    ├── summary_exp_c.csv                          # Aggregated success %, mean, SD & p95 for Experiment C
    ├── fig_exp_a.png                              # Plot: Iterative resolution time vs. RTT
    ├── fig_exp_b.png                              # Plot: Cold vs. reused encrypted transport overhead
    └── fig_exp_c.png                              # Plot: Latency & reliability under packet loss
```

---

## 3. Prerequisites & Environment Setup

Tested on **Ubuntu 24.04 LTS** with root (`sudo`) privileges for network namespaces and `tc netem`:

```bash
sudo apt update
sudo apt install -y iproute2 iputils-ping dnsutils tcpdump wireshark \
  nsd unbound openssl python3 python3-pip python3-pandas \
  python3-matplotlib python3-numpy python3-httpx python3-dnspython
```

---

## 4. Reproducibility & Execution Steps

### Step 1: Verify Virtual Topology & DNS Daemons
Ensure the 8 network namespaces (`client`, `r1`, `r2`, `unbound`, `ns_root`, `ns_tld`, `ns_auth1`, `ns_auth2`), NSD authoritative zones, and Unbound Do53/DoT/DoH listeners are active:
```bash
ip netns list
sudo ip netns exec client dig @10.10.2.53 www.popular.lab +short
```

### Step 2: Run Custom Iterative Resolver Proof-of-Concept (`resolver.py`)
Demonstrate iterative resolution from Root (`10.10.3.11`) without recursion (`RD=0`):
```bash
# 1. Standard glued delegation (3 hops)
sudo ip netns exec client python3 src/resolver.py www.popular.lab

# 2. Glueless referral requiring out-of-bailiwick NS sub-lookup
sudo ip netns exec client python3 src/resolver.py www.longtail.lab

# 3. Cross-zone CNAME alias chasing
sudo ip netns exec client python3 src/resolver.py cname1.cdn.lab

# 4. Non-existent domain (NXDOMAIN)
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

## 5. Key Experimental Takeaways

1. **Iterative Latency Scales Linearly with Hop Count & RTT:** Uncached iterative lookups require 3 sequential round trips (`Root -> .lab -> Auth`), yielding ~65.7 ms at 20 ms RTT, ~305.0 ms at 100 ms RTT, and ~605.0 ms at 200 ms RTT.
2. **Connection Reuse Eliminates Encryption Overhead:** On cold (`new`) connections at 200 ms RTT, multi-RTT TCP/TLS handshakes slow DoH to 621.79 ms and DoT to 1,059.01 ms versus 201.92 ms for Do53. Reusing persistent connections amortizes handshake setup, bringing DoT (206.47 ms) and DoH (208.70 ms) within ~3% of plaintext Do53.
3. **Encrypted TCP Transports Outperform UDP Under Packet Loss:** At 5% packet loss (20 ms base RTT), connectionless Do53 drops to 95.0% query completion with 717.72 ms p95 tail latency, whereas DoT and DoH maintain 100.0% reliability via TCP retransmission.

---

## 6. AI-Use Disclosure

AI assistance (Google Gemini) was utilized during development for troubleshooting Linux network namespace routing rules, debugging NSD/Unbound configuration syntax, structuring `matplotlib` plotting scripts, and formatting documentation/report layouts. All core wire-level DNS framing (`dns_wire.py`, `resolver.py`), benchmarking execution, Wireshark packet captures, and experimental validation were executed and verified directly by the group members.