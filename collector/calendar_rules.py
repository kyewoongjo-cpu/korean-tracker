"""선수 목록을 새로 찾아도 되는 기간인지 판단 (config/windows.json)."""
import datetime as dt

from .common import ROOT, load


def windows():
    return load(ROOT / "config" / "windows.json", {}) or {}


def in_range(day, start, end):
    md = day.strftime("%m-%d")
    return start <= md <= end if start <= end else (md >= start or md <= end)


def window_open(sport, key="default", day=None, rules=None):
    r = (rules if rules is not None else windows()).get(sport, {})
    ranges = r.get(key) or r.get("default")
    if not ranges:
        return True  # 규칙이 없으면 항상 갱신
    return any(in_range(day or dt.date.today(), a, b) for a, b in ranges)
