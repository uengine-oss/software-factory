#!/usr/bin/env python3
"""TTS 에 넘기기 전에 천 단위 쉼표 숫자를 한국어 읽기로 바꾼다 — 자막 · 화면 글은 그대로 두고 「읽는 글」에만 쓴다.

ElevenLabs(eleven_multilingual_v2)는 「30,000」「2,880」 같은 쉼표 숫자를 쉼표에서 끊거나 어색하게 읽는다.
쉼표 없는 네 자리 이상 숫자도 위험하다 — 시험에서 「3910회」를 「삼, 구, 백십 회」로 읽었다. 그래서 둘 다 바꾼다.
    2,880회        → 이천팔백팔십회
    1,000 킬로그램 → 천 킬로그램
    300,000원      → 삼십만원
    1,626.14       → 천육백이십육 점 일사
    189,271만원    → 십팔억 구천이백칠십일만원   (뒤에 붙은 만 · 억은 곱해서 읽는다)
    3910회         → 삼천구백십회                 (쉼표 없는 네 자리 이상 — 영문 · 숫자 · - . / : , % 에 붙은 코드 · 날짜 · 시각 · 소수는 그대로)
쓰는 법:
    from ko_numbers import say_numbers         # 이 폴더를 sys.path 에 넣는다
    spoken = say_numbers(text)
    python3 ko_numbers.py "문장"               # 바뀐 결과 보기
    python3 ko_numbers.py --test
"""
import re
import sys

DIG = '영일이삼사오육칠팔구'
PAT = re.compile(r'(?<![\d.,])([−-]?)(\d{1,3}(?:,\d{3})+)(\.\d+)?(?![\d,])(만(?!큼)|억)?')
PLAIN = re.compile(r'(?<![A-Za-z0-9_\-−./:,])([1-9]\d{3,})(?![A-Za-z0-9_\-./:,%])(만(?!큼)|억)?')   # 3910 · 2028년 (0 으로 시작하는 번호는 제외)


def _four(n):
    s = ''
    for v, u in ((1000, '천'), (100, '백'), (10, '십'), (1, '')):
        d = n // v % 10
        if d:
            s += ('' if d == 1 and u else DIG[d]) + u
    return s


def ko_int(n):
    """정수를 한자어 수 읽기로(만 · 억 · 조 단위 띄어 씀). 10000 → 만, 1억 → 일억."""
    if n == 0:
        return '영'
    out = []
    for u, v in (('경', 10 ** 16), ('조', 10 ** 12), ('억', 10 ** 8), ('만', 10 ** 4), ('', 1)):
        q = n // v % 10000
        if q:
            out.append(('' if q == 1 and u == '만' and not out else _four(q)) + u)
    return ' '.join(out)


def _sub(m):
    sign, intpart, frac, unit = m.group(1), m.group(2), m.group(3), m.group(4)
    n = int(intpart.replace(',', ''))
    if unit and not frac:
        n *= 10 ** 4 if unit == '만' else 10 ** 8
        unit = ''
    s = ko_int(n)
    if frac:
        s += ' 점 ' + ''.join(DIG[int(c)] for c in frac[1:])
    return ('마이너스 ' if sign else '') + s + (unit or '')


def _plain(m):
    n = int(m.group(1))
    unit = m.group(2)
    if unit:
        n *= 10 ** 4 if unit == '만' else 10 ** 8
    return ko_int(n)


def say_numbers(text):
    """천 단위 쉼표 숫자와 쉼표 없는 네 자리 이상 숫자를 한국어 읽기로(코드 · 날짜 · 시각 · 소수 · 세 자리 이하는 그대로)."""
    return PLAIN.sub(_plain, PAT.sub(_sub, text))


def has_grouped_number(text):
    """읽는 법이 바뀌는 글인가 — 음성 캐시 키를 바꿀 때 쓴다."""
    return say_numbers(text) != text


def _test():
    cases = {
        '2,880회': '이천팔백팔십회', '4,000에서 2,880으로': '사천에서 이천팔백팔십으로', '1,000 킬로그램': '천 킬로그램',
        '1,200개': '천이백개', '3,910': '삼천구백십', '30,000': '삼만', '300,000원': '삼십만원', '10,000': '만',
        '110,000': '십일만', '1,000,000': '백만', '123,456,789': '일억 이천삼백사십오만 육천칠백팔십구',
        '189,271만원': '십팔억 구천이백칠십일만원', '1,626.14': '천육백이십육 점 일사', '−1,500': '마이너스 천오백',
        'ST-20-MAG02 2026-12-06 0.71%': 'ST-20-MAG02 2026-12-06 0.71%', '1,000만큼': '천만큼', '15,000억': '일조 오천억',
        '3910회를': '삼천구백십회를', '2028년까지': '이천이십팔년까지', 'FM540 1번 476건': 'FM540 1번 476건', 'WSA-261102-0001': 'WSA-261102-0001',
        '10:40~11:06': '10:40~11:06', '1626.14': '1626.14', '0002번': '0002번', '12000만': '일억 이천만', 'S45C 2000타': 'S45C 이천타',
    }
    bad = [(k, say_numbers(k), v) for k, v in cases.items() if say_numbers(k) != v]
    for k, got, want in bad:
        print('FAIL', k, '→', got, '| 기대', want)
    print('ok' if not bad else f'{len(bad)} 실패', len(cases), '건')
    return not bad


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']:
        sys.exit(0 if _test() else 1)
    print(say_numbers(' '.join(sys.argv[1:]) or sys.stdin.read()))
