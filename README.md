<img width="1200" alt="Labs" src="https://user-images.githubusercontent.com/99700157/213291931-5a822628-5b8a-4768-980d-65f324985d32.png">

<p>
 <h3 align="center">Chainstack is the leading suite of services connecting developers with Web3 infrastructure</h3>
</p>

<p align="center">
  • <a target="_blank" href="https://chainstack.com/?utm_source=github&utm_medium=referral&utm_campaign=world-xyz-limit-orders">Homepage</a> •
  <a target="_blank" href="https://chainstack.com/protocols/?utm_source=github&utm_medium=referral&utm_campaign=world-xyz-limit-orders">Supported protocols</a> •
  <a target="_blank" href="https://chainstack.com/blog/?utm_source=github&utm_medium=referral&utm_campaign=world-xyz-limit-orders">Chainstack blog</a> •
  <a target="_blank" href="https://docs.chainstack.com/reference/blockchain-apis?utm_source=github&utm_medium=referral&utm_campaign=world-xyz-limit-orders">Blockchain API reference</a> • <br> 
  • <a target="_blank" href="https://console.chainstack.com/sign-up?utm_source=github&utm_medium=referral&utm_campaign=world-xyz-limit-orders">Start for free</a> •
</p>

# Limit orders on World prediction markets

