"""Tokenisation for recall only (never for deciding meaning).

Code identifiers are split on case/underscore boundaries and also kept whole; Hangul runs become character bigrams
(Korean attaches particles to words, so whole-word matching misses 「알림이」 vs 「알림」). Lines are normalised for
verbatim lookup of pasted code.
"""
import hashlib

def _is_hangul(ch):
    return '가' <= ch <= '힣' or 'ㄱ' <= ch <= 'ㆎ'

def _is_word(ch):
    return ch.isascii() and (ch.isalnum() or ch == '_')

def runs(text):
    """Split text into runs of ascii-word chars and Hangul chars (everything else separates)."""
    out, cur, kind = [], [], None
    for ch in text:
        k = 'w' if _is_word(ch) else ('h' if _is_hangul(ch) else None)
        if k != kind and cur:
            out.append((kind, ''.join(cur)))
            cur = []
        kind = k
        if k:
            cur.append(ch)
    if cur and kind:
        out.append((kind, ''.join(cur)))
    return out

def split_ident(word):
    """fooBarBaz / foo_bar / HTTPServer -> parts (lowercased)."""
    parts, cur = [], ''
    for i, ch in enumerate(word):
        if ch == '_':
            if cur:
                parts.append(cur)
            cur = ''
            continue
        if cur and ch.isupper() and (cur[-1].islower() or cur[-1].isdigit() or (i + 1 < len(word) and word[i + 1].islower() and cur[-1].isupper())):
            parts.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        parts.append(cur)
    return [p.lower() for p in parts if p]

STOP = set('the a an of to in is it and or for on with as at by be this that from if else return const let var def function self cls true false none null undefined new await async import export class'.split())

def tokens(text):
    out = []
    for kind, r in runs(text or ''):
        if kind == 'w':
            low = r.lower()
            if len(low) > 1 and low not in STOP and not low.isdigit():
                out.append(low)
            parts = split_ident(r)
            if len(parts) > 1:
                out.extend(p for p in parts if len(p) > 1 and p not in STOP and not p.isdigit())
        else:
            if len(r) == 1:
                out.append(r)
            else:
                out.extend(r[i:i + 2] for i in range(len(r) - 1))
    return out

def ident_spans(text):
    """Identifier-ish spans for identity lookup: ascii word runs plus dotted/slashed paths kept whole."""
    spans, cur = [], ''
    for ch in (text or '') + ' ':
        if ch.isascii() and (ch.isalnum() or ch in '_./-'):
            cur += ch
        else:
            if cur:
                spans.append(cur.strip('./-'))
            cur = ''
    out = set()
    for s in spans:
        if not s:
            continue
        out.add(s)
        for p in s.replace('/', '.').split('.'):
            if p:
                out.add(p)
    return out

def norm_line(line):
    return ' '.join(line.split())

def line_key(line):
    n = norm_line(line)
    return hashlib.blake2b(n.encode(), digest_size=8).hexdigest() if len(n) >= 12 else None
