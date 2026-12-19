#!/usr/bin/env python3
"""튜토리얼에 넣은 유튜브 영상 ID 가 모두 실제 영상인지 — oEmbed 로 확인한다(공개·일부 공개 모두 200).

    python3 check_youtube_ids.py <videos.json 또는 results.json> …

{key: {"id": …}} 모양의 JSON 이면 된다. 하나라도 200 이 아니면 종료 코드 1.
(손으로 옮긴 ID 의 l/I 같은 실수를 여기서 잡는다.)
"""
import json
import sys
import urllib.request


def status(vid):
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"
    try:
        return urllib.request.urlopen(url, timeout=20).status
    except Exception as e:  # noqa: BLE001
        return getattr(e, "code", str(e))


def main():
    bad = []
    n = 0
    for path in sys.argv[1:]:
        for key, v in json.load(open(path, encoding="utf-8")).items():
            n += 1
            s = status(v["id"])
            if s != 200:
                bad.append((path, key, v["id"], s))
    print(f"{n} ids, not OK: {bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
