"""공통 도구: 파일 읽기/쓰기, 요청 재시도, 한국 선수 판별, 호출 예산"""
import datetime as dt
import json
import os
import pathlib
import re
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "web" / "data"
CACHE = ROOT / "cache"
for _d in (DATA, DATA / "players", DATA / "standings", CACHE):
    _d.mkdir(parents=True, exist_ok=True)

def _load_env():
    """내 컴퓨터에서 실행할 때 .env 파일의 키를 읽음(GitHub 에서는 Secrets 사용)."""
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()

KOREA = {"south korea", "korea republic", "republic of korea", "korea", "대한민국", "kor"}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def age_hours(iso):
    """ISO 시각으로부터 몇 시간 지났는지. 없으면 아주 큰 값."""
    if not iso:
        return 10**6
    try:
        t = dt.datetime.fromisoformat(iso)
        return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 3600
    except ValueError:
        return 10**6


def log(*a):
    print("[collector]", *a, flush=True)


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def is_korean(nationality):
    """'South-Korea', 'Korea Republic', '대한민국' 등 표기 차이를 모두 인정. 북한은 제외."""
    if not nationality:
        return False
    n = re.sub(r"[-_]", " ", str(nationality)).strip().lower()
    return n in KOREA


def load(path, default=None):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def save(path, obj):
    """임시 파일에 쓴 뒤 교체(쓰다가 끊겨도 기존 파일이 깨지지 않게)."""
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(p)


def http_json(url, params=None, headers=None, method="GET", data=None, retries=3, pause=0.25):
    last = None
    for i in range(retries):
        try:
            r = requests.request(method, url, params=params, headers=headers, data=data, timeout=30)
            if r.status_code == 429:
                time.sleep(5 * (i + 1))
                continue
            r.raise_for_status()
            time.sleep(pause)
            return r.json()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    safe_err = re.sub(r"(key=)[^&\s]+", r"\1***", str(last))
    raise RuntimeError(f"요청 실패: {url} ({safe_err})")


class Budget:
    """API 호출 횟수 예산."""

    def __init__(self, n):
        self.left = int(n)
        self.used = 0

    def use(self, k=1):
        if self.left < k:
            return False
        self.left -= k
        self.used += k
        return True


KO_NAMES = load(ROOT / "config" / "names_ko.json", {}) or {}


def ko_name(*variants, pid=None):
    """영문 이름 변형들로 한글 이름 찾기. 못 찾으면 None."""
    if pid and KO_NAMES.get("id:" + str(pid)):
        return KO_NAMES["id:" + str(pid)]
    for v in variants:
        k = norm(v)
        if k and k in KO_NAMES:
            return KO_NAMES[k]
    return None


OVERRIDES = load(ROOT / "config" / "overrides.json", {}) or {}
