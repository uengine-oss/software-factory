#!/usr/bin/env python3
"""편집기 — 녹화(rec/)를 나레이션 절마다 잘라 붙이고, 기다림은 줄이고, 자막을 입힌 mp4 를 만든다.

    python3 edit.py <slug> --estimate --ko   무료 무음 초안: 나레이션 길이는 추정(설정 rates, 한국어 8.5자/초)
    python3 edit.py <slug> --frames --ko     초안 · 최종본에서 절마다 가운데 프레임 → <slug>/frames/<절>.png (직접 열어 본다)
    python3 edit.py <slug> --narrate --ko    유료: ElevenLabs 나레이션(글이 같은 절은 다시 만들지 않는다) + 최종본
    python3 edit.py <slug> --ko              이미 만든 나레이션으로 최종본 다시(cut.json 만 고쳤을 때)
    … --en                                    영어 영상(ELEVENLABS_VOICE_ID_EN, 영어 속도) — 언어를 안 주면 설정 lang(기본 ko)
    … --nosub                                 자막을 입히지 않는다. EDIT_VOICE=<목소리 id> 면 이번만 다른 목소리

<slug> = 영상 이름(<videos_dir>/<slug>, 없으면 이 도구의 examples/<slug>) 또는 영상 폴더 경로.

<slug>/sections.json  [{"id": "ask", "text": "읽을 나레이션.", "sub": "top"}, …]
    "sub": "top" 이면 그 절의 자막을 위(상단 막대 아래)로 — 채팅 입력처럼 화면 아래가 주인공일 때.
    "sub": "side" 는 휴대폰("fit" 세션) 왼쪽 빈 띠에, 세로 가운데, 좁게 — 휴대폰 화면을 가리지 않는다.
<slug>/cut.json       {"say": {"읽는 말": "자막 글자"}, "sections": {"ask": [["main", "s0-1.4", "sent+1"], ["main", "sent+1", "card", 3.0]], …},
                       "thumb": "card+0.5", "thumb_video": "main", "blur": {"ask": [[405, 682, 440, 22]]}}
    조각 = [영상, 시작, 끝] 실제 속도, [영상, 시작, 끝, 초] 그 길이로 줄임(빨리 감기), [영상, 시작, 끝, "hold"] 시작 프레임을 그 동안 멈춰 보여 줌.
    시작 · 끝은 rec/marks.json 의 마크(± 초)나 공유 시계의 초. 영상 = 세션 이름(rec/<name>.webm).
    "blur"(선택): 절마다 가릴 페이지 사각형 [x, y, w, h](1280×720 페이지의 CSS px) — 키 · 경로 · 개인정보.
    "nocrop"(선택): {"<영상>": true} — 창이 프레임을 꽉 채운 세션(데스크톱 앱)은 1.5배 잘라 내기를 하지 않는다.
    "fit"(선택): {"<영상>": "#RRGGBB"} — 세로 세션(휴대폰)은 16:9 로 늘리지 않고 화면 높이에 맞춰 그 색 위 가운데에.
    한 절은 적어도 나레이션 + 0.9초(앞 0.3, 뒤 0.6). 모자라면 마지막 줄인 조각이 먼저 늘어나고(실제 속도보다 느려지지는 않는다),
    그래도 모자라면 마지막 프레임을 멈춰 둔다.
    "audio"(선택): [{"file": "rec/listener.wav", "at": "audio:open", "gain": 1.0, "duck": 0.35}, …] — 같은 시계로 녹음한 소리.
    실제 속도 조각에서만 들리고, 나레이션이 나오는 동안은 "duck" 크기로 줄어든다.
결과: <slug>/out/<slug>-<ko|en>.mp4 · .srt · .jpg(썸네일) · timeline.json ("estimate": true 면 무음 초안 — upload.py 가 거절한다).
글꼴 · 속도 · 목소리는 videocfg.py(설정 · .env)에서.
"""
import array
import json
import os
import re
import subprocess
import sys
import pathlib
import wave

from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import videocfg as C  # noqa: E402

W, H = 1920, 1080
LEAD, TAIL = 0.3, 0.6

args = [a for a in sys.argv[1:] if not a.startswith('--')]
if not args:
    raise SystemExit(__doc__)
