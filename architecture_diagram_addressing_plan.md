# Network Architecture & Addressing Plan — Project 17: DNS Resolution Analyzer

**Course:** CS3001 Computer Networks  
**Authors:** Laiba Ashfaq Adamji (24K-0840) & Manahil Zulfiqar (24K-0675)  

---

## 1. System Topology Diagram

To eliminate public Internet jitter while preserving authentic Layer-3 routing, multi-tier DNS delegation, and controlled WAN impairments, the testbed is constructed on Ubuntu Linux using eight isolated **Linux Network Namespaces (`netns`)**, virtual Ethernet (`veth`) pairs, static IPv4 routing, and a Layer-2 Linux bridge (`br-c`).

```text
+---------------------------------------------------------------------------------------------------+
|                                   UBUNTU HOST KERNEL (8 NETNS)                                    |
|                                                                                                   |
|   +--------------------------+                                                                    |
|   |   Namespace: client      |                                                                    |
|   |   IP: 10.10.1.10/24      |                                                                    |
|   |   GW: 10.10.1.1          |                                                                    |
|   |   Tools: resolver.py,    |                                                                    |
|   |    dnsbench.py, tcpdump  |                                                                    |
|   +------------+-------------+                                                                    |
|                | veth-client <-> veth-r1-lan (Subnet A: 10.10.1.0/24)                             |
|   +------------+-------------+                                                                    |
|   |   Namespace: r1          |                                                                    |
|   |   LAN IP: 10.10.1.1/24   |                                                                    |
|   |   WAN IP: 10.10.0.1/30   |                                                                    |
|   +------------+-------------+                                                                    |
|                | veth-r1-tr <==== [ tc netem: RTT Delay & Packet Loss ] ====> veth-r2-tr          |
|                |                       (Transit Link: 10.10.0.0/30)                               |
|   +------------+-------------+                                                                    |
|   |   Namespace: r2          |                                                                    |
|   |   WAN IP: 10.10.0.2/30   |                                                                    |
|   |   DNS IP: 10.10.2.1/24   |                                                                    |
|   |   Auth IP: 10.10.3.1/24  |                                                                    |
|   +-----+--------------+-----+                                                                    |
|         |              |                                                                          |
|         |              +----------------------------------------------------+                     |
|         | veth-r2-dns <-> veth-unbound                                      | veth-r2-auth        |
|         | (Subnet B: 10.10.2.0/24)                                          | (Subnet C:          |
|   +-----+--------------------+                                        +-----+--------------+      |
|   |   Namespace: unbound     |                                        |  Linux Bridge br-c |      |
|   |   IP: 10.10.2.53/24      |                                        |  (10.10.3.0/24)    |      |
|   |   GW: 10.10.2.1          |                                        +-+-----+-----+----+-+      |
|   |   Services:              |                                          |     |     |    |        |
|   |    - Do53 (UDP/TCP :53)  |         +--------------------------------+     |     |    |        |
|   |    - DoT  (TLS/TCP :853) |         |                +---------------------+     |    |        |
|   |    - DoH  (HTTPS   :443) |         |                |               +-----------+    |        |
|   +--------------------------+         v                v               v                v        |
|                                 +------------+   +------------+   +------------+   +------------+ |
|                                 |  ns_root   |   |   ns_tld   |   |  ns_auth1  |   |  ns_auth2  | |
|                                 | 10.10.3.11 |   | 10.10.3.12 |   | 10.10.3.21 |   | 10.10.3.22 | |
|                                 | NSD (:53)  |   | NSD (:53)  |   | NSD (:53)  |   | NSD (:53)  | |
|                                 | Zone: .    |   | Zone: .lab |   | Zones:     |   | Zones:     | |
|                                 +------------+   +------------+   | popular.lab|   | hosting.lab| |
|                                                                   | cdn.lab    |   | longtail   | |
|                                                                   | big.lab    |   |   .lab     | |
|                                                                   +------------+   +------------+ |
+---------------------------------------------------------------------------------------------------+
```

---

## 2. IPv4 Addressing Plan & Subnets

