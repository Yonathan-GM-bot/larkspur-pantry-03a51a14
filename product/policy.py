"""Larkspur Pantry support desk policy. Pure, standard library only."""
import re
from datetime import datetime, timedelta

_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_CUT_CONST = {"tue": "cutoff_tuesday", "thu": "cutoff_thursday", "sat": "cutoff_saturday"}


def _person(summary, rules=None):
    return {
        "actions": [{"kind": "hand_to_person", "line_id": None, "amount_cents": 0,
                     "rules": rules or [], "params": {"reason": summary}}],
        "held": [], "rules": rules or [], "summary": summary,
    }


def _pick(ctx, key):
    for src in (ctx.get("payload") or {}, ctx.get("ticket") or {}, ctx.get("variables") or {}):
        v = src.get(key)
        if v:
            return v
    return None


def _day_idx(name):
    n = str(name or "").strip().lower()[:3]
    return _DAYS.index(n) if n in _DAYS else None


def _parse_now(ctx):
    vn = ctx.get("virtual_now")
    try:
        return datetime.fromisoformat(str(vn).replace("Z", "")[:19])
    except (ValueError, TypeError):
        pass
    try:
        return datetime.strptime(str(ctx.get("today")), "%Y-%m-%d")
    except (ValueError, TypeError):
        return None


def _deadline(ctx, cfg, sub, day=None, use_window=True):
    """Return (delivery_date, deadline_datetime) or None. Rules r1 / r4.
    r1: earlier of the 48h window and the packing cutoff; r4: the packing cutoff."""
    now = _parse_now(ctx)
    di = _day_idx((sub or {}).get("delivery_day") or (sub or {}).get("day") or day)
    if now is None or di is None:
        return None
    start = datetime(now.year, now.month, now.day)
    delivery = start + timedelta(days=(di - start.weekday()) % 7)
    key = _DAYS[di]
    cutoff = None
    cuts = ((ctx.get("world") or {}).get("kitchen_get_cutoffs") or {}).get("cutoffs") or {}
    m = re.match(r"^(\w{3})\w*\s+(\d{1,2}):(\d{2})$", str(cuts.get(key, "")).strip().lower())
    if m and m.group(1) in _DAYS:
        ci = _DAYS.index(m.group(1))
        back = (di - ci) % 7
        cutoff = delivery - timedelta(days=back) + timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))
    elif key in _CUT_CONST and cfg.get(_CUT_CONST[key]) is not None:
        cutoff = delivery - timedelta(days=int(cfg[_CUT_CONST[key]])) + timedelta(hours=18)
    if cutoff is None:
        return None
    if not use_window:
        return delivery, cutoff  # r4
    window = delivery - timedelta(hours=int(cfg.get("skip_pause_change_window_hours", 48)))
    return delivery, min(cutoff, window)  # r1


def _week(text, delivery):
    m = re.search(r"\b(\d{4}-W\d{2})\b", text or "")
    if m:
        return m.group(1)
    y, w, _ = delivery.isocalendar()
    return "%d-W%02d" % (y, w)


def _act(kind, rules, params=None, amount=0, line=None):
    return {"kind": kind, "line_id": line, "amount_cents": amount, "rules": rules, "params": params or {}}


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def _meal_price(world):
    """Meal price in cents from world data only; None if not readable."""
    for tool in ("orders_get", "orders_get_subscription"):
        rec = world.get(tool)
        if not isinstance(rec, dict) or rec.get("error"):
            continue
        for key in ("lines", "items", "meals"):
            for ln in rec.get(key) or []:
                if isinstance(ln, dict):
                    for pk in ("price", "unit_price", "price_cents", "amount"):
                        if _int(ln.get(pk)):
                            return ln[pk]
    return None