ESTIMATE, NARRATE = '--estimate' in sys.argv, '--narrate' in sys.argv
LANG = 'ko' if '--ko' in sys.argv else 'en' if '--en' in sys.argv else C.cfg('lang', 'ko')
RATE = C.rate(LANG)
D = pathlib.Path(C.video_dir(args[0]))
SLUG = D.name
OUT = D / 'out'
ED = D / 'ed'
if not (D / 'sections.json').exists():
    raise SystemExit(f'{D}/sections.json 이 없습니다 — 영상 이름이나 폴더 경로를 확인하세요')
OUT.mkdir(exist_ok=True)

# --frames: 이미 만든 영상에서 절마다 가운데 프레임(PNG — jpg 로 뽑다 실패한 적이 있다)
if '--frames' in sys.argv:
    tl, mp4 = json.load(open(OUT / 'timeline.json')), OUT / f'{SLUG}-{LANG}.mp4'
    fr = D / 'frames'
    fr.mkdir(exist_ok=True)
    for s in tl['sections']:
        mid = s['start'] + s['length'] / 2
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{mid:.2f}', '-i', str(mp4), '-frames:v', '1', str(fr / f"{s['section']}.png")], check=True)
    print(f"{len(tl['sections'])} frames → {fr}" + ('  (무음 초안)' if tl.get('estimate') else ''))
    raise SystemExit(0)

ED.mkdir(exist_ok=True)
sections = json.load(open(D / 'sections.json', encoding='utf-8'))
cut = json.load(open(D / 'cut.json', encoding='utf-8'))
say = cut.get('say', {})

marks = {}
for m in json.load(open(D / 'rec' / 'marks.json')):
    marks[m[0]] = m[1]  # 두 번 쓴 마크는 마지막 것


def at(expr):
    """'card+0.5', 'sent-1', 'card', 12.3 → 공유 시계의 초."""
    if isinstance(expr, (int, float)):
        return float(expr)
    m = re.fullmatch(r'\s*([^+\-\s][^+]*?)\s*(?:([+\-])\s*([\d.]+))?\s*', expr)
    name, sign, n = m.group(1), m.group(2), m.group(3)
    if not re.fullmatch(r'[\d.]+', name) and name not in marks:
        raise SystemExit(f'마크가 없습니다: {name!r} (rec/marks.json)')
    base = float(name) if re.fullmatch(r'[\d.]+', name) else marks[name]
    return base + (float(n) if sign == '+' else -float(n) if sign == '-' else 0.0)


def video_time(video, t):
    """공유 시계 → 그 세션 영상 안의 시간(영상은 그 페이지가 열릴 때 시작한다)."""
    return max(0.0, t - marks.get(f'{video}:open', 0.0))


# ---------------------------------------------------------------- 나레이션
def narration():
    if ESTIMATE:
        return {s['id']: {'dur': round(len(s['text']) / RATE, 2), 'file': None} for s in sections}
    nd = D / 'narration'
    if NARRATE:
        nd.mkdir(exist_ok=True)
        json.dump([{'scene': i + 1, 'text': s['text']} for i, s in enumerate(sections)], open(nd / 'narration.json', 'w'), ensure_ascii=False, indent=1)
        subprocess.run([sys.executable, str(HERE / 'narrate.py'), '--script', str(nd / 'narration.json'), '--out-dir', str(nd), '--lang', LANG], check=True)
    if not (nd / 'durations.json').exists():
        raise SystemExit('아직 나레이션이 없습니다: 초안은 --estimate, 실제 나레이션은 --narrate(유료)')
    durs = {d['scene']: d for d in json.load(open(nd / 'durations.json'))}
    said = {x['scene']: x['text'] for x in json.load(open(nd / 'narration.json'))}
    out = {}
    for i, s in enumerate(sections):
        if said.get(i + 1) != s['text']:
            raise SystemExit(f'"{s["id"]}" 의 나레이션이 sections.json 보다 오래됐습니다 — --narrate 로 다시')
        out[s['id']] = {'dur': durs[i + 1]['duration'], 'file': str(nd / durs[i + 1]['file'])}
    return out


# ---------------------------------------------------------------- 자막
def sentences(text):
    return [p for p in re.split(r'(?<=[.?!])\s+(?=[A-Z0-9"“‘\'(가-힣])', text.strip()) if p]


