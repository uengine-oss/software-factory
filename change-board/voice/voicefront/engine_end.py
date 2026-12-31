"""엔진 연결이 끝난 까닭 — 오류 코드(없으면 닫힘 코드 · HTTP 상태)로만 가른다. 오류 글의 낱말은 보지 않고, 글은 화면에 내지 않는다.

OpenAI 의 오류 글에는 키의 앞뒤 몇 글자가 들어 있을 수 있다 → 화면 글은 여기서 정한 것만 쓰고, 기록에는 코드만 남긴다(scrub 은 그 밖의 글에)."""
from __future__ import annotations

import json
import re
from typing import Any

EXPIRED, INVALID, QUOTA, RATE, DENIED, LOST = "key-expired", "key-invalid", "quota", "rate", "denied", "lost"
CODES = {
    "expired_secret_key": EXPIRED, "expired_api_key": EXPIRED, "token_expired": EXPIRED,
    "invalid_api_key": INVALID, "invalid_secret_key": INVALID, "missing_api_key": INVALID, "account_deactivated": INVALID, "invalid_authentication": INVALID,
    "insufficient_quota": QUOTA, "billing_hard_limit_reached": QUOTA, "billing_not_active": QUOTA, "quota_exceeded": QUOTA,
    "rate_limit_exceeded": RATE,
    "permission_denied": DENIED, "insufficient_permissions": DENIED, "missing_scope": DENIED, "model_not_found": DENIED,
    "unsupported_country_region_territory": DENIED, "organization_must_be_verified": DENIED, "ip_not_authorized": DENIED,
}
TYPES = {"authentication_error": INVALID, "insufficient_quota": QUOTA, "permission_error": DENIED}
STATUS = {401: INVALID, 403: DENIED, 404: DENIED, 429: RATE, 3000: INVALID, 3003: DENIED}  # HTTP 상태 · WebSocket 닫힘 코드(3000 = 인증 안 됨)
FINAL = {EXPIRED, INVALID, QUOTA, DENIED}  # 다시 이어도 같은 까닭으로 닫힌다

TEXT = {
    EXPIRED: "OpenAI 키가 만료돼 실시간 대화가 끝났어요. 새 키로 바꾸고 음성 대화 프로그램을 다시 실행해 주세요.",
    INVALID: "OpenAI 키가 맞지 않아 실시간 대화를 할 수 없어요. 올바른 키를 넣고 음성 대화 프로그램을 다시 실행해 주세요.",
    QUOTA: "OpenAI 잔액이 없거나 사용 한도에 도달해 실시간 대화를 할 수 없어요. OpenAI 결제 설정에서 충전하거나 한도를 늘린 뒤 다시 연결해 주세요.",
    DENIED: "이 OpenAI 키에 실시간 대화 모델을 쓸 권한이 없거나 모델 이름이 잘못됐어요. 키의 권한이나 모델 설정을 고치고 음성 대화 프로그램을 다시 실행해 주세요.",
    RATE: "OpenAI에 요청이 몰려 실시간 대화가 끊겼어요. 잠시 뒤 다시 연결해 주세요.",
    LOST: "실시간 대화 연결이 끊겼어요. 「눌러서 말하기」를 눌러 다시 연결해 주세요.",
}
ONCE = {  # 대화는 이어지는 오류
    RATE: "OpenAI에 요청이 몰려 이번에는 답하지 못했어요. 잠시 뒤 같은 말을 다시 해 주세요.",
    "renew": "OpenAI에 다시 연결하지 못했어요. 30초마다 자동으로 다시 연결해요. 연결될 때까지 하신 말은 AI CTO가 듣지 못해요.",
    "": "이번에는 답하지 못했어요. 같은 말을 다시 해 주세요.",
}
KEYISH = re.compile(r"\b(?:sk|ek|pk)-[^\s\"',;)]+")


def scrub(text: Any) -> str:
    """키처럼 생긴 것을 통째로 가린다 — 가운데가 별표로 가려져 앞뒤만 남은 것도(board.mask 는 온전한 키만 가린다)."""
    return KEYISH.sub("[비밀값 가림]", str(text or ""))


def kind_of(code: Any = "", etype: Any = "", status: Any = None) -> str:
    """코드 → 종류 → 상태 차례로 본다. 모르면 LOST."""
    return CODES.get(str(code or "")) or TYPES.get(str(etype or "")) or STATUS.get(status if isinstance(status, int) else 0) or LOST


def of_exception(e: BaseException) -> tuple[str, str] | None:
    """연결 · 보내기 예외 → (종류, 코드). 연결과 관계없는 예외면 None."""
    r = getattr(e, "response", None)
    status = getattr(r, "status_code", None)
    if isinstance(status, int):  # 연결을 여는 때 거절됨
        code = etype = ""
        try:
            err = json.loads(bytes(getattr(r, "body", b"") or b"")).get("error") or {}
            code, etype = str(err.get("code") or ""), str(err.get("type") or "")
        except (ValueError, AttributeError, TypeError):
            pass
        return kind_of(code, etype, status), code or f"http-{status}"
    if hasattr(e, "rcvd") and hasattr(e, "sent"):  # 닫힌 연결
        got = e.rcvd
        if got is None:
            return LOST, "closed"
        code = str(getattr(got, "reason", "") or "").rsplit(".", 1)[-1]  # OpenAI 는 닫는 까닭에 「invalid_request_error.expired_secret_key」 꼴의 코드를 싣는다
        code = code if code in CODES else ""
        return kind_of(code, "", got.code), code or f"close-{got.code}"
    if isinstance(e, (OSError, TimeoutError)):
        return LOST, type(e).__name__
    return None


class Merged:
    """되풀이되는 오류를 한 줄로 — 처음 것은 바로, 그 뒤는 수만 센다. 화면에는 수가 바뀐 것을 2초에 한 번까지만 알린다."""

    def __init__(self, clock, gap: float = 2.0):
        self.clock, self.gap = clock, gap
        self.rows: dict[str, dict] = {}

    def add(self, key: str) -> tuple[bool, bool, int]:
        """(처음인가, 화면에 알릴 때인가, 지금까지 수)"""
        now = self.clock()
        row = self.rows.get(key)
        if row is None:
            if len(self.rows) > 100:
                self.rows.pop(next(iter(self.rows)))
            self.rows[key] = {"n": 1, "at": now}
            return True, True, 1
        row["n"] += 1
        show = now - row["at"] >= self.gap
        if show:
            row["at"] = now
        return False, show, row["n"]

    def repeated(self) -> dict[str, int]:
        return {k: r["n"] for k, r in self.rows.items() if r["n"] > 1}


class QuietLog:
    """터미널 기록(loguru filter) — 같은 자리의 같은 줄이 1분 안에 되풀이되면 처음 것만 남긴다. 키처럼 생긴 것은 가린다."""

    def __init__(self, clock, window: float = 60.0):
        self.clock, self.window = clock, window
        self.seen: dict[tuple, list] = {}

    def __call__(self, record) -> bool:
        record["message"] = scrub(record["message"])
        if record["level"].no < 30:
            return True
        now, k = self.clock(), (record["name"], record["line"], record["message"][:300])
        row = self.seen.get(k)
        if row and now - row[0] < self.window:
            row[1] += 1
            return False
        if row and row[1]:
            record["message"] += f"  (앞의 같은 줄 {row[1]}번 더)"
        if len(self.seen) > 500:
            self.seen.clear()
        self.seen[k] = [now, 0]
        return True