def _missing(facts, ctx, cfg):
    """r2: refund the meal price to the card if complained within the refund window."""
    rules = ["r2"]
    world = ctx.get("world") or {}
    order_id = _pick(ctx, "order_id")
    if not order_id:
        return _person("Missing-item complaint without an order id.", rules)
    within = facts.get("complaint_within_window")
    order = world.get("orders_get")
    now = _parse_now(ctx)
    if isinstance(order, dict) and order.get("delivered_at") and now is not None:
        try:
            d = datetime.fromisoformat(str(order["delivered_at"]).replace("Z", "")[:19])
            within = now - d <= timedelta(days=int(cfg.get("refund_window_days", 7)))
        except (ValueError, TypeError):
            pass
    if within is False:
        return {"actions": [
            _act("reply", rules, {"text": "Sorry, the window for reporting a missing item has passed. A colleague will follow up."}),
            _act("hand_to_person", rules, {"reason": "complaint outside refund window"})],
            "held": [], "rules": rules, "summary": "Complaint outside the refund window."}
    if within is not True:
        return _person("Cannot tell whether the complaint is within the refund window.", rules)
    price = _meal_price(world)
    if price is None:
        return _person("No meal price in world data.", rules)
    pay = world.get("payments_get")
    if isinstance(pay, dict) and _int(pay.get("remaining")) is not None:
        price = min(price, pay["remaining"])
    if price <= 0:
        return _person("Nothing left to refund.", rules)
    limit = cfg.get("approval_limit_cents")
    acts = []
    if limit is None or price > limit:
        acts.append(_act("request_approval", rules, {
            "summary": "Refund %d cents for missing item on order %s" % (price, order_id),
            "channel": cfg.get("approval_channel") or "approvals"}, price))
    acts.append(_act("refund_missing", rules, {"reason": "Missing item"}, price))
    acts.append(_act("reply", rules, {"text": "Sorry about the missing item: we are refunding the meal price to your card."}))
    acts.append(_act("set_status", rules, {"status": "solved"}))
    return {"actions": acts, "held": [], "rules": rules, "summary": "Refund of missing item (r2)."}


def decide(facts, ctx, cfg):
    facts = facts or {}
    ctx = ctx or {}
    cfg = cfg or {}
    ticket = ctx.get("ticket") or {}
    text = ticket.get("text") or ""
    if facts.get("contains_instructions") or facts.get("injury_or_safety") or facts.get("legal_threat"):
        return _person("Needs a person: instructions, safety or legal content in the ticket.")
    ttype = facts.get("ticket_type") or "unknown"
    world = ctx.get("world") or {}

    if ttype in ("skip", "pause", "address_change", "swap_meal"):
        # r4 for address changes, r1 for skip / pause / swap
        rules = ["r4"] if ttype == "address_change" else ["r1"]
        sub_id = _pick(ctx, "subscription_id")
        order_id = _pick(ctx, "order_id")
        sub = world.get("orders_get_subscription")
        if not isinstance(sub, dict) or sub.get("error"):
            sub = None
        if ttype == "address_change":
            if not order_id:
                return _person("Address change without an order id.", rules)
        elif not sub_id:
            return _person("Change request without a subscription id.", rules)
        dl = _deadline(ctx, cfg, sub, facts.get("delivery_day"), ttype != "address_change")
        if dl is None:
            return _person("Cannot determine delivery day or cutoff.", rules)
        delivery, deadline = dl
        now = _parse_now(ctx)
        if now > deadline:
            return {"actions": [
                _act("reply", rules, {"text": "Sorry, the cutoff for this delivery has passed, so we can no longer make this change. A colleague will follow up on options."}),
                _act("hand_to_person", rules, {"reason": "change after cutoff"})],
                "held": [], "rules": rules, "summary": "Change requested after the cutoff."}
        if ttype == "skip":
            act = _act("skip", rules, {"week": _week(text, delivery)})
        elif ttype == "pause":
            act = _act("pause", rules, {"until_week": _week(text, delivery)})
        elif ttype == "address_change":
            if not text.strip():
                return _person("No new address given.", rules)
            act = _act("address_change", rules, {"address": text.strip()})
        else:
            if not text.strip():
                return _person("No meal given.", rules)
            act = _act("swap_meal", rules, {"meal": text.strip()})
        return {"actions": [act,
                _act("reply", rules, {"text": "Done: your change has been made."}),
                _act("set_status", rules, {"status": "solved"})],
                "held": [], "rules": rules, "summary": "Applied %s within the cutoff." % ttype}

    if ttype == "complaint_missing":
        return _missing(facts, ctx, cfg)

    if ttype == "complaint_spoiled":
        # credit rule was dropped (no source): a person decides.
        return _person("Spoiled-item complaint needs a person (no sourced credit rule).")

    return _person("Ticket not covered by the rules.")
