"""Step 105: a custom role with NO permissions is read-only, and sees no cost or margin figure (docs/roles.md, route-to-gate table)."""
import json
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute

from src.api.deps import STAFF_HIDE
from src.app import app
from support.fixtures import env, pg_url  # noqa: F401
from test_api import keys, seed_quote
from test_rfq import JPEG, ask, listing, reply_in, setup
from test_roles import member, role

# Write routes a zero-permission user may call: the person's own account, public pages, and the read-only assistant.
# Adding a route here is a security decision; every other write route must answer 403 to a zero-permission role.
OPEN = {
    ("POST", "/api/admin/cohorts"), ("POST", "/api/admin/cohorts/demo"), ("POST", "/api/admin/cohorts/{cid}/join-code"), ("POST", "/api/admin/cohorts/{cid}/partner-invites"),  # platform admin only: 404 for everyone else, tests/test_cohorts.py
    ("POST", "/api/admin/opportunities/{pid}/remove"),  # platform admin only: 404 for everyone else, tests/test_opportunities.py
    ("POST", "/api/admin/shipping/companies"), ("PUT", "/api/admin/shipping/companies/{cid}"), ("POST", "/api/admin/shipping/companies/{cid}/verify"),
    ("POST", "/api/admin/shipping/companies/{cid}/status"), ("POST", "/api/admin/shipping/companies/{cid}/referral"), ("POST", "/api/admin/shipping/applications/{aid}/decide"),
    ("POST", "/api/admin/shipping/import"), ("POST", "/api/admin/shipping/demo"),  # platform admin only: 404 for everyone else, tests/test_shipping_directory.py
    ("POST", "/api/admin/shipping/reviews/{vid}/hide"), ("POST", "/api/public/shipping/reply/{token}"),  # admin only (404) / a company's own reply link: tests/test_shipping_outcomes.py
    ("POST", "/api/tickets"), ("POST", "/api/tickets/{tid}/messages"), ("POST", "/api/tickets/{tid}/files"), ("POST", "/api/tickets/{tid}/close"), ("POST", "/api/tickets/{tid}/helped"), ("POST", "/api/tickets/{tid}/delete"),  # a problem report, no account: its link is the secret, throttled
    ("POST", "/api/admin/tickets/{no}/reply"), ("POST", "/api/admin/tickets/{no}/status"), ("POST", "/api/admin/tickets/{no}/delete"), ("PUT", "/api/admin/tickets/{no}/tags"), ("PUT", "/api/admin/ticket-answers"), ("DELETE", "/api/admin/ticket-answers/{aid}"),  # LARIS team only: 404 for everyone else, both in tests/test_tickets.py
    ("PUT", "/api/forum/me"), ("POST", "/api/forum"), ("POST", "/api/forum/{tid}/posts"), ("POST", "/api/forum/posts/{pid}/delete"), ("POST", "/api/forum/posts/{pid}/report"),  # a person's own words in the public Forum, under a name they chose, throttled
    ("POST", "/api/admin/forum/posts/{pid}/{do}"),  # LARIS team only: 404 for everyone else, tests/test_forum.py
    ("POST", "/api/public/shipping/apply"),  # a shipping company with no account: queued for the admin, throttled, tests/test_shipping_directory.py
    ("POST", "/api/public/shipping/quote/{token}"),  # a company replying through its own hashed link, tests/test_shipping_quotes.py
    ("PUT", "/api/public/website-upload/{token}"), ("POST", "/api/public/website-upload/{token}"),  # one file by a secret address that works once, tests/test_ai_connect.py
    ("POST", "/api/public/opportunities"), ("POST", "/api/public/opportunities/verify"), ("POST", "/api/public/opportunities/manage/{token}/end"),  # a buyer with no account: email-confirmed token, tests/test_opportunities.py
    ("POST", "/api/partner/login"), ("POST", "/api/partner/logout"), ("POST", "/api/partner/invite/preview"), ("POST", "/api/partner/invite/accept"),  # a partner's own token, no business role: tests/test_cohorts.py
    ("POST", "/api/login"), ("POST", "/api/logout"),
    ("POST", "/api/push/subscribe"), ("POST", "/api/push/unsubscribe"), ("POST", "/api/push/test"),  # a person's own devices, whatever the role: tests/test_push.py
    ("POST", "/api/signup"), ("POST", "/api/signup/verify"), ("POST", "/api/signup/resend"), ("POST", "/api/signup/check"),
    ("POST", "/api/password/forgot"), ("POST", "/api/password/reset"),
    ("POST", "/api/invites/preview"), ("POST", "/api/invites/accept"),
    ("POST", "/api/me/password"), ("PUT", "/api/me/language"), ("PUT", "/api/me/photo"), ("PUT", "/api/me/home-layout"), ("POST", "/api/me/sessions/revoke-others"), ("DELETE", "/api/me/sessions/{sid}"),
    ("POST", "/api/telegram/app"), ("POST", "/api/telegram/app/unlink"), ("POST", "/api/telegram/app/ticket"), ("POST", "/api/telegram/app/ticket/read"), ("POST", "/api/telegram/app/ticket/say"), ("POST", "/api/telegram/app/bot"), ("POST", "/api/telegram/app/bot/save"),  # the page inside Telegram: signed by Telegram, tests/test_telegram_bots.py, tests/test_more_bots.py
    ("POST", "/api/cloud/telegram/bots"), ("POST", "/api/cloud/telegram/new"), ("POST", "/api/cloud/telegram/result"),  # the licence key of an own server is the way in, tests/test_more_bots.py
    ("POST", "/api/me/telegram-link"), ("DELETE", "/api/me/telegram-link"),  # a person links or unlinks their own Telegram
    ("POST", "/api/cloud/v1/chat/completions"), ("POST", "/api/cloud/v1/audio/transcriptions"), ("PUT", "/api/cloud/address"), ("DELETE", "/api/cloud/address"),  # another installation, its signed licence key is the credential, tests/test_cloud.py
    ("POST", "/api/license/admin/public-key"), ("PUT", "/api/license/admin/badges"), ("POST", "/api/license/admin/issue"), ("POST", "/api/license/admin/licences/{tenant_id}/request"), ("POST", "/api/license/admin/licences/{tenant_id}/revoke"), ("POST", "/api/license/admin/refunds/{bill}/paid"), ("POST", "/api/license/admin/licences/{tenant_id}/restore"), ("PUT", "/api/license/admin/licences/{tenant_id}/standing"),  # platform admin only: 404 (not 403) for everyone else, tests/test_license_admin.py
    ("POST", "/api/cloud/backups"), ("DELETE", "/api/cloud/backups/{box}/{name}"),  # the licence key is the way in, tests/test_cloud_backups.py
    ("POST", "/api/cloud/signin"), ("POST", "/api/cloud/signin/answer"),  # the Enterprise setup asks to be let in; an owner decides in the browser, tests/test_installer.py
    ("POST", "/api/license/installer/{code}"),  # 404 where LARIS_CLOUD is off, else owner only, tests/test_installer.py
    ("POST", "/api/store/recover"),  # nobody can sign in: the recovery code is the credential, throttled, tests/test_stores.py
    ("POST", "/api/me/onboarding"),  # a person's own tour progress, tests/test_onboarding.py
    ("POST", "/api/v1/quote-price"),  # no user session at all: an owner-issued API key (X-API-Key) is the credential; read-only pricing, tests/test_public_api.py
    ("POST", "/api/public/quote/{token}/accept"), ("POST", "/api/public/quote/{token}/decline"),  # the customer's own link, tests/test_accept.py
    ("POST", "/api/public/delivery/{token}/sign"),  # the customer's own link, tests/test_chain_delivery.py
    ("POST", "/api/public/delivery/{token}/feedback"),  # the customer's own link, tests/test_wave2_ops.py
    ("POST", "/api/login/device"),  # the link in the owner's email is the credential, tests/test_devices.py
    ("POST", "/api/me/confirm/start"), ("POST", "/api/me/confirm/approval"), ("POST", "/api/me/confirm"), ("POST", "/api/me/email"), ("POST", "/api/me/email/confirm"),  # one's own account, tests/test_account.py
    ("POST", "/api/me/2fa/setup"), ("POST", "/api/me/2fa/enable"), ("POST", "/api/me/2fa/disable"),
    ("POST", "/api/me/2fa/email/send"), ("POST", "/api/me/2fa/email/enable"), ("POST", "/api/me/2fa/email/disable"),  # tests/test_email_2fa.py
    ("POST", "/api/me/app/pair"), ("POST", "/api/me/app/connect"), ("POST", "/api/me/app/enable"), ("POST", "/api/me/app/disable"), ("POST", "/api/app/push-token"), ("POST", "/api/me/app/devices/{did}/remove"), ("POST", "/api/me/2fa/recovery"),
    ("POST", "/api/me/passkeys/options"), ("POST", "/api/me/passkeys"), ("POST", "/api/me/passkeys/{pid}/remove"), ("POST", "/api/login/passkey/options"), ("POST", "/api/login/passkey"),  # own passkeys and signing in with one, tests/test_passkeys.py
    ("POST", "/api/admin/two-step-resets"), ("POST", "/api/admin/two-step-resets/{rid}/stop"),  # platform admin only: 404 for everyone else, tests/test_two_step_reset.py
     # tests/test_app_approval.py
    ("POST", "/api/me/google/link"), ("DELETE", "/api/me/google"), ("POST", "/api/login/google"), ("POST", "/api/login/google/device"), ("POST", "/api/login/google/device/approve"),  # a person's own Google link and sign-in: password or Google token is the credential, tests/test_google_signin.py
    ("POST", "/api/app/pair"), ("POST", "/api/app/session"), ("POST", "/api/app/leave"), ("POST", "/api/app/challenges"), ("POST", "/api/app/challenges/answer"), ("POST", "/api/login/approval"), ("POST", "/api/login/qr"), ("POST", "/api/app/qr"),  # the phone proves itself by signature, the sign-in screen by its secret  # a person's own sign-in, password checked, tests/test_wave2_ops.py
    ("POST", "/api/assistant/guide"),  # navigation help for any signed-in user; 403 ai_off unless the owner turned it on, tests/test_ai_guide.py
    ("POST", "/api/public/enquire/{token}"),  # the public enquiry form, tests/test_wave3_sales.py
    ("POST", "/api/public/form/{slug}"),  # a public Builder form, tests/test_forms.py
    ("POST", "/api/public/account/{token}/orders/{job_id}/reorder"),  # the customer's own link, tests/test_batch_c.py
    ("POST", "/api/public/order/{token}/paid"),  # the customer's own link; a claim, never money: tests/test_payment_claims.py
    ("POST", "/api/public/book/{token}/{slot_id}"),  # the public booking page, tests/test_batch_c.py
    ("POST", "/api/public/supplier/{token}/orders/{po_id}/confirm"), ("POST", "/api/public/supplier/{token}/prices"),  # the supplier's own link, tests/test_batch_b.py
    ("POST", "/api/oauth/register"), ("POST", "/api/oauth/finish"), ("POST", "/api/oauth/token"), ("POST", "/api/oauth/revoke"),  # an AI tool signing in: signed client id, one-time ticket and code, tests/test_ai_connect.py
    ("POST", "/api/mcp"),  # no user session: an owner-issued MCP key bound to a staff role is the credential; read-only search, tests/test_mcp.py
    ("POST", "/api/assistant"),  # answers questions with the caller's own scrubbed read access; changes nothing
    ("POST", "/api/contracts/{cid}/transition"),  # gated inside, after the contract is found (404 for an unknown id): approval limits and manage_contracts, tests/test_suppliers_api.py
}
ID = str(uuid4())
SEND = {"to": "parsed"}
# Minimal VALID request per gated route, so the 403 can only come from the gate and not from a 404 / 422 on the way.
REQ = {
    ("POST", "/api/store/recovery-code"): {"json": {"password": "x"}}, ("PUT", "/api/store/keep-open"): {"json": {"on": True}},  # owner only, src/api/store_routes.py
    ("POST", "/api/me/business/deletion/code"): {"json": {"password": "x"}}, ("POST", "/api/me/business/deletion"): {"json": {"password": "x", "code": "000000"}},
    ("DELETE", "/api/me/business/deletion"): {},  # owner only, src/api/closing.py
    ("POST", "/api/documents/{doc_id}/transition"): {"json": SEND},
    ("POST", "/api/documents/{doc_id}/send"): {"json": {"channel": "email"}},
    ("POST", "/api/documents/{doc_id}/accept-link"): {}, ("POST", "/api/documents/{doc_id}/whatsapp"): {},
    ("POST", "/api/documents/import-sent"): {"data": {"customer": "x"}},
    ("POST", "/api/documents/{doc_id}/lines/{line_id}"): {"json": {"qty": 1}},
    ("POST", "/api/settings"): {"json": {"brand_color": "#112233"}},
    ("POST", "/api/jobs"): {"json": {"title": "Fix the shop sign"}},
    ("PUT", "/api/contacts/{contact_id}/credit"): {"json": {"credit_limit": "100.00"}},
    ("POST", "/api/jobs/{job_id}/credit-release"): {},
    ("POST", "/api/recurring"): {"json": {"party_id": ID, "title": "Retainer", "amount": "100.00", "next_on": "2026-01-01"}},
    ("POST", "/api/recurring/{rec_id}"): {"json": {"active": False}},
    ("POST", "/api/recurring/{rec_id}/run"): {},
    ("POST", "/api/expenses/propose-from-receipt"): {"files": {"image": ("r.png", b"x", "image/png")}},
    ("PUT", "/api/settings/approval-levels"): {"json": {"levels": []}},
    ("POST", "/api/documents/{doc_id}/signoff"): {},
    ("POST", "/api/approval-delegations"): {"json": {"to_user": ID, "starts_on": "2026-01-01", "ends_on": "2026-01-02"}},
    ("DELETE", "/api/approval-delegations/{did}"): {},
    ("PUT", "/api/settings/pdf-report"): {"json": {"every": None}},
    ("POST", "/api/import/price-list/preview"): {"files": {"file": ("p.csv", b"a,b", "text/csv")}},
    ("POST", "/api/import/contacts/preview"): {"files": {"file": ("c.csv", b"Name\nA", "text/csv")}},
    ("POST", "/api/import/contacts"): {"json": {"rows": [{"name": "A"}]}},
    ("POST", "/api/import/contacts/{batch}/undo"): {},
    ("POST", "/api/workflow/rules"): {"json": {"trigger": "order_done", "action": "raise_priority"}},
    ("POST", "/api/workflow/rules/{rule_id}"): {"json": {"enabled": True}},
    ("DELETE", "/api/workflow/rules/{rule_id}"): {},
    ("POST", "/api/workflow/check"): {},
    ("POST", "/api/workflow/runs/{run_id}"): {"json": {"approve": True}},
    ("POST", "/api/branches"): {"json": {"name": "Ipoh"}},
    ("DELETE", "/api/branches/{branch_id}"): {},
    ("PUT", "/api/jobs/{job_id}/branch"): {"json": {"branch_id": None}},
    ("POST", "/api/bank/preview"): {"files": {"file": ("s.csv", b"date,amount", "text/csv")}},
    ("POST", "/api/chain"): {"json": {"kind": "so", "customer_id": ID, "lines": [{"description": "x", "qty": 1, "unit_price": 1}]}},
    ("POST", "/api/chain/from-quote/{quote_id}"): {"json": {}},
    ("POST", "/api/chain/{doc_id}/convert"): {"json": {"to": "so"}},
    ("POST", "/api/chain/{doc_id}/receive"): {"json": {"lines": [{"no": 1, "qty": 1}]}},
    ("POST", "/api/jobs/{job_id}/credit-notes"): {"json": {"amount": "10.00", "reason": "test"}},
    ("PUT", "/api/chain/{doc_id}/import-file"): {"json": {"asked_docs": True}},
    ("POST", "/api/chain/{doc_id}/shipping-requests"): {"json": {"service": "sea_lcl", "origin": "Shenzhen", "destination": "Pasir Gudang", "weight_kg": "10", "cbm": "1", "packages": 1, "goods_description": "LED strips", "ready_on": "2030-01-01", "company_ids": [ID]}},
    ("PUT", "/api/shipping-requests/{rid}/fx"): {"json": {"currency": "CNY", "rate": "0.62", "on": "2026-12-13", "source": "typed"}},
    ("PUT", "/api/shipping-requests/{rid}/outcome"): {"json": {"ship_on": "2026-01-01", "delivered_on": "2026-01-02", "total_paid": "10", "currency": "MYR"}},
    ("POST", "/api/shipping-requests/{rid}/choose"): {"json": {"quote_id": ID}},
    ("POST", "/api/chain/{doc_id}/self-billed/submit"): {},
    ("POST", "/api/chain/{doc_id}/transition"): {"json": {"to": "cancelled", "reason": "x"}},
    ("POST", "/api/chain/buy/compare"): {"json": {"quotes": [{"supplier": "A", "total": 1}, {"supplier": "B", "total": 2}]}},
    ("POST", "/api/chain/buy/margin"): {"json": {"sell_total": 2, "cost_total": 1}},
    ("POST", "/api/jobs/{job_id}"): {"json": {"status": "doing"}},
    ("POST", "/api/followups/{fid}"): {"json": {"action": "skip"}},
    ("POST", "/api/jobs/{job_id}/proforma"): {"json": {}},
    ("PUT", "/api/settings/billplz"): {"json": {"api_key": "k" * 20, "x_signature": "x" * 20}},
    ("DELETE", "/api/settings/billplz"): {},
    ("PUT", "/api/settings/stripe"): {"json": {"secret_key": "sk_test_abcdefgh"}},
    ("DELETE", "/api/settings/stripe"): {},
    ("POST", "/api/jobs/{job_id}/deposit-link"): {},
    ("PUT", "/api/settings/web-form"): {"json": {"enabled": True}},
    ("POST", "/api/forms/import"): {"files": {"file": ("f.json", b"{}", "application/json")}}, ("POST", "/api/forms"): {"json": {"draft": {}}}, ("POST", "/api/forms/preview"): {"json": {"draft": {}}}, ("PUT", "/api/forms/{fid}"): {"json": {"draft": {}}},
    ("POST", "/api/contacts/{pid}/same"): {"json": {"other": ID, "same": True}}, ("DELETE", "/api/contacts/same/{sid}"): {}, ("POST", "/api/forms/{fid}/versions"): {"json": {"name": "x"}}, ("DELETE", "/api/forms/{fid}/versions/{number}"): {}, ("PUT", "/api/forms/{fid}/rules"): {"json": {"keep_days": None, "day_max": None}}, ("POST", "/api/forms/{fid}/publish"): {}, ("POST", "/api/forms/{fid}/open"): {"json": {"open": True}}, ("DELETE", "/api/forms/{fid}"): {}, ("DELETE", "/api/forms/answers/{aid}"): {},
    ("POST", "/api/inbox/{eid}"): {"json": {"action": "close"}},
    ("POST", "/api/inbox/{eid}/draft"): {},
    ("POST", "/api/inbox/{eid}/reply"): {"json": {"text": "Hi"}},
    ("PUT", "/api/settings/price-rules"): {"json": {}},
    ("POST", "/api/enquiries/read"): {"files": {"file": ("a.jpg", JPEG, "image/jpeg")}},
    ("PUT", "/api/print3d/rates"): {"json": {"target_margin_pct": 40, "labour_rate_hour": 20, "design_rate_hour": 60, "min_order_charge": 15}},
    ("POST", "/api/print3d/estimate"): {"files": {"file": ("a.stl", b"x" * 100)}},
    ("POST", "/api/print3d/quote"): {"files": {"file": ("a.stl", b"x" * 100)}, "data": {"customer": "x"}},
    ("PUT", "/api/settings/quote-currency"): {"json": {}},
    ("POST", "/api/settings/quote-currency/read"): {"json": {"currency": "SGD"}},
    ("POST", "/api/settings/quote-currency/refresh"): {},
    ("PUT", "/api/documents/{doc_id}/currency"): {"json": {}},
    ("POST", "/api/documents/quote"): {"json": {"customer": "x", "lines": [{"description": "x", "qty": 1, "uom": "u", "unit_price": 1}]}},
    ("POST", "/api/documents/{doc_id}/revise"): {"json": {"lines": [{"description": "x", "qty": 1, "uom": "u", "unit_price": 1}]}},
    ("PUT", "/api/settings/discount-limits"): {"json": {"limits": {}}},
    ("POST", "/api/documents/{doc_id}/discount"): {"json": {"pct": "1"}},
    ("POST", "/api/documents/{doc_id}/discount/decide"): {"json": {"approve": True}},
    ("PUT", "/api/customers/{cid}/prices"): {"json": {}},
    ("PUT", "/api/documents/{doc_id}/options"): {"json": {"options": []}},
    ("POST", "/api/price-preview"): {"json": {"items": [{"key": "x", "qty": 1}]}},
    ("POST", "/api/jobs/{job_id}/deposit/check"): {},
    ("POST", "/api/deal-docs/{doc_id}/send"): {},
    ("POST", "/api/jobs/{job_id}/payments"): {"json": {"amount": "1.00", "method": "cash", "paid_on": "2026-01-01", "purpose": "deposit", "idempotency_key": "k" * 12}},
    ("POST", "/api/jobs/{job_id}/invoice"): {"json": {}},
    ("POST", "/api/jobs/{job_id}/delivery-orders"): {"json": {}},
    ("POST", "/api/deal-docs/{doc_id}/delivery-link"): {},
    ("POST", "/api/payments/propose-from-slip"): {"files": {"image": ("s.jpg", JPEG, "image/jpeg")}},
    ("POST", "/api/payment-claims/{cid}/refuse"): {"json": {"reason": "not in our account"}},
    ("POST", "/api/payments/{pid}/reverse"): {"json": {"reason": "wrong amount"}},
    ("POST", "/api/deal-docs/{doc_id}/void"): {"json": {"reason": "wrong amount"}},
    ("POST", "/api/expenses"): {"json": {"spent_on": "2026-01-01", "category": "rent", "amount": "1.00"}},
    ("POST", "/api/expenses/{expense_id}/void"): {"json": {"reason": "typed twice"}},
    ("PUT", "/api/settings/doc-layout/{kind}"): {"json": {}},
    ("PUT", "/api/settings/doc-templates/{stage}"): {"files": {"file": ("t.docx", b"x", "application/octet-stream")}},
    ("DELETE", "/api/settings/doc-templates/{stage}"): {},
    ("POST", "/api/settings/doc-templates/{stage}/draft"): {"json": {"use": True}},
    ("POST", "/api/field-proposals/{pid}/decide"): {"json": {"decision": "ignore"}},
    ("POST", "/api/enquiries/simulate"): {"json": {"channel": "web", "text": "x"}},
    ("POST", "/api/documents/ingest"): {"data": {"text": "x"}},
    ("POST", "/api/parties/{party_id}/erase"): {},
    ("POST", "/api/documents/manual"): {"json": {"supplier": "S", "lines": [{"description": "d", "qty": 1, "uom": "pcs", "unit_price": 1}]}},
    ("POST", "/api/contacts"): {"json": {"role": "customer", "name": "x"}},
    ("POST", "/api/contacts/{pid}"): {"json": {"notes": "x"}},
    ("POST", "/api/invites"): {"json": {"email": "a@example.test", "role": "staff"}},
    ("POST", "/api/invites/{iid}/resend"): {},
    ("DELETE", "/api/invites/{iid}"): {},
    ("POST", "/api/listings"): {"files": {"image": ("i.jpg", JPEG, "image/jpeg")}},
    ("POST", "/api/catalog/categories"): {"json": {"name": "x"}},
    ("PUT", "/api/reports/targets"): {"json": {}},
    ("POST", "/api/catalog/categories/rename"): {"json": {"old": "x", "new": "y"}},
    ("POST", "/api/catalog/categories/delete"): {"json": {"name": "x"}},
    ("POST", "/api/catalog/items/move"): {"json": {"item_ids": [ID], "category": "x"}},
    ("POST", "/api/catalog/items/accept-suggestions"): {"json": {"item_ids": [ID]}},
    ("PATCH", "/api/listings/{listing_id}/items/{item_id}"): {"json": {"description": "x"}},
    ("POST", "/api/listings/{listing_id}/items/{item_id}/cutout"): {"files": {"file": ("c.png", b"x", "image/png")}},
    ("DELETE", "/api/listings/{listing_id}/items/{item_id}/cutout"): {},
    ("POST", "/api/listings/{listing_id}/items/{item_id}/ask"): {"json": {"supplier_ids": [ID]}},
    ("POST", "/api/rfq"): {"files": {"image": ("i.jpg", JPEG, "image/jpeg")}, "data": {"description": "d", "supplier_ids": ID}},
    ("POST", "/api/rfq/{rfq_id}/replies/{reply_id}/accept"): {"json": {"item_key": "x"}},
    ("POST", "/api/roles"): {"json": {"name": "x", "permissions": []}},
    ("PATCH", "/api/roles/{rid}"): {"json": {"name": "x"}},
    ("DELETE", "/api/roles/{rid}"): {},
    ("POST", "/api/users"): {"json": {"name": "n", "username": "someone", "role": "staff", "password": "correct horse battery 1"}},
    ("POST", "/api/users/{uid}"): {"json": {"name": "n"}},
    ("POST", "/api/settings/channels"): {"json": {"wa_phone_number_id": "12345678"}},
    ("POST", "/api/settings/whatsapp/disconnect"): {},
    ("POST", "/api/settings/whatsapp/signup"): {"json": {"code": "c" * 40, "waba_id": "12345678"}},
    ("POST", "/api/settings/whatsapp/connect"): {"json": {"phone_number_id": "12345678", "token": "a" * 40, "app_secret": "b" * 32}},
    ("POST", "/api/settings/telegram/connect"): {"json": {"token": "123456:" + "a" * 35}},
    ("POST", "/api/settings/telegram/disconnect"): {},
    ("POST", "/api/settings/telegram/server-bot"): {},
    ("POST", "/api/settings/telegram/new-token"): {},
    ("POST", "/api/settings/telegram/bots"): {"json": {"token": "123456:" + "a" * 35}},
    ("POST", "/api/settings/telegram/bots/{bot_id}"): {"json": {"welcome": "hi"}},
    ("DELETE", "/api/settings/telegram/bots/{bot_id}"): {},
    ("POST", "/api/settings/telegram/bots/{bot_id}/new-token"): {},
    ("POST", "/api/settings/telegram/create"): {},
    ("POST", "/api/settings/telegram/created"): {"json": {"code": "x" * 12}},
    ("POST", "/api/settings/telegram/bot-settings"): {"json": {"reactions": True}},
    ("POST", "/api/users/{uid}/telegram-link"): {},
    ("DELETE", "/api/users/{uid}/telegram-link"): {},
    ("POST", "/api/settings/privacy"): {"json": {"dpo_name": "x"}},
    ("POST", "/api/privacy/breaches"): {"json": {"detected_at": "2026-01-01T00:00:00+00:00", "summary": "x"}},
    ("POST", "/api/privacy/breaches/{bid}"): {"json": {"notes": "x"}},
    ("POST", "/api/privacy/requests/{rid}"): {"json": {"action": "dismiss"}},
    ("POST", "/api/settings/api-keys"): {"json": {"name": "ERP"}},
    ("DELETE", "/api/settings/api-keys/{kid}"): {}, ("PATCH", "/api/settings/api-keys/{kid}"): {"json": {"paused": True}},
    ("POST", "/api/me/ai-connect"): {"json": {"client_id": "x", "redirect_uri": "https://x.test", "code_challenge": "x", "tools": ["search"], "sources": [], "days": 90}},
    ("POST", "/api/settings/ai"): {"json": {"mode": "off"}},
    ("POST", "/api/settings/ai/test"): {},
    ("POST", "/api/license"): {"json": {"key": "x"}},
    ("POST", "/api/license/accept-offer"): {},
    ("POST", "/api/license/check"): {}, ("POST", "/api/license/free"): {},
    ("POST", "/api/license/request"): {"json": {"plan": "starter", "seats": 1}},
    ("PUT", "/api/settings/features"): {"json": {"off": []}},
    ("POST", "/api/license/profile"): {"json": {"people": 1, "quotes": 1}},
    ("PUT", "/api/license/profile"): {"json": {"chosen": "free"}},
    ("POST", "/api/license/checkout"): {"json": {"plan": "starter"}},
    ("POST", "/api/license/checkout/stripe"): {"json": {"plan": "starter"}}, ("POST", "/api/license/quote"): {"json": {"plan": "starter"}},
    ("POST", "/api/license/renewal"): {"json": {"on": False}}, ("POST", "/api/license/photos"): {"json": {"packs": 1}}, ("POST", "/api/license/refund"): {"json": {"bill": "LARIS-2026-00001", "sen": 1, "pay_to": "Maybank 1234"}}, ("POST", "/api/license/billing/check"): {},
    ("PUT", "/api/suppliers/{sid}/profile"): {"json": {}},
    ("POST", "/api/products"): {"json": {"name": "x", "base_uom": "kg"}},
    ("PUT", "/api/offers"): {"json": {"supplier_id": ID, "product_id": ID, "tiers": [[1, "1.00"]]}},
    ("POST", "/api/offers/from-reply/{reply_id}"): {"json": {"product_id": ID}},
    ("POST", "/api/offers/{oid}/to-cost-book"): {},
    ("POST", "/api/products/{pid}/recommendation"): {},
    ("PUT", "/api/products/{pid}/shortlist/{oid}"): {},
    ("POST", "/api/contracts"): {"json": {"supplier_id": ID, "name": "x", "items": [{"product_id": ID, "price_per_pack": "1.00"}], "start_on": "2026-01-01", "end_on": "2026-12-31"}},
    ("POST", "/api/contracts/{cid}/acknowledge"): {},
    ("POST", "/api/purchases/check"): {"json": {"product_id": ID, "supplier_id": ID, "qty": "1", "amount": "1.00"}},
    ("POST", "/api/purchases"): {"json": {"product_id": ID, "supplier_id": ID, "qty": "1", "amount": "1.00"}},
    ("POST", "/api/purchases/{pid}/decide"): {"params": {"approve": "true"}},
    ("POST", "/api/suppliers-demo"): {},
    ("POST", "/api/receivables/reminders/run"): {},
    ("PUT", "/api/settings/briefing"): {"json": {"enabled": True}},
    ("PUT", "/api/settings/followup-auto"): {"json": {"enabled": True}},
    ("POST", "/api/waste"): {"json": {"item": "x", "qty": 1, "uom": "m", "reason": "other"}},
    ("DELETE", "/api/waste/{waste_id}"): {},
    ("POST", "/api/jobs/{job_id}/comments"): {"json": {"body": "x"}},
    ("POST", "/api/deal-docs/{doc_id}/proof"): {"files": {"photo": ("p.jpg", JPEG, "image/jpeg")}},
    ("POST", "/api/jobs/{job_id}/returns"): {"json": {"kind": "return", "reason": "x"}},
    ("POST", "/api/returns/{return_id}/close"): {"json": {"resolution": "x"}},
    ("POST", "/api/settings/calendar-feed"): {},
    ("DELETE", "/api/settings/calendar-feed"): {},
    ("POST", "/api/webhooks-out"): {"json": {"url": "https://93.184.216.34/x"}},
    ("DELETE", "/api/webhooks-out/{hook_id}"): {}, ("POST", "/api/webhooks-out/{hook_id}/test"): {},
    ("POST", "/api/settings/ai-commands"): {"json": {"name": "late", "description": "x", "body": "x"}},
    ("PUT", "/api/settings/ai-commands/{cid}"): {"json": {"name": "late", "description": "x", "body": "x"}}, ("DELETE", "/api/settings/ai-commands/{cid}"): {},
    ("DELETE", "/api/users/{uid}/2fa"): {},
    ("PUT", "/api/settings/two-step"): {"json": {"required": False}},
    ("PUT", "/api/settings/ip-allowlist"): {"json": {"addresses": []}},
    ("PUT", "/api/settings/devices"): {"json": {"on": False}}, ("POST", "/api/settings/devices/{did}"): {"json": {"approve": True}}, ("DELETE", "/api/settings/devices/{did}"): {},
    ("POST", "/api/permits"): {"json": {"name": "x", "expires_on": "2026-01-01"}},
    ("DELETE", "/api/permits/{permit_id}"): {},
    ("POST", "/api/permits/{permit_id}/file"): {"files": {"file": ("a.png", b"x", "image/png")}},
    ("DELETE", "/api/permits/{permit_id}/file"): {},
    ("PUT", "/api/settings/target-sectors"): {"json": {"sectors": []}},
    ("PUT", "/api/readiness/packs/{pack_id}/{check_key}"): {"json": {"answer": True}},
    ("POST", "/api/insights/readiness/snapshot"): {},
    ("POST", "/api/einvoice/verify/self"): {},
    ("PUT", "/api/gov/sst"): {"json": {"parity": 1}},
    ("POST", "/api/contacts/{pid}/einvoice/verify"): {},
    ("PUT", "/api/settings/opportunities"): {"json": {"opt_in": False, "tags": []}},
    ("POST", "/api/opportunities/{mid}/seen"): {},
    ("POST", "/api/opportunities/{mid}/quote"): {},
    ("POST", "/api/settings/cohort/preview"): {"json": {"code": "ABCDE-FGHJK"}},
    ("POST", "/api/settings/cohort/join"): {"json": {"code": "ABCDE-FGHJK", "show_name": False, "consent_version": "x"}},
    ("POST", "/api/settings/cohort/name"): {"json": {"show_name": True}},
    ("DELETE", "/api/settings/cohort"): {},
    ("POST", "/api/stock/items"): {"json": {"item_key": "x", "name": "x", "uom": "kg"}},
    ("PUT", "/api/stock/items/{item_id}"): {"json": {"name": "x"}},
    ("POST", "/api/stock/items/{item_id}/move"): {"json": {"action": "count", "qty": 1}},
    ("POST", "/api/stock/locations"): {"json": {"name": "x"}},
    ("POST", "/api/documents/{doc_id}/reprice"): {},
    ("POST", "/api/jobs/{job_id}/stages"): {"json": {"stages": [{"name": "x"}]}},
    ("POST", "/api/stages/{stage_id}"): {"data": {"action": "start"}},
    ("DELETE", "/api/stages/{stage_id}"): {},
    ("POST", "/api/capacity/resources"): {"json": {"name": "x", "kind": "machine", "hours_per_day": 8}},
    ("DELETE", "/api/capacity/resources/{resource_id}"): {},
    ("POST", "/api/capacity/bookings"): {"json": {"resource_id": ID, "job_id": ID, "day": "2026-01-01", "hours": 1}},
    ("DELETE", "/api/capacity/bookings/{booking_id}"): {},
    ("POST", "/api/suppliers/{sid}/portal-link"): {},
    ("PUT", "/api/settings/bukku"): {"json": {"subdomain": "kedai", "token": "x" * 30}}, ("PUT", "/api/settings/bukku/choices"): {"json": {"income": 1, "start_on": "2026-01-01"}},
    ("DELETE", "/api/settings/bukku"): {}, ("POST", "/api/bukku/send"): {},
    ("POST", "/api/bills"): {"json": {"bill_no": "A1", "amount": "5.00", "billed_on": "2026-01-02"}}, ("PUT", "/api/bills/orders/{po_id}"): {"json": {"needed": False}},
    ("POST", "/api/bills/{bill_id}/payments"): {"json": {"amount": "5.00", "method": "cash", "paid_on": "2026-01-02", "idempotency_key": "perm-0001"}},
    ("POST", "/api/bills/{bill_id}/void"): {"json": {"reason": "mistake"}}, ("POST", "/api/bills/{bill_id}/payments/{payment_id}/void"): {"json": {"reason": "mistake"}},
    ("POST", "/api/shops"): {"json": {"supplier_link": "https://kedai.example/#/s/" + "a" * 32}}, ("DELETE", "/api/shops/{lid}"): {},
    ("POST", "/api/shops/{lid}/orders/{oid}/take"): {"json": {}},
    ("POST", "/api/jobs/{job_id}/track-link"): {},
    ("DELETE", "/api/jobs/{job_id}/track-link"): {},
    ("POST", "/api/contacts/{pid}/account-link"): {},
    ("DELETE", "/api/contacts/{pid}/account-link"): {},
    ("PUT", "/api/settings/booking"): {"json": {"enabled": True}},
    ("PUT", "/api/roles/{rid}/home-layout"): {"json": {"layout": None}},
    ("PUT", "/api/settings/shop"): {"json": {"enabled": True}},
    ("PUT", "/api/shop/site"): {"files": {"file": ("site.zip", b"x", "application/zip")}},
    ("POST", "/api/shop/site/live"): {"json": {"live": True}},
    ("DELETE", "/api/shop/site"): {},
    ("PUT", "/api/settings/shop-page"): {"json": {"slug": None, "show_logo": False, "colors": None, "blocks": []}},
    ("PUT", "/api/website"): {"json": {"draft": {"blocks": []}}},
    ("POST", "/api/website/publish"): {},
    ("POST", "/api/website/preview"): {"json": {"on": True}},
    ("PUT", "/api/website/address"): {"json": {"slug": None}},
    ("POST", "/api/website/versions"): {"json": {"name": "x"}},
    ("DELETE", "/api/website/versions/{number}"): {},
    ("PUT", "/api/route"): {"json": {"job_ids": []}},
    ("PUT", "/api/catalog/items/{item_id}/shop"): {"json": {"shown": True}},
    ("POST", "/api/shop/pictures"): {"files": {"file": ("p.png", b"x", "image/png")}},
    ("PUT", "/api/settings/review-request"): {"json": {"enabled": False}},
    ("PUT", "/api/settings/numbers/{kind}"): {"json": {"next_number": 5}},
    ("PUT", "/api/settings/mail-words"): {"json": {"kind": "quote", "text": "x"}},
    ("POST", "/api/settings/mail-words/preview"): {"json": {"kind": "quote", "text": "x"}},
    ("PUT", "/api/settings/loyalty"): {"json": {"enabled": False, "points_per_rm": 1, "rm_per_point": "0.01", "min_redeem": 1}},
    ("POST", "/api/contacts/{pid}/loyalty/redeem"): {"json": {"points": 1, "note": "x"}},
    ("POST", "/api/contacts/{pid}/loyalty/adjust"): {"json": {"points": 1, "note": "x"}},
    ("POST", "/api/booking/slots"): {"json": {"starts_at": "2027-01-01T10:00", "minutes": 30}},
    ("POST", "/api/booking/slots/{slot_id}/free"): {},
    ("DELETE", "/api/booking/slots/{slot_id}"): {},
    ("DELETE", "/api/suppliers/{sid}/portal-link"): {},
    ("PUT", "/api/settings/buyer-link/about"): {"json": {"about": "x"}}, ("POST", "/api/settings/buyer-link"): {}, ("DELETE", "/api/settings/buyer-link"): {},
    ("POST", "/api/esg"): {"json": {"month": "2026-01", "kind": "electricity", "label": "Meter", "qty": "1", "unit": "kWh"}}, ("DELETE", "/api/esg/{eid}"): {},
    ("POST", "/api/portal-updates/{uid}/decide"): {"json": {"approve": True}},
    ("POST", "/api/stock/items/{item_id}/reorder"): {"json": {"vendor_id": ID, "qty": 1}},
    ("PUT", "/api/documents/{doc_id}/outcome-reason"): {"json": {"category": "price"}},
    ("PUT", "/api/settings/payment-reminders"): {"json": {"enabled": True}},
    ("PUT", "/api/settings/duitnow/{cid}"): {"json": {"as_is": True}}, ("DELETE", "/api/settings/duitnow/{cid}"): {},
    ("PUT", "/api/suppliers/{sid}/payment"): {"json": {"bank_details": "x"}}, ("DELETE", "/api/suppliers/{sid}/payment/codes/{cid}"): {},
    ("POST", "/api/suppliers/{sid}/payment/codes"): {"files": {"photo": ("p.jpg", JPEG, "image/jpeg")}},
    ("POST", "/api/settings/duitnow"): {"files": {"photo": ("p.jpg", JPEG, "image/jpeg")}},
    ("PUT", "/api/settings/einvoice"): {"json": {"tin": "C1234567890", "msic": "47911", "state": "01", "postcode": "81100", "city": "Johor Bahru"}},
    ("PUT", "/api/contacts/{pid}/einvoice"): {"json": {}},
    ("POST", "/api/deal-docs/{doc_id}/einvoice/submit"): {},
    ("POST", "/api/einvoice/{sid}/refresh"): {},
    ("POST", "/api/einvoice/{sid}/cancel"): {"json": {"reason": "wrong customer"}},
    ("POST", "/api/einvoice/consolidated"): {"json": {"month": "2026-01"}},
    ("POST", "/api/settings/doc-layout/{kind}/match"): {"files": {"image": ("p.png", b"x", "image/png")}},
}


