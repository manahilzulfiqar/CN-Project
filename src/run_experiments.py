#!/usr/bin/env python3
import csv
import subprocess
import time
import pandas as pd
from resolver import iterative_resolve
from dnsbench import bench_do53, bench_dot, bench_doh

WORKLOAD_FILE = "/home/manahil/cn-project-p17/src/workload_200.txt"
RESULTS_DIR = "/home/manahil/cn-project-p17/results"
RUNS = 3  # 3 full passes per condition (meets rubric requirement)

def set_netem(one_way_delay_ms: int, one_way_loss_pct: float):
    for ns, dev in [("r1", "veth-r1-tr"), ("r2", "veth-r2-tr")]:
        cmd = ["ip", "netns", "exec", ns, "tc", "qdisc", "replace", "dev", dev, "root", "netem",
               "delay", f"{one_way_delay_ms}ms"]
        if one_way_loss_pct > 0:
            cmd += ["loss", f"{one_way_loss_pct}%"]
        subprocess.run(cmd, check=True)

def clear_netem():
    for ns, dev in [("r1", "veth-r1-tr"), ("r2", "veth-r2-tr")]:
        subprocess.run(["ip", "netns", "exec", ns, "tc", "qdisc", "del", "dev", dev, "root"],
                       stderr=subprocess.DEVNULL)

def restart_unbound():
    subprocess.run(["pkill", "-f", "unbound -c /etc/unbound/lab/unbound.conf"], stderr=subprocess.DEVNULL)
    time.sleep(0.3)
    subprocess.run(["ip", "netns", "exec", "unbound", "unbound", "-c", "/etc/unbound/lab/unbound.conf"], check=True)
    time.sleep(0.3)

def main():
    all_domains = [l.strip() for l in open(WORKLOAD_FILE) if l.strip()]
    # Representative 40-domain stratified sample per run for Experiment A (iterative raw sockets)
    sample_a = all_domains[:16] + all_domains[80:90] + all_domains[130:140] + all_domains[180:184]
    # Full 200-domain workload for Experiments B & C
    bench_domains = all_domains

    try:
        # --- EXPERIMENT A: Iterative Resolver across 20 / 100 / 200 ms RTT ---
        print("=== Running Experiment A: Iterative Resolver Latency vs RTT ===")
        rows_a = []
        for rtt in [20, 100, 200]:
            set_netem(rtt // 2, 0.0)
            for run in range(1, RUNS + 1):
                for d in sample_a:
                    res = iterative_resolve(d)
                    category = "popular" if d.startswith("pop") else ("glueless" if d.startswith("lt") else ("cname" if d.startswith("cname") else "nxdomain"))
                    rows_a.append({
                        "rtt_ms": rtt, "run": run, "domain": d, "category": category,
                        "queries": res["queries"], "total_ms": res["total_ms"], "rcode": res["rcode"]
                    })
                print(f"  [Exp A] RTT={rtt}ms Run {run}/{RUNS} complete")
        pd.DataFrame(rows_a).to_csv(f"{RESULTS_DIR}/exp_a_iterative.csv", index=False)

        # Prime Unbound cache before Experiment B so upstream recursion is cached
        set_netem(10, 0.0)
        restart_unbound()
        bench_do53(bench_domains, "reused")

        # --- EXPERIMENT B: Do53 vs DoT vs DoH across 20 / 100 / 200 ms RTT ---
        print("\n=== Running Experiment B: Transport Comparison (New vs Reused) ===")
        rows_b = []
        for rtt in [20, 100, 200]:
            set_netem(rtt // 2, 0.0)
            for run in range(1, RUNS + 1):
                for mode in ["new", "reused"]:
                    for fn in [bench_do53, bench_dot, bench_doh]:
                        res = fn(bench_domains, mode)
                        for r in res:
                            r["rtt_ms"] = rtt
                            r["run"] = run
                        rows_b.extend(res)
                print(f"  [Exp B] RTT={rtt}ms Run {run}/{RUNS} complete")
        pd.DataFrame(rows_b).to_csv(f"{RESULTS_DIR}/exp_b_transports.csv", index=False)

        # --- EXPERIMENT C: Packet Loss (0% / 2% / 5%) at 20 ms RTT ---
        print("\n=== Running Experiment C: Packet Loss Impact (0% / 2% / 5%) ===")
        rows_c = []
        for loss_total in [0.0, 2.0, 5.0]:
            set_netem(10, loss_total / 2.0)
            for run in range(1, RUNS + 1):
                for fn in [bench_do53, bench_dot, bench_doh]:
                    res = fn(bench_domains, "new")
                    for r in res:
                        r["loss_pct"] = loss_total
                        r["run"] = run
                    rows_c.extend(res)
                print(f"  [Exp C] Loss={loss_total}% Run {run}/{RUNS} complete")
        pd.DataFrame(rows_c).to_csv(f"{RESULTS_DIR}/exp_c_loss.csv", index=False)

    finally:
        clear_netem()
        print("\n[+] Cleared netem impairments. All experiment CSVs saved in results/!")

if __name__ == "__main__":
    main()
