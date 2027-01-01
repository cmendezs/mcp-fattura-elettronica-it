"""
MCP tools for the FatturaElettronicaBody section of FatturaPA (XSD v1.2.4,
Specifiche Tecniche 1.10 — the two version numbers are independent).

Covers general document data, line items, VAT summary, payment terms,
Natura exemption codes, AltriDatiGestionali entries, and attachments.
"""

from __future__ import annotations

import base64
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastmcp import FastMCP
from mcp_einvoicing_core.logging_utils import get_logger
from mcp_einvoicing_core.xml_utils import (
    format_amount,
    format_quantity,
    validate_date_iso,
    validate_iban,
)
from pydantic import Field

from mcp_fattura_elettronica_it.models import SPORT_WORKER_EXEMPTION_TIPO_DATO
from mcp_fattura_elettronica_it.natura import NATURA_CODES

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# TipoDocumento reference table (TD01–TD28)
# ---------------------------------------------------------------------------

TIPO_DOCUMENTO: dict[str, dict] = {
    "TD01": {"description": "Fattura", "use_case": "Standard B2B/B2G invoice"},
    "TD02": {
        "description": "Acconto/anticipo su fattura",
        "use_case": "Advance payment on invoice",
    },
    "TD03": {
        "description": "Acconto/anticipo su parcella",
        "use_case": "Advance payment on professional fee",
    },
    "TD04": {"description": "Nota di credito", "use_case": "Credit note (reversal of TD01)"},
    "TD05": {"description": "Nota di debito", "use_case": "Debit note"},
    "TD06": {
        "description": "Parcella",
        "use_case": "Professional fee invoice (avvocati, medici, etc.)",
    },
    "TD07": {
        "description": "Fattura semplificata",
        "use_case": "Simplified invoice ≤400 EUR — use generate_fattura_semplificata() (VFSM10 format, namespace v1.0)",
    },
    "TD08": {
        "description": "Nota di credito semplificata",
        "use_case": "Simplified credit note — use generate_fattura_semplificata() (VFSM10 format, namespace v1.0)",
    },
    "TD09": {
        "description": "Nota di debito semplificata",
        "use_case": "Simplified debit note — use generate_fattura_semplificata() (VFSM10 format, namespace v1.0)",
    },
    "TD16": {
        "description": "Integrazione fattura reverse charge interno",
        "use_case": "Domestic reverse charge self-invoice",
    },
    "TD17": {
        "description": "Integrazione/autofattura acquisto servizi dall'estero",
        "use_case": "Self-invoice for services purchased abroad",
    },
    "TD18": {
        "description": "Integrazione per acquisto di beni intraunionali",
        "use_case": "Self-invoice for intra-EU goods purchase",
    },
    "TD19": {
        "description": "Integrazione/autofattura per acquisto di beni da soggetti non residenti (art. 64, comma 2, e art. 72, comma 5, del D.Lgs. 10/2026)",
        "use_case": "Self-invoice for goods bought from non-residents",
    },
    "TD20": {
        "description": "Autofattura per regolarizzazione e integrazione delle fatture (ex art. 31, c.11, TU Sanzioni tributarie amministrative e penali o art. 97, comma 5, del D.Lgs. 10/2026)",
        "use_case": "Self-invoice for regularisation",
    },
    "TD21": {
        "description": "Autofattura per splafonamento",
        "use_case": "Self-invoice for VAT exemption ceiling exceeded",
    },
    "TD22": {
        "description": "Estrazione beni da Deposito IVA",
        "use_case": "Extraction of goods from VAT warehouse",
    },
    "TD23": {
        "description": "Estrazione beni da Deposito IVA con versamento IVA",
        "use_case": "Extraction with VAT payment",
    },
    "TD24": {
        "description": "Fattura differita di cui all'art. 72, comma 4, lett. a), del D.Lgs. 10/2026",
        "use_case": "Deferred invoice (goods, DDT-based)",
    },
    "TD25": {
        "description": "Fattura differita di cui all'art. 72, comma 4, lett. b), del D.Lgs. 10/2026",
        "use_case": "Deferred invoice (services)",
    },
    "TD26": {
        "description": "Cessione di beni ammortizzabili e passaggi interni (art. 63 del D.Lgs. 10/2026)",
        "use_case": "Transfer of depreciable assets",
    },
    "TD27": {
        "description": "Fattura per autoconsumo o per cessioni gratuite senza rivalsa",
        "use_case": "Invoice for self-consumption or free transfers",
    },
    "TD28": {
        "description": "Acquisti da San Marino con IVA (fattura cartacea)",
        "use_case": "Purchases from San Marino with VAT (cross-border since 2022)",
    },
    "TD29": {
        "description": "Comunicazione per omessa o irregolare fatturazione (art. 31, comma 10, del Testo Unico Sanzioni tributarie amministrative e penali)",
        "use_case": "Communication for omitted or irregular invoicing by Italian supplier — added in FatturaPA XSD v1.2.3",
    },
}

