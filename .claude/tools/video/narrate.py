#!/usr/bin/env python3
"""ElevenLabs 나레이션(유료) — narration.json → <out-dir>/scene-NN.wav + durations.json. edit.py · build.py 가 부른다.

    python3 narrate.py --script narration.json --out-dir <폴더> [--lang ko|en] [--voice-id <id>] [--env-file <.env>] [--force]

narration.json = [{"scene": 1, "text": "..."}, ...]
키: ELEVENLABS_API_KEY — 환경변수나 프로젝트 .env(--env-file 로 바꿀 수 있다)에서만 읽는다. 값은 출력하지도 파일에 쓰지도 않는다.
목소리: --voice-id, 없으면 EDIT_VOICE → (영어면 ELEVENLABS_VOICE_ID_EN) → ELEVENLABS_VOICE_ID.
모델 · 목소리 설정: video.config.json 의 narration.model(기본 eleven_multilingual_v2) · narration.settings.
앞뒤 장면의 글을 previous_text / next_text 로 함께 보내 장면 사이 억양이 끊기지 않게 한다.
글 · 목소리 · 모델이 같은 장면은 다시 만들지 않는다(texts.json 에 지문). --force 면 모두 다시.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import videocfg as C  # noqa: E402

MODEL = C.cfg("narration.model", "eleven_multilingual_v2")
SETTINGS = C.cfg("narration.settings", {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True})


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=noprint_wrappers=1:nokey=1", path], capture_output=True, text=True).stdout.strip()
    return round(float(out), 3)


def synth(key, voice, text, prev_text, next_text):
    body = {"text": text, "model_id": MODEL, "voice_settings": SETTINGS}
    if prev_text:
        body["previous_text"] = prev_text
    if next_text:
        body["next_text"] = next_text
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
        data=json.dumps(body).encode("utf-8"),
        headers={"xi-api-key": key, "content-type": "application/json", "accept": "audio/mpeg"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as res:
            return res.read()
    except urllib.error.HTTPError as err:
        raise SystemExit(f"ElevenLabs {err.code}: {err.read()[:300].decode('utf-8', 'ignore')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--lang", default="ko")
    ap.add_argument("--env-file")
    ap.add_argument("--voice-id")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.env_file:
        os.environ["VIDEO_ENV_FILE"] = a.env_file

    voice = a.voice_id or C.voice_id(a.lang)
    if C.unset(voice):
        raise SystemExit("나레이션 목소리가 없습니다: .env 에 ELEVENLABS_VOICE_ID(영어는 ELEVENLABS_VOICE_ID_EN)를 넣거나 --voice-id <id>")
    scenes = sorted(json.load(open(a.script, encoding="utf-8")), key=lambda s: s["scene"])
    os.makedirs(a.out_dir, exist_ok=True)
    stamp_path = os.path.join(a.out_dir, "texts.json")
    stamps = json.load(open(stamp_path)) if os.path.exists(stamp_path) and not a.force else {}
    digest = lambda text: hashlib.sha256(f"{voice}|{MODEL}|{text}".encode()).hexdigest()
    todo = [s for s in scenes if stamps.get(str(s["scene"])) != digest(s["text"])
            or not os.path.exists(os.path.join(a.out_dir, f"scene-{s['scene']:02d}.wav"))]
    if todo:  # 돈이 드는 만큼을 먼저 보인다
        print(f"새로 만들 장면 {len(todo)}개 · {sum(len(s['text']) for s in todo)}자 (다시 쓰는 장면 {len(scenes) - len(todo)}개)")
    key = None

    durations = []
    for i, s in enumerate(scenes):
        n, text = s["scene"], s["text"]
        wav = os.path.join(a.out_dir, f"scene-{n:02d}.wav")
        if s in todo:
            if key is None:
                key = C.env("ELEVENLABS_API_KEY")
                if not key:
                    raise SystemExit(f"ELEVENLABS_API_KEY 가 없습니다({C.env_file()} 또는 환경변수)")
            prev_text = scenes[i - 1]["text"] if i > 0 else ""
            next_text = scenes[i + 1]["text"] if i + 1 < len(scenes) else ""
            mp3 = wav[:-4] + ".mp3"
            with open(mp3, "wb") as f:
                f.write(synth(key, voice, text, prev_text, next_text))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ar", "44100", "-ac", "1", wav], check=True)
            os.remove(mp3)
            stamps[str(n)] = digest(text)
            json.dump(stamps, open(stamp_path, "w"))
            status = "new"
        else:
            status = "reused"
        d = duration(wav)
        durations.append({"scene": n, "duration": d, "file": os.path.basename(wav)})
        print(f"scene {n:02d}  {d:6.2f}s  {len(text):4d} chars  {status}")

    json.dump(durations, open(os.path.join(a.out_dir, "durations.json"), "w"), ensure_ascii=False, indent=1)
    total = sum(d["duration"] for d in durations)
    print(f"total {total:.1f}s ({total / 60:.1f} min) · {sum(len(s['text']) for s in scenes) / total:.1f} chars/s")


if __name__ == "__main__":
    main()
