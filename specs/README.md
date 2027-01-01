# specs — mcp-fattura-elettronica-it

Reference documents for the Italian FatturaPA / SdI electronic invoicing package.
All files sourced from Agenzia delle Entrate (AdE) official publications.
Retrieved: 2026-05-21, except where a later date is given.

---

## XSD schemas (active — in `../schemas/`)

The XSD files are stored in `src/mcp_fattura_elettronica_it/schemas/` so the validator can load them
without path gymnastics. This directory holds the non-schema specs only.

| File | Version | Format | Supplied as | Source | Retrieved |
|---|---|---|---|---|---|
| `FatturaPA_FPR12_v1.2.4.xsd` | 1.2.4 | FPR12 (B2B/B2C) | `Schema_VFPR12_v1.2.4_24112026.xsd` | https://www.agenziaentrate.gov.it/portale/specifiche-tecniche-versione-1.10-utilizzabili-dall-11-gennaio-2027 | 2027-01-01 |
| `FatturaPA_FPA12_v1.2.4.xsd` | 1.2.4 | FPA12 (B2G/PA) | same file | same page | 2027-01-01 |
| `FatturaSemplificata_VFSM10_v1.0.3.xsd` | 1.0.3 | VFSM10 (simplified invoice) | `Schema_VFSM10_v1.0.3_24112026.xsd` | same page | 2027-01-01 |

Compared with 1.2.3 and 1.0.2, the new schemas change documentation texts and add `RF21`; the
simplified schema also drops the unreferenced type `Art73Type`. The earlier schemas are therefore not
kept for older documents.

**Namespace note:** FPR12 and FPA12 share namespace
`http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2`. The simplified invoice
format (VFSM10, covering TD07/TD08/TD09) uses a separate namespace
`http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.0` and is a distinct XML
format; it cannot be validated against the ordinary invoice XSD.

**Schema content note:** `FatturaPA_FPR12_v1.2.4.xsd` and `FatturaPA_FPA12_v1.2.4.xsd`
are byte-identical — the ordinary FatturaPA schema does not itself distinguish FPR12
from FPA12. The two `FormatoTrasmissione` values differ only in SdI business rules
(e.g. the 6-char IPA `CodiceDestinatario` required for FPA12), not in XSD structure.
Both files are kept bundled under separate names so format-keyed schema lookup
(`_get_xsd_path`) stays simple, and so the audit gate's schema-presence check
(CHECK 5b) continues to verify both.

---

## Technical specifications

| File | Description | Version | Source | Retrieved |
|---|---|---|---|---|
| `Allegato A - Specifiche tecniche vers 1.10_241126.pdf` | Invoice format, codes and SdI controls, including the error codes (Italian) | 1.10 (status table 20/11/2026, file of 24/11/2026) | https://www.agenziaentrate.gov.it/portale/specifiche-tecniche-versione-1.10-utilizzabili-dall-11-gennaio-2027 | 2027-01-01 |
| `Appendix A - Technical Specifications vers 1.10_24112026.pdf` | English version of Allegato A | 1.10 | same page | 2027-01-01 |
| `Motivi_dell_aggiornamento_24novembre2026.pdf` | Reasons for each update | 24/11/2026 | same page | 2027-01-01 |
| `Specifiche-tecniche-relative-al-Sistema-di-Interscambio-versione-1.8.4.pdf` | SdI technical specification — submission endpoints, notification types, file format rules | 1.8.4 | AdE / fatturapa.gov.it | 2026-05-21 |
| `Specifiche_tecniche_del_formato_FatturaPA_V1.4.pdf` | FatturaPA XML format specification (older reference; v1.4) | 1.4 | AdE | 2026-05-21 |
| `Specifiche-Tecniche-Fatturazione-Europea-v2.6.pdf` | European e-invoicing technical specification — EN 16931 / UBL / CII interoperability | 2.6 | AdE | 2026-05-21 |

---

## Presentation materials

Retrieved 2027-01-01 from the 1.10 page above.

| File | Description | Format |
|---|---|---|
| `RappresentazioneTabellareFattOrdinaria_24112026.xlsx` | Tabular reference for ordinary invoice elements | XLSX |
| `RappresentazioneTabellareFattSemplificata_24112026.xlsx` | Tabular reference for simplified invoice elements | XLSX |
| `Foglio_di_stile_fattura_ordinaria_ver1.2.4.xsl` | Stylesheet for ordinary invoices (v1.2.4) | XSL |
| `Foglio_di_stile_VFSM10_v1.0.3.xsl` | Stylesheet for simplified invoices (v1.0.3) | XSL |
| `Foglio_di_stile_fatturaPA_v1.2.3.xsl` | Stylesheet for public administration invoices (v1.2.3, retrieved 2026-05-21) | XSL |

`[NEED: Foglio di stile fatturaPA 1.2.4]`, if AdE publishes one; only the ordinary and simplified
stylesheets were available for 1.10.

---

## Version history note

XSD 1.2.4 and VFSM10 1.0.3 accompany Specifiche tecniche 1.10, which adds the fiscal regime RF21 and
the legal references of D.Lgs. 10/2026. XSD 1.2.3 had added TD29. The XML namespaces are unchanged.

The documents state that D.Lgs. 10/2026 applies from 1 January 2027. The date from which 1.10 is
usable, 11 January 2027, appears in the address of the publication page, not inside these documents.

There is no FatturaPA version "1.6.1".

---

## SDICoop endpoint URLs — unresolved (IT-LC-5)

`sdi/config.py:75` carries `[NEED: verify SDICoop test/production endpoint URLs from AdE
accreditation portal]` for the hardcoded defaults `https://testservizi.fatturapa.it/ricevi_fatture`
(test) and `https://servizi.fatturapa.it/ricevi_fatture` (production).

Checked 2026-08-06 against the bundled `Specifiche-tecniche-relative-al-Sistema-di-Interscambio-
versione-1.8.4.pdf`: the document describes the SdICoop web-service model (SOAP/HTTPS, WSDL) at a
conceptual level (§3.1.2, §3.2.2) but explicitly defers the actual endpoint URLs and WSDL contracts
to separate documents — "Istruzioni per il servizio SDICoop - Trasmissione" and "... - Ricezione" —
published on the AdE accreditation portal, which is not bundled in `specs/`. No endpoint URL string
appears anywhere in the PDF.

**Result: not confirmed.** The `[NEED: verify]` marker in `sdi/config.py` stays in place. Resolving
this requires either downloading the "Istruzioni per il servizio SDICoop" documents from the AdE
accreditation portal, or verified confirmation from an accredited SDI channel operator.

---

## No public SdI API

SdI does not expose a public Swagger/OpenAPI endpoint. Connectivity to production is
via accredited SOAP web services, SFTP, or PEC. Accreditation requires registration
of your endpoint and certificate with AdE. The `Specifiche-tecniche-relative-al-
Sistema-di-Interscambio-versione-1.8.4.pdf` describes the SOAP interface in detail.