def chunks(sentence, limit=110):
    if len(sentence) <= limit:
        return [sentence]
    parts = re.split(r'(?<=[,;:])\s+|\s+(?=— )', sentence)
    out, cur = [], ''
    for p in parts:
        if cur and len(cur) + 1 + len(p) > limit:
            out.append(cur); cur = p
        else:
            cur = f'{cur} {p}'.strip()
    if cur:
        out.append(cur)
    return out


def written(text):
    for spoken in sorted(say, key=len, reverse=True):
        text = text.replace(spoken, say[spoken])
    return text


def caption_png(text, path, pos='bottom'):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if text:
        d = ImageDraw.Draw(img)
        f = C.font(40)
        # 'side': 휴대폰("fit" 세션, 가운데 약 472px 폭) 왼쪽 빈 띠의 세로 가운데 — 휴대폰 화면(아래 시트 · 위 막대)을 가리지 않는다
        side = pos == 'side'
        maxw, cx = (560, (W - 472) / 4) if side else (1560, W / 2)
        words, lines, cur = text.split(' '), [], ''
        for w in words:
            t = (cur + ' ' + w).strip()
            if d.textlength(t, font=f) <= maxw: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
        lh, box_h = 56, 56 * len(lines) + 34
        y0 = (H - box_h) / 2 if side else 150 if pos == 'top' else H - 54 - box_h
        widest = max(d.textlength(l, font=f) for l in lines)
        d.rounded_rectangle((cx - widest / 2 - 32, y0, cx + widest / 2 + 32, y0 + box_h), radius=14, fill=(8, 10, 14, 210))
        for i, l in enumerate(lines):
            d.text((cx - d.textlength(l, font=f) / 2, y0 + 17 + i * lh), l, font=f, fill=(240, 244, 248, 255))
    img.save(path)


def srt_time(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


# ---------------------------------------------------------------- 자르기
narr = narration()
pieces, timeline, t = [], [], 0.0
spans = []  # 조각마다(출력 순서): (시작, 끝, 실제 속도?, 멈춤 뺀 출력 길이, 멈춤) — "audio" 용
for s in sections:
    sid = s['id']
    if sid not in cut['sections']:
        raise SystemExit(f'cut.json 에 절 "{sid}" 의 조각이 없습니다')
    # p[3]: 초(줄임) 또는 "hold"(시작 프레임을 그 동안 멈춰 보여 줌, 소리는 계속)
    segs = [[p[0], at(p[1]), at(p[2]), ('hold' if len(p) > 3 and p[3] == 'hold' else float(p[3]) if len(p) > 3 else None)] for p in cut['sections'][sid]]
    for p in segs:
        if p[2] <= p[1]:
            raise SystemExit(f'{sid}: 조각 {p} 가 시작보다 먼저 끝납니다')
    length = lambda: sum((p[3] if isinstance(p[3], float) else p[2] - p[1]) for p in segs)
    need = narr[sid]['dur'] + LEAD + TAIL
    if length() < need:
        fast = [p for p in segs if isinstance(p[3], float)]
        if fast:
            p = fast[-1]
            p[3] = min(p[2] - p[1], p[3] + need - length())
    hold = max(0.0, need - length())
    timeline.append({'section': sid, 'start': round(t, 2), 'narration_at': round(t + LEAD, 2), 'narration_dur': narr[sid]['dur'],
                     'length': round(length() + hold, 2), 'pieces': [[p[0], round(p[1], 2), round(p[2], 2), p[3]] for p in segs], 'hold': round(hold, 2)})
    for j, (video, a, b, outlen) in enumerate(segs):
        src = D / 'rec' / f'{video}.webm'
        va, vb = video_time(video, a), video_time(video, b)
        frozen = outlen == 'hold'
        if frozen: outlen = None
        dur = outlen if outlen else vb - va
        spans.append((a, b, not outlen, dur, hold if hold and j == len(segs) - 1 else 0.0))
        # Playwright 는 페이지(뷰포트 크기)를 1.5배 프레임의 왼쪽 위에 그린다: 그 부분만 잘라 낸다("nocrop" 세션은 그대로)
        crop = 'null' if (cut.get('nocrop') or {}).get(video) else 'crop=iw/1.5:ih/1.5:0:0'
        vf = ('trim=end_frame=1,' if frozen else '') + (f'setpts=PTS/{(vb - va) / outlen:.4f},' if outlen else '') + crop
        for k, (bx, by, bw, bh) in enumerate((cut.get('blur') or {}).get(sid) or []):
            vf += f',split[m{k}][r{k}];[r{k}]crop={bw}:{bh}:{bx}:{by},boxblur=6:2[b{k}];[m{k}][b{k}]overlay={bx}:{by}'
        fit = (cut.get('fit') or {}).get(video)
        if fit:
            vf += f',fps=30,scale=-2:{H - 60}:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={fit}'
        else:
            vf += f',fps=30,scale={W}:{H}:flags=lanczos'
        if frozen:
            vf += f',tpad=stop_mode=clone:stop_duration={vb - va:.2f}'
        if hold and j == len(segs) - 1:
            vf += f',tpad=stop_mode=clone:stop_duration={hold:.2f}'
            dur += hold
        f = ED / f'{len(pieces):02d}.mp4'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', f'{va:.2f}', '-to', f'{vb:.2f}', '-i', str(src), '-an', '-vf', vf,
                        '-t', f'{dur:.3f}', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', str(f)], check=True)
        pieces.append(f)
    t += length() + hold
total = t
(ED / 'list.txt').write_text(''.join(f"file '{p.name}'\n" for p in pieces), encoding='utf-8')
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(ED / 'list.txt'), '-c', 'copy', str(ED / 'silent.mp4')], check=True)

