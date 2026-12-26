"""에러 난 API 는 한동안 읽지 않는 차단기. 상태는 cache/breaker.json 에 저장."""
import datetime as dt
import os

from .common import CACHE, load, log, save

PATH = CACHE / "breaker.json"
# config.json 의 "sources" 로 켜고 끔. API-Football 은 계정 정지 해제 전까지 꺼 둠
DEFAULTS = {"soccer": False}
HARD = ("suspended", "401", "403", "unauthorized", "forbidden", "invalid key", "access")


def now():
    return dt.datetime.now(dt.timezone.utc)


def allowed(name, cfg, env=None):
    env = os.environ if env is None else env
    src = cfg.get("sources", {})
    if name == "soccer":  # = API-Football
        if not src.get("api_football", DEFAULTS["soccer"]):
            return False
        # 여러 사용자가 IP 를 같이 쓰는 GitHub 서버에서는 호출하지 않음(정지 위험)
        if env.get("GITHUB_ACTIONS") and not src.get("api_football_on_github", False):
            return False
    until = (load(PATH, {}) or {}).get(name, {}).get("until")
    return not until or dt.datetime.fromisoformat(until) <= now()


def ok(name):
    state = load(PATH, {}) or {}
    if state.pop(name, None) is not None:
        save(PATH, state)


def fail(name, err):
    state = load(PATH, {}) or {}
    cur = state.get(name, {})
    cur["fails"] = cur.get("fails", 0) + 1
    cur["error"] = str(err)[:200]
    hours = 24 * 7 if any(w in str(err).lower() for w in HARD) else (24 if cur["fails"] >= 3 else 0)
    if hours:
        cur["until"] = (now() + dt.timedelta(hours=hours)).isoformat()
        log(f"'{name}' 은(는) {hours}시간 동안 읽지 않아요:", cur["error"])
    state[name] = cur
    save(PATH, state)
