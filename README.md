# Larkspur Pantry

Made by the TRP2 delivery harness. Desk: **product** (policy.py + actions.py on the harness kit).

`mold.yaml` is what discovery learned (JSON, valid YAML); each rule cites the question or policy page it came from, and each default says why.

## Rules

- **r1** (policy:changes, q:topic-declan-1): Customers may skip, pause or change their box up to the earlier of the 48‑hour window or the specific packing cutoff for that delivery day.
- **r2** (policy:changes): Missing or damaged items are refunded to the customer's card at the meal price if the complaint is made within 7 days of delivery.
- **r4** (q:edge-You can skip, pause ): Address changes are treated like other box changes and must be submitted before the applicable packing cutoff for the delivery day.
- **r5** (order:larkspur-change-1): Spoiled items with a photo are refunded to the customer's card instead of being credited.
- **r6** (order:larkspur-change-1): Thursday's packing cutoff is moved to Tuesday 12:00 (i.e., two days before delivery).
- **change-larkspur-change-1** (order:larkspur-change-1): Two changes from now: refunds for missing items over €20 need Aoife's approval in #accounts (no approval was needed below €300 before), and spoiled items with a photo are refunded to the card instead of credited. Thursday's packing cutoff moves to Tuesday 12:00.
