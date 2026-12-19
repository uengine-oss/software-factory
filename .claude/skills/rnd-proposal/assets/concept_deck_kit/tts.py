# -*- coding: utf-8 -*-
import os, sys, json, subprocess, hashlib
from openai import OpenAI
from narration import NARR

def load_env(p=None):
    # OPENAI_API_KEY 가 든 .env 경로: 인수 → 환경 변수 OPENAI_ENV_FILE → 현재 폴더 .env
    p = p or os.environ.get("OPENAI_ENV_FILE") or ".env"
    if not os.path.exists(p):
        raise SystemExit(f"{p} 가 없습니다. OPENAI_ENV_FILE 로 OPENAI_API_KEY 가 든 .env 경로를 주세요.")
    d = {}
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line: continue
        k, v = line.split("=", 1)
        d[k.strip()] = v.strip().strip('"').strip("'")
    return d

VOICE = "onyx"
MODEL = "gpt-4o-mini-tts"
INSTR = ("차분하고 신뢰감 있는 한국어 브리핑 톤으로 또박또박 읽어 주세요. "
         "기술 설명이므로 서두르지 말고, 문장 사이에 자연스러운 쉼을 두세요. "
         "과장된 억양 없이 담담하게 읽어 주세요.")

def dur(path):
    r = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
                        "-of","default=nw=1:nk=1", path], capture_output=True, text=True)
    return float(r.stdout.strip())

def main(only=None):
    env = load_env()
    client = OpenAI(api_key=env["OPENAI_API_KEY"], base_url=env.get("OPENAI_BASE_URL"))
    os.makedirs("audio", exist_ok=True)
    manifest = {}
    if os.path.exists("audio/manifest.json"):
        manifest = json.load(open("audio/manifest.json"))
    total = 0.0
    for sid, stages in NARR.items():
        if only and sid not in only: continue
        for i, text in enumerate(stages, 1):
            key = f"{sid}_{i}"
            path = f"audio/{key}.mp3"
            h = hashlib.sha1((VOICE + MODEL + text).encode()).hexdigest()[:12]
            if os.path.exists(path) and manifest.get(key, {}).get("h") == h:
                d = manifest[key]["d"]
            else:
                with client.audio.speech.with_streaming_response.create(
                        model=MODEL, voice=VOICE, input=text,
                        instructions=INSTR, response_format="mp3") as r:
                    r.stream_to_file(path)
                d = dur(path)
                manifest[key] = {"h": h, "d": round(d, 2), "chars": len(text)}
                print(f"  ✓ {key}  {d:5.1f}s  ({len(text)}자)")
            total += d
        json.dump(manifest, open("audio/manifest.json","w"), ensure_ascii=False, indent=1)
    print(f"\n총 {len(manifest)}개 · {total/60:.1f}분")

if __name__ == "__main__":
    main(sys.argv[1:] or None)
