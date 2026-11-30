#!/usr/bin/env python3
import argparse
import csv
import socket
import ssl
import struct
import time
import httpx
from dns_wire import build_query, parse_response

UNBOUND_IP = "10.10.2.53"
CA_CERT = "/etc/unbound/unbound.crt"


def bench_do53(domains: list[str], conn_mode: str) -> list[dict]:
    rows = []
    sock = None
    if conn_mode == "reused":
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.0)

    for domain in domains:
        _, pkt = build_query(domain, qtype="A", rd=True, use_edns=True)
        if conn_mode == "new":
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(2.0)
        t0 = time.perf_counter()
        try:
            sock.sendto(pkt, (UNBOUND_IP, 53))
            resp, _ = sock.recvfrom(4096)
            q_ms = (time.perf_counter() - t0) * 1000.0
            parsed = parse_response(resp)
            rows.append({
                "protocol": "Do53", "conn_mode": conn_mode, "domain": domain,
                "tcp_ms": 0.0, "tls_ms": 0.0, "query_ms": q_ms, "total_ms": q_ms,
                "tx_bytes": len(pkt), "rx_bytes": len(resp), "rcode": parsed["rcode_str"], "ok": 1
            })
        except Exception:
            q_ms = (time.perf_counter() - t0) * 1000.0
            rows.append({
                "protocol": "Do53", "conn_mode": conn_mode, "domain": domain,
                "tcp_ms": 0.0, "tls_ms": 0.0, "query_ms": q_ms, "total_ms": q_ms,
                "tx_bytes": len(pkt), "rx_bytes": 0, "rcode": "TIMEOUT", "ok": 0
            })
        finally:
            if conn_mode == "new" and sock:
                sock.close()

    if conn_mode == "reused" and sock:
        sock.close()
    return rows


def _open_dot_socket(ctx: ssl.SSLContext) -> tuple[ssl.SSLSocket, float, float]:
    t0 = time.perf_counter()
    raw_sock = socket.create_connection((UNBOUND_IP, 853), timeout=3.0)
    tcp_ms = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    tls_sock = ctx.wrap_socket(raw_sock, server_hostname="resolver.lab")
    tls_ms = (time.perf_counter() - t1) * 1000.0
    return tls_sock, tcp_ms, tls_ms


def bench_dot(domains: list[str], conn_mode: str) -> list[dict]:
    rows = []
    ctx = ssl.create_default_context(cafile=CA_CERT)
    tls_sock = None

    for idx, domain in enumerate(domains):
        _, pkt = build_query(domain, qtype="A", rd=True, use_edns=True)
        framed = struct.pack("!H", len(pkt)) + pkt
        tcp_ms, tls_ms = 0.0, 0.0

        try:
            if conn_mode == "new" or tls_sock is None:
                tls_sock, tcp_ms, tls_ms = _open_dot_socket(ctx)

            t2 = time.perf_counter()
            tls_sock.sendall(framed)
            raw_len = b""
            while len(raw_len) < 2:
                chunk = tls_sock.recv(2 - len(raw_len))
                if not chunk:
                    raise ConnectionError("DoT closed")
                raw_len += chunk
            msg_len = struct.unpack("!H", raw_len)[0]
            resp = b""
            while len(resp) < msg_len:
                chunk = tls_sock.recv(msg_len - len(resp))
                if not chunk:
                    raise ConnectionError("DoT incomplete")
                resp += chunk
            q_ms = (time.perf_counter() - t2) * 1000.0
            parsed = parse_response(resp)
            rows.append({
                "protocol": "DoT", "conn_mode": conn_mode, "domain": domain,
                "tcp_ms": tcp_ms, "tls_ms": tls_ms, "query_ms": q_ms,
                "total_ms": tcp_ms + tls_ms + q_ms,
                "tx_bytes": len(framed), "rx_bytes": len(resp) + 2, "rcode": parsed["rcode_str"], "ok": 1
            })
        except Exception:
            rows.append({
                "protocol": "DoT", "conn_mode": conn_mode, "domain": domain,
                "tcp_ms": tcp_ms, "tls_ms": tls_ms, "query_ms": 0.0,
                "total_ms": tcp_ms + tls_ms,
                "tx_bytes": len(framed), "rx_bytes": 0, "rcode": "ERROR", "ok": 0
            })
            if tls_sock:
                try:
                    tls_sock.close()
                except Exception:
                    pass
                tls_sock = None
        finally:
            if conn_mode == "new" and tls_sock:
                tls_sock.close()
                tls_sock = None

    if tls_sock:
        tls_sock.close()
    return rows


