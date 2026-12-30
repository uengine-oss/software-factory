"""Masking of secrets, mail addresses and phone numbers before text leaves the graph (model cards, voice answers).

The board collector already has the function (collector/changeboard/textutil.mask). When this tool runs inside a board
checkout we reuse it; elsewhere (an installed copy) the same rules are used from the small fallback below.
"""
import os, re, sys

def _from_collector():
    here = os.path.dirname(os.path.abspath(__file__))
    for up in ('../../../collector', '../../collector', '../collector', 'collector'):
        d = os.path.normpath(os.path.join(here, up))
        if os.path.isfile(os.path.join(d, 'changeboard', 'textutil.py')):
            if d not in sys.path:
                sys.path.insert(0, d)
            try:
                from changeboard.textutil import mask as m   # type: ignore
                return m
            except Exception:
                return None
    return None

_EMAIL = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
_PHONE = re.compile(r'(?<![\w\-])(?:\+82[\s\-.]?(?:0)?1[016789][\s\-.]?\d{3,4}[\s\-.]?\d{4}|01[016789][\s\-.]?\d{3,4}[\s\-.]?\d{4}'
                    r'|0(?:2|[3-6][1-5]|70)[\s\-.]\d{3,4}[\s\-.]\d{4})(?![\w\-])')
_SECRETS = [re.compile(p, re.S if p.startswith('-----BEGIN') else 0) for p in (
    r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----', r'\b(?:sk|rk|pk)-(?:[A-Za-z0-9_\-]{2,}-)?[A-Za-z0-9_\-]{20,}',
    r'\bgh[pousr]_[A-Za-z0-9]{20,}', r'\bgithub_pat_[A-Za-z0-9_]{20,}', r'\bAIza[0-9A-Za-z_\-]{30,}', r'\bya29\.[0-9A-Za-z_\-]{20,}', r'\b1//[0-9A-Za-z_\-]{30,}',
    r'\bxox[abprs]-[A-Za-z0-9\-]{10,}', r'\bAKIA[0-9A-Z]{16}\b', r'\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}')]
_KV = re.compile(r'(?i)\b(password|passwd|client[_-]?secret|api[_-]?key|access[_-]?token|refresh[_-]?token|secret[_-]?key)(\s*[:=]\s*[\'"]?)([A-Za-z0-9_\-./+=]{16,})')

def _kv(m):
    v = m.group(3)
    if not (re.search(r'\d', v) and re.search(r'[A-Za-z]', v)):
        return m.group(0)
    return f'{m.group(1)}{m.group(2)}[비밀값 가림]'

def _fallback(text):
    if not text:
        return text
    for rx in _SECRETS:
        text = rx.sub('[비밀값 가림]', text)
    text = _KV.sub(_kv, text)
    text = _EMAIL.sub('[메일 가림]', text)
    return _PHONE.sub('[전화 가림]', text)

_impl = _from_collector() or _fallback

def mask(text):
    return _impl(text)
