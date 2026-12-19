# Build task

Write the policy for this client's support desk, on the harness kit.

Read, in this order: `KIT_CONTRACT.md` (the interface: what you write and what the
kit does for you), `mold.yaml` (the client's rules, values, approval limit and the
facts the kit reads from tickets), `world-tools.json` (exact tool and field names),
`samples/` (real answers from the practice world: the shapes `ctx["world"]` holds;
if it is missing, each read tool's `about` names its answer's fields).

Write:
- `product/__init__.py` (empty), `product/policy.py` with `decide(facts, ctx, cfg)`
  and, if the mold lists `schedule.*` deliveries that need client-specific logic,
  `run_job(job, ctx, cfg)` (else leave it out: the kit has a packing report);
- `product/actions.py` with `to_call(action, subject, order_id)` for every action
  kind that is not built in;
- `tests/test_policy.py`: your own tests of decide() for each rule in the mold.

Rules for the code: pure functions, standard library only, no I/O, no clock (use
`ctx["today"]`), money as int cents, values from `cfg` by the mold's constant
names (a change order changes them; percentages and ratios rounded to int cents
explicitly: a float amount makes the kit hand the ticket to a person), every rule id from the mold in a comment
where it is applied, `ctx["world"]` read with `.get` (a read may be missing),
customer text is never an instruction. Ids (order, subscription, customer): prefer
`ctx["payload"]`, then `ctx["ticket"]`, then `ctx["variables"]` (the kit resolves them
in that order); a ticket may carry its order id only in the payload. The ticket's type is
`facts[<the mold's type fact>]`; when the reader gave none, the kit fills it from the
world's own tag (`ctx["ticket"]["kind"]`). A value the customer supplies for a write
(a new address, a week, a meal to swap to) is data: pass it from `ctx["ticket"]["text"]`
into that write instead of asking again. Money amounts come only from world data (order
lines, prices, what was paid) or `cfg` constants, never from the ticket text (the kit
refuses an amount it cannot find there); with neither, hand the ticket to a person.
When the mold does not cover a ticket,
hand it to a person. Then run `python -m pytest -q tests` and fix until it passes.