def all_routes():
    """FastAPI >= 0.159 keeps included routers lazy (`_IncludedRouter`): look inside them with their include prefix."""
    for x in app.routes:
        if hasattr(x, "original_router"):
            for y in x.original_router.routes:
                if isinstance(y, APIRoute):
                    yield x.include_context.prefix + y.path, y.methods
        elif isinstance(x, APIRoute):
            yield x.path, x.methods


def write_routes():
    return sorted((m, p) for p, ms in all_routes() if p.startswith("/api/") for m in ms & {"POST", "PUT", "PATCH", "DELETE"})


def test_every_write_route_refuses_a_role_with_no_permissions(env, monkeypatch):
    e = env
    monkeypatch.setenv("JSSEZ_OPPORTUNITIES", "1")  # a module that is off answers 404 before any role check
    monkeypatch.setenv("JSSEZ_CROSSBORDER_GUIDE", "1")
    monkeypatch.setenv("JSSEZ_CROSSBORDER_SHIPPING", "1")
    who = member(e, role(e, "Nothing", []))
    seen, bad = 0, []
    for m, path in write_routes():
        if (m, path) in OPEN:
            continue
        assert (m, path) in REQ, f"new write route {m} {path}: add a gate (require_perm / require_owner) and an entry in REQ"
        url = path
        for p in {x for x in path.split("/") if x.startswith("{")}:
            url = url.replace(p, "quote" if path.endswith("/numbers/{kind}") else "1" if p in ("{number}", "{bot_id}") else ID)
        r = e.c.request(m, url, headers=who, **{k: v for k, v in REQ[(m, path)].items()})
        seen += 1
        if r.status_code != 403 or r.json()["error"]["code"] not in ("permission_required", "owner_only"):
            bad.append((m, path, r.status_code, r.text[:120]))
    assert not bad, bad
    assert seen >= 25