# 자막: 절의 나레이션을 문장 · 조각으로 나눠, 글자 수 비율로 시간을 나눈다
subs = []
for s, tl in zip(sections, timeline):
    parts = [c for se in sentences(s['text']) for c in chunks(se)]
    total_chars = sum(len(c) for c in parts) or 1
    a = tl['narration_at']
    for c in parts:
        d = tl['narration_dur'] * len(c) / total_chars
        subs.append((a, a + d, written(c), s.get('sub', 'bottom')))
        a += d
if '--nosub' in sys.argv:  # 자막 없는 영상(자막이 없는 발표에 끼워 넣을 때) — .srt 도 비운다
    subs = []
caps = ED / 'caps'
caps.mkdir(exist_ok=True)
for f in caps.iterdir():
    f.unlink()
caption_png('', caps / 'blank.png')
lines, clock = [], 0.0
for i, (a, b, text, pos) in enumerate(subs):
    if a > clock:
        lines += ["file 'blank.png'", f'duration {a - clock:.3f}']
    caption_png(text, caps / f'c{i:03d}.png', pos)
    lines += [f"file 'c{i:03d}.png'", f'duration {b - a:.3f}']
    clock = b
lines += ["file 'blank.png'", f'duration {max(0.1, total - clock):.3f}', "file 'blank.png'"]
(caps / 'list.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
(OUT / f'{SLUG}-{LANG}.srt').write_text(''.join(f'{i + 1}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n\n' for i, (a, b, text, _) in enumerate(subs)), encoding='utf-8')

# 나레이션 + 자막을 위에
ins = ['-i', str(ED / 'silent.mp4'), '-f', 'concat', '-safe', '0', '-i', str(caps / 'list.txt')]
flt = ['[1:v]format=rgba[cap]', '[0:v][cap]overlay=0:0:eof_action=pass,format=yuv420p[v]']
voiced = [(tl, narr[tl['section']]['file']) for tl in timeline if narr[tl['section']]['file']]
mixed, n_in = [], 2
if voiced:
    # 나레이션은 따로 먼저 섞어 하나의 입력으로 넣는다(지연 입력 스무 개를 영상과 한 그래프에 넣으면 ffmpeg 가 멈췄다)
    nins, nflt = [], []
    for k, (tl, f) in enumerate(voiced):
        nins += ['-i', f]
        ms = int(tl['narration_at'] * 1000)
        nflt.append(f'[{k}:a]aresample=48000,adelay={ms}|{ms}[a{k}]')
    nflt.append(''.join(f'[a{k}]' for k in range(len(voiced))) + f'amix=inputs={len(voiced)}:normalize=0,apad,atrim=0:{total:.2f}[n]')
    narr_wav = ED / 'narration.wav'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *nins, '-filter_complex', ';'.join(nflt), '-map', '[n]', '-ar', '48000', str(narr_wav)], check=True)
    ins += ['-i', str(narr_wav)]
    mixed.append(f'[{n_in}:a]')
    n_in += 1
