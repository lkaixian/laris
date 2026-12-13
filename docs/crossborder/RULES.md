# Cross-border rule cards

> **Status: not fully confirmed.** Everything here is built and tested against mocks only. The rule cards are still TO VERIFY, the shipping companies are demo data, and the legal wording, the e-invoice send and the customs-agent check of the declaration worksheet (a future improvement) have not been confirmed by a person with official access.

Every legal or tax statement LARIS shows for buying from overseas comes from a card in `config/crossborder_rules.yaml`. No model writes or decides any of it.
A card is **VERIFIED** only when a person has read the official source and entered their initials and the date; until then it is **TO VERIFY** and the screen says so.
A card older than 180 days since its last check shows a "may be out of date" note. Drafted from general knowledge on 2026-12-13; **none has been checked against an official source yet.**

Footer on every guide screen: "Guidance, not legal or tax advice. Confirm with Royal Malaysian Customs, LHDN or a licensed customs agent."

| Card | Country | Authority | Source | Status | Verified by | Last checked |
|---|---|---|---|---|---|---|
| `my_hs_lookup` | MY | Royal Malaysian Customs Department | https://www.customs.gov.my | TO VERIFY | - | - |
| `my_prohibited` | MY | Royal Malaysian Customs Department | https://www.customs.gov.my | TO VERIFY | - | - |
| `my_docs_before` | MY | Royal Malaysian Customs Department | https://www.customs.gov.my | TO VERIFY | - | - |
| `my_form_e` | MY | Ministry of Investment, Trade and Industry (MITI) / Royal Malaysian Customs Department | https://www.miti.gov.my | TO VERIFY | - | - |
| `my_form_d` | MY | Ministry of Investment, Trade and Industry (MITI) / Royal Malaysian Customs Department | https://www.miti.gov.my | TO VERIFY | - | - |
| `my_landed_cost` | MY | Royal Malaysian Customs Department | https://www.customs.gov.my | TO VERIFY | - | - |
| `my_k1` | MY | Royal Malaysian Customs Department | https://www.customs.gov.my | TO VERIFY | - | - |
| `my_self_billed` | MY | Inland Revenue Board of Malaysia (LHDN) | https://www.hasil.gov.my/en/e-invoice/ | TO VERIFY | - | - |
| `my_self_billed_due` | MY | Inland Revenue Board of Malaysia (LHDN) | https://www.hasil.gov.my/en/e-invoice/ | TO VERIFY | - | - |
| `my_records` | MY | Inland Revenue Board of Malaysia (LHDN) / Royal Malaysian Customs Department | https://www.hasil.gov.my | TO VERIFY | - | - |
| `sg_export_permit` | SG | Singapore Customs | https://www.customs.gov.sg | TO VERIFY | - | - |
| `sg_checkpoint` | SG | Immigration and Checkpoints Authority (ICA) / Singapore Customs | https://www.customs.gov.sg | TO VERIFY | - | - |

## Constants the code uses (also in the YAML, to be verified)
| Name | Value |
|---|---|
| `self_billed_type_code` | `11` |
| `self_billed_classification` | `034` |
| `foreign_supplier_tin` | `EI00000000030` |
| `foreign_supplier_msic` | `00000` |
| `hs_digits` | `{'MY': 10, 'SG': 8}` |
| `stale_after_days` | `180` |
| `drafted_on` | `2026-12-13` |

## How to verify a card
1. Open the source link, read the current rule, and compare it with the card text in English and Malay.
2. Correct the text in the YAML if it is wrong. Set `status: VERIFIED`, `verified_by: <initials>` and `last_checked: <date>`.
3. Run `python -m pytest -q tests/test_import_guide.py`. A card marked VERIFIED without initials and a date is shown as TO VERIFY.