| Subnet Name | Network CIDR | Gateway | Namespace | Interface Name | Assigned IPv4 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Transit Link** | `10.10.0.0/30` | — | `r1` | `veth-r1-tr` | `10.10.0.1/30` |
| **Transit Link** | `10.10.0.0/30` | — | `r2` | `veth-r2-tr` | `10.10.0.2/30` |
| **Subnet A (Client LAN)** | `10.10.1.0/24` | `10.10.1.1` | `client` | `veth-client` | `10.10.1.10/24` |
| **Subnet A (Client LAN)** | `10.10.1.0/24` | — | `r1` | `veth-r1-lan` | `10.10.1.1/24` |
| **Subnet B (Recursive DNS)** | `10.10.2.0/24` | `10.10.2.1` | `unbound` | `veth-unbound` | `10.10.2.53/24` |
| **Subnet B (Recursive DNS)** | `10.10.2.0/24` | — | `r2` | `veth-r2-dns` | `10.10.2.1/24` |
| **Subnet C (Authoritative)** | `10.10.3.0/24` | `10.10.3.1` | `r2` | `veth-r2-auth` | `10.10.3.1/24` |
| **Subnet C (Authoritative)** | `10.10.3.0/24` | `10.10.3.1` | `ns_root` | `veth-root` | `10.10.3.11/24` |
| **Subnet C (Authoritative)** | `10.10.3.0/24` | `10.10.3.1` | `ns_tld` | `veth-tld` | `10.10.3.12/24` |
| **Subnet C (Authoritative)** | `10.10.3.0/24` | `10.10.3.1` | `ns_auth1` | `veth-auth1` | `10.10.3.21/24` |
| **Subnet C (Authoritative)** | `10.10.3.0/24` | `10.10.3.1` | `ns_auth2` | `veth-auth2` | `10.10.3.22/24` |

---

## 3. Nodes, Services & Listening Ports

| Node (`netns`) | Software / Role | Transport & Port | Protocol | Function |
| :--- | :--- | :--- | :--- | :--- |
| `client` | Python 3 (`resolver.py`, `dnsbench.py`), `tcpdump` | Ephemeral client ports | UDP/TCP/TLS/HTTPS | Generates iterative & encrypted DNS workloads; captures `.pcapng` traces |
| `r1` & `r2` | Linux Kernel IPv4 Forwarding + `tc netem` | Layer-3 Routing | IPv4 | Connects client LAN to DNS/Auth subnets; applies symmetric RTT delay & loss |
| `unbound` | Unbound 1.19 Recursive Resolver | `UDP 53`, `TCP 53` | Do53 (Plaintext) | Standard recursive caching resolver |
| `unbound` | Unbound 1.19 Recursive Resolver | `TCP 853` | DoT (RFC 7858) | DNS over TLS 1.3 using self-signed X.509 certificate |
| `unbound` | Unbound 1.19 Recursive Resolver | `TCP 443` (`/dns-query`) | DoH (RFC 8484) | DNS over HTTPS (HTTP/2 binary wire-format POST) |
| `ns_root` | NSD 4.8 Authoritative Server | `UDP 53`, `TCP 53` | DNS | Serves root zone (`.`), delegates `.lab` to `10.10.3.12` |
| `ns_tld` | NSD 4.8 Authoritative Server | `UDP 53`, `TCP 53` | DNS | Serves `.lab` TLD zone, delegates subdomains with glue/glueless NS records |
| `ns_auth1` | NSD 4.8 Authoritative Server | `UDP 53`, `TCP 53` | DNS | Authoritative for `popular.lab` (glue), `cdn.lab` (CNAMEs), `big.lab` (large TXT) |
| `ns_auth2` | NSD 4.8 Authoritative Server | `UDP 53`, `TCP 53` | DNS | Authoritative for `hosting.lab` and `longtail.lab` (glueless delegation) |

---

## 4. Communication Flows

### Flow A: Iterative Resolution (`resolver.py`, `RD=0`)
1. **Client $\rightarrow$ Root (`10.10.3.11:53`):** `client` sends an uncached query (`RD=0`) through `r1`–`r2` (`tc netem`). `ns_root` replies with an `NS` referral to `ns.lab` + glue `A` record `10.10.3.12`.
2. **Client $\rightarrow$ TLD (`10.10.3.12:53`):** `client` queries `ns_tld`. For `popular.lab`, `ns_tld` returns `ns1.popular.lab` + glue `10.10.3.21`. For `longtail.lab`, `ns_tld` returns out-of-bailiwick `ns2.hosting.lab` without glue, triggering a recursive sub-lookup from `ns_root` to resolve `ns2.hosting.lab` (`10.10.3.22`).
3. **Client $\rightarrow$ Authoritative (`10.10.3.21:53` or `10.10.3.22:53`):** Returns final `A` record, `CNAME` alias (restarting iteration from root), `NXDOMAIN`, or truncated UDP reply (`TC=1`) which triggers an automatic TCP/53 fallback retry.

### Flow B: Encrypted Stub-to-Resolver Benchmarking (`dnsbench.py` $\rightarrow$ `unbound`)
1. `client` sends queries across `r1`–`r2` to `10.10.2.53` using **Do53** (`UDP :53`), **DoT** (`TCP/TLS :853`), or **DoH** (`TCP/TLS/HTTP2 :443`).
2. Each protocol is evaluated in **`new` mode** (fresh socket + TCP/TLS handshake per query) and **`reused` mode** (persistent socket/session across 200 queries) to measure handshake amortization and packet-loss recovery.