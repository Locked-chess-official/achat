from __future__ import annotations

NYT = object()


class FGK:
    class Node:
        __slots__ = ("sym", "weight", "parent", "left", "right", "order")

        def __init__(self, sym, weight=0, parent=None, order=0):
            self.sym = sym
            self.weight = weight
            self.parent = parent
            self.left: FGK.Node | None = None
            self.right: FGK.Node | None = None
            self.order = order

    def __init__(self):
        self.root = self.Node(NYT, weight=0, order=1)
        self.nyt = self.root
        self.nodes = [self.root]
        self.leaf = {}
        self.next_order = 0

    @staticmethod
    def is_leaf(n):
        return n.left is None and n.right is None

    @staticmethod
    def path(n):
        bits = []
        while n.parent is not None:
            bits.append(1 if n.parent.right is n else 0)
            n = n.parent
        bits.reverse()
        return bits

    def insert(self, sym):
        old = self.nyt
        new_nyt = self.Node(NYT, parent=old, order=0)
        new_leaf = self.Node(sym, parent=old, order=0)
        old.sym = None
        old.left = new_nyt
        old.right = new_leaf
        new_leaf.order = self.next_order; self.next_order -= 1
        new_nyt.order = self.next_order;  self.next_order -= 1
        self.nodes.extend([new_nyt, new_leaf])
        self.leaf[sym] = new_leaf
        self.nyt = new_nyt
        return new_leaf

    def block_leader(self, n):
        best = n
        for m in self.nodes:
            if m.weight == n.weight and m.order > best.order:
                best = m
        return best

    def swap(self, a, b):
        pa, pb = a.parent, b.parent
        if pa.left is a: pa.left = b
        else:            pa.right = b
        if pb.left is b: pb.left = a
        else:            pb.right = a
        a.parent, b.parent = pb, pa
        a.order, b.order = b.order, a.order

    def update(self, n):
        while n is not None:
            leader = self.block_leader(n)
            if leader is not n and leader is not n.parent and n is not leader.parent:
                self.swap(n, leader)
            n.weight += 1
            n = n.parent


def bits_of(v: int, n: int) -> list[int]:
    return [(v >> i) & 1 for i in range(n - 1, -1, -1)]


def literal_bits(cp: int) -> list[int]:
    if cp < 0x80:     return [0] + bits_of(cp, 7)
    if cp < 0x800:    return [1, 0] + bits_of(cp, 11)
    if cp < 0x10000:  return [1, 1, 0] + bits_of(cp, 16)
    return [1, 1, 1] + bits_of(cp, 21)


def huffman_bits(text: str):
    cps = [ord(c) for c in text]
    t = FGK()
    bits, owner = [], []

    def push(arr, i):
        for b in arr:
            bits.append(b)
            owner.append(i)

    for i, cp in enumerate(cps):
        lf = t.leaf.get(cp)
        if lf is not None:
            push(t.path(lf), i)
            t.update(lf)
        else:
            push(t.path(t.nyt), i)
            push(literal_bits(cp), i)
            nl = t.insert(cp)
            t.update(nl)
    return bits, owner, len(cps)


def to_segments(text: str):
    bits, owner, count = huffman_bits(text)
    pad = (4 - ((len(bits) + 24) % 4)) % 4
    header = bits_of(pad, 3) + bits_of(count, 21)
    all_bits = header + bits
    all_owner = [-1] * 24 + owner
    while len(all_bits) % 4:
        all_bits.append(0)
        all_owner.append(-2)

    segs, seg_owner = [], []
    for i in range(0, len(all_bits), 4):
        b = all_bits[i:i + 4]
        v = b[0] * 8 + b[1] * 4 + b[2] * 2 + b[3]
        segs.append("a" * (v + 1))
        o = sorted({x for x in all_owner[i:i + 4] if x >= 0})
        seg_owner.append(o)
    return segs, seg_owner, len(bits)


def encode(text: str) -> str:
    segs, _, _ = to_segments(text)
    return " ".join(segs)


class DecodeError(Exception):
    pass


def decode(s: str) -> str:
    s = str(s).strip()
    if not s:
        raise DecodeError("no content")
    toks = s.replace("\u3000", " ").split()
    bits: list[int] = []
    for tk in toks:
        if not tk or any(c != "a" for c in tk):
            raise DecodeError(f"contains a non-'a' character: {tk[:12]!r} (only 'a' is accepted)")
        if len(tk) > 16:
            raise DecodeError(f"one fragment of the 'a' is too long to be recognized (len {len(tk)})")
        bits.extend(bits_of(len(tk) - 1, 4))

    pos = 0

    def read(n):
        nonlocal pos
        if pos + n > len(bits):
            raise DecodeError("the only-a text is incomplete")
        v = 0
        for _ in range(n):
            v = (v << 1) | bits[pos]
            pos += 1
        return v

    pad = read(3)
    count = read(21)
    end = len(bits) - pad
    if pad > 3 or end < pos:
        raise DecodeError("the filled-in information is invalid. This is not a valid only-a text")
    for i in range(end, len(bits)):
        if bits[i] != 0:
            raise DecodeError("the tail filling anomaly, which means that the only-a text may have been edited")

    t = FGK()
    out: list[int] = []

    def rbit():
        nonlocal pos
        if pos >= end:
            raise DecodeError("the only-a text is incomplete")
        b = bits[pos]
        pos += 1
        return b

    def read2(n):
        v = 0
        for _ in range(n):
            v = (v << 1) | rbit()
        return v

    for _ in range(count):
        node = t.root
        if t.root is not t.nyt:
            while not t.is_leaf(node):
                node = node.right if rbit() else node.left # type: ignore
        if node is t.nyt:
            b0 = rbit()
            if b0 == 0:
                cp = read2(7)
            else:
                b1 = rbit()
                if b1 == 0:
                    cp = read2(11)
                else:
                    b2 = rbit()
                    cp = read2(16) if b2 == 0 else read2(21)
            if cp > 0x10FFFF:
                raise DecodeError("the result has invalid character, which means that the only-a text may have been edited")
            nl = t.insert(cp)
            t.update(nl)
        else:
            cp = node.sym # type: ignore
            t.update(node)
        out.append(cp)

    if pos != end:
        raise DecodeError("there is extra content at the end of the only-a text")
    return "".join(chr(c) for c in out)


def main():
    import argparse
    parser = argparse.ArgumentParser(
        prog="python -m achat",
        description="Translate between normal text and only-a text"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-d", "--decode",
        nargs=argparse.REMAINDER,
        help="Translate only-a text to normal text"
    )
    group.add_argument(
        "-e", "--encode",
        metavar="<normal text>",
        help="Translate normal text to only-a text"
    )
    args= parser.parse_args()
    if args.decode is not None:
        print(decode(" ".join(args.decode)))
        return
    elif args.encode is not None:
        print(encode(args.encode))
        return


if __name__ == "__main__":
    main()
