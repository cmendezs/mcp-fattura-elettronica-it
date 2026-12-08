"""A confirmation token only executes the tool call it was issued for."""

from __future__ import annotations

import base64
import inspect
from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from mcp_einvoicing_core.confirmation import ConfirmationGate, ConfirmationStore

from mcp_fattura_elettronica_it.tools.sdi_tools import register_sdi_tools
from mcp_fattura_elettronica_it.tools.signing_tools import register_signing_tools


class _Registry:
    """Stand-in for FastMCP that keeps the registered handlers."""

    def __init__(self) -> None:
        self.tools: dict[str, Callable[..., Any]] = {}

    def tool(self, name: str, **_: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def register(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.tools[name] = fn
            return fn

        return register


_REGISTRY = _Registry()
register_sdi_tools(_REGISTRY)  # type: ignore[arg-type]
register_signing_tools(_REGISTRY)  # type: ignore[arg-type]


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


_SIGN = (
    {"xml": "<Fattura/>", "cert_path": "/certs/a.p12", "cert_password": "test-password-a"},
    {"xml": "<Fattura n='2'/>", "cert_path": "/certs/b.p12", "cert_password": "test-password-b"},
)

# tool name -> (confirmed arguments, altered arguments)
_CASES: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "it__submit_to_sdi": (
        {"signed_file_base64": _b64("<signed/>"), "filename": "IT01234567890_00001.xml"},
        {"signed_file_base64": _b64("<other/>"), "filename": "IT01234567890_00002.xml"},
    ),
    "it__send_esito_committente": (
        {
            "identificativo_sdi": "111",
            "esito": "EC01",
            "nome_file": "IT01234567890_00001.xml",
            "esito_xml": "<Esito/>",
        },
        {
            "identificativo_sdi": "222",
            "esito": "EC02",
            "nome_file": "IT01234567890_00002.xml",
            "esito_xml": "<Esito n='2'/>",
        },
    ),
    "it__sign_fattura_xades": _SIGN,
    "it__sign_fattura_cades": _SIGN,
}


@pytest.fixture
def backend(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Fresh gate, and every outbound call routed to one shared mock."""
    monkeypatch.setattr("mcp_einvoicing_core.confirmation._HITL_DISABLED", False)
    monkeypatch.setattr(ConfirmationGate, "_default", ConfirmationGate(ConfirmationStore()))
    for name in ("SDI_READ_ONLY", "SDI_ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)

    send = AsyncMock()

    async def _sign(*args: Any, **kwargs: Any) -> bytes:
        await send()
        return b"<signed/>"

    signer = MagicMock()
    signer.is_configured.return_value = True
    signer.from_env.return_value.sign = _sign
    monkeypatch.setattr("mcp_fattura_elettronica_it.tools.signing_tools.SignerClient", signer)

    manager = MagicMock()
    manager.return_value.submit_document = send
    manager.return_value.submit_lifecycle_status = send
    monkeypatch.setattr("mcp_fattura_elettronica_it.tools.sdi_tools.SDILifecycleManager", manager)
    return send


@pytest.mark.parametrize("name", list(_CASES))
async def test_token_rejected_when_any_argument_changes(name: str, backend: AsyncMock) -> None:
    tool = _REGISTRY.tools[name]
    args, altered = _CASES[name]
    # A new tool argument must be altered here, and added to the handler's payload.
    assert set(altered) == set(inspect.signature(tool).parameters) - {"confirmation_token"}

    token = (await tool(**args))["token"]

    for argument, value in altered.items():
        response = await tool(**{**args, argument: value}, confirmation_token=token)
        assert response.get("status") == "awaiting_confirmation", argument
        assert response["token"] != token, argument
    backend.assert_not_awaited()

    await tool(**args, confirmation_token=token)
    backend.assert_awaited_once()


@pytest.mark.parametrize("name", ["it__submit_to_sdi", "it__send_esito_committente"])
async def test_token_rejected_when_the_environment_changes(
    name: str, backend: AsyncMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _REGISTRY.tools[name]
    token = (await tool(**_CASES[name][0]))["token"]

    monkeypatch.setenv("SDI_ENVIRONMENT", "production")
    response = await tool(**_CASES[name][0], confirmation_token=token)

    assert response["status"] == "awaiting_confirmation"
    backend.assert_not_awaited()


@pytest.mark.parametrize(
    ("issuer", "other"),
    [
        ("it__sign_fattura_xades", "it__sign_fattura_cades"),
        ("it__sign_fattura_cades", "it__submit_to_sdi"),
        ("it__submit_to_sdi", "it__send_esito_committente"),
    ],
)
async def test_token_rejected_for_another_tool(issuer: str, other: str, backend: AsyncMock) -> None:
    token = (await _REGISTRY.tools[issuer](**_CASES[issuer][0]))["token"]

    response = await _REGISTRY.tools[other](**_CASES[other][0], confirmation_token=token)

    assert response["status"] == "awaiting_confirmation"
    backend.assert_not_awaited()