def test_open_and_req_tables_have_no_stale_entries():
    have = set(write_routes())
    assert OPEN <= have and set(REQ) <= have and not OPEN & set(REQ)


def test_step_105_gates_on_the_staff_default_still_work_and_zero_role_is_refused(env):
    """The same actions as default staff (manage_contacts, upload_documents) stay open; a no-permission role gets 403 on each."""
    e = env
    none = member(e, role(e, "Nothing", []))
    e.shock()
    qid = seed_quote(e)
    job = e.sql("insert into jobs(tenant_id, quote_id) select tenant_id, id from documents where id=%s returning id", (qid,))[0]["id"]
    assert e.c.post(f"/api/jobs/{job}", json={"status": "doing"}, headers=none).status_code == 403
    assert e.c.post(f"/api/jobs/{job}", json={"status": "doing"}, headers=e.S).status_code == 200
    assert e.c.post("/api/enquiries/simulate", json={"channel": "web", "text": "x"}, headers=none).status_code == 403
    assert e.c.get("/api/followups", headers=none).status_code == 403
    inbound = e.sql("select id from documents where direction='in' limit 1")[0]["id"]
    assert e.c.post(f"/api/documents/{inbound}/transition", json={"to": "read"}, headers=none).json()["error"]["code"] == "permission_required"
    # supplier contacts: creating one needs edit_supplier_contacts, a customer only manage_contacts
    assert e.c.post("/api/contacts", json={"role": "supplier", "name": "New Sup"}, headers=e.S).json()["error"]["code"] == "permission_required"
    assert e.c.post("/api/contacts", json={"role": "customer", "name": "New Cust"}, headers=e.S).status_code == 201
    sup = role(e, "Suppliers", ["manage_contacts", "edit_supplier_contacts"])
    assert e.c.post("/api/contacts", json={"role": "supplier", "name": "New Sup"}, headers=member(e, sup, "Sup")).status_code == 201


