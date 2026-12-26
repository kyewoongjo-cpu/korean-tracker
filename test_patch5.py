"""python test_patch5.py"""
from collector import breaker, supplements
breaker.PATH = breaker.CACHE / "breaker_test.json"
assert not breaker.allowed("soccer", {}, {})
on = {"sources": {"api_football": True}}
assert breaker.allowed("soccer", on, {}) and not breaker.allowed("soccer", on, {"GITHUB_ACTIONS": "true"})
breaker.fail("baseball", "account suspended")
assert not breaker.allowed("baseball", {}, {})
breaker.ok("baseball"); assert breaker.allowed("baseball", {}, {})
breaker.fail("media", "timeout"); assert breaker.allowed("media", {}, {})
breaker.PATH.unlink()
assert callable(supplements.query_players)
print("✓ 5차 테스트 통과")
