"""Point market.json at a World market."""

from enum import Enum
from typing import Annotated

import typer
from solders.pubkey import Pubkey

from mmkit import books, config, rpc, world
from mmkit.common import Json, address, emit_one
from mmkit.venue import manifest

Force = Annotated[bool, typer.Option("--force", help="Replace a market.json that points at another market.")]
Quote = Annotated[
    str | None, typer.Option("--quote", parser=address, help="Mint of the book's quote currency; default CASH.")
]
Market = Annotated[str, typer.Argument(help="Market address, or a YES or NO ticker such as CPI-A45-Y")]


class Outcome(str, Enum):
    yes = "yes"
    no = "no"


Side = Annotated[Outcome | None, typer.Option(help="Outcome token to trade. Default: the ticker's side, else yes.")]


def main(market: Market, side: Side = None, quote: Quote = None, force: Force = False, as_json: Json = False) -> None:
    """Write market.json for a World market and one of its outcome tokens; picks its Manifest book when there is exactly one."""
    key, ticker_side = world.resolve(market)
    side = side or Outcome(ticker_side or "yes")
    old = config.existing()
    if old and old["issuer"]["ledger"] != str(key) and not force:
        raise SystemExit(f"market.json points at {old['name']} — pass --force to replace it")
    acc = rpc.account(key)
    if acc is None:
        raise SystemExit(f"{key} not found — closed, or not a market address")
    m = world.parse_market(key, acc.data)
    d = world.to_config(m, side.value, books.token(quote) if quote else None)
    pair = (Pubkey.from_string(d["base"]["mint"]), Pubkey.from_string(d["quote"]["mint"]))
    found = [str(k) for k in manifest.find_markets(*pair)]
    d["venue"]["market"] = config.chosen_book(old, d, found)
    config.save(d)
    out = {"name": d["name"], "side": side.value, "manifest_market": d["venue"]["market"], "manifest_markets": found}
    if not d["venue"]["market"] and not as_json:
        out["next"] = "set venue.market to one of these, or run `mm create`"
    emit_one(out, as_json, "wrote market.json")


if __name__ == "__main__":
    typer.run(main)