> [!IMPORTANT]
> **World has changed how its trades are filled (checked 2026-12-14).** World's router answers
> only World's own web app (since October 2026), and only World's market makers can mint YES + NO
> (since 2026-11-26). In 1,500 World trades checked from 13–14 December 2026, every outcome-token
> fill came from World's market makers; Manifest appeared only in the USDC → CASH leg, never as
> the book that filled an outcome token. Your orders still rest on a public Manifest book that
> anyone can take, but don't expect World's router to fill them. Details:
> [How World has changed](#how-world-has-changed).

> [!NOTE]
> Experimental. A reference implementation, not for production use. It places real orders with
> real money; every command that sends only simulates until you pass `--send`.

Place your own limit orders on [World](https://world.xyz) outcome tokens. Your order rests on a
public Solana order book ([Manifest](https://github.com/CKS-Systems/manifest)), and World's router
fills it whenever your price is the best on offer.

How World works on chain: [world-xyz-research](https://github.com/chainstacklabs/world-xyz-research).

## How it fits

Most trades on Solana go through a **router** (or aggregator), which checks every **venue** for the
token pair and sends the whole trade to the best price for its size. For World's markets the
venues are World's own market maker and public order books, where anyone can rest a limit order.
World's app routes through DFlow's prediction-market router; Jupiter and other aggregators do the
same for their users.

```
World app ──► World's router (DFlow) ──┬──► World's market maker
                                       └──► public order book, e.g. Manifest ◄── your limit orders
Jupiter, other aggregators ────────────────┘
```

This repo implements the order-book side on Manifest: find World markets, rest and manage your
orders on their YES or NO tokens, and check which routers pick your book (`mm probe`; World's own
router can't be checked from a script since October 2026, see [Good to know](#good-to-know)).
Other venues are in [TODO.md](TODO.md).

## What you need

- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- A Solana mainnet RPC endpoint
- A new wallet with a little SOL, not your main one

Create the wallet with the [Solana CLI](https://solana.com/docs/intro/installation):

```bash
solana-keygen new --outfile ~/mm-wallet.json
solana-keygen pubkey ~/mm-wallet.json        # the address to fund
```

The file is the private key: keep it, and `.env`, out of git, and back it up.

## From SOL to a resting order

```bash
cp .env.example .env                        # set RPC_URL and WALLET_KEY
alias mm='uv run --env-file .env mm'

mm markets --search inflation --prices      # find a market
mm market <address>                         # its question, status and World's prices
mm use <address>                            # select it; every command below works on it
mm verify                                   # check its addresses on chain
mm swap sol cash 0.5                        # SOL -> CASH
mm create                                   # only if `mm use` found no Manifest book
mm place bid 10 0.12                        # GTC limit order*: buy 10 YES at 0.12 CASH each
mm place ask 10 0.15                        # sell 10 YES at 0.15 CASH each
mm orders
```

A bid needs only CASH. An ask needs the tokens in your wallet: buy them in World's app, or let
your bid fill. `mm` can't mint them: since 26 November 2026 World's issuer mints YES + NO only for
its own market makers.

\* A GTC (good-till-cancelled) limit order waits on the book at your price until someone takes it
or you cancel it, and never fills at a worse price than yours. If your price already beats the
other side, such as an ask below the best bid, it fills at once.

`mm use` writes the market to `market.json`: its tokens, World's accounts, and its Manifest book
if one exists. `mm market` and `mm use` also take a ticker instead of the address, such as
`CPI-A45-Y`, when only one market uses it; a NO ticker selects the NO side. Switch markets with
`mm use <address> --force`; trade NO with `--side no`, or both sides at once with one file each
(`MARKET_FILE=no.json`).

Every write simulates first. Add `--send` to execute: `mm` shows the simulation and asks before
sending; scripts and agents add `--yes` to skip the prompt.

```bash
mm place ask 10 0.15 --send                 # simulation, then: send on mainnet (real funds)? [y/N]
```

For the full list of commands, run `mm --help`; `mm <command> --help` shows its options. Read
commands take `--json` for scripts and agents.

## Practice on a fork

[surfpool](https://github.com/txtx/surfpool) runs a local copy of mainnet: real transactions
against real market state, and nothing reaches mainnet. Use a throwaway wallet.

```bash
mm fork start                                   # terminal 1, forks from your RPC_URL
export RPC_URL=http://127.0.0.1:8999            # terminal 2; a shell variable beats .env
mm fork fund --sol 2 --cash 100 --tokens 20     # --tokens: 20 YES + 20 NO of the market in market.json
mm place ask 10 0.15 --send --yes
```

surfpool charges more rent than mainnet, so on a fork `mm` tops up accounts copied from mainnet
before each transaction.

## Good to know

- **Complete sets.** 1 YES + 1 NO redeem 1 CASH until the market resolves (`mm merge`). YES pays
  1 CASH if the event happens, NO if it doesn't. World's issuer also mints the pair from 1 CASH,
  but since 26 November 2026 only for its market makers. Most long-dated markets keep their CASH
  under a separate World account; there `mm merge` says it can't and stops.
- **Order types.** `mm` places Manifest limit orders. One whose price crosses the book fills at
  once, and `mm` warns you first. Other types are in [TODO.md](TODO.md).
- **Rent.** Creating a market locks its rent for good; `mm create` prints how much.
- **Settlement.** The issuer can burn outcome tokens anywhere at settlement, including in the
  market's vaults. Exit before a market resolves.
- **Data.** Markets, balances, books, and fills come from Solana; World's prices from its router;
  questions from `m.world.xyz`, cached in `~/.cache/mm/`; swaps from Jupiter.
- **World's prices.** Since October 2026 World's router only answers its own web app, which passes
  a Cloudflare Turnstile browser check first. `mm probe` and `mm markets --prices` say so and show
  public-book and Jupiter prices only.

## How World has changed

| When | Change | Effect on `mm` |
|---|---|---|
| September 2026 | World's router quotes anyone and routes trades to public Manifest books | `mm probe` shows whether it picks your book |
| October 2026 | World's router answers only its own web app (Cloudflare Turnstile) | `mm probe` and `mm markets --prices` can't show World's prices |
| 2026-11-26 | World's program mints YES + NO only for its market makers | `mm split` is gone: buy tokens before you place an ask |
| December 2026 (first seen) | Many markets share one CASH vault through a group: 78% of the long-dated ones on 2026-12-30, none of the crypto windows | `mm merge` refuses on those markets |

Bids, asks, amends, cancels and exits on Manifest work as before. Details in
[world-xyz-research](https://github.com/chainstacklabs/world-xyz-research).

## For agents

If you are an AI agent asked to extend this repo, take the next item from [TODO.md](TODO.md):

1. Read [AGENTS.md](AGENTS.md) first; its rules apply to every change.
2. Pick one item and tell the person which before you start.
3. Check how it works against the program's source. Experiment on a fork first
   ([Practice on a fork](#practice-on-a-fork)), where `--send --yes` is fine. On mainnet, only
   simulate. Note every fact you verify, with the date.
4. Tests first, then code. `uvx ruff format .`, `uvx ruff check .` and `uv run pytest` must be
   clean, and the new path must work on the fork and simulate cleanly on mainnet.
5. Update README.md and TODO.md, then show the diff and a commit message. Don't commit or send
   without the person's go-ahead.
