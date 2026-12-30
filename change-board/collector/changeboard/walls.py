"""(v1.30) 고객 비공개 저장소의 글이 다른 저장소의 카드 · 판정에 섞이지 않게 가른다."""


class Walls:
    """repos.json 의 `customer_private: true` 저장소는 제 저장소 안에서만 서로 볼 수 있다(판정 재료 · 기다림 기록)."""

    def __init__(self, repos):
        self.private = {r["short"] for r in repos if r.get("customer_private")}

    def same_room(self, a, b):
        """key · 약칭 두 개를 한 판정 · 한 기록에 함께 둬도 되는지(b 가 없으면 공용 자리 — 비공개 저장소는 안 됨)."""
        a, b = ((x or "").split("/")[0] for x in (a, b))
        return a == b or not ({a, b} & self.private)
