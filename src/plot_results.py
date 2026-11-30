#!/usr/bin/env python3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RESULTS_DIR = "/home/manahil/cn-project-p17/results"
plt.rcParams.update({"figure.dpi": 150, "font.size": 10})

df_a = pd.read_csv(f"{RESULTS_DIR}/exp_a_iterative.csv")
run_a = df_a.groupby(["rtt_ms", "category", "run"])["total_ms"].mean().reset_index()
sum_a = run_a.groupby(["rtt_ms", "category"])["total_ms"].agg(["mean", "std"]).reset_index()
print("\n--- EXPERIMENT A: Iterative Resolution Latency (ms) ---")
print(sum_a.to_string(index=False))
sum_a.to_csv(f"{RESULTS_DIR}/summary_exp_a.csv", index=False)

fig, ax = plt.subplots(figsize=(7, 4.2))
for cat, label in [("popular", "Popular (3 queries, Glue)"), ("glueless", "Longtail (6 queries, Glueless)"), ("cname", "CNAME Chain (6 queries)")]:
    sub = sum_a[sum_a["category"] == cat]
    ax.errorbar(sub["rtt_ms"], sub["mean"], yerr=sub["std"], marker="o", capsize=4, linewidth=2, label=label)
ax.set_title("Experiment A: Iterative Resolution Time vs. Network RTT")
ax.set_xlabel("Added Round-Trip Time (ms)")
ax.set_ylabel("Mean Resolution Time (ms ± SD)")
ax.grid(True, linestyle="--", alpha=0.5)
ax.legend()
plt.tight_layout()
plt.savefig(f"{RESULTS_DIR}/fig_exp_a.png")
plt.close()

df_b = pd.read_csv(f"{RESULTS_DIR}/exp_b_transports.csv")
ok_b = df_b[df_b["ok"] == 1]
run_b = ok_b.groupby(["rtt_ms", "protocol", "conn_mode", "run"]).agg(
    mean_ms=("total_ms", "mean"),
    p95_ms=("total_ms", lambda x: np.percentile(x, 95)),
    tx_bytes=("tx_bytes", "mean"),
).reset_index()
sum_b = run_b.groupby(["rtt_ms", "protocol", "conn_mode"]).agg(
    mean_ms=("mean_ms", "mean"),
    sd_ms=("mean_ms", "std"),
    p95_ms=("p95_ms", "mean"),
    avg_wire_bytes=("tx_bytes", "mean"),
).reset_index()
print("\n--- EXPERIMENT B: Do53 vs DoT vs DoH Latency (ms) ---")
print(sum_b.to_string(index=False))
sum_b.to_csv(f"{RESULTS_DIR}/summary_exp_b.csv", index=False)

fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
for idx, mode in enumerate(["new", "reused"]):
    ax = axes[idx]
    for proto in ["Do53", "DoT", "DoH"]:
        sub = sum_b[(sum_b["conn_mode"] == mode) & (sum_b["protocol"] == proto)]
        ax.errorbar(sub["rtt_ms"], sub["mean_ms"], yerr=sub["sd_ms"], marker="s", capsize=4, linewidth=2, label=proto)
    ax.set_title(f"Connection Mode: {mode.upper()}")
    ax.set_xlabel("Added RTT (ms)")
    if idx == 0:
        ax.set_ylabel("Mean Query Latency (ms ± SD)")
    ax.grid(True, linestyle="--", alpha=0.5)
    ax.legend()
plt.suptitle("Experiment B: Encrypted DNS Transport Overhead vs. RTT")
plt.tight_layout()
plt.savefig(f"{RESULTS_DIR}/fig_exp_b.png")
plt.close()

df_c = pd.read_csv(f"{RESULTS_DIR}/exp_c_loss.csv")
run_c = df_c.groupby(["loss_pct", "protocol", "run"]).agg(
    success_rate=("ok", lambda x: x.mean() * 100.0),
    mean_ms=("total_ms", "mean"),
    p95_ms=("total_ms", lambda x: np.percentile(x, 95)),
).reset_index()
sum_c = run_c.groupby(["loss_pct", "protocol"]).agg(
    success_pct=("success_rate", "mean"),
    mean_ms=("mean_ms", "mean"),
    sd_ms=("mean_ms", "std"),
    p95_ms=("p95_ms", "mean"),
).reset_index()
print("\n--- EXPERIMENT C: Packet Loss Impact at 20ms RTT ---")
print(sum_c.to_string(index=False))
sum_c.to_csv(f"{RESULTS_DIR}/summary_exp_c.csv", index=False)

fig, ax = plt.subplots(figsize=(7, 4.2))
for proto in ["Do53", "DoT", "DoH"]:
    sub = sum_c[sum_c["protocol"] == proto]
    ax.errorbar(sub["loss_pct"], sub["mean_ms"], yerr=sub["sd_ms"], marker="^", capsize=4, linewidth=2, label=proto)
ax.set_title("Experiment C: Mean Latency Under Packet Loss (20 ms Base RTT)")
ax.set_xlabel("Round-Trip Packet Loss (%)")
ax.set_ylabel("Mean Latency (ms ± SD)")
ax.grid(True, linestyle="--", alpha=0.5)
ax.legend()
plt.tight_layout()
plt.savefig(f"{RESULTS_DIR}/fig_exp_c.png")
plt.close()
print("\n[+] Saved fig_exp_a.png, fig_exp_b.png, fig_exp_c.png and summary CSVs!")
