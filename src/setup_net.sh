#!/usr/bin/env bash
set -e

echo "[*] Cleaning up any old namespaces and bridges..."
for ns in client r1 r2 unbound ns_root ns_tld ns_auth1 ns_auth2; do
    ip netns del "$ns" 2>/dev/null || true
done
ip link del br-c 2>/dev/null || true

echo "[*] Creating 8 network namespaces..."
for ns in client r1 r2 unbound ns_root ns_tld ns_auth1 ns_auth2; do
    ip netns add "$ns"
    ip netns exec "$ns" ip link set lo up
done

echo "[*] Wiring Subnet A (10.10.1.0/24): client <-> r1"
ip link add veth-client type veth peer name veth-r1-a
ip link set veth-client netns client
ip link set veth-r1-a netns r1

ip netns exec client ip addr add 10.10.1.10/24 dev veth-client
ip netns exec client ip link set veth-client up
ip netns exec client ip route add default via 10.10.1.1

ip netns exec r1 ip addr add 10.10.1.1/24 dev veth-r1-a
ip netns exec r1 ip link set veth-r1-a up

echo "[*] Wiring Transit Link (10.10.0.0/30): r1 <-> r2"
ip link add veth-r1-tr type veth peer name veth-r2-tr
ip link set veth-r1-tr netns r1
ip link set veth-r2-tr netns r2

ip netns exec r1 ip addr add 10.10.0.1/30 dev veth-r1-tr
ip netns exec r1 ip link set veth-r1-tr up

ip netns exec r2 ip addr add 10.10.0.2/30 dev veth-r2-tr
ip netns exec r2 ip link set veth-r2-tr up

echo "[*] Wiring Subnet B (10.10.2.0/24): r2 <-> unbound"
ip link add veth-r2-b type veth peer name veth-unbound
ip link set veth-r2-b netns r2
ip link set veth-unbound netns unbound

ip netns exec r2 ip addr add 10.10.2.1/24 dev veth-r2-b
ip netns exec r2 ip link set veth-r2-b up

ip netns exec unbound ip addr add 10.10.2.53/24 dev veth-unbound
ip netns exec unbound ip link set veth-unbound up
ip netns exec unbound ip route add default via 10.10.2.1

echo "[*] Wiring Subnet C (10.10.3.0/24): r2 + 4 DNS servers via bridge br-c"
ip link add name br-c type bridge
ip link set br-c up

ip link add veth-r2-c type veth peer name br-r2-c
ip link set veth-r2-c netns r2
ip link set br-r2-c master br-c
ip link set br-r2-c up
ip netns exec r2 ip addr add 10.10.3.1/24 dev veth-r2-c
ip netns exec r2 ip link set veth-r2-c up

attach_dns_node() {
    local ns=$1
    local ip=$2
    ip link add "veth-$ns" type veth peer name "br-$ns"
    ip link set "veth-$ns" netns "$ns"
    ip link set "br-$ns" master br-c
    ip link set "br-$ns" up
    ip netns exec "$ns" ip addr add "$ip/24" dev "veth-$ns"
    ip netns exec "$ns" ip link set "veth-$ns" up
    ip netns exec "$ns" ip route add default via 10.10.3.1
}

attach_dns_node ns_root 10.10.3.11
attach_dns_node ns_tld 10.10.3.12
attach_dns_node ns_auth1 10.10.3.21
attach_dns_node ns_auth2 10.10.3.22

echo "[*] Enabling IP forwarding and static routes on R1 and R2..."
ip netns exec r1 sysctl -qw net.ipv4.ip_forward=1
ip netns exec r2 sysctl -qw net.ipv4.ip_forward=1

ip netns exec r1 ip route add default via 10.10.0.2
ip netns exec r2 ip route add 10.10.1.0/24 via 10.10.0.1

echo "[+] Topology setup complete!"
