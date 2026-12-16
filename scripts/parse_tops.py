#!/usr/bin/env python3
"""Read an IEX HIST TOPS capture (pcap or pcapng, uncompressed) from stdin and
print, as JSON, the last regular-hours round-lot IEX trade for each requested
symbol, plus IEX's official closing price where IEX publishes one.

Usage: gunzip -c TOPS.pcap.gz | python3 parse_tops.py tickers.txt > day.json

Message layouts follow the IEX TOPS 1.6 specification:
  IEX-TP header (40 bytes, little-endian), then [len:uint16][message] pairs.
  Trade Report  'T' 0x54: type, flags, ts(int64 ns), symbol(8), size(u32),
                          price(int64, 4 implied decimals), trade id(int64)
  Trade Break   'B' 0x42: same layout as Trade Report
  Official Price'X' 0x58: type, price type ('Q' open / 'M' close), ts, symbol, price
"""
import json
import struct
import sys

FLAG_EXTENDED = 0x40   # 'T' extended-hours trade
FLAG_ODD_LOT = 0x20    # 'I' odd-lot trade
KEEP = 8               # recent eligible trades kept per symbol (for trade breaks)

TRADE = struct.Struct('<BBq8sIqq')       # 38 bytes
OFFICIAL = struct.Struct('<BBq8sq')      # 26 bytes
IEXTP = struct.Struct('<BBHIIHHqqq')     # 40 bytes


def load_symbols(path):
    out = {}
    with open(path) as fh:
        for line in fh:
            s = line.split('#', 1)[0].strip().upper()
            if s:
                out[s.encode().ljust(8)] = s
    return out


class Reader:
    def __init__(self, fh):
        self.fh = fh

    def read(self, n):
        b = self.fh.read(n)
        if len(b) < n:
            raise EOFError
        return b


def packets(fh):
    """Yield (linktype, frame bytes) from a pcap or pcapng stream."""
    r = Reader(fh)
    magic = r.read(4)
    if magic in (b'\xd4\xc3\xb2\xa1', b'\x4d\x3c\xb2\xa1'):
        end = '<'
    elif magic in (b'\xa1\xb2\xc3\xd4', b'\xa1\xb2\x3c\x4d'):
        end = '>'
    elif magic == b'\x0a\x0d\x0d\x0a':
        yield from _pcapng(r, magic)
        return
    else:
        raise SystemExit('input is not a pcap or pcapng file (magic %r)' % magic)
    hdr = r.read(20)
    linktype = struct.unpack(end + 'HHiIII', hdr)[5] & 0x0FFFFFFF
    rec = struct.Struct(end + 'IIII')
    while True:
        try:
            _, _, incl, _ = rec.unpack(r.read(16))
            yield linktype, r.read(incl)
        except EOFError:
            return


def _pcapng(r, first):
    end = '<'
    links = []
    block_type_bytes = first
    while True:
        try:
            if block_type_bytes is None:
                block_type_bytes = r.read(4)
            raw_len = r.read(4)
            if block_type_bytes == b'\x0a\x0d\x0d\x0a':
                bom = r.read(4)
                end = '<' if bom == b'\x4d\x3c\x2b\x1a' else '>'
                total = struct.unpack(end + 'I', raw_len)[0]
                r.read(total - 12)
                links = []
                block_type_bytes = None
                continue
            btype = struct.unpack(end + 'I', block_type_bytes)[0]
            total = struct.unpack(end + 'I', raw_len)[0]
            body = r.read(total - 8)
            block_type_bytes = None
            if btype == 1:                       # Interface Description Block
                links.append(struct.unpack(end + 'H', body[:2])[0])
            elif btype == 6:                     # Enhanced Packet Block
                iface, _, _, cap, _ = struct.unpack(end + 'IIIII', body[:20])
                yield (links[iface] if iface < len(links) else 1), body[20:20 + cap]
            elif btype == 3:                     # Simple Packet Block
                orig = struct.unpack(end + 'I', body[:4])[0]
                yield (links[0] if links else 1), body[4:4 + orig]
        except EOFError:
            return


def udp_payload(linktype, frame):
    off = 0
    if linktype == 1:                            # Ethernet
        etype = struct.unpack('>H', frame[12:14])[0]
        off = 14
        while etype in (0x8100, 0x88A8):         # VLAN tags
            etype = struct.unpack('>H', frame[off + 2:off + 4])[0]
            off += 4
        if etype != 0x0800:
            return None
    elif linktype == 113:                        # Linux cooked capture
        off = 16
    elif linktype not in (101, 228):             # raw IPv4
        return None
    ihl = (frame[off] & 0x0F) * 4
    if frame[off + 9] != 17:                     # not UDP
        return None
    return frame[off + ihl + 8:]


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: parse_tops.py tickers.txt < capture.pcap')
    wanted = load_symbols(sys.argv[1])
    recent = {k: [] for k in wanted}             # symbol -> [(trade_id, price, ts)]
    official = {}
    last_ts = 0
    msgs = 0
    stdin = sys.stdin.buffer
    for linktype, frame in packets(stdin):
        p = udp_payload(linktype, frame)
        if p is None or len(p) < 40:
            continue
        version, _, proto, _, _, plen, count, _, _, _ = IEXTP.unpack_from(p, 0)
        if version != 1 or proto != 0x8003:      # 0x8003 = TOPS
            continue
        pos = 40
        endp = 40 + plen
        for _ in range(count):
            if pos + 2 > endp:
                break
            mlen = p[pos] | (p[pos + 1] << 8)
            pos += 2
            t = p[pos]
            if t == 0x54 or t == 0x42:
                _, flags, ts, sym, size, price, tid = TRADE.unpack_from(p, pos)
                lst = recent.get(sym)
                if lst is not None:
                    if t == 0x54:
                        if not flags & (FLAG_EXTENDED | FLAG_ODD_LOT):
                            lst.append((tid, price, ts))
                            if len(lst) > KEEP:
                                del lst[0]
                    else:
                        recent[sym] = [x for x in lst if x[0] != tid]
                last_ts = ts
            elif t == 0x58:
                _, ptype, ts, sym, price = OFFICIAL.unpack_from(p, pos)
                if ptype == 0x4D and sym in wanted:          # 'M' = official close
                    official[sym] = price
            pos += mlen
            msgs += 1
    out = {}
    for sym, name in wanted.items():
        lst = recent[sym]
        row = {}
        if lst:
            row['last'] = lst[-1][1] / 10000.0
            row['lastTs'] = lst[-1][2]
        if sym in official:
            row['officialClose'] = official[sym] / 10000.0
        out[name] = row
    json.dump({'messages': msgs, 'lastTs': last_ts, 'symbols': out}, sys.stdout, indent=1)


if __name__ == '__main__':
    main()
