# Venues to test

A venue gets a module only if it passes all three, in order:

1. Anyone can create a market for a World outcome token (Token-2022, permanent delegate).
2. World's router routes to it — both directions — and from what bid depth.
3. A fill spends no taker SOL.

| Venue | 1 | 2 | 3 | Fees | Rent back? | Notes |
|---|---|---|---|---|---|---|
| Manifest | yes | yes | yes, with a spare block | 0 | no | shipped |
| Phoenix | | | | | | |
| OpenBook v2 | | | | | | |

# World's split and merge

Since prediCt's 2026-11-26 upgrade, `split` refuses plain wallets (`Unauthorized`), so `mm split`
is gone. Live splits now carry a twelfth account and come only from World's market makers. If
World opens `split` to everyone again, bring the command back, checked against a live split first.

Some markets keep their CASH vault under a separate prediCt account instead of the market itself.
There `merge` fails (`owner does not match`), and `mm merge` refuses up front. Find what `merge`
expects on those markets from a live merge on one, then support it.

# World's price without its router

World's router needs a Turnstile browser check since October 2026, so `mm` can't read World's
quotes. Find out whether World's market maker keeps its prices in an on-chain account `mm` can
read. If it does, use that for `probe` and `markets --prices`. If it doesn't, drop World's
columns from both.

# Order types to add

`mm` places Manifest `Limit` orders only. Manifest's program has more; each needs its semantics
checked against the program source and a simulation before it ships.

| Type | What it's for |
|---|---|
| `PostOnly` | Rest only — refuse an order that would fill at once, so you never take liquidity |
| `ImmediateOrCancel` | Take what's there now, rest nothing |
| Expiring (`last_valid_slot`) | An order that stops being valid after a slot |
| `Reverse`, `ReverseTight` | After a fill, re-post the other side at a set spread — two-sided quoting that maintains itself |
| `Global` | Funds shared across several markets from one global account, instead of a deposit per market |