# ---------------------------------------------------------------------------
# ModalitaPagamento reference table (MP01–MP23)
# ---------------------------------------------------------------------------

MODALITA_PAGAMENTO: dict[str, str] = {
    "MP01": "Contanti",
    "MP02": "Assegno",
    "MP03": "Assegno circolare",
    "MP04": "Contanti presso Tesoreria",
    "MP05": "Bonifico",
    "MP06": "Vaglia cambiario",
    "MP07": "Bollettino bancario",
    "MP08": "Carta di pagamento",
    "MP09": "RID",
    "MP10": "RID utenze",
    "MP11": "RID veloce",
    "MP12": "RIBA",
    "MP13": "MAV",
    "MP14": "Quietanza erario stato",
    "MP15": "Giroconto su conti di contabilità speciale",
    "MP16": "Domiciliazione bancaria",
    "MP17": "Domiciliazione postale",
    "MP18": "Bollettino di c/c postale",
    "MP19": "SEPA Direct Debit",
    "MP20": "SEPA Direct Debit CORE",
    "MP21": "SEPA Direct Debit B2B",
    "MP22": "Trattenuta su somme già riscosse",
    "MP23": "PagoPA",
}


def register_body_tools(mcp: FastMCP) -> None:
    """Register the 7 FatturaElettronicaBody tools on the FastMCP instance."""

    @mcp.tool()
    def build_dati_generali(
        tipo_documento: Annotated[
            str,
            Field(
                description=(
                    "Document type code TD01–TD28. Use get_tipo_documento_codes() for the "
                    "full list. Most invoices use TD01 (standard invoice)."
                )
            ),
        ],
        data: Annotated[
            str,
            Field(
                description=(
                    "Invoice date in ISO 8601 format (YYYY-MM-DD), e.g. '2026-01-15'. "
                    "Must not be a future date for ordinary invoices."
                )
            ),
        ],
        numero: Annotated[
            str,
            Field(
                description=(
                    "Invoice number (Numero), max 20 alphanumeric chars. "
                    "Must be unique and sequential per fiscal year."
                )
            ),
        ],
        divisa: Annotated[
            str,
            Field(
                default="EUR",
                description="ISO 4217 currency code. Default 'EUR'. Other currencies for cross-border invoices.",
            ),
        ] = "EUR",
        causale: Annotated[
            str | list[str] | None,
            Field(
                default=None,
                description=(
                    "Free-text description/reason for the invoice (Causale), max 200 chars each. "
                    "Pass a single string or a list of strings for multiple Causale elements. "
                    "The XSD allows maxOccurs='unbounded'."
                ),
            ),
        ] = None,
        rif_numero_linea: Annotated[
            int | None,
            Field(
                default=None,
                description="Line number reference for credit/debit notes linking back to the original invoice.",
            ),
        ] = None,
        id_documento_riferimento: Annotated[
            str | None,
            Field(
                default=None,
                description="Number of the original invoice (for credit notes TD04, debit notes TD05, etc.).",
            ),
        ] = None,
        data_documento_riferimento: Annotated[
            str | None,
            Field(
                default=None,
                description="Date of the original invoice (YYYY-MM-DD), for TD04/TD05.",
            ),
        ] = None,
    ) -> dict:
        """Build the DatiGenerali block required in every FatturaElettronicaBody.

        Use this as step 6 in the invoice generation workflow, after validate_cessionario()
        and before add_linea_dettaglio(). Call get_tipo_documento_codes() first to select
        the correct TD code (most invoices use TD01; credit notes use TD04; professional
        fee invoices use TD06).

        For credit notes (TD04) or debit notes (TD05), set id_documento_riferimento to the
        original invoice number and data_documento_riferimento to its issue date.

        Validates: tipo_documento must be a valid TD01–TD28 code; data must be YYYY-MM-DD;
        numero must not exceed 20 characters.

        On success returns {'DatiGenerali': {...}} ready for generate_fattura_xml().
        On failure returns {'error': '<reason>'}.
        """
        if tipo_documento not in TIPO_DOCUMENTO:
            return {
                "error": (
                    f"Invalid tipo_documento '{tipo_documento}'. "
                    f"Valid codes: {', '.join(TIPO_DOCUMENTO.keys())}."
                )
            }

        if not validate_date_iso(data):
            return {"error": f"Invalid date format '{data}'. Use YYYY-MM-DD."}

        if len(numero) > 20:
            return {"error": "Invoice number (Numero) must not exceed 20 characters."}

        dati_generali_documento: dict = {
            "TipoDocumento": tipo_documento,
            "Divisa": divisa.upper(),
            "Data": data,
            "Numero": numero,
        }

        if causale:
            if isinstance(causale, str):
                causale = [causale]
            dati_generali_documento["Causale"] = [c[:200] for c in causale]

        dati_generali: dict = {"DatiGeneraliDocumento": dati_generali_documento}

        if id_documento_riferimento:
            dati_riferimento: dict = {"IdDocumento": id_documento_riferimento}
            if data_documento_riferimento:
                dati_riferimento["Data"] = data_documento_riferimento
            if rif_numero_linea:
                dati_riferimento["RiferimentoNumeroLinea"] = rif_numero_linea
            dati_generali["DatiFattureCollegate"] = dati_riferimento

        return {"DatiGenerali": dati_generali}

    @mcp.tool()
    def get_tipo_documento_codes() -> dict:
        """Return the complete list of document type codes (TD01–TD28) with descriptions and use cases.

        Call this to choose the correct TipoDocumento before calling build_dati_generali().
        Common codes: TD01 (standard invoice), TD04 (credit note), TD05 (debit note),
        TD06 (professional fee), TD16–TD19 (reverse charge self-invoices), TD28 (San Marino).

        Always succeeds. Returns {'codes': [{'code', 'description', 'use_case'}, ...], 'total': int}.
        """
        codes = [
            {"code": code, "description": info["description"], "use_case": info["use_case"]}
            for code, info in TIPO_DOCUMENTO.items()
        ]
        return {"codes": codes, "total": len(codes)}

    @mcp.tool()
    def add_linea_dettaglio(
        numero_linea: Annotated[
            int,
            Field(
                description=(
                    "Sequential line number starting at 1. "
                    "Each DettaglioLinee entry must have a unique NumeroLinea."
                ),
                ge=1,
                le=9999,
            ),
        ],
        descrizione: Annotated[
            str,
            Field(description="Description of the good or service (max 1000 chars)."),
        ],
        quantita: Annotated[
            float | None,
            Field(
                default=None,
                description=(
                    "Quantity (Quantita). Optional for services billed as a lump sum. "
                    "When provided, unit_price × quantita should equal prezzo_totale."
                ),
            ),
        ] = None,
        unita_misura: Annotated[
            str | None,
            Field(
                default=None,
                description="Unit of measure (e.g. 'PZ', 'KG', 'ORE', 'M2'). Optional.",
            ),
        ] = None,
        prezzo_unitario: Annotated[
            float,
            Field(description="Unit price before VAT (PrezzoUnitario). Negative for credit notes."),
        ] = 0.0,
        prezzo_totale: Annotated[
            float,
            Field(
                description=(
                    "Total line amount before VAT (PrezzoTotale = quantita × prezzo_unitario). "
                    "Must be provided explicitly; the tool does not auto-compute it."
                )
            ),
        ] = 0.0,
        aliquota_iva: Annotated[
            float,
            Field(
                description=(
                    "VAT rate as a percentage (e.g. 22.0 for 22%, 10.0 for 10%, 0.0 for exempt). "
                    "Use 0.0 together with a Natura code for exempt/out-of-scope supplies."
                ),
                ge=0.0,
                le=100.0,
            ),
        ] = 22.0,
        natura: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Natura exemption code: N1, N2.1, N2.2, N3.1–N3.6, N4, N5, N6.1–N6.9, N7. "
                    "Parent codes N2, N3, N6 are invalid since Jan 2021 and are not accepted. "
                    "Required when aliquota_iva is 0.0. Use get_natura_codes() for the full list."
                ),
            ),
        ] = None,
        ritenuta: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Withholding tax flag: 'SI' to indicate that this line is subject to "
                    "ritenuta d'acconto. Use check_ritenuta_acconto() to compute the amount."
                ),
            ),
        ] = None,
        altri_dati_gestionali: Annotated[
            list[dict] | None,
            Field(
                default=None,
                description=(
                    "Optional list of AltriDatiGestionali entries (DettaglioLinee, XSD "
                    "maxOccurs unbounded). Each entry is a dict with XSD-cased keys: "
                    "'TipoDato' (str, required, max 10 chars), 'RiferimentoTesto' (str, "
                    "optional, max 60 chars), 'RiferimentoNumero' (str/float, optional), "
                    "'RiferimentoData' (str YYYY-MM-DD, optional) — the same shape returned "
                    "by build_sport_worker_exemption_dato_gestionale()['AltriDatiGestionali'], "
                    "which can be passed straight through in this list for the sport-worker "
                    "IRPEF exemption codifica ('ESENZSPORT')."
                ),
            ),
        ] = None,
    ) -> dict:
        """Build a single DettaglioLinee (line item) entry for the FatturaElettronicaBody.

        Use this as step 7 in the invoice generation workflow — call once per line item
        after build_dati_generali(). Collect all returned dicts into a list and pass it
        to compute_totali() (step 8) and then generate_fattura_xml() (step 10).

        numero_linea must be sequential starting at 1; do not reuse numbers in the same invoice.
        prezzo_totale must be provided explicitly (not computed); use negative values for credit notes.
        When aliquota_iva is 0.0, natura is required — call get_natura_codes() to select the code.
        Set ritenuta='SI' on lines subject to withholding tax and include the DatiRitenuta block
        from check_ritenuta_acconto() when generating XML.
        altri_dati_gestionali (optional): structured management data entries, emitted after
        Natura in the XSD element order. See build_sport_worker_exemption_dato_gestionale()
        for the codifica introduced by Specifiche Tecniche 1.9.1.

        On success returns {'DettaglioLinee': {...}}, plus 'warnings' (list[str])
        when aliquota_iva is a non-standard IT VAT rate (outside 4, 5, 10, 22).
        On failure returns {'error': '<reason>'}.
        """
        if aliquota_iva == 0.0 and not natura:
            return {
                "error": (
                    "A Natura code is required when aliquota_iva is 0.0. "
                    "Use get_natura_codes() to choose the correct code."
                )
            }

        if natura and natura not in NATURA_CODES:
            return {
                "error": (
                    f"Invalid natura code '{natura}'. Use get_natura_codes() for the complete list."
                )
            }

        if ritenuta and ritenuta not in ("SI",):
            return {"error": "ritenuta must be 'SI' or omitted."}

        adg_entries: list[dict] = []
        if altri_dati_gestionali:
            for i, entry in enumerate(altri_dati_gestionali):
                tipo_dato = entry.get("TipoDato")
                if not tipo_dato:
                    return {"error": f"altri_dati_gestionali[{i}]: 'TipoDato' is required."}
                if len(tipo_dato) > 10:
                    return {
                        "error": (
                            f"altri_dati_gestionali[{i}]: 'TipoDato' must not exceed 10 characters."
                        )
                    }
                riferimento_testo = entry.get("RiferimentoTesto")
                if riferimento_testo and len(riferimento_testo) > 60:
                    return {
                        "error": (
                            f"altri_dati_gestionali[{i}]: 'RiferimentoTesto' must not "
                            "exceed 60 characters."
                        )
                    }
                riferimento_data = entry.get("RiferimentoData")
                if riferimento_data and not validate_date_iso(riferimento_data):
                    return {
                        "error": (
                            f"altri_dati_gestionali[{i}]: invalid 'RiferimentoData' "
                            f"'{riferimento_data}'. Use YYYY-MM-DD."
                        )
                    }

                adg_xml_entry: dict = {"TipoDato": tipo_dato}
                if riferimento_testo:
                    adg_xml_entry["RiferimentoTesto"] = riferimento_testo
                if entry.get("RiferimentoNumero") is not None:
                    adg_xml_entry["RiferimentoNumero"] = format_amount(entry["RiferimentoNumero"])
                if riferimento_data:
                    adg_xml_entry["RiferimentoData"] = riferimento_data
                adg_entries.append(adg_xml_entry)

        warnings: list[str] = []
        standard_it_rates = {4.0, 5.0, 10.0, 22.0}
        if aliquota_iva != 0.0 and aliquota_iva not in standard_it_rates:
            message = (
                f"Unusual IT VAT rate {aliquota_iva:.2f}% on linea {numero_linea}; "
                "standard rates are 4, 5, 10, 22"
            )
            logger.warning(message)
            warnings.append(message)

        linea: dict = {
            "NumeroLinea": numero_linea,
            "Descrizione": descrizione[:1000],
            "PrezzoUnitario": format_quantity(prezzo_unitario, min_decimals=2),
            "PrezzoTotale": format_amount(prezzo_totale),
            "AliquotaIVA": format_amount(aliquota_iva),
        }

        if quantita is not None:
            linea["Quantita"] = format_quantity(quantita, min_decimals=2)
        if unita_misura:
            linea["UnitaMisura"] = unita_misura
        if natura:
            linea["Natura"] = natura
        if ritenuta:
            linea["Ritenuta"] = ritenuta
        if adg_entries:
            linea["AltriDatiGestionali"] = adg_entries

        result: dict = {"DettaglioLinee": linea}
        if warnings:
            result["warnings"] = warnings
        return result

    @mcp.tool()
    def build_sport_worker_exemption_dato_gestionale(
        riferimento_numero: Annotated[
            float | None,
            Field(
                default=None,
                description=(
                    "Optional cumulative annual compensation amount (EUR) to record in "
                    "RiferimentoNumero. Not mandated by the spec for this codifica — a "
                    "convenience for callers who want to track it on the invoice."
                ),
            ),
        ] = None,
        riferimento_data: Annotated[
            str | None,
            Field(
                default=None,
                description="Optional reference date (YYYY-MM-DD) for RiferimentoData.",
            ),
        ] = None,
    ) -> dict:
        """Build the AltriDatiGestionali entry for the sport-worker IRPEF exemption codifica.

        Covers compensation under art. 36, comma 6, D.Lgs. 36/2021 (lavoro sportivo
        dilettantistico), exempt from the taxable base up to EUR 15,000/year. Sets
        TipoDato to 'ESENZSPORT' — verified against AdE Allegato A – Specifiche
        Tecniche 1.9.1 (in force 2026-05-15). RiferimentoTesto/RiferimentoNumero are
        not mandated for this codifica (unlike e.g. 'ALI-COMP', which requires
        RiferimentoNumero); both are left to the caller's discretion here.

        Pass the returned dict's 'AltriDatiGestionali' value inside a list to
        add_linea_dettaglio()'s altri_dati_gestionali parameter — or pass the dict
        itself if you are constructing the list manually.

        On success returns {'AltriDatiGestionali': {'TipoDato': 'ESENZSPORT', ...}}.
        On failure (invalid riferimento_data) returns {'error': '<reason>'}.
        """
        if riferimento_data and not validate_date_iso(riferimento_data):
            return {"error": f"Invalid riferimento_data '{riferimento_data}'. Use YYYY-MM-DD."}

        entry: dict = {"TipoDato": SPORT_WORKER_EXEMPTION_TIPO_DATO}
        if riferimento_numero is not None:
            entry["RiferimentoNumero"] = format_amount(riferimento_numero)
        if riferimento_data:
            entry["RiferimentoData"] = riferimento_data

        return {"AltriDatiGestionali": entry}

    @mcp.tool()
    def compute_totali(
        linee: Annotated[
            list,
            Field(
                description=(
                    "List of line item dicts, each containing at least: "
                    "'prezzo_totale' (float), 'aliquota_iva' (float), and optionally 'natura' (str). "
                    "These are the raw values, not the DettaglioLinee dicts."
                )
            ),
        ],
    ) -> dict:
        """Compute DatiRiepilogo VAT summary totals grouped by AliquotaIVA and Natura.

        Use this as step 8 in the invoice generation workflow, after all add_linea_dettaglio()
        calls and before generate_fattura_xml(). Pass the raw line values (not the
        DettaglioLinee dicts): each item needs 'prezzo_totale' (float), 'aliquota_iva' (float),
        and optionally 'natura' (str).

        Groups lines by (aliquota_iva, natura) pair, sums imponibile, and computes
        imposta = imponibile × aliquota / 100 (rounded HALF_UP to 2 decimal places).
        EsigibilitaIVA defaults to 'I' (immediata) for all groups.

        Always succeeds (empty list produces empty DatiRiepilogo). Returns:
        {'DatiRiepilogo': [...], 'totale_imponibile': str, 'totale_imposta': str, 'totale_fattura': str}.
        Pass 'DatiRiepilogo' directly to generate_fattura_xml() as dati_riepilogo.
        """
        groups: dict[tuple, dict] = {}

        for linea in linee:
            prezzo_totale = Decimal(str(linea.get("prezzo_totale", 0)))
            aliquota = Decimal(str(linea.get("aliquota_iva", 22)))
            natura = linea.get("natura")

            key = (str(aliquota), natura or "")
            if key not in groups:
                groups[key] = {
                    "AliquotaIVA": f"{aliquota:.2f}",
                    "ImponibileImporto": Decimal(0),
                    "Imposta": Decimal(0),
                    "Natura": natura,
                    "EsigibilitaIVA": "I",  # Immediata (default)
                }

            groups[key]["ImponibileImporto"] += prezzo_totale
            if aliquota > 0:
                groups[key]["Imposta"] += (prezzo_totale * aliquota / 100).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

        riepilogo = []
        totale_imponibile = Decimal(0)
        totale_imposta = Decimal(0)

        for entry in groups.values():
            imponibile = entry["ImponibileImporto"].quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            imposta = entry["Imposta"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            totale_imponibile += imponibile
            totale_imposta += imposta

            riepilogo_entry: dict = {
                "AliquotaIVA": entry["AliquotaIVA"],
                "ImponibileImporto": str(imponibile),
                "Imposta": str(imposta),
                "EsigibilitaIVA": entry["EsigibilitaIVA"],
            }
            if entry["Natura"]:
                riepilogo_entry["Natura"] = entry["Natura"]

            riepilogo.append(riepilogo_entry)

        totale_fattura = (totale_imponibile + totale_imposta).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        return {
            "DatiRiepilogo": riepilogo,
            "totale_imponibile": str(totale_imponibile.quantize(Decimal("0.01"))),
            "totale_imposta": str(totale_imposta.quantize(Decimal("0.01"))),
            "totale_fattura": str(totale_fattura),
        }

    @mcp.tool()
    def get_natura_codes() -> dict:
        """Return the complete list of valid Natura exemption codes with legal references.

        Call this when add_linea_dettaglio() requires a Natura code (i.e. aliquota_iva is 0.0).
        Common codes: N1 (excluded, art. 29 D.Lgs. 10/2026), N2.1 (out-of-scope, territoriality),
        N3.1 (exports), N3.2 (intra-EU supplies), N4 (VAT-exempt), N6.x (reverse charge),
        N7 (OSS/IOSS — VAT paid in another EU state).
        Note: parent codes N2, N3, N6 were removed from the FatturaPA XSD enumeration
        effective 1 January 2021. Use sub-codes (N2.1, N2.2, N3.1–N3.6, N6.1–N6.9) instead.

        Always succeeds. Returns {'codes': [{'code', 'description', 'legal_ref'}, ...], 'total': int}.
        """
        codes = [
            {"code": code, "description": info["description"], "legal_ref": info["legal_ref"]}
            for code, info in NATURA_CODES.items()
        ]
        return {"codes": codes, "total": len(codes)}

    @mcp.tool()
    def build_dati_pagamento(
        condizioni_pagamento: Annotated[
            str,
            Field(
                description=(
                    "Payment terms code: "
                    "'TP01' = full payment in instalments, "
                    "'TP02' = full single payment, "
                    "'TP03' = advance payment."
                )
            ),
        ],
        modalita_pagamento: Annotated[
            str,
            Field(
                description=(
                    "Payment method code MP01–MP23. Common values: "
                    "MP05 (bonifico/bank transfer), MP01 (cash), MP08 (card), "
                    "MP19/MP20/MP21 (SEPA direct debit), MP23 (PagoPA). "
                    "Use a valid MP code from the FatturaPA reference."
                )
            ),
        ],
        importo_pagamento: Annotated[
            float,
            Field(
                description="Payment amount (may equal or differ from invoice total for instalments)."
            ),
        ],
        data_scadenza_pagamento: Annotated[
            str | None,
            Field(
                default=None,
                description="Payment due date (YYYY-MM-DD). Omit for immediate payment.",
            ),
        ] = None,
        iban: Annotated[
            str | None,
            Field(
                default=None,
                description="IBAN for bank transfer (MP05). Validated for format (letters+digits, max 34 chars).",
            ),
        ] = None,
        istituto_finanziario: Annotated[
            str | None,
            Field(
                default=None,
                description="Name of the financial institution (bank name). Optional.",
            ),
        ] = None,
    ) -> dict:
        """Build the DatiPagamento block for the FatturaElettronicaBody.

        Use this as step 9 in the invoice generation workflow, after compute_totali() and
        before generate_fattura_xml(). The block is optional in the XML but strongly
        recommended for B2B invoices.

        condizioni_pagamento: TP01 = instalments, TP02 = single full payment, TP03 = advance.
        modalita_pagamento: MP05 (bank transfer) is most common for B2B; include iban when using MP05.
        importo_pagamento: for TP02 this should equal totale_fattura from compute_totali();
        for TP01 (instalments) call this tool once per instalment tranche.

        Validates: condizioni_pagamento in {TP01, TP02, TP03}; modalita_pagamento in MP01–MP23;
        IBAN format (letters + digits, max 34 chars); data_scadenza_pagamento is YYYY-MM-DD.

        On success returns {'DatiPagamento': {...}} ready for generate_fattura_xml().
        On failure returns {'error': '<reason>'}.
        """
        if condizioni_pagamento not in ("TP01", "TP02", "TP03"):
            return {
                "error": (
                    f"Invalid condizioni_pagamento '{condizioni_pagamento}'. "
                    "Valid values: TP01 (instalments), TP02 (single payment), TP03 (advance)."
                )
            }

        if modalita_pagamento not in MODALITA_PAGAMENTO:
            return {
                "error": (
                    f"Invalid modalita_pagamento '{modalita_pagamento}'. "
                    f"Valid codes: {', '.join(MODALITA_PAGAMENTO.keys())}."
                )
            }

        if iban and not validate_iban(iban):
            return {"error": f"Invalid IBAN format: '{iban}'."}

        if data_scadenza_pagamento and not validate_date_iso(data_scadenza_pagamento):
            return {
                "error": f"Invalid due date format '{data_scadenza_pagamento}'. Use YYYY-MM-DD."
            }

        dettaglio_pagamento: dict = {
            "ModalitaPagamento": modalita_pagamento,
            "ImportoPagamento": f"{importo_pagamento:.2f}",
        }

        if data_scadenza_pagamento:
            dettaglio_pagamento["DataScadenzaPagamento"] = data_scadenza_pagamento
        if iban:
            dettaglio_pagamento["IBAN"] = iban.replace(" ", "").upper()
        if istituto_finanziario:
            dettaglio_pagamento["IstitutoFinanziario"] = istituto_finanziario

        return {
            "DatiPagamento": {
                "CondizioniPagamento": condizioni_pagamento,
                "DettaglioPagamento": dettaglio_pagamento,
            }
        }

    @mcp.tool()
    def add_allegato(
        nome_allegato: Annotated[
            str,
            Field(
                description=(
                    "Attachment file name (NomeAllegato), max 60 chars. "
                    "Include the extension (e.g. 'contract.pdf', 'ddt_001.pdf')."
                )
            ),
        ],
        attachment_base64: Annotated[
            str,
            Field(
                description=(
                    "Base64-encoded content of the attachment. "
                    "Any binary file is accepted; common formats: PDF, XML, JPG, ZIP."
                )
            ),
        ],
        formato_allegato: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "MIME type or format description (FormatoAllegato), max 10 chars. "
                    "Examples: 'PDF', 'XML', 'ZIP'. Optional but recommended."
                ),
            ),
        ] = None,
        descrizione_allegato: Annotated[
            str | None,
            Field(
                default=None,
                description="Short description of the attachment content, max 100 chars. Optional.",
            ),
        ] = None,
    ) -> dict:
        """Build an Allegati (attachment) entry to include in a FatturaPA document.

        Use this when you need to attach supporting documents (e.g. DDT, contract, PDF)
        to the invoice. Call once per file, collect results in a list, and pass it to
        generate_fattura_xml() as the allegati parameter.

        attachment_base64 must be valid standard base64 (RFC 4648); the tool verifies
        decodability. nome_allegato must include the file extension (e.g. 'contract.pdf').
        formato_allegato (e.g. 'PDF', 'XML', 'ZIP') is optional but recommended for
        recipients to identify the content without decoding.

        On success returns {'Allegati': {'NomeAllegato', 'Attachment', 'size_bytes', ...}}.
        On failure returns {'error': '<reason>'} (invalid base64 or name > 60 chars).
        """
        try:
            decoded = base64.b64decode(attachment_base64)
        except Exception as exc:  # noqa: BLE001 — untrusted input; any decode failure becomes a tool error, not a crash
            return {"error": f"Invalid base64 content: {exc}"}

        if len(nome_allegato) > 60:
            return {"error": "nome_allegato must not exceed 60 characters."}

        allegato: dict = {
            "NomeAllegato": nome_allegato,
            "Attachment": attachment_base64,
            "size_bytes": len(decoded),
        }

        if formato_allegato:
            allegato["FormatoAllegato"] = formato_allegato[:10]
        if descrizione_allegato:
            allegato["DescrizioneAllegato"] = descrizione_allegato[:100]

        return {"Allegati": allegato}
