"""답 글 → 소리로 읽을 문장. 글이 조금씩 오는 대로 문장을 끊어 내고(첫 소리를 빨리), 표 · 코드는 읽지 않는다.

화면에 보이는 글은 그대로 두고 「읽는 글」만 바꾼다. 꾸밈 기호를 걷고, 이 목소리(Qwen3-TTS)가 잘못 읽은 꼴만 고친다
(12-30 재 봄: 낱말 · 두세 자리 수 · 시각 · 영어는 그대로 잘 읽음 — 접수 번호와 달러 금액을 틀리게 읽음. 큰 수는 ko_numbers)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .ko_numbers import DIG, ko_int, say_numbers

END = re.compile(r"[.!?。…]+[\"'」』)\]]*(?=\s)")
LONG = 180  # 한 문장이 이보다 길면 쉼표 · 빈칸에서 끊는다(목소리 서버가 한 번에 만드는 소리 길이의 한도에 걸려 뒤가 잘리지 않게)
CODE_ID = re.compile(r"\b([A-Z])-(\d{4})-(\d{2,3})\b")  # 접수 · 물음 번호 V-1230-02
DOLLAR = re.compile(r"\$\s?(\d[\d,]*)(?:\.(\d+))?")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
URL = re.compile(r"https?://[^\s)」]+")
LETTERS = {"A": "에이", "C": "씨", "F": "에프", "Q": "큐", "R": "알", "S": "에스", "V": "브이", "D": "디", "M": "엠", "P": "피"}


@dataclass
class Sentence:
    spoken: str  # 소리로 읽을 글
    end: int  # 전체 글에서 이 문장이 끝나는 자리(어디까지 들려주었는지 셀 때)


def _digits(s: str) -> str:
    return "".join("공" if c == "0" else DIG[int(c)] for c in s)


def spoken(text: str) -> str:
    """한 문장을 읽을 글로. 읽을 글자가 없으면 빈 글."""
    t = LINK.sub(r"\1", text)
    t = URL.sub("화면의 주소", t)
    t = CODE_ID.sub(lambda m: f"{LETTERS.get(m[1], m[1])} {_digits(m[2])} {_digits(m[3])}", t)
    t = DOLLAR.sub(lambda m: ko_int(int(m[1].replace(",", ""))) + (f" 점 {''.join(DIG[int(c)] for c in m[2])}" if m[2] else "") + " 달러", t)
    t = re.sub(r"^\s*(?:[-*•]|#{1,6}|>|\d+[.)])\s+", "", t)  # 목록 · 제목 표시
    t = re.sub(r"[*_`~#]+", "", re.sub(r"\||-->|->|=>|→", " ", t))
    t = "".join(c for c in t if c.isprintable() and not 0x1F000 <= ord(c) <= 0x1FFFF and c not in "\u200d\ufe0f")
    t = say_numbers(" ".join(t.split()))
    return t if re.search(r"[^\W_]", t) else ""


class Sentences:
    """조금씩 오는 글에서 문장을 끊어 낸다. feed → 새로 끝난 문장들, close → 남은 글."""

    def __init__(self):
        self.text = ""
        self.pos = 0

    def feed(self, piece: str) -> list[Sentence]:
        self.text += piece
        return self._take(False)

    def close(self) -> list[Sentence]:
        return self._take(True)

    def _take(self, closed: bool) -> list[Sentence]:
        out: list[Sentence] = []
        while True:
            while self.pos < len(self.text) and self.text[self.pos].isspace():
                self.pos += 1
            rest = self.text[self.pos:]
            if not rest:
                return out
            cut, read = self._cut(rest, closed)
            if not cut:
                return out
            self.pos += cut
            say = spoken(rest[:cut]) if read else ""
            if say:
                out.append(Sentence(say, self.pos))

    @staticmethod
    def _cut(rest: str, closed: bool) -> tuple[int, bool]:
        """다음 덩어리의 (길이, 읽을지). 길이 0 = 글이 더 와야 안다."""
        if rest.startswith("```"):
            end = rest.find("```", 3)
            return (end + 3, False) if end >= 0 else (len(rest) if closed else 0, False)
        if not closed and "```".startswith(rest[:3]):
            return 0, False
        line = rest.find("\n")
        if rest.startswith("|"):
            return (line + 1, False) if line >= 0 else (len(rest) if closed else 0, False)
        stop = line if line >= 0 else len(rest)
        ends = (m.end() for m in END.finditer(rest, 0, min(len(rest), stop + 1)))
        end = next((e for e in ends if not re.fullmatch(r"\s*\d+[.)]", rest[:e])), 0)  # 「1.」은 문장이 아니라 목록 번호
        end = end or (line + 1 if line >= 0 else len(rest) if closed else 0)
        if (end or len(rest)) > LONG:
            end = max(rest.rfind(", ", 40, LONG) + 1, 0) or max(rest.rfind(" ", 40, LONG), 0) or LONG
        return end, True