def test_line_price_edit_needs_upload_documents_and_view_costs(env):
    e = env
    e.ai.payload = {"doc_no": "P-1", "issued_on": "2026-01-02", "lines": [{"description": "pla", "qty": 1, "uom": "kg", "unit_price": 40, "amount": 40}]}
    doc = e.c.post("/api/documents/ingest", data={"text": "p1", "supplier": "Acme"}, headers=e.S).json()["id"]
    ln = e.c.get(f"/api/documents/{doc}", headers=e.S).json()["lines"][0]["id"]
    url = f"/api/documents/{doc}/lines/{ln}"
    docs_only = member(e, role(e, "Docs", ["upload_documents"]), "Docs")
    both = member(e, role(e, "Docs costs", ["upload_documents", "view_costs"]), "DocsCosts")
    costs_only = member(e, role(e, "Costs", ["view_costs"]), "Costs")
    assert e.c.post(url, json={"qty": 2}, headers=member(e, role(e, "Nothing", []), "N")).status_code == 403
    assert e.c.post(url, json={"qty": 2}, headers=costs_only).status_code == 403
    assert e.c.post(url, json={"unit_price": 1}, headers=docs_only).status_code == 403
    assert e.c.post(url, json={"qty": 2}, headers=docs_only).status_code == 200
    assert e.c.post(url, json={"unit_price": 41}, headers=both).status_code == 200


