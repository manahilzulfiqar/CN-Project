#!/usr/bin/env python3
import argparse
import socket
import struct
import time
from dns_wire import build_query, parse_response

ROOT_IP = "10.10.3.11"

def send_udp(server_ip: str, packet: bytes, timeout: float = 1.0, retries: int = 2) -> tuple[bytes, float, str]:
    for attempt in range(retries + 1):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        t0 = time.perf_counter()
        try:
            sock.sendto(packet, (server_ip, 53))
            resp, _ = sock.recvfrom(4096)
            rtt_ms = (time.perf_counter() - t0) * 1000.0
            return resp, rtt_ms, "UDP"
        except socket.timeout:
            if attempt == retries:
                raise TimeoutError(f"UDP timeout querying {server_ip} after {retries + 1} attempts")
        finally:
            sock.close()

def send_tcp(server_ip: str, packet: bytes, timeout: float = 2.0) -> tuple[bytes, float, str]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    t0 = time.perf_counter()
    try:
        sock.connect((server_ip, 53))
        sock.sendall(struct.pack("!H", len(packet)) + packet)
        raw_len = b""
        while len(raw_len) < 2:
            chunk = sock.recv(2 - len(raw_len))
            if not chunk:
                raise ConnectionError("TCP connection closed early")
            raw_len += chunk
        msg_len = struct.unpack("!H", raw_len)[0]
        data = b""
        while len(data) < msg_len:
            chunk = sock.recv(msg_len - len(data))
            if not chunk:
                raise ConnectionError("Incomplete TCP DNS payload")
            data += chunk
        rtt_ms = (time.perf_counter() - t0) * 1000.0
        return data, rtt_ms, "TCP"
    finally:
        sock.close()

def iterative_resolve(domain: str, qtype: str = "A", root_ip: str = ROOT_IP, depth: int = 0) -> dict:
    current_name = domain.strip(".")
    server_ip = root_ip
    steps = []
    total_queries = 0
    tcp_fallbacks = 0
    t_start = time.perf_counter()

    while True:
        _, pkt = build_query(current_name, qtype=qtype, rd=False, use_edns=True)
        raw_resp, rtt_ms, proto = send_udp(server_ip, pkt)
        total_queries += 1
        parsed = parse_response(raw_resp)

        if parsed["tc"] == 1:
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": "UDP (TC=1)", "rtt_ms": rtt_ms, "note": "Truncated! Retrying over TCP..."
            })
            raw_resp, rtt_ms, proto = send_tcp(server_ip, pkt)
            total_queries += 1
            tcp_fallbacks += 1
            parsed = parse_response(raw_resp)

        if parsed["rcode"] != 0:
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": proto, "rtt_ms": rtt_ms, "note": f"RCODE={parsed['rcode_str']}"
            })
            break

        matching_ans = [r for r in parsed["answers"] if r["type"] == qtype.upper()]
        if matching_ans:
            vals = ", ".join(f"{r['data']} (TTL={r['ttl']})" for r in matching_ans)
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": proto, "rtt_ms": rtt_ms, "note": f"ANSWER: {vals}"
            })
            return {
                "rcode": parsed["rcode_str"],
                "answers": [r["data"] for r in matching_ans],
                "steps": steps,
                "queries": total_queries,
                "tcp_fallbacks": tcp_fallbacks,
                "total_ms": (time.perf_counter() - t_start) * 1000.0,
            }

        cnames = [r for r in parsed["answers"] if r["type"] == "CNAME"]
        if cnames:
            target = cnames[0]["data"]
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": proto, "rtt_ms": rtt_ms, "note": f"CNAME -> {target} (restarting from root)"
            })
            current_name = target
            server_ip = root_ip
            continue

        ns_records = [r for r in parsed["authorities"] if r["type"] == "NS"]
        if not ns_records:
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": proto, "rtt_ms": rtt_ms, "note": "NODATA (SOA returned)"
            })
            break

        glue_map = {r["name"].lower(): r["data"] for r in parsed["additionals"] if r["type"] == "A"}
        next_ip = None
        chosen_ns = ns_records[0]["data"]
        for ns in ns_records:
            if ns["data"].lower() in glue_map:
                chosen_ns = ns["data"]
                next_ip = glue_map[ns["data"].lower()]
                break

        if next_ip:
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": proto, "rtt_ms": rtt_ms, "note": f"REFERRAL -> {chosen_ns} (glue {next_ip})"
            })
            server_ip = next_ip
        else:
            steps.append({
                "server": server_ip, "qname": current_name, "qtype": qtype,
                "proto": proto, "rtt_ms": rtt_ms, "note": f"GLUELESS REFERRAL -> {chosen_ns} (resolving NS...)"
            })
            sub = iterative_resolve(chosen_ns, qtype="A", root_ip=root_ip, depth=depth + 1)
            total_queries += sub["queries"]
            tcp_fallbacks += sub["tcp_fallbacks"]
            for s in sub["steps"]:
                s["note"] = f"[sub-lookup] {s['note']}"
                steps.append(s)
            if not sub["answers"]:
                break
            server_ip = sub["answers"][0]

    return {
        "rcode": parsed["rcode_str"],
        "answers": [],
        "steps": steps,
        "queries": total_queries,
        "tcp_fallbacks": tcp_fallbacks,
        "total_ms": (time.perf_counter() - t_start) * 1000.0,
    }

def main():
    parser = argparse.ArgumentParser(description="From-scratch iterative DNS resolver")
    parser.add_argument("domain", help="Domain name to resolve (e.g., www.popular.lab)")
    parser.add_argument("--type", default="A", help="Record type: A, TXT, NS, SOA (default: A)")
    args = parser.parse_args()

    res = iterative_resolve(args.domain, qtype=args.type)
    print(f"\n=== Iterative Resolution Trace: {args.domain} ({args.type.upper()}) ===")
    for i, s in enumerate(res["steps"], 1):
        print(f"Step {i}: @{s['server']:<11} [{s['proto']:<10}] {s['rtt_ms']:6.2f} ms | {s['note']}")
    print("-" * 72)
    print(f"Status: {res['rcode']} | Answers: {res['answers'] or 'None'}")
    print(f"Total Queries: {res['queries']} | TCP Fallbacks: {res['tcp_fallbacks']} | Total Time: {res['total_ms']:.2f} ms\n")

if __name__ == "__main__":
    main()
