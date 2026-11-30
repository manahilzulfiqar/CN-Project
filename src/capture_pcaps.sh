#!/usr/bin/env bash
set -e
PCAP_DIR="/home/manahil/cn-project-p17/pcaps"
SRC_DIR="/home/manahil/cn-project-p17/src"

capture_case() {
    local name=$1
    shift
    echo "[*] Capturing $name.pcapng..."
    ip netns exec client tcpdump -i veth-client -w "$PCAP_DIR/$name.pcapng" >/dev/null 2>&1 &
    local PID=$!
    sleep 0.5
    "$@" >/dev/null
    sleep 0.5
    kill -INT "$PID" 2>/dev/null || true
    wait "$PID" 2>/dev/null || true
}

capture_case "01_udp_iterative_glue" ip netns exec client python3 "$SRC_DIR/resolver.py" www.popular.lab
capture_case "02_tcp_fallback_tc1"   ip netns exec client python3 "$SRC_DIR/resolver.py" huge.big.lab --type TXT
capture_case "03_dot_session_853"    ip netns exec client python3 "$SRC_DIR/dnsbench.py" --protocol DoT --mode new --limit 2 --out /tmp/dot_cap.csv
capture_case "04_doh_session_443"    ip netns exec client python3 "$SRC_DIR/dnsbench.py" --protocol DoH --mode new --limit 2 --out /tmp/doh_cap.csv

chmod 644 "$PCAP_DIR"/*.pcapng
echo "[+] Saved all 4 .pcapng files in $PCAP_DIR"
