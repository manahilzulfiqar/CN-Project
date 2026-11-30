import random
import struct

QTYPE_MAP = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "TXT": 16, "AAAA": 28, "OPT": 41}
RTYPE_REV = {v: k for k, v in QTYPE_MAP.items()}
RCODE_MAP = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}

def encode_qname(domain: str) -> bytes:
    domain = domain.strip(".")
    if not domain:
        return b"\x00"
    out = bytearray()
    for label in domain.split("."):
        raw = label.encode("ascii")
        if len(raw) > 63:
            raise ValueError(f"Label too long: {label}")
        out.append(len(raw))
        out.extend(raw)
    out.append(0)
    return bytes(out)

def decode_name(buf: bytes, offset: int) -> tuple[str, int]:
    labels = []
    jumped = False
    end_offset = offset
    visited = set()
    while True:
        if offset >= len(buf):
            raise ValueError("Truncated name in DNS packet")
        length = buf[offset]
        if (length & 0xC0) == 0xC0:
            if offset + 1 >= len(buf):
                raise ValueError("Truncated compression pointer")
            ptr = ((length & 0x3F) << 8) | buf[offset + 1]
            if ptr in visited:
                raise ValueError("Compression pointer loop detected")
            visited.add(ptr)
            if not jumped:
                end_offset = offset + 2
            offset = ptr
            jumped = True
        elif length == 0:
            if not jumped:
                end_offset = offset + 1
            break
        else:
            offset += 1
            labels.append(buf[offset : offset + length].decode("ascii", errors="replace"))
            offset += length
            if not jumped:
                end_offset = offset
    return (".".join(labels) if labels else "."), end_offset

def build_query(domain: str, qtype: str = "A", rd: bool = False, use_edns: bool = True, tx_id: int | None = None) -> tuple[int, bytes]:
    if tx_id is None:
        tx_id = random.randint(0, 65535)
    flags = 0x0100 if rd else 0x0000
    arcount = 1 if use_edns else 0
    header = struct.pack("!HHHHHH", tx_id, flags, 1, 0, 0, arcount)
    question = encode_qname(domain) + struct.pack("!HH", QTYPE_MAP[qtype.upper()], 1)
    additional = b""
    if use_edns:
        additional = b"\x00" + struct.pack("!HHIH", 41, 1232, 0, 0)
    return tx_id, header + question + additional

def _parse_rrs(buf: bytes, offset: int, count: int) -> tuple[list[dict], int]:
    records = []
    for _ in range(count):
        name, offset = decode_name(buf, offset)
        rtype, rclass, ttl, rdlength = struct.unpack("!HHIH", buf[offset : offset + 10])
        offset += 10
        rdata_start = offset
        rdata_end = offset + rdlength
        type_str = RTYPE_REV.get(rtype, f"TYPE{rtype}")
        if rtype == 1 and rdlength == 4:
            val = ".".join(str(b) for b in buf[rdata_start:rdata_end])
        elif rtype in (2, 5):
            val, _ = decode_name(buf, rdata_start)
        elif rtype == 16:
            chunks = []
            pos = rdata_start
            while pos < rdata_end:
                slen = buf[pos]
                pos += 1
                chunks.append(buf[pos : pos + slen].decode("utf-8", errors="replace"))
                pos += slen
            val = "".join(chunks)
        elif rtype == 6:
            mname, pos = decode_name(buf, rdata_start)
            rname, _ = decode_name(buf, pos)
            val = f"{mname} {rname}"
        elif rtype == 41:
            val = f"EDNS0(udp={rclass})"
        else:
            val = buf[rdata_start:rdata_end].hex()
        records.append({"name": name, "type": type_str, "ttl": ttl, "data": val})
        offset = rdata_end
    return records, offset

def parse_response(buf: bytes) -> dict:
    tx_id, flags, qdcount, ancount, nscount, arcount = struct.unpack("!HHHHHH", buf[:12])
    qr = (flags >> 15) & 1
    aa = (flags >> 10) & 1
    tc = (flags >> 9) & 1
    rd = (flags >> 8) & 1
    ra = (flags >> 7) & 1
    rcode = flags & 0x0F
    offset = 12
    questions = []
    for _ in range(qdcount):
        qname, offset = decode_name(buf, offset)
        qtype, qclass = struct.unpack("!HH", buf[offset : offset + 4])
        offset += 4
        questions.append({"name": qname, "type": RTYPE_REV.get(qtype, str(qtype))})
    answers, offset = _parse_rrs(buf, offset, ancount)
    authorities, offset = _parse_rrs(buf, offset, nscount)
    additionals, offset = _parse_rrs(buf, offset, arcount)
    return {
        "id": tx_id, "qr": qr, "aa": aa, "tc": tc, "rd": rd, "ra": ra,
        "rcode": rcode, "rcode_str": RCODE_MAP.get(rcode, f"RCODE{rcode}"),
        "questions": questions, "answers": answers,
        "authorities": authorities, "additionals": additionals,
    }
