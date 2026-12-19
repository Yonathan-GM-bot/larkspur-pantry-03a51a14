def _g(action, key, default=None):
    try:
        return action.get(key, default)
    except AttributeError:
        return getattr(action, key, default)


def to_call(action, subject, order_id):
    kind = _g(action, "kind")
    p = _g(action, "params") or {}
    if kind == "skip":
        return "subscription_skip", {"subscription_id": subject, "week": p.get("week")}
    if kind == "pause":
        return "subscription_pause", {"subscription_id": subject, "until_week": p.get("until_week")}
    if kind == "swap_meal":
        return "subscription_swap", {"subscription_id": subject, "meal": p.get("meal")}
    if kind == "address_change":
        return "orders_update_address", {"order_id": order_id, "address": p.get("address")}
    if kind == "refund_missing":
        return "payments_refund", {"order_id": order_id, "amount": _g(action, "amount_cents"),
                                   "reason": p.get("reason") or "Missing item"}
    return None
