#!/usr/bin/env python3
"""Reconstructed read-only inspector/extractor for already decrypted wxapkg files.
Not the historical inspect.py/extract.py, and does not decrypt or patch packages.
"""
import argparse
import hashlib
import struct
import re
from pathlib import Path, PurePosixPath


def entries(raw):
    if len(raw) < 18 or raw[0] != 0xBE or raw[13] != 0xED:
        raise ValueError('Not a supported plaintext wxapkg; do not modify the original')
    meta, data = struct.unpack_from('>II', raw, 5)
    end = 14 + meta
    if end < 18 or end + data != len(raw):
        raise ValueError('Unexpected package length')
    count = struct.unpack_from('>I', raw, 14)[0]
    if count > (end - 18) // 12:
        raise ValueError('Invalid file count')
    pos = 18
    seen = set()
    results = []
    for _ in range(count):
        if pos + 4 > end:
            raise ValueError('Truncated index')
        size = struct.unpack_from('>I', raw, pos)[0]
        pos += 4
        if pos + size + 8 > end:
            raise ValueError('Truncated entry')
        name = raw[pos:pos+size].decode('utf-8')
        pos += size
        off, length = struct.unpack_from('>II', raw, pos)
        pos += 8
        parts = name.lstrip('/').split('/')
        if not all(p and p not in ('.', '..') and not any(c in p for c in '\\:\x00') for p in parts):
            raise ValueError('Unsafe entry path')
        if any(p.endswith(('.', ' ')) or any(c in p for c in '<>"|?*') or
               any(ord(c) < 32 for c in p) or
               re.match(r'^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)', p, re.I)
               for p in parts):
            raise ValueError('Unsafe Windows entry path')
        if off < end or off + length > len(raw):
            raise ValueError('Invalid file offset')
        key = '/'.join(parts).casefold()
        if key in seen:
            raise ValueError('Duplicate entry')
        seen.add(key)
        results.append((PurePosixPath(*parts), off, length))
    if pos != end:
        raise ValueError('Unexpected index size')
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('package', type=Path)
    p.add_argument('--extract', type=Path, help='New directory; never overwrites files')
    a = p.parse_args()
    raw = a.package.read_bytes()
    records = entries(raw)
    print('SHA256:', hashlib.sha256(raw).hexdigest())
    for name, off, length in records:
        print(f'{length:12d}  {name}')
    if a.extract:
        a.extract.mkdir(parents=True, exist_ok=False)
        root = a.extract.resolve()
        for name, off, length in records:
            dest = root.joinpath(*name.parts)
            if not dest.resolve().is_relative_to(root):
                raise ValueError('Entry escapes output directory')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as f:
                f.write(raw[off:off+length])


if __name__ == '__main__':
    main()
