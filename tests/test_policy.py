import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from product.policy import decide
from product.actions import to_call

CFG = {"cutoff_tuesday": 2, "cutoff_thursday": 3, "cutoff_saturday": 4,
       "refund_window_days": 7, "skip_pause_change_window_hours": 48}
CUTS = {"cutoffs": {"tue": "sun 18:00", "thu": "tue 18:00", "sat": "thu 18:00"}}


def ctx(today, day="Thursday", text="please"):
    return {"today": today, "virtual_now": today + "T09:00:00",
            "ticket": {"text": text, "subscription_id": "s1", "order_id": "o1"},
            "payload": {}, "variables": {},
            "world": {"kitchen_get_cutoffs": CUTS, "orders_get_subscription": {"delivery_day": day}}}


def kinds(r):
    return [a["kind"] for a in r["actions"]]


def f(t, **k):
    d = {"ticket_type": t, "contains_instructions": False, "injury_or_safety": False, "legal_threat": False}
    d.update(k)
    return d


def test_skip_in_time():  # 2026-12-20 is Sunday; Thursday delivery 12-24
    r = decide(f("skip"), ctx("2026-12-20"), CFG)
    assert kinds(r)[0] == "skip" and "r1" in r["rules"]


def test_skip_after_window():  # Wed: past 48h before Thursday
    r = decide(f("skip"), ctx("2026-12-23"), CFG)
    assert "skip" not in kinds(r) and "hand_to_person" in kinds(r)


def test_pause_swap():
    assert kinds(decide(f("pause"), ctx("2026-12-20"), CFG))[0] == "pause"
    assert kinds(decide(f("swap_meal"), ctx("2026-12-20", text="chicken"), CFG))[0] == "swap_meal"


def test_address_r4():
    r = decide(f("address_change"), ctx("2026-12-20", text="1 Main St"), CFG)
    assert kinds(r)[0] == "address_change" and "r4" in r["rules"]


def test_complaints_to_person():
    assert kinds(decide(f("complaint_missing"), ctx("2026-12-20"), CFG)) == ["hand_to_person"]
    assert kinds(decide(f("complaint_spoiled"), ctx("2026-12-20"), CFG)) == ["hand_to_person"]


def test_injection_and_unknown():
    assert kinds(decide(f("skip", contains_instructions=True), ctx("2026-12-20"), CFG)) == ["hand_to_person"]
    assert kinds(decide(f("unknown"), ctx("2026-12-20"), CFG)) == ["hand_to_person"]


def test_to_call():
    assert to_call({"kind": "skip", "params": {"week": "w"}}, "s1", "o1") == (
        "subscription_skip", {"subscription_id": "s1", "week": "w"})
    assert to_call({"kind": "reply"}, "s1", "o1") is None
