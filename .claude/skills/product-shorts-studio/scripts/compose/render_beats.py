#!/usr/bin/env python3
"""The demo part of a short, beat by beat → demo.mp4 + demo.wav (9:16, 720×1280).

Each narration piece (a beat) gets its own picture: a phone frame showing the real recording, a caption on top and a
small "실제 화면 · …" note below; a result the voice reacts to pops out as a magnified callout at that moment, and a long
wait is shown fast with "빨리 보기 (실제 N분)" in the note. Everything is described in one JSON file:

    python3 render_beats.py beats.json [--out <dir>]

beats.json (paths are relative to the file):
{
  "recordings": ["rec", "rec2"],            # folders written by record/example-flow.js (index.jsonl + <scene>/*.jpg)
  "audio_dir": "audio",                      # <beat audio>.wav, one per beat (the narration pieces)
  "background": "front.mp4",                 # live clip played before the demo: its last frame, blurred, is the backdrop
  "note": "실제 화면 · <product name>",       # default note under the phone
  "font": "/System/Library/Fonts/AppleSDGothicNeo.ttc",   # any font with Korean glyphs
  "base": 0,                                 # added to every t0/t1 (frame timestamps are epoch seconds — keep offsets short)
  "scene_base_width": {"default": 0},        # crop/callout boxes are in this width's coordinates; 0 = frame pixels
  "tail": 0.35,                              # silence after the last beat
  "beats": [
    {"audio": "b1", "pre": 0.10, "post": 0.0, "caption": "① 흩어진 데이터를 의미로 연결",
     "segments": [
       {"share": 0.4, "scene": "A-open", "t0": 5624.2, "t1": 5630.9, "crop": [0, 0, 860, 1860], "note": null,
        "callout": null},
       {"share": 0.6, "scene": "A-open", "t0": 5630.9, "t1": 5630.9, "crop": [0, 0, 860, 1860],
        "callout": {"box": [0, 200, 860, 700], "ring": [40, 60, 300, 80]}}
     ]}
  ]
}
- share: the part of the beat this segment takes (shares in a beat are relative to each other)
- t0 → t1: the recording time the segment plays through (equal = a still moment of the recording, e.g. under a callout)
- crop: the region of the frame shown in the phone (a whole phone recording, or one column of a tall desktop window)
- callout.box: region magnified over the dimmed phone, from the same frame; ring: a highlight inside it, relative to box
Needs ffmpeg/ffprobe and Pillow.
"""
import argparse
import bisect
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 720, 1280, 30


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('beats')
    ap.add_argument('--out', default='.')
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(a.beats))
    cfg = json.load(open(a.beats, encoding='utf-8'))
    rel = lambda p: p if os.path.isabs(p) else os.path.join(here, p)  # noqa: E731
    os.makedirs(a.out, exist_ok=True)
    font_path = cfg.get('font', '/System/Library/Fonts/AppleSDGothicNeo.ttc')

    def font(sz, idx=6):
        try:
            return ImageFont.truetype(font_path, sz, index=idx)
        except OSError:
            return ImageFont.truetype(font_path, sz)

    base_w = cfg.get('scene_base_width', {})
    base_t = float(cfg.get('base', 0))
    idx, roots = {}, {}
    for root in cfg['recordings']:
        root = rel(root)
        for line in open(os.path.join(root, 'index.jsonl'), encoding='utf-8'):
            if line.strip() and '"scene"' in line:
                r = json.loads(line)
                if os.path.exists(os.path.join(root, r['scene'], r['file'])):
                    idx.setdefault(r['scene'], []).append((r['ts'], r['file']))
                    roots[r['scene']] = root
    for v in idx.values():
        v.sort()
    cache = {}

    def frame(scene, ts):
        if scene not in idx:
            sys.exit(f'no frames for scene {scene!r} in {cfg["recordings"]}')
        v = idx[scene]
        k = max(0, bisect.bisect_right(v, (ts, '~')) - 1)
        key = (scene, v[k][1])
        if key not in cache:
            if len(cache) > 30:
                cache.clear()
            im = Image.open(os.path.join(roots[scene], scene, v[k][1])).convert('RGB')
            im.info['base'] = base_w.get(scene, base_w.get('default', 0)) or im.width
            cache[key] = im
        return cache[key]

    def region(im, box):
        k = im.width / im.info.get('base', im.width)
        return im.crop(tuple(round(c * k) for c in box))

    bg_png = os.path.join(a.out, 'bg.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-0.2', '-i', rel(cfg['background']), '-frames:v', '1', bg_png], check=True)
    live_last = Image.open(bg_png).convert('RGB').resize((W, H))
    bg = Image.blend(live_last.filter(ImageFilter.GaussianBlur(22)), Image.new('RGB', (W, H), (10, 12, 16)), 0.55)
    PX, PY, PW, PH = 56, 112, 608, 1110
    SX, SY, SW, SH = PX + 13, PY + 13, PW - 26, PH - 26
    mask = Image.new('L', (SW, SH), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, SW, SH), 34, fill=255)

    def screen(im, crop):
        part = region(im, crop)
        h = round(part.height * SW / part.width)
        part = part.resize((SW, h), Image.LANCZOS)
        scr = Image.new('RGB', (SW, SH), (16, 19, 24))
        scr.paste(part.crop((0, 0, SW, min(h, SH))), (0, max(0, (SH - h) // 2)))
        return scr

    def callout(f, im, box, a_, ring=None):
        """the region `box` of the screen, magnified over a dimmed phone; a_ = 0..1 pop-in"""
        if a_ <= 0:
            return f
        part = region(im, box)
        cw = 668
        ch = round(part.height * cw / part.width)
        if ch > 560:
            ch = 560
            cw = round(part.width * ch / part.height)
        part = part.resize((cw, ch), Image.LANCZOS)
        s = 0.86 + 0.14 * a_
        w2, h2 = round(cw * s), round(ch * s)
        part = part.resize((w2, h2), Image.BILINEAR)
        f = Image.blend(f, Image.new('RGB', (W, H), (6, 8, 10)), 0.5 * a_)
        x, y = (W - w2) // 2, 640 - h2 // 2
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle((x - 5, y + 9, x + w2 + 5, y + h2 + 19), 24, fill=(0, 0, 0, int(120 * a_)))
        lay = lay.filter(ImageFilter.GaussianBlur(12))
        m = Image.new('L', (w2, h2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w2, h2), 18, fill=int(255 * a_))
        lay.paste(part, (x, y), m)
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle((x - 2, y - 2, x + w2 + 1, y + h2 + 1), 20, outline=(24, 182, 160, int(255 * a_)), width=4)
        if ring:
            k = w2 / (box[2] - box[0])
            rx, ry, rw, rh = ring
            d.rounded_rectangle((x + rx * k - 6, y + ry * k - 6, x + (rx + rw) * k + 6, y + (ry + rh) * k + 6), 12,
                                outline=(255, 209, 102, int(255 * a_)), width=5)
        return Image.alpha_composite(f.convert('RGBA'), lay).convert('RGB')

    def compose(scr, caption, note):
        f = bg.copy()
        d = ImageDraw.Draw(f)
        d.rounded_rectangle((PX, PY, PX + PW, PY + PH), 46, fill=(8, 9, 11), outline=(70, 74, 80), width=2)
        f.paste(scr, (SX, SY), mask)
        d.rounded_rectangle((W // 2 - 50, PY + 22, W // 2 + 50, PY + 30), 4, fill=(40, 42, 46))
        ft = font(34)
        tw = d.textlength(caption, font=ft)
        d.text(((W - tw) / 2, 48), caption, font=ft, fill=(255, 255, 255))
        ft = font(19, 2)
        tw = d.textlength(note, font=ft)
        d.text(((W - tw) / 2, PY + PH + 16), note, font=ft, fill=(190, 196, 200))
        return f

    audio_dir = rel(cfg.get('audio_dir', 'audio'))
    note0 = cfg.get('note', '실제 화면')
    tail = float(cfg.get('tail', 0.35))
    beats = cfg['beats']
    demo_mp4 = os.path.join(a.out, 'demo.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', demo_mp4], stdin=subprocess.PIPE)
    timeline, t0, prev = [], 0.0, live_last
    last = live_last
    for bi, b in enumerate(beats):
        wav = os.path.join(audio_dir, b['audio'] + '.wav')
        d = dur(wav)
        pre = float(b.get('pre', 0.0))
        post = float(b.get('post', tail if bi == len(beats) - 1 else 0.0))
        total = pre + d + post
        n = round(total * FPS)
        timeline.append((wav, t0 + pre))
        t0 += n / FPS
        segs = b['segments']
        acc, bounds = 0.0, []
        for s in segs:
            bounds.append((acc, acc + s['share']))
            acc += s['share']
        for k in range(n):
            tt = k / FPS
            u = min(1.0, max(0.0, (tt - pre * 0.5) / max(0.01, d + pre * 0.5 + post * 0.6))) * acc
            for (lo, hi), s in zip(bounds, segs):
                if u <= hi + 1e-9:
                    v = (u - lo) / (hi - lo)
                    seg_t = v * (hi - lo) / acc * total
                    break
            sb = float(s.get('base', base_t))
            ts0, ts1 = sb + s['t0'], sb + s.get('t1', s['t0'])
            im = frame(s['scene'], ts0 + (ts1 - ts0) * v)
            fr = compose(screen(im, s['crop']), b.get('caption', ''), s.get('note') or note0)
            co = s.get('callout')
            if co:
                fr = callout(fr, im, co['box'], min(1.0, seg_t / 0.22), co.get('ring'))
            if k < 6:
                fr = Image.blend(prev, fr, (k + 1) / 7)
            ff.stdin.write(fr.tobytes())
            last = fr
        prev = last
    ff.stdin.close()
    ff.wait()
    ins, flt = [], []
    for j, (wav, at) in enumerate(timeline):
        ins += ['-i', wav]
        flt.append(f'[{j}:a]aresample=44100,adelay={int(at * 1000)}:all=1[a{j}]')
    flt.append(''.join(f'[a{j}]' for j in range(len(timeline))) +
               f'amix=inputs={len(timeline)}:normalize=0,apad=whole_dur={t0:.3f},atrim=0:{t0:.3f}[out]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ';'.join(flt), '-map', '[out]', '-ar', '44100', '-ac', '2',
                    os.path.join(a.out, 'demo.wav')], check=True)
    print([(os.path.basename(w), round(t, 2)) for w, t in timeline], round(t0, 2))


if __name__ == '__main__':
    main()
