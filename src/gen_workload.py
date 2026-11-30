#!/usr/bin/env python3
import pathlib

zones_dir = pathlib.Path("/home/manahil/cn-project-p17/src/zones")

# 1. Append 80 popular names to popular.lab.zone
pop_lines = ["\n; --- Generated 80 popular records ---"]
workload = []
for i in range(1, 81):
    host = f"pop{i}.popular.lab"
    pop_lines.append(f"pop{i}.popular.lab. IN A 10.10.4.{i}")
    workload.append(host)
with open(zones_dir / "popular.lab.zone", "a") as f:
    f.write("\n".join(pop_lines) + "\n")

# 2. Append 50 longtail names (glueless delegation) to longtail.lab.zone
lt_lines = ["\n; --- Generated 50 longtail records ---"]
for i in range(1, 51):
    host = f"lt{i}.longtail.lab"
    lt_lines.append(f"lt{i}.longtail.lab. IN A 10.10.5.{i}")
    workload.append(host)
with open(zones_dir / "longtail.lab.zone", "a") as f:
    f.write("\n".join(lt_lines) + "\n")

# 3. Append 50 CNAME chains across cdn.lab -> popular.lab
cdn_lines = ["\n; --- Generated 50 CNAME records ---"]
for i in range(1, 51):
    host = f"cname{i}.cdn.lab"
    target_idx = (i % 80) + 1
    cdn_lines.append(f"cname{i}.cdn.lab. IN CNAME pop{target_idx}.popular.lab.")
    workload.append(host)
with open(zones_dir / "cdn.lab.zone", "a") as f:
    f.write("\n".join(cdn_lines) + "\n")

# 4. Add 20 NXDOMAIN names to workload
for i in range(1, 21):
    workload.append(f"missing{i}.popular.lab")

pathlib.Path("/home/manahil/cn-project-p17/src/workload_200.txt").write_text("\n".join(workload) + "\n")
print(f"[+] Generated {len(workload)} domains in src/workload_200.txt and updated zone files!")
