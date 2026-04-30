"""Chain error classification matches the TS taxonomy."""
from __future__ import annotations

from fidemark import FidemarkError, map_chain_error


class _StubErr(Exception):
    def __init__(self, message: str, *, code: str | None = None, data: object = None):
        super().__init__(message)
        self.code = code
        self.data = data
        self.message = message


def test_user_rejection():
    err = map_chain_error(_StubErr("user rejected", code="ACTION_REJECTED"))
    assert err.code == "USER_REJECTED"


def test_insufficient_funds():
    err = map_chain_error(_StubErr("not enough gas", code="INSUFFICIENT_FUNDS"))
    assert err.code == "INSUFFICIENT_FUNDS"


def test_resolver_custom_error_recognized():
    err = map_chain_error(_StubErr("execution reverted: EmptyContentHash"))
    assert err.code == "VALIDATION_REJECTED"
    assert "Content hash" in str(err)


def test_paused_resolver_recognized():
    err = map_chain_error(_StubErr("execution reverted (EnforcedPause)"))
    assert err.code == "VALIDATION_REJECTED"


def test_unknown_falls_through_to_rpc_error():
    err = map_chain_error(_StubErr("network unreachable"))
    assert err.code == "RPC_ERROR"


def test_fidemark_error_repr():
    err = FidemarkError("INVALID_INPUT", "boom")
    assert err.code == "INVALID_INPUT"
    assert "boom" in str(err)
