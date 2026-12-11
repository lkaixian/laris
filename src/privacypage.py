"""Public /privacy: what LARIS collects and who it goes to, for app-store and Meta review forms. Plain text, no script.
It describes how the software works. It has not been reviewed by a lawyer (docs/lawyer-review-brief.md)."""
import os
from html import escape

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LARIS privacy policy</title>
<style>:root{{color-scheme:light dark}}body{{font:16px/1.6 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem}}h2{{margin-top:2rem}}</style>
<h1>LARIS privacy policy</h1>
<p>Last updated 12 December 2026. LARIS is software that helps small businesses in Malaysia handle customer enquiries, quotes, orders and invoices.
Each business that uses LARIS decides what it records about its own customers. This page explains how the software handles that data.</p>

<h2>Who is responsible</h2>
<p>The business you are dealing with is responsible for its customer records. The operator of this LARIS service ({host}) provides the software and the servers
and handles the data only on that business's behalf. {contact}</p>

<h2>What is collected</h2>
<ul>
<li><b>Messages</b> you send to a business through WhatsApp or Telegram: the text, voice notes, photos and files, your name and phone number or chat id.</li>
<li><b>Business records</b> the business creates: customer name, contact details, quotes, orders, invoices, payments, delivery sign-offs and notes.</li>
<li><b>Account data</b> for people who sign in: name, email, username and a salted password hash. Passwords are never stored in readable form.</li>
<li><b>Technical data</b>: IP address and browser type in access logs, used for security and to limit abuse.</li>
</ul>

<h2>Why it is used</h2>
<p>To answer your enquiry, prepare and send quotes, deliver and invoice orders, follow up on quotes, keep the business's accounts, and keep the service secure.
Prices are always set by rules and approved by the business owner. Artificial intelligence is used only to read messages and documents and to draft replies.</p>

<h2>Who it is shared with</h2>
<p>Only service providers needed to run LARIS, under their own terms: Meta (WhatsApp messaging), Telegram (messaging), an AI language and speech service
(reading messages, voice notes and documents), an email delivery service, Stripe (card payments, where a business turns them on), and Cloudflare (secure network access).
Data is not sold and is not used for advertising.</p>

<h2>How long it is kept</h2>
<p>Chat message text is blanked after 180 days. Quotes, orders, invoices and payments are kept as long as the business needs them for its accounts and tax records.
Backups are kept for a limited time.</p>

<h2>Your rights</h2>
<p>Under the Personal Data Protection Act 2010 you may ask to see, correct or erase your personal data and withdraw consent. LARIS has tools for the business to export
and erase a customer's data and to record consent and any data breach. Make the request to the business you dealt with, or use the contact above.</p>

<h2>Security</h2>
<p>Connections are encrypted, businesses' data is kept apart from each other in the database, access is limited by role, and important actions are logged.
No system is perfectly secure. If personal data is breached, the business and affected people are told as the law requires.</p>

<h2>Changes</h2>
<p>This page is updated when LARIS changes how it handles data; the date above shows the latest version.</p></html>"""


def render(host: str) -> str:
    mail = os.environ.get("PRIVACY_EMAIL", "").strip()
    contact = f"Contact: {escape(mail)}." if mail else "To reach the operator, use the contact details of the business that told you about LARIS."
    return PAGE.format(host=escape(host), contact=contact)


HEAD = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>:root{{color-scheme:light dark}}body{{font:16px/1.6 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem}}h2{{margin-top:2rem}}</style>
<h1>{title}</h1>"""

TERMS = """<p>Last updated 12 December 2026. These terms cover your use of LARIS ({host}), software that helps small businesses handle enquiries, quotes, orders and invoices.
By signing in or using a business's LARIS link you agree to them.</p>
<h2>The service</h2><p>LARIS is provided as is, without a guarantee that it is always available or free of errors. Features may change.
Prices and amounts shown are produced by rules the business sets; the business is responsible for checking them before sending a quote.</p>
<h2>Your account</h2><p>Keep your password private and tell the business owner if you think someone else has used your account.
Do not use LARIS to break the law, to send spam, to harm others, or to try to reach data that is not yours.</p>
<h2>Business data</h2><p>Each business owns the records it enters and is responsible for having the right to record its customers' details. See the
<a href="/privacy">privacy policy</a>.</p>
<h2>Suspension</h2><p>Accounts that abuse the service may be limited or closed.</p>
<h2>Liability</h2><p>To the extent the law allows, the operator is not liable for indirect or business losses arising from the use of LARIS.</p>
<h2>Law</h2><p>These terms are governed by the laws of Malaysia.</p></html>"""

DELETION = """<p>You can ask for your personal data held in LARIS to be deleted at any time.</p>
<h2>How to ask</h2>
<ol><li>Contact the business you dealt with (the one that sent you the quote or chatted with you on WhatsApp or Telegram) and ask it to erase your data.
It can do this itself from LARIS, which removes your details and message history from its records.</li>
<li>{contact}</li>
<li>Say which phone number or chat you used, so the right record can be found. We may ask you to confirm it is yours.</li></ol>
<h2>What happens</h2><p>Your personal details and messages are erased or anonymised. Records a business must keep by law, such as invoice totals for its accounts, are kept
without your personal details where the law allows. Backups age out within a limited time. We aim to respond within 21 days.</p>
<p>More detail: <a href="/privacy">privacy policy</a>.</p></html>"""


def terms(host: str) -> str:
    return HEAD.format(title="LARIS terms of service") + TERMS.format(host=escape(host))


def deletion() -> str:
    mail = os.environ.get("PRIVACY_EMAIL", "").strip()
    contact = f"Or email {escape(mail)}." if mail else "Or contact the operator through the business's own contact details."
    return HEAD.format(title="Delete your data from LARIS") + DELETION.format(contact=contact)
