# -*- coding: utf-8 -*-
"""개념 설명 슬라이드 → 나레이션 동기화 동영상"""
import os, json, time, glob, shutil, subprocess as sp
from playwright.sync_api import sync_playwright
from narration import NARR

OUT = "../video"
LEAD, TAIL, PAD = 1.0, 1.2, 0.35     # 리드인 / 꼬리 / 세그먼트 간 여유
W, H, FPS = 1600, 900, 30

def run(cmd):
    r = sp.run(cmd, capture_output=True, text=True)
    if r.returncode: raise RuntimeError(" ".join(cmd[:6]) + "\n" + r.stderr[-1500:])
    return r

def dur(p):
    return float(run(["ffprobe","-v","error","-show_entries","format=duration",
                      "-of","default=nw=1:nk=1", p]).stdout.strip())

LEADS = {}

def record(order, man):
    os.makedirs(f"{OUT}/raw", exist_ok=True)
    if os.path.exists(f"{OUT}/raw/leads.json"):
        LEADS.update(json.load(open(f"{OUT}/raw/leads.json")))
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--force-color-profile=srgb","--font-render-hinting=none"])
        for sid, idx, stages in order:
            tgt = f"{OUT}/raw/{sid}.webm"
            if os.path.exists(tgt): print(f"  = {sid} (재사용)"); continue
            ctx = b.new_context(viewport={"width":W,"height":H}, device_scale_factor=1,
                                record_video_dir=f"{OUT}/raw/tmp",
                                record_video_size={"width":W,"height":H})
            tp = time.monotonic()
            pg = ctx.new_page()
            pg.goto("file://" + os.path.abspath("deck.html") + f"#rec,s={idx}")
            pg.wait_for_timeout(900)
            pg.evaluate(f"deck.goto({idx},1)")
            t0 = time.monotonic(); LEADS[sid] = round(t0 - tp, 3); acc = LEAD
            time.sleep(LEAD)
            for k in range(1, stages+1):
                if k > 1: pg.evaluate(f"deck.stage={k}")
                acc += man[f"{sid}_{k}"]["d"] + PAD
                slp = acc - (time.monotonic() - t0)
                if slp > 0: time.sleep(slp)
            time.sleep(TAIL)
            v = pg.video
            ctx.close()
            shutil.move(v.path(), tgt)
            json.dump(LEADS, open(f"{OUT}/raw/leads.json","w"), indent=1)
            print(f"  ✓ {sid}  {dur(tgt):5.1f}s  (lead {LEADS[sid]:.2f}s)")
        b.close()
    shutil.rmtree(f"{OUT}/raw/tmp", ignore_errors=True)

def build_audio(order, man):
    os.makedirs(f"{OUT}/aud", exist_ok=True)
    sil = f"{OUT}/aud/_sil.m4a"
    if not os.path.exists(sil):
        run(["ffmpeg","-y","-loglevel","error","-f","lavfi","-i",
             "anullsrc=r=48000:cl=stereo","-t","0.05","-c:a","aac","-b:a","160k", sil])
    for sid, idx, stages in order:
        out = f"{OUT}/aud/{sid}.m4a"
        parts = []
        for k in range(1, stages+1):
            parts.append((f"audio/{sid}_{k}.mp3", man[f"{sid}_{k}"]["d"]))
        # lead 무음 + [세그먼트 + PAD 무음] ... + tail 무음
        f = [f"anullsrc=r=48000:cl=stereo:d={LEAD}"]
        ins, fl, n = [], [], 0
        cmd = ["ffmpeg","-y","-loglevel","error"]
        cmd += ["-f","lavfi","-t",str(LEAD),"-i","anullsrc=r=48000:cl=stereo"]; n += 1
        for p_, d in parts:
            cmd += ["-i", p_]; n += 1
            cmd += ["-f","lavfi","-t",str(PAD),"-i","anullsrc=r=48000:cl=stereo"]; n += 1
        cmd += ["-f","lavfi","-t",str(TAIL),"-i","anullsrc=r=48000:cl=stereo"]; n += 1
        chain = "".join(f"[{i}:a]" for i in range(n)) + f"concat=n={n}:v=0:a=1[a]"
        cmd += ["-filter_complex", chain, "-map","[a]","-c:a","aac","-b:a","160k","-ar","48000", out]
        run(cmd)
    print("  ✓ 오디오 트랙 생성")

def mux(order):
    os.makedirs(f"{OUT}/seg", exist_ok=True)
    if os.path.exists(f"{OUT}/raw/leads.json"):
        LEADS.update(json.load(open(f"{OUT}/raw/leads.json")))
    segs = []
    for sid, idx, stages in order:
        v, a = f"{OUT}/raw/{sid}.webm", f"{OUT}/aud/{sid}.m4a"
        o = f"{OUT}/seg/{sid}.mp4"
        ad, vd = dur(a), dur(v)
        lead = min(LEADS.get(sid, 1.4), max(0.0, vd - ad))
        # 녹화 리드인을 잘라내고, 오디오 길이에 맞춰 마지막 프레임을 늘려 맞춤
        run(["ffmpeg","-y","-loglevel","error","-ss",f"{lead:.3f}","-i",v,"-i",a,
             "-filter_complex", f"[0:v]fps={FPS},scale={W}:{H},tpad=stop_mode=clone:stop_duration=8,"
                                f"trim=0:{ad:.3f},setpts=PTS-STARTPTS[v]",
             "-map","[v]","-map","1:a","-c:v","libx264","-crf","20","-preset","medium",
             "-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart", o])
        segs.append(o); print(f"  ✓ {sid}  영상{vd:5.1f}s / 음성{ad:5.1f}s / 트림{lead:.2f}s → {dur(o):5.1f}s")
    lst = f"{OUT}/seg/list.txt"
    open(lst,"w").write("".join(f"file '{os.path.basename(p)}'\n" for p in segs))
    final = f"{OUT}/" + os.environ.get("DECK_VIDEO_NAME", "아키텍처_개념설명.mp4")
    run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",lst,
         "-c","copy","-movflags","+faststart", final])
    return final

def main():
    man = json.load(open("audio/manifest.json"))
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page()
        pg.goto("file://" + os.path.abspath("deck.html")); pg.wait_for_timeout(500)
        meta = pg.evaluate("window.deck.meta"); b.close()
    order = [(m["id"], i, m["stages"]) for i, m in enumerate(meta)
             if m["kind"] == "concept" and m["id"] in NARR]
    print(f"세그먼트 {len(order)}장")
    print("① 화면 녹화"); record(order, man)
    print("② 오디오 트랙"); build_audio(order, man)
    print("③ 합성"); f = mux(order)
    print(f"\n완성 → {f}  ({dur(f)/60:.1f}분, {os.path.getsize(f)/1024/1024:.0f} MB)")

if __name__ == "__main__":
    main()
