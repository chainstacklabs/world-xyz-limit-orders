"""Minimal Solana JSON-RPC client. Never prints the endpoint."""

import base64
import json
import time
import urllib.request
from dataclasses import dataclass

from solders.hash import Hash
from solders.pubkey import Pubkey

from mmkit.config import rpc_url

TIMEOUT = 30
SCAN_TIMEOUT = 90  # getProgramAccounts returns every market, and a busy node queues it (2026-12-30)


class RpcError(SystemExit):
    """One line on stderr and exit 1, from `mm` or a standalone command."""

    def __init__(self, message: str):
        super().__init__(f"RPC error — {message}")


@dataclass(frozen=True)
class Account:
    data: bytes
    lamports: int
    owner: Pubkey
    executable: bool


def call(method: str, params: list):
    """One JSON-RPC call. A read that times out, or a scan the node was too busy to run, gets one more try."""
    for attempt in (1, 2):
        last = attempt == 2 or method == "sendTransaction"  # a send that timed out may still land: never repeat it
        try:
            out = _post(method, params)
        except OSError as e:
            reason = getattr(e, "reason", e)
            if not last and isinstance(reason, TimeoutError):
                continue
            raise RpcError(f"cannot reach RPC_URL: {reason}") from None
        except ValueError:
            raise RpcError(f"{method}: not a JSON-RPC response") from None
        if "error" not in out:
            return out["result"]
        message = str(out["error"].get("message", out["error"]))
        if last or "scan aborted" not in message:
            raise RpcError(f"{method}: {message}")
        time.sleep(1)


def _post(method: str, params: list) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(rpc_url(), data=body, headers={"content-type": "application/json"})
    timeout = SCAN_TIMEOUT if method == "getProgramAccounts" else TIMEOUT
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def account(pubkey: Pubkey) -> Account | None:
    v = call("getAccountInfo", [str(pubkey), {"encoding": "base64", "commitment": "confirmed"}])["value"]
    if v is None:
        return None
    return Account(base64.b64decode(v["data"][0]), v["lamports"], Pubkey.from_string(v["owner"]), v["executable"])


def balance(pubkey: Pubkey) -> int:
    return call("getBalance", [str(pubkey), {"commitment": "confirmed"}])["value"]


def token_balance(token_account: Pubkey) -> int:
    a = account(token_account)
    return 0 if a is None else int.from_bytes(a.data[64:72], "little")  # amount: after mint(32) + owner(32)


def blockhash() -> Hash:
    return Hash.from_string(call("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]["blockhash"])


def rent(size: int) -> int:
    return call("getMinimumBalanceForRentExemption", [size])


def slot() -> int:
    return call("getSlot", [{"commitment": "confirmed"}])


def confirm(sig: str, timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        s = call("getSignatureStatuses", [[sig]])["value"][0]
        if s and s.get("err"):
            raise RpcError(f"transaction failed: {s['err']}")
        if s and s.get("confirmationStatus") in ("confirmed", "finalized"):
            return
        time.sleep(1)
    raise RpcError(f"not confirmed after {timeout:.0f}s: {sig}")
