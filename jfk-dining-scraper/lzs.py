"""Minimal lz-string compressToEncodedURIComponent / decompressFromEncodedURIComponent."""
KEY = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-$"


def decompress(s):
    if not s:
        return ""
    s = s.replace(" ", "+")
    vals = [KEY.index(c) for c in s]
    length, reset = len(vals), 32
    data = {"val": vals[0], "pos": reset, "idx": 1}

    def bits(n):
        res, p, maxp = 0, 1, 1 << n
        while p != maxp:
            b = data["val"] & data["pos"]
            data["pos"] >>= 1
            if data["pos"] == 0:
                data["pos"] = reset
                data["val"] = vals[data["idx"]] if data["idx"] < length else 0
                data["idx"] += 1
            res |= (1 if b > 0 else 0) * p
            p <<= 1
        return res

    d = {0: 0, 1: 1, 2: 2}
    enlarge, dsize, numbits = 4, 4, 3
    nxt = bits(2)
    if nxt == 2:
        return ""
    c = chr(bits(8 if nxt == 0 else 16))
    d[3] = c
    w, out = c, [c]
    while True:
        if data["idx"] > length:
            return ""
        c = bits(numbits)
        if c in (0, 1):
            d[dsize] = chr(bits(8 if c == 0 else 16))
            dsize += 1
            c = dsize - 1
            enlarge -= 1
        elif c == 2:
            return "".join(out)
        if enlarge == 0:
            enlarge = 1 << numbits
            numbits += 1
        if c in d:
            entry = d[c]
        elif c == dsize:
            entry = w + w[0]
        else:
            return None
        out.append(entry)
        d[dsize] = w + entry[0]
        dsize += 1
        enlarge -= 1
        w = entry
        if enlarge == 0:
            enlarge = 1 << numbits
            numbits += 1


def compress(s):
    if not s:
        return ""
    bpc = 6
    dictionary, to_create = {}, {}
    w, enlarge, dsize, numbits = "", 2, 3, 2
    out, val, pos = [], 0, 0

    def emit(value, n):
        nonlocal val, pos
        for _ in range(n):
            val = (val << 1) | (value & 1)
            if pos == bpc - 1:
                pos = 0
                out.append(KEY[val])
                val = 0
            else:
                pos += 1
            value >>= 1

    def emit_w():
        nonlocal enlarge, numbits
        if w in to_create:
            code = ord(w[0])
            if code < 256:
                emit(0, numbits)
                emit(code, 8)
            else:
                emit(1, numbits)
                emit(code, 16)
            enlarge -= 1
            if enlarge == 0:
                enlarge = 1 << numbits
                numbits += 1
            del to_create[w]
        else:
            emit(dictionary[w], numbits)
        enlarge -= 1
        if enlarge == 0:
            enlarge = 1 << numbits
            numbits += 1

    for c in s:
        if c not in dictionary:
            dictionary[c] = dsize
            dsize += 1
            to_create[c] = True
        wc = w + c
        if wc in dictionary:
            w = wc
        else:
            emit_w()
            dictionary[wc] = dsize
            dsize += 1
            w = c
    if w:
        emit_w()
    emit(2, numbits)
    while True:
        val <<= 1
        if pos == bpc - 1:
            out.append(KEY[val])
            break
        pos += 1
    return "".join(out)