def bench_doh(domains: list[str], conn_mode: str) -> list[dict]:
    rows = []
    url = f"https://{UNBOUND_IP}/dns-query"
    headers = {"Content-Type": "application/dns-message", "Accept": "application/dns-message"}
    client = None
    if conn_mode == "reused":
        client = httpx.Client(http2=True, verify=CA_CERT, timeout=3.0)

    for domain in domains:
        _, pkt = build_query(domain, qtype="A", rd=True, use_edns=True)
        if conn_mode == "new":
            client = httpx.Client(http2=True, verify=CA_CERT, timeout=3.0)
        t0 = time.perf_counter()
        try:
            r = client.post(url, content=pkt, headers=headers)
            total_ms = (time.perf_counter() - t0) * 1000.0
            parsed = parse_response(r.content)
            rows.append({
                "protocol": "DoH", "conn_mode": conn_mode, "domain": domain,
                "tcp_ms": 0.0, "tls_ms": 0.0, "query_ms": total_ms, "total_ms": total_ms,
                "tx_bytes": len(pkt), "rx_bytes": len(r.content), "rcode": parsed["rcode_str"], "ok": 1
            })
        except Exception:
            total_ms = (time.perf_counter() - t0) * 1000.0
            rows.append({
                "protocol": "DoH", "conn_mode": conn_mode, "domain": domain,
                "tcp_ms": 0.0, "tls_ms": 0.0, "query_ms": total_ms, "total_ms": total_ms,
                "tx_bytes": len(pkt), "rx_bytes": 0, "rcode": "ERROR", "ok": 0
            })
        finally:
            if conn_mode == "new" and client:
                client.close()

    if conn_mode == "reused" and client:
        client.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description="Benchmark Do53, DoT, and DoH against Unbound")
    parser.add_argument("--workload", default="/home/manahil/cn-project-p17/src/workload_200.txt")
    parser.add_argument("--protocol", choices=["Do53", "DoT", "DoH", "ALL"], default="ALL")
    parser.add_argument("--mode", choices=["new", "reused", "BOTH"], default="BOTH")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of queries (0 = all)")
    parser.add_argument("--out", required=True, help="Output CSV path")
    args = parser.parse_args()

    domains = [line.strip() for line in open(args.workload) if line.strip()]
    if args.limit > 0:
        domains = domains[: args.limit]

    protos = ["Do53", "DoT", "DoH"] if args.protocol == "ALL" else [args.protocol]
    modes = ["new", "reused"] if args.mode == "BOTH" else [args.mode]

    all_rows = []
    for p in protos:
        for m in modes:
            if p == "Do53":
                res = bench_do53(domains, m)
            elif p == "DoT":
                res = bench_dot(domains, m)
            else:
                res = bench_doh(domains, m)
            ok_cnt = sum(r["ok"] for r in res)
            avg_ms = sum(r["total_ms"] for r in res) / max(len(res), 1)
            print(f"[{p:<4} | {m:<6}] {ok_cnt}/{len(res)} ok | mean={avg_ms:.2f} ms")
            all_rows.extend(res)

    fieldnames = ["protocol", "conn_mode", "domain", "tcp_ms", "tls_ms", "query_ms", "total_ms", "tx_bytes", "rx_bytes", "rcode", "ok"]
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"[+] Saved {len(all_rows)} rows to {args.out}")


if __name__ == "__main__":
    main()
