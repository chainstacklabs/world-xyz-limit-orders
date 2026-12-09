import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from solders.pubkey import Pubkey

from mmkit import world

from .conftest import FIXTURES, WORLD_MARKET


def test_parse_market(cfg, world_bytes):
    m = world.parse_market(WORLD_MARKET, world_bytes)
    assert (m.cash_mint, m.yes_mint, m.no_mint, m.vault) == (
        cfg.quote.mint,
        cfg.base.mint,
        cfg.counterpart.mint,
        cfg.issuer.collateral_vault,
    )
    assert (m.start, m.end) == (datetime(2026, 7, 21, 23, 10, tzinfo=UTC), datetime(2026, 7, 21, 23, 15, tzinfo=UTC))
    assert m.ended()


def test_long_dated_market_has_no_window(world_bytes):
    no_window = world_bytes[:258] + bytes(16) + world_bytes[274:]
    m = world.parse_market(WORLD_MARKET, no_window)
    assert m.end is None and not m.ended()


def test_rejects_other_accounts(world_bytes):
    with pytest.raises(SystemExit, match="not a World market"):
        world.parse_market(WORLD_MARKET, bytes(8) + world_bytes[8:])


def test_to_config_is_market_json(cfg, world_bytes, monkeypatch):
    m = world.parse_market(WORLD_MARKET, world_bytes)
    md = {
        t.mint: {"symbol": t.symbol, "name": t.symbol, "uri": "", "decimals": t.decimals, "program": str(t.program)}
        for t in (cfg.base, cfg.quote, cfg.counterpart)
    }
    monkeypatch.setattr(world, "metadata", lambda mints: md)
    assert world.to_config(m) == json.loads((FIXTURES / "market.json").read_text())


def test_closed_market(world_bytes, monkeypatch):
    monkeypatch.setattr(world, "metadata", lambda mints: {})
    with pytest.raises(SystemExit, match="closed"):
        world.to_config(world.parse_market(WORLD_MARKET, world_bytes))


def test_router_quote_no_route(monkeypatch):
    monkeypatch.setattr(world, "get_json", lambda url, headers: {"error": "no route"})
    assert world.router_quote(Pubkey.default(), Pubkey.default(), 1) is None


def test_router_quote_unreachable(monkeypatch):
    def down(url, headers):
        raise OSError("network down")

    monkeypatch.setattr(world, "get_json", down)
    assert world.router_quote(Pubkey.default(), Pubkey.default(), 1) is None


def test_world_prices_per_token(monkeypatch, world_bytes):
    m = world.parse_market(WORLD_MARKET, world_bytes)
    monkeypatch.setattr(world, "router_quote", lambda a, b, atoms: 3_000_000 if a == m.cash_mint else 400_000)
    assert world.buy_price(m, m.yes_mint) == Decimal("0.3333")  # 1 CASH buys 3 tokens
    assert world.sell_price(m, m.yes_mint) == Decimal("0.4")
    monkeypatch.setattr(world, "router_quote", lambda a, b, atoms: None)
    assert world.buy_price(m, m.yes_mint) is None and world.sell_price(m, m.yes_mint) is None


def test_gated_router_answers_an_empty_404(monkeypatch):
    # 2026-10-12: world.xyz sends a Turnstile JWT to the router; without it every path is an empty 404
    def refuse(url, headers):
        raise SystemExit(f"{world.ROUTER}: HTTP 404")

    monkeypatch.setattr(world, "get_json", refuse)
    assert world.gated()
    monkeypatch.setattr(world, "get_json", lambda url, headers: {"outAmount": "1"})
    assert not world.gated()


def test_unreachable_router_is_not_called_gated(monkeypatch):
    def down(url, headers):
        raise SystemExit(f"{world.ROUTER}: unreachable or not JSON")

    monkeypatch.setattr(world, "get_json", down)
    assert not world.gated()


# finding a market by ticker


def two_markets(world_bytes, symbols):
    """Synthetic markets, one per (YES, NO) ticker pair, with fresh addresses and mints."""
    base = world.parse_market(WORLD_MARKET, world_bytes)
    ms, md = [], {}
    for yes, no in symbols:
        m = world.Market(
            Pubkey.new_unique(), base.cash_mint, Pubkey.new_unique(), Pubkey.new_unique(), base.vault, None, None
        )
        md |= {m.yes_mint: {"symbol": yes}, m.no_mint: {"symbol": no}}
        ms.append(m)
    return ms, md


def test_resolve_takes_an_address():
    assert world.resolve(str(WORLD_MARKET)) == (WORLD_MARKET, None)


@pytest.mark.parametrize(("ticker", "side"), [("ABC-Y", "yes"), ("abc-n", "no")])
def test_resolve_takes_a_ticker(monkeypatch, tmp_path, world_bytes, ticker, side):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    ms, md = two_markets(world_bytes, [("ABC-Y", "ABC-N"), ("XYZ-Y", "XYZ-N")])
    monkeypatch.setattr(world, "list_markets", lambda: ms)
    monkeypatch.setattr(world, "metadata", lambda mints: {k: v for k, v in md.items() if k in mints})
    assert world.resolve(ticker) == (ms[0].address, side)


def test_resolve_unknown_text(monkeypatch, tmp_path, world_bytes):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    ms, md = two_markets(world_bytes, [("ABC-Y", "ABC-N")])
    monkeypatch.setattr(world, "list_markets", lambda: ms)
    monkeypatch.setattr(world, "metadata", lambda mints: md)
    with pytest.raises(SystemExit, match="neither a market address nor a World ticker"):
        world.resolve("CPI")


def test_resolve_refuses_a_shared_ticker(monkeypatch, tmp_path, world_bytes):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    ms, md = two_markets(world_bytes, [("BTC-UP", "BTC-DN"), ("BTC-UP", "BTC-DN")])
    monkeypatch.setattr(world, "list_markets", lambda: ms)
    monkeypatch.setattr(world, "metadata", lambda mints: md)
    with pytest.raises(SystemExit, match="2 World markets use BTC-UP") as e:
        world.resolve("BTC-UP")
    assert all(str(m.address) in str(e.value) for m in ms)


def test_symbols_are_fetched_once(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    live, closed = Pubkey.new_unique(), Pubkey.new_unique()
    asked = []
    monkeypatch.setattr(world, "metadata", lambda mints: asked.extend(mints) or {live: {"symbol": "ABC-Y"}})
    assert world.symbols([live, closed]) == {live: "ABC-Y", closed: None}
    asked.clear()
    assert world.symbols([live, closed]) == {live: "ABC-Y", closed: None} and asked == []  # closed mints stay closed


def test_metadata_reads_every_batch(monkeypatch):
    mints = [Pubkey.new_unique() for _ in range(250)]

    def accounts(method, params):
        info = lambda m: {"extensions": [{"extension": "tokenMetadata", "state": {"symbol": m, "name": m, "uri": ""}}]}
        parsed = lambda m: {"data": {"parsed": {"info": info(m) | {"decimals": 6}}}, "owner": "x"}
        return {"value": [parsed(m) for m in params[0]]}

    monkeypatch.setattr(world.rpc, "call", accounts)
    md = world.metadata(mints)
    assert len(md) == 250 and all(md[m]["symbol"] == str(m) for m in mints)
