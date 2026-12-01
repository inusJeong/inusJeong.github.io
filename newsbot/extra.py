"""암송·회화 탭 데이터: 둘 다 30일 과정이라 토익처럼 '학습일(day)' 기준으로 돈다.

진도는 발송 성공 시에만 전진하므로, 발송이 빠진 날이 있어도 순서가 밀리지 않는다.
"""
from __future__ import annotations

import json
from functools import lru_cache

from .config import DATA


@lru_cache(maxsize=4)
def _load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def todays_bible(day_index: int) -> dict:
    """성경암송: 일차 1~6의 144구절을 30일에 한 번씩 돈다."""
    days = _load("bible.json")["days"]
    d = days[day_index % len(days)]
    return {**d, "total_days": len(days), "round": day_index // len(days) + 1}


LAMP_TRACKS = ("jeondo", "life", "church")   # 등불노트: 전도·생활·교회


def todays_lamp(day_index: int, tracks: list[str] | None = None) -> list[dict]:
    """등불노트 암송. 고른 갈래마다 30일 순환으로 그날 분량을 돌려준다."""
    bank = _load("lamp.json")["tracks"]
    out = []
    for key in tracks or LAMP_TRACKS:
        t = bank.get(key)
        if not t:
            continue
        days = t["days"]
        d = days[day_index % len(days)]
        out.append({"key": key, "name": t["name"], **d,
                    "total_days": len(days), "round": day_index // len(days) + 1})
    return out


def todays_talk(day_index: int) -> dict:
    """영어 회화: 패턴 1개 + 말하기 연습 + 상황 대화 + 덩어리 표현."""
    days = _load("talk.json")["days"]
    d = days[day_index % len(days)]
    return {**d, "total_days": len(days), "round": day_index // len(days) + 1}
