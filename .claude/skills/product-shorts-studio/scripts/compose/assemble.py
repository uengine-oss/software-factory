#!/usr/bin/env python3
"""Front live clip + demo (render_beats.py → demo.mp4, demo.wav) + live ending with the end card → the finished short.

    python3 assemble.py --front front.mp4 --demo-dir . --ending ending.mp4 --end-voice audio/end.mp3 \
        --product "<YOUR_PRODUCT>" --tagline "<한 줄 가치>" --logo logo-white.png --out short.mp4 [--card-at 4.4]

- The end card fades in over the ending clip at --card-at seconds: product name, one-line value, a green
  「더 알아보기」 button, and the white company logo small at the top right.
- The closing line (--end-voice, e.g. 「<한 줄 가치>, <YOUR_ORG> <YOUR_PRODUCT>.」 read with a falling ending) starts
  0.15 s after the card; the last frame is held until it ends.
- All three parts are loudness-normalised (-16 LUFS) and joined at 720×1280, 30 fps.
Needs ffmpeg/ffprobe and Pillow. Any font with Korean glyphs works (--font).
"""
import argparse
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 720, 1280, 30


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--front', required=True, help='live clip before the demo')
    ap.add_argument('--demo-dir', default='.', help='folder with demo.mp4 and demo.wav')
    ap.add_argument('--ending', required=True, help='live clip the end card goes over')
    ap.add_argument('--end-voice', required=True, help='closing line audio')
    ap.add_argument('--product', required=True)
    ap.add_argument('--tagline', required=True)
    ap.add_argument('--cta', default='더 알아보기')
    ap.add_argument('--logo', required=True, help='white logo PNG with transparency')
    ap.add_argument('--font', default='/System/Library/Fonts/AppleSDGothicNeo.ttc')
    ap.add_argument('--card-at', type=float, default=4.4)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    work = os.path.dirname(os.path.abspath(a.out))

    def font(sz, idx=6):
        try:
            return ImageFont.truetype(a.font, sz, index=idx)
        except OSError:
            return ImageFont.truetype(a.font, sz)

    lg = Image.open(a.logo).convert('RGBA')
    lg = lg.crop(lg.getbbox())
    logo = lg.resize((150, round(lg.height * 150 / lg.width)), Image.LANCZOS)

    def overlay(f, card):
        if card <= 0:
            return f
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        d.rectangle((0, 620, W, H), fill=(0, 0, 0, int(135 * card)))
        for y in range(0, 150):
            d.line((0, y, W, y), fill=(0, 0, 0, int(95 * card * (1 - y / 150))))
        lgc = logo.copy()
        lgc.putalpha(lgc.getchannel('A').point(lambda v: int(v * card)))
        ov.alpha_composite(lgc, (W - lgc.width - 30, 38))
        ft = font(64)
        tw = d.textlength(a.product, font=ft)
        d.text(((W - tw) / 2, 830), a.product, font=ft, fill=(255, 255, 255, int(255 * card)))
        ft2 = font(30, 2)
        tw2 = d.textlength(a.tagline, font=ft2)
        d.text(((W - tw2) / 2, 915), a.tagline, font=ft2, fill=(235, 238, 240, int(255 * card)))
        ft3 = font(40)
        tw3 = d.textlength(a.cta, font=ft3)
        d.rounded_rectangle(((W - tw3) / 2 - 90, 985, (W + tw3) / 2 + 90, 1075), 16, fill=(94, 140, 58, int(255 * card)))
        d.text(((W - tw3) / 2, 1005), a.cta, font=ft3, fill=(255, 255, 255, int(255 * card)))
        return Image.alpha_composite(f.convert('RGBA'), ov).convert('RGB')

    ed = dur(a.ending)
    nv = dur(a.end_voice)
    voice_at = a.card_at + 0.15
    hold = max(0.5, voice_at + nv + 0.45 - ed)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.ending, '-vf', f'fps={FPS},scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    fs = W * H * 3
    frames = [Image.frombytes('RGB', (W, H), raw[i:i + fs]) for i in range(0, len(raw) - fs + 1, fs)]
    ending_v = os.path.join(work, 'ending-v.mp4')
    ending_wav = os.path.join(work, 'ending.wav')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', ending_v], stdin=subprocess.PIPE)
    for k, f in enumerate(frames):
        ff.stdin.write(overlay(f, max(0.0, min(1.0, (k / FPS - a.card_at) / 0.45))).tobytes())
    last = overlay(frames[-1], 1.0)
    for _ in range(round(hold * FPS)):
        ff.stdin.write(last.tobytes())
    ff.stdin.close()
    ff.wait()
    tot = len(frames) / FPS + round(hold * FPS) / FPS
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.ending, '-i', a.end_voice, '-filter_complex',
                    f'[0:a]aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16[a0];[1:a]adelay={int(voice_at * 1000)}:all=1,loudnorm=I=-16[a1];'
                    f'[a0][a1]amix=inputs=2:normalize=0,apad=whole_dur={tot:.3f},atrim=0:{tot:.3f}[out]',
                    '-map', '[out]', '-ar', '44100', '-ac', '2', ending_wav], check=True)
    norm = f'fps={FPS},scale={W}:{H},setsar=1'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.front, '-i', os.path.join(a.demo_dir, 'demo.mp4'), '-i', os.path.join(a.demo_dir, 'demo.wav'),
                    '-i', ending_v, '-i', ending_wav, '-filter_complex',
                    f'[0:v]{norm}[v0];[1:v]setsar=1[v1];[3:v]setsar=1[v2];[0:a]aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16[a0];'
                    f'[2:a]loudnorm=I=-16[a1];[v0][a0][v1][a1][v2][4:a]concat=n=3:v=1:a=1[v][a]',
                    '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '19', '-c:a', 'aac', '-b:a', '160k',
                    '-movflags', '+faststart', a.out], check=True)
    print(a.out, round(dur(a.out), 2))


if __name__ == '__main__':
    main()
