import pytest
from solders.pubkey import Pubkey

from mmkit import checks, issuer, rpc
from mmkit.spl import ata

# The 11-account roster of a split by another participant on the fixture market:
# AiZuHpA6tTb8LBkpQQJd9nz4NfZpMZT3KPjitNbSA9tnANtcfRC2PtC86ZXqy8WGsm4xBoXbd8iWLBU7u5v7qVx
# merge takes the same roster (live merges checked 2026-12-09, after the 2026-11-26 upgrade).
OWNER = Pubkey.from_string("FuNgUdjWtHTQq6mEzGjcfTcmCZWbESrBoK8ywyADV5tu")
ROSTER = [
    "FuNgUdjWtHTQq6mEzGjcfTcmCZWbESrBoK8ywyADV5tu",
    "638vJXume9w4RMhxMUJLPgkoj8K9UhMJr2jKM8j6KWs",
    "CASHx9KJUStyftLFWGvEVf59SGeG9sh5FfcnZMVPCASH",
    "93gJ8Ct8xLUFdTu3MKttzb6KLBuE4RN9VRaHGUEmTemX",
    "7PVbdSQiuh4hHkmRBCVjRr9kUfiotc6XYzvfWxZXcm5Z",
    "CP4ViB6K3rhd8oeXfgAFQ1uccEDj5vXnKZt5A6doFQof",
    "GZEyYgkfNTYNahHbjLYf8h1W4XwXUsxpJ9GHL6j5jC1G",
    "H4fFyuPSw4KbCu6FzsMtpyXePzpyGrZcQ1LC31mCWkwc",
    "517QggrENLMwecpVeTiogMCEB3YdTaMhp3RLXanM9m59",
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]
BASE_ACCOUNT = 7  # that owner holds BTC-UP outside its ATA; we always use the ATA


def test_merge_matches_mainnet(cfg):
    ix = issuer.merge(cfg, OWNER, 12_771_627)
    assert bytes(ix.data).hex() == "948dec2fae7e456f" + "2be1c20000000000"
    keys = [str(a.pubkey) for a in ix.accounts]
    assert keys[:BASE_ACCOUNT] + keys[BASE_ACCOUNT + 1 :] == ROSTER[:BASE_ACCOUNT] + ROSTER[BASE_ACCOUNT + 1 :]
    assert ix.accounts[BASE_ACCOUNT].pubkey == ata(OWNER, cfg.base)
    assert [a.is_writable for a in ix.accounts] == [True] * 9 + [False] * 2
    assert [a.is_signer for a in ix.accounts] == [True] + [False] * 10


def test_no_split():
    # since prediCt's 2026-11-26 upgrade, split from a plain wallet fails Unauthorized (fork, 2026-12-09)
    assert not hasattr(issuer, "split")


def test_ata_matches_mainnet(cfg):
    assert str(ata(OWNER, cfg.quote)) == ROSTER[5]


def vault(mint: Pubkey, authority: Pubkey) -> bytes:
    return bytes(mint) + bytes(authority) + bytes(107)  # token account: mint, owner, then the rest


def test_market_holds_its_vault(cfg):
    assert issuer.market_holds_vault(cfg, vault(cfg.collateral.mint, cfg.issuer.ledger))
    # 37 of 100 sampled markets keep CASH under a separate 231-byte prediCt account (2026-12-09)
    assert not issuer.market_holds_vault(cfg, vault(cfg.collateral.mint, Pubkey.new_unique()))


@pytest.mark.parametrize(
    ("holder_owner", "mint_ok", "ok"),
    [("ledger", True, True), ("issuer", True, True), ("other", True, False), ("ledger", False, False)],
)
def test_verify_accepts_both_vault_layouts(monkeypatch, cfg, holder_owner, mint_ok, ok):
    holder = cfg.issuer.ledger if holder_owner == "ledger" else Pubkey.new_unique()
    owner = cfg.issuer.program if holder_owner == "issuer" else Pubkey.new_unique()
    accounts = {
        cfg.issuer.collateral_vault: rpc.Account(
            vault(cfg.collateral.mint if mint_ok else Pubkey.new_unique(), holder), 1, Pubkey.default(), False
        ),
        holder: rpc.Account(bytes(231), 1, owner, False),
    }
    monkeypatch.setattr(rpc, "account", lambda k: accounts.get(k))
    assert checks._vault(cfg) is ok
