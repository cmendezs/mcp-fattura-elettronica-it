"""Specifiche tecniche 1.10: fiscal regime RF21 and XSD 1.2.4 / 1.0.3."""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

import mcp_fattura_elettronica_it
from mcp_fattura_elettronica_it.tools.header_tools import REGIME_FISCALE

_SCHEMAS = Path(mcp_fattura_elettronica_it.__file__).parent / "schemas"
_XSD_FILES = (
    "FatturaPA_FPR12_v1.2.4.xsd",
    "FatturaPA_FPA12_v1.2.4.xsd",
    "FatturaSemplificata_VFSM10_v1.0.3.xsd",
)
_XS = "{http://www.w3.org/2001/XMLSchema}"


def _xsd_regimes(filename: str) -> set[str]:
    root = etree.parse(str(_SCHEMAS / filename)).getroot()
    values = {node.get("value", "") for node in root.iter(f"{_XS}enumeration")}
    return {value for value in values if value.startswith("RF")}


@pytest.mark.parametrize("filename", _XSD_FILES)
def test_regime_table_matches_bundled_schema(filename: str) -> None:
    assert set(REGIME_FISCALE) == _xsd_regimes(filename)


@pytest.mark.parametrize("code", ["RF20", "RF21"])
def test_new_regimes_are_known(code: str) -> None:
    assert code in REGIME_FISCALE


@pytest.mark.parametrize("code", ["RF03", "RF22", "RF99"])
def test_unknown_regimes_are_not_listed(code: str) -> None:
    assert code not in REGIME_FISCALE