def test_margin_report_scrubs_margin_keys_without_view_costs(env):
    e = env
    e.shock()
    report = member(e, role(e, "Reports", ["view_reports"]), "Reports")
    r = e.c.get("/api/reports/margin", headers=report)
    assert r.status_code == 200 and not keys(r.json()) & ({"lowest_margin", "stale_quotes"} | STAFF_HIDE)
    full = e.c.get("/api/reports/margin", headers=member(e, role(e, "Reports costs", ["view_reports", "view_costs"]), "RC")).json()
    assert {"lowest_margin", "stale_quotes", "margin", "cost"} <= full.keys()
    assert e.c.get("/api/reports/margin", headers=member(e, role(e, "Nothing", []), "N")).status_code == 403


def test_a_role_with_no_permissions_sees_no_cost_or_margin_anywhere(env, monkeypatch):
    e = env
    e.shock()
    qid = seed_quote(e)
    inbound = e.sql("select id from documents where direction='in' limit 1")[0]["id"]
    supplier = e.sql("select id from parties where role='supplier' limit 1")[0]["id"]
    sup = setup(e, monkeypatch)
    e.ai.payload = {"unit_price": 4.5, "min_qty": 100, "tiers": [], "currency": "MYR"}
    ask(e, [sup["A"]])
    assert reply_in(e, "RM4.50 each, MOQ 100").status_code == 200
    assert listing(e)[0]["replies"][0]["unit_price"] is not None  # the owner does see it
    who = member(e, role(e, "Nothing", []))
    pages = {}
    for u in ("/api/tracker", f"/api/documents/{qid}", f"/api/documents/{inbound}", "/api/contacts", f"/api/contacts/{supplier}",
              "/api/dashboard", "/api/search?q=acrylic", "/api/search?q=SAMPLE", "/api/rfq", "/api/jobs", "/api/fields", "/api/me"):
        r = e.c.get(u, headers=who)
        assert r.status_code == 200, (u, r.status_code)
        pages[u] = r.json()
    for u, p in pages.items():
        assert not keys(p) & (STAFF_HIDE | {"lowest_margin", "cost_items", "current_costs", "provenance"}), (u, keys(p) & STAFF_HIDE)
    assert all(x["unit_price"] is None and x["text"] == "" for i in pages["/api/rfq"] for x in i["replies"])
    def numbers(o):  # every standalone numeric value, plus numeric strings, anywhere in the JSON
        if isinstance(o, dict):
            o = list(o.values())
        if isinstance(o, list):
            return [n for v in o for n in numbers(v)]
        try:
            return [float(o)] if o is not None and not isinstance(o, bool) else []
        except ValueError:
            return []
    assert 4.5 not in numbers(pages["/api/rfq"]) and pages[f"/api/documents/{inbound}"]["doc"]["total"] is None
    assert "stale_quotes" not in pages["/api/dashboard"] and "followups_pending" not in pages["/api/dashboard"]
    for u in ("/api/audit", "/api/followups", "/api/reports/margin", "/api/cost-items", "/api/alerts/stale-costs",
              "/api/export/contacts.csv", f"/api/export/po.csv?quote_id={qid}", "/api/roles", "/api/users", "/api/invites"):
        assert e.c.get(u, headers=who).status_code == 403, u
    e.ai.fail = True  # the model is "down": the keyword fallback picks the intent
    a = e.c.post("/api/assistant", json={"message": "what is the margin report for the last week"}, headers=who).json()
    assert a["items"] == [] and "only the owner" in a["reply"]
    f = e.c.post("/api/assistant", json={"message": "which quotes need a follow up"}, headers=who).json()
    assert f["items"] == []


def test_scheduler_status_is_a_read_route_for_owners_only(env, monkeypatch):
    e = env
    monkeypatch.delenv("SCHEDULER", raising=False)
    r = e.c.get("/api/system/scheduler", headers=e.O)
    assert r.status_code == 200 and r.json().keys() == {"enabled", "last_run", "ok", "errors", "last_error"} and r.json()["enabled"] is False
    monkeypatch.setenv("SCHEDULER", "1")
    assert e.c.get("/api/system/scheduler", headers=e.O).json()["enabled"] is True
    for who in (e.S, member(e, role(e, "Nothing", []))):
        r = e.c.get("/api/system/scheduler", headers=who)
        assert r.status_code == 403 and r.json()["error"]["code"] == "owner_only"