# 같은 시계로 녹음한 소리("audio"): 실제 속도 조각의 구간만, 그 조각이 놓인 자리에. 나레이션 동안은 작게("duck")
said_at = [(tl['narration_at'], tl['narration_at'] + tl['narration_dur']) for tl in timeline]
for k, tr in enumerate(cut.get('audio') or []):
    src, at0, gain = D / tr['file'], at(tr.get('at', 0.0)), float(tr.get('gain', 1.0))
    duck = float(tr.get('duck', gain))
    pcm = ED / f'audio{k}-src.raw'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(src), '-ac', '1', '-ar', '48000', '-f', 's16le', str(pcm)], check=True)
    srcs = array.array('h', pcm.read_bytes())
    trk_pcm = array.array('h', bytes(2 * int((total + 1) * 48000)))
    out_t, used = 0.0, 0
    for a, b, real, dur, hold in spans:
        if real and b - at0 > 0:
            s0 = max(0.0, a - at0)
            o0 = int((out_t + s0 - (a - at0)) * 48000)
            n = min(int((b - at0 - s0) * 48000), len(srcs) - int(s0 * 48000), len(trk_pcm) - o0)
            if n > 0:
                trk_pcm[o0:o0 + n] = srcs[int(s0 * 48000):int(s0 * 48000) + n]
                used += 1
        out_t += dur + hold
    trk = ED / f'audio{k}.wav'
    if used:
        with wave.open(str(trk), 'w') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(trk_pcm.tobytes())
        ins += ['-i', str(trk)]
        quiet = '+'.join(f'between(t,{x:.2f},{y:.2f})' for x, y in said_at) or '0'
        flt.append(f"[{n_in}:a]aresample=48000,volume='if(gt({quiet},0),{duck},{gain})':eval=frame[x{k}]")
        n_in += 1
        mixed.append(f'[x{k}]')
if mixed:
    flt.append(''.join(mixed) + f'amix=inputs={len(mixed)}:normalize=0,apad,atrim=0:{total:.2f}[a]')
else:
    flt.append(f'anullsrc=r=48000:cl=mono,atrim=0:{total:.2f}[a]')
dst = OUT / f'{SLUG}-{LANG}.mp4'
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *ins, '-filter_complex', ';'.join(flt), '-map', '[v]', '-map', '[a]', '-t', f'{total:.2f}',
                '-c:v', 'libx264', '-preset', 'medium', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(dst)], check=True)

# 썸네일: 자막 없는 녹화 프레임("thumb" 마크, 없으면 둘째 절 첫 조각의 가운데)
thumb = cut.get('thumb')
tv = cut.get('thumb_video', 'main')
tt = video_time(tv, at(thumb)) if thumb else None
if tt is None:
    p = timeline[min(1, len(timeline) - 1)]['pieces'][0]
    tv, tt = p[0], video_time(p[0], (p[1] + p[2]) / 2)
tfit = (cut.get('fit') or {}).get(tv)
tcrop = '' if (cut.get('nocrop') or {}).get(tv) else 'crop=iw/1.5:ih/1.5:0:0,'
tscale = f'scale=-2:{H - 60}:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={tfit}' if tfit else f'scale={W}:{H}:flags=lanczos'
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', f'{tt:.2f}', '-i', str(D / 'rec' / f'{tv}.webm'), '-frames:v', '1',
                '-vf', f'{tcrop}{tscale}', '-q:v', '3', str(OUT / f'{SLUG}-{LANG}.jpg')], check=True)
json.dump({'total': round(total, 2), 'estimate': ESTIMATE, 'lang': LANG, 'sections': timeline}, open(OUT / 'timeline.json', 'w'), indent=1, ensure_ascii=False)
for tl in timeline:
    print(f"{tl['start']:6.1f}  {tl['section']:12s} narr {tl['narration_dur']:5.2f} / section {tl['length']:5.2f}" + (f"  hold {tl['hold']:.1f}" if tl['hold'] else ''))
print(f'total {total:.1f}s → {dst}' + ('  (ESTIMATE: silent draft)' if ESTIMATE else ''))
