from code_graph.mask import mask, _fallback

SAMPLE = 'mail a.b@example.com tel 010-1234-5678 key sk-live-AbCdEf0123456789ZzYyXx api_key = "Abcd1234Efgh5678Ijkl"'

def test_both_implementations_hide_the_values():
    for f in (mask, _fallback):
        o = f(SAMPLE)
        assert 'a.b@example.com' not in o and '010-1234-5678' not in o and 'sk-live' not in o and 'Abcd1234Efgh5678Ijkl' not in o

def test_plain_code_is_untouched():
    code = 'def reminder_text(item, lang):\n    return item["when"]'
    assert mask(code) == code

def test_fallback_matches_the_collectors_mask_on_samples():
    """The small copy used outside a board checkout must hide what the collector's mask hides."""
    import sys
    from code_graph import mask as m
    if m._impl is m._fallback:
        return          # no collector next to this copy (e.g. a vendored template): nothing to compare
    for sample in (SAMPLE, 'tel +82 10 9999 8888, x@y.org', 'token ghp_abcdefghijklmnopqrstuvwxyz0123456789',
                   '-----BEGIN RSA PRIVATE KEY-----\nMIIEabc123SECRETBODY\nline2\n-----END RSA PRIVATE KEY-----', 'refresh 1//0gAbCdEfGhIjKlMnOpQrStUvWxYz0123456789'):
        a, b = m._impl(sample), m._fallback(sample)
        for secret in ('x@y.org', '+82 10 9999 8888', 'ghp_abcdefghijklmnopqrstuvwxyz0123456789', 'a.b@example.com', '010-1234-5678', 'SECRETBODY', '1//0gAbCdEfGhIjKlMnOpQrStUvWxYz0123456789'):
            assert (secret in a) == (secret in b)

def test_fallback_hides_private_key_blocks_and_refresh_tokens():
    o = _fallback('-----BEGIN PRIVATE KEY-----\nSECRETBODY\n-----END PRIVATE KEY----- 1//0gAbCdEfGhIjKlMnOpQrStUvWxYz0123456789')
    assert 'SECRETBODY' not in o and '1//0g' not in o
