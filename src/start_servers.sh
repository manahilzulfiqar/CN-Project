#!/usr/bin/env bash
set -e
BASE="$(cd "$(dirname "$0")" && pwd)"

echo "[*] Stopping any existing lab NSD/Unbound instances..."
pkill -f "nsd -c $BASE/configs" 2>/dev/null || true
pkill -f "unbound -c $BASE/configs" 2>/dev/null || true
sleep 0.5

echo "[*] Starting 4 authoritative NSD servers in Subnet C..."
ip netns exec ns_root nsd -c "$BASE/configs/nsd_root.conf"
ip netns exec ns_tld  nsd -c "$BASE/configs/nsd_tld.conf"
ip netns exec ns_auth1 nsd -c "$BASE/configs/nsd_ns1.conf"
ip netns exec ns_auth2 nsd -c "$BASE/configs/nsd_ns2.conf"

echo "[*] Starting Unbound (Do53/DoT/DoH) in Subnet B..."
ip netns exec unbound unbound -c "/etc/unbound/lab/unbound.conf"

echo "[+] All DNS servers started successfully!"
