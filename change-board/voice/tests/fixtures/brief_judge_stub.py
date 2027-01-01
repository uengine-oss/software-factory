"""시험용 말 판정 — `claude -p … --output-format json` 자리(BRIEFING_SAY_CLAUDE). 물음의 <말>…</말> 을 정해 둔 답으로 바꾼다(모델 부르지 않음).
BRIEF_JUDGE_LOG 가 있으면 받은 말을 한 줄씩 남긴다."""
import json
import os
import re
import sys

SAID = {"다음 거 보자": ("next", None), "자세히 보자": ("detail", None), "어떻게 구현했는지 보자": ("how", None), "휴지통 만든 거 보여 줘": ("goto", 4), "위로": ("up", None),
        "링크는 언제까지 열려 있어?": ("ask", None), "누가 열었는지도 알 수 있어?": ("ask", None), "이 금고 앱은 누가 써?": ("ask", None), "지금까지 진행된 보고 좀 보자": ("start", None)}

prompt = sys.stdin.read()
text = re.search(r"<말>(.*?)</말>", prompt, re.S).group(1)
act, n = next((v for k, v in SAID.items() if k.rstrip("?") == text.rstrip("?")), ("other", None))
if "act" not in prompt or ("start" == act) != ("가상 직원이 발표하듯" in prompt):
    act, n = "other", None
if os.environ.get("BRIEF_JUDGE_LOG"):
    with open(os.environ["BRIEF_JUDGE_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"text": text, "act": act}, ensure_ascii=False) + "\n")
print(json.dumps({"result": json.dumps({"act": act, "n": n}), "total_cost_usd": 0.001, "is_error": False}, ensure_ascii=False))
