"""Public /privacy, /terms and /data-deletion, in the shared frame (src/sitepage.py). Plain HTML, no script.
Written against Malaysia's Personal Data Protection Act 2010 (as amended by Act A1727). It has not been reviewed by a lawyer: docs/lawyer-review-brief.md."""
import os
from html import escape

from .sitepage import shell

UPDATED = "12 December 2026"


def _mail() -> str:
    m = os.environ.get("PRIVACY_EMAIL", "").strip()
    return f'<a href="mailto:{escape(m)}">{escape(m)}</a>' if m else "the contact details of the business that told you about LARIS"


def _toc(items):
    return '<ol class="toc">' + "".join(f'<li><a href="#s{i}">{t}</a></li>' for i, t in enumerate(items, 1)) + "</ol>"


def _page(title, intro, sections):
    toc = _toc([t for t, _ in sections])
    up = '<p><a class="up" href="#contents">&uarr; Back to contents</a></p>'
    body = "".join(f'<h2 id="s{i}">{i}. {t}</h2>{b}{up}' for i, (t, b) in enumerate(sections, 1))
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")  # wide tables scroll on a phone, not the page
    return f'<h1>{title}</h1><p class="meta">Last updated: {UPDATED}</p>{intro}<nav class="panel" id="contents" aria-label="Contents" style="display:block"><h2>Contents</h2>{toc}</nav>{body}'


def privacy(host: str) -> str:
    S = [
        ("Who we are and our role", f"""<p>LARIS is business software for small and medium businesses in Malaysia. It helps a business receive customer enquiries (through WhatsApp, Telegram, a web form or email), prepare quotes, track jobs, deliveries and stock, and issue invoices. This service runs at <b>{escape(host)}</b>.</p>
<p>There are two roles. The <b>business</b> that uses LARIS decides why and how your personal data is used for its dealings with you; it is the <b>data user</b> under the Personal Data Protection Act 2010 (the "PDPA"). The <b>operator</b> of this LARIS service ("we", "us") provides the software and servers and processes that data only on the business's instructions; for that we act as its <b>data processor</b>. For personal data of people who sign up to LARIS itself (such as business owners and their staff), and for the technical data described below, we are the data user.</p>
<p>Contact for anything in this policy: """ + _mail() + ".</p>"),
        ("What personal data we handle", """<table><tr><th>Group</th><th>Examples</th><th>Where it comes from</th></tr>
<tr><td>Customer and enquirer details</td><td>Name, phone number, WhatsApp or Telegram identifier, email, delivery address, company name, tax or registration number you give a business</td><td>You, when you contact a business or fill in its form</td></tr>
<tr><td>Messages and files</td><td>Text, voice notes, photos, documents and locations you send in a chat or form; transcripts and text read from them</td><td>You</td></tr>
<tr><td>Transaction records</td><td>Quotes, orders, jobs, delivery sign-offs and proof photos, invoices, payments, reviews and feedback</td><td>The business, and you when you approve, sign or pay</td></tr>
<tr><td>Account data</td><td>Name, email, username, role, a salted password hash, two-step sign-in settings, sign-in history</td><td>The person who signs in to LARIS</td></tr>
<tr><td>Technical data</td><td>IP address, browser and device type, time of each request, error records, security logs</td><td>Automatically, when you use LARIS</td></tr>
<tr><td>Payment data</td><td>Whether a payment succeeded and its amount. Card numbers are entered with Stripe and never reach us.</td><td>Stripe, where a business turns on card payments</td></tr></table>
<p>We do not ask for, and ask businesses not to record, sensitive personal data (health, political opinions, religious beliefs, criminal records) unless the law allows it and you have given explicit consent. We do not knowingly collect data from children under 18 without a parent or guardian.</p>"""),
        ("Why we use it, and on what basis", """<p>Personal data is processed only for purposes directly related to the business's dealings with you:</p>
<ul><li>to answer your enquiry and prepare, send and follow up quotes;</li><li>to confirm, schedule, deliver and invoice work, and to record payments and warranties;</li>
<li>to keep the business's accounts and meet tax, e-invoicing and other legal duties;</li><li>to read your messages, voice notes and documents and draft replies, using artificial intelligence (see section 7);</li>
<li>to run, secure, back up, fix and improve LARIS, and to prevent fraud and abuse;</li><li>to send you messages you asked for or expect, such as a quote, a delivery update or a reminder.</li></ul>
<p>The legal basis is your consent (given when you contact the business, accept a quote, or tick a box), the performance of a contract or steps you asked for before one, a legal duty, or, for security and abuse prevention, the legitimate interests of the business and of us, as the PDPA allows. We do not use personal data for advertising, we do not sell it, and we do not use it to make decisions about you without a person in the business reviewing them: AI drafts, a person approves, and prices come from the business's own rules.</p>"""),
        ("How we apply the seven PDPA principles", """<table><tr><th>Principle</th><th>What it means here</th></tr>
<tr><td>General</td><td>Data is processed only with consent or another lawful basis, for a lawful purpose, and only what is needed.</td></tr>
<tr><td>Notice and choice</td><td>This page is the notice. A customer chat tells you who you are talking to. You may decline, and withdraw consent at any time (section 11).</td></tr>
<tr><td>Disclosure</td><td>Data goes only to the parties in section 5, for the purposes in section 3, or where the law requires.</td></tr>
<tr><td>Security</td><td>The measures in section 9.</td></tr>
<tr><td>Retention</td><td>Data is kept no longer than needed (section 8).</td></tr>
<tr><td>Data integrity</td><td>Records can be corrected on request, and businesses are reminded to keep them accurate.</td></tr>
<tr><td>Access</td><td>You can ask to see and correct your data (section 11).</td></tr></table>"""),
        ("Who we share data with", """<p>Each business's data is kept separate from every other business's. We share personal data only with the following kinds of provider, each used to run a specific part of LARIS and bound by its own terms and privacy commitments:</p>
<table><tr><th>Provider</th><th>Purpose</th><th>What it sees</th></tr>
<tr><td>Meta Platforms (WhatsApp Business Platform)</td><td>Receive and send WhatsApp messages</td><td>Your number, name, messages and files on WhatsApp</td></tr>
<tr><td>Telegram</td><td>Receive and send Telegram messages</td><td>Your Telegram identifier, name, messages and files</td></tr>
<tr><td>AI language, vision and speech providers</td><td>Read messages, voice notes, photos and documents; draft replies</td><td>The content being read, with only what is needed for the task</td></tr>
<tr><td>Email delivery provider</td><td>Send quotes, invoices, reminders and sign-in emails</td><td>Recipient address and message</td></tr>
<tr><td>Stripe</td><td>Card payments and subscriptions, where enabled</td><td>Payment details you enter with Stripe</td></tr>
<tr><td>Cloudflare</td><td>Secure network access to this service</td><td>Traffic passing to LARIS, including IP addresses</td></tr>
<tr><td>Hosting and backup</td><td>Servers that store the database and encrypted backups</td><td>Stored records</td></tr></table>
<p>We may also disclose data where the law, a court or a competent authority requires it, to protect rights, safety or property, or in a sale or restructuring of the business, in which case this policy continues to apply to it. We do not sell personal data or share it for advertising.</p>"""),
        ("Transfers outside Malaysia", """<p>Several providers above process data outside Malaysia, including in Singapore, the United States and Europe. Under section 129 of the PDPA, personal data may be transferred abroad where you have consented, where it is needed to carry out your instructions or a contract with you, or where the place or provider has protections comparable to the PDPA. We choose providers with published security and privacy commitments and send them only what each task needs. By contacting a business through WhatsApp or Telegram you accept that those services operate internationally.</p>"""),
        ("Artificial intelligence", """<p>LARIS uses AI to read incoming messages, voice notes, photos and documents, to suggest which catalogue items or services you mean, and to draft replies. AI never sets a price and never sends a quote on its own: prices come from the business's rules, and an owner or authorised staff member reviews and approves quotes before they are sent. Content sent to an AI provider is used to produce the answer for that request. We do not use customers' messages to train our own models, and we configure providers so that they do not use the content to train theirs where the provider allows this. Tell the business if you would prefer to deal with a person.</p>"""),
        ("How long we keep data", """<table><tr><th>Data</th><th>Kept for</th></tr>
<tr><td>Chat message text</td><td>Blanked automatically after 180 days. The business may set a shorter period.</td></tr>
<tr><td>Quotes, orders, jobs, deliveries, invoices and payments</td><td>As long as the business needs them for its accounts, warranties and tax duties. Malaysian tax law generally requires business records to be kept for seven years.</td></tr>
<tr><td>Account data</td><td>While the account is active, then removed or anonymised after closure unless a law requires it to be kept.</td></tr>
<tr><td>Security and access logs</td><td>Up to 12 months.</td></tr>
<tr><td>Backups</td><td>A limited rolling period. Erased data leaves backups as they are replaced, and is not restored into live use.</td></tr></table>
<p>When data is no longer needed it is erased or anonymised so that it can no longer identify you.</p>"""),
        ("Security", """<ul><li>All connections to LARIS are encrypted (HTTPS) and the service sets strict browser protections.</li>
<li>Each business's records are isolated from every other business's inside the database itself, not only in the application.</li>
<li>Access is limited by role and permission. Passwords are stored only as salted hashes, sign-in attempts are rate-limited, and owners can turn on two-step sign-in.</li>
<li>Secrets and API keys are kept out of the code and stored encrypted where they must be kept. Customer webhooks from Meta and Stripe are verified by signature.</li>
<li>Sensitive actions are recorded in an activity log. Daily database backups are taken, and restoring from them has been tested.</li>
<li>Staff and providers with access are bound by confidentiality.</li></ul>
<p>No system is completely secure. If a personal data breach occurs that is likely to cause significant harm, we notify the Personal Data Protection Commissioner and the affected people as the PDPA requires, within the time it sets, and tell them what happened and what they can do.</p>"""),
        ("Cookies and similar storage", """<p>LARIS signed-in pages use a session token stored in your browser so that you stay signed in, and may store your language and display choices. These are strictly necessary for the service and are not used for advertising or cross-site tracking. The public pages (status, privacy, terms, data deletion) set no cookies. We do not use third-party advertising or analytics trackers.</p>"""),
        ("Your rights and how to use them", f"""<p>Under the PDPA you may:</p>
<ul><li><b>Access</b> the personal data held about you and ask for a copy;</li><li><b>Correct</b> data that is inaccurate, incomplete or out of date;</li>
<li><b>Withdraw consent</b> to processing, in writing, understanding that some services may then be unavailable;</li>
<li><b>Limit</b> processing that is causing, or is likely to cause, you damage or distress;</li><li><b>Opt out</b> of direct marketing at any time;</li>
<li><b>Ask us to erase</b> your data, and, where the PDPA's data portability provisions apply, ask for it to be sent to you or another provider in a usable format.</li></ul>
<p>Make the request to the business you dealt with, or to """ + _mail() + """. For erasure see <a href="/data-deletion">how to delete your data</a>. We may need to confirm who you are first, and may charge a reasonable fee for copies as the law allows. We aim to answer within 21 days, the period the PDPA sets, and will tell you if we cannot act on a request and why.</p>
<p>If you are not satisfied, you may complain to the Personal Data Protection Commissioner of Malaysia (Jabatan Perlindungan Data Peribadi, <a href="https://www.pdp.gov.my">www.pdp.gov.my</a>).</p>"""),
        ("Data protection officer", """<p>Where the PDPA requires, we have appointed a data protection officer and registered them with the Commissioner. They can be reached through the contact address in section 1.</p>"""),
        ("Third-party sites", """<p>Links in a business's messages or in LARIS may lead to other sites. We do not control them and are not responsible for their privacy practices.</p>"""),
        ("Language", """<p>This policy is written in English. In line with the PDPA, a Bahasa Malaysia version is available on request.</p>"""),
        ("Changes to this policy", f"""<p>We update this policy when LARIS changes how it handles personal data or when the law changes. The date at the top shows the latest version. If a change significantly affects your rights we will tell account holders in LARIS or by email. Last updated: {UPDATED}.</p>"""),
    ]
    return shell("LARIS privacy policy", _page("LARIS privacy policy",
        '<p>This policy explains what personal data LARIS handles, why, who sees it, how long it is kept and what rights you have under the Personal Data Protection Act 2010 (Malaysia). It applies to customers who contact a business through LARIS, and to people who sign in to LARIS.</p>'
        '''<section class="panel" aria-labelledby="short"><h2 id="short">In short</h2><ul>
<li>The business you contact decides how your data is used. LARIS processes it for that business.</li>
<li>We do not sell personal data or use it for advertising.</li>
<li>AI helps read messages and draft replies. It never sets a price or sends a quote on its own.</li>
<li>Chat message text is blanked after 180 days, or sooner if the business chooses.</li>
<li>You can ask to see, correct or erase your data.</li></ul>
<p class="actions"><a href="/data-deletion">Delete my data</a><a href="#s11">Your rights</a></p></section>''', S), path="/privacy")


def terms(host: str) -> str:
    S = [
        ("Who these terms apply to", f"""<p>These terms form an agreement between you and the operator of LARIS ("we", "us"), the service at <b>{escape(host)}</b> and any apps and pages that connect to it (the "Service"). They apply to business owners and staff who use LARIS ("Business Users") and to customers who use a business's LARIS links, forms or chats ("Customers"). By signing in, creating an account or using the Service you agree to them. If you use it for a business, you confirm you may bind that business. If you do not agree, do not use the Service.</p>"""),
        ("The Service", """<p>LARIS helps businesses handle enquiries, quotes, jobs, deliveries, stock, invoices and payments, and offers an AI assistant that reads messages and drafts replies. Features depend on the plan. We may change, add or remove features, and will give reasonable notice of changes that remove something you rely on. We aim for the Service to be available at all times, but do not guarantee it: it may be interrupted for maintenance, by faults, or by events outside our control. Current service status is at <a href="/status">/status</a>.</p>"""),
        ("Accounts and security", """<ul><li>Give accurate information and keep it up to date.</li><li>Keep passwords and access tokens secret. You are responsible for all activity under your account, so tell us at once if you suspect misuse.</li>
<li>Owners decide who in their business has access and at what role, and must remove access when someone leaves.</li><li>We may require stronger sign-in (such as two-step verification) where we think it is needed.</li></ul>"""),
        ("Plans, fees and payment", """<p>Paid plans, their prices and their limits are shown on the <a href="/#/pricing">pricing page</a>. Prices are in Malaysian ringgit unless stated and exclude taxes such as SST where they apply. Subscriptions renew for the period you chose until cancelled. You can cancel at any time and keep access to the end of the paid period. Fees already paid are not refunded except where the law requires or we say so in writing. If a licence expires the account becomes read-only: your data stays available to view and export, but new records cannot be added until it is renewed. We may change prices for future periods with at least 30 days' notice. Card payments are handled by Stripe under its own terms.</p>"""),
        ("Your content and data", """<p>Business Users own the records they put into LARIS ("Content"). You give us a licence to host, copy, process, transmit and display Content only as needed to provide and secure the Service, and as the privacy policy describes. You promise that you have the right to put Content into LARIS, including the right to record your customers' personal data and to message them, and that you will comply with the Personal Data Protection Act 2010, the Personal Data Protection Act's consent rules for marketing, and other laws that apply to you. For personal data of your customers we act as your data processor, and the <a href="/privacy">privacy policy</a> applies. You can export your data at any time while your account is active.</p>"""),
        ("Acceptable use", """<p>You must not: use the Service for anything unlawful, deceptive, defamatory or abusive; send spam or unsolicited marketing, or message people who have not agreed to be contacted; upload malware or content that infringes others' rights; try to access another business's data, probe or test the Service's security without our written permission, overload it, or bypass limits; scrape, resell or sublicense the Service; use it to build a competing product; or use it to process data that the law forbids you to process. We may suspend content or access that breaches these rules.</p>"""),
        ("AI features and your responsibility for output", """<p>AI suggestions, readings of documents or voice notes, and draft replies may be wrong or incomplete. Prices come from the business's own rules, and a person in the business must review and approve quotes, invoices and other documents before they are sent or relied on. You are responsible for what you send to your customers and for checking tax, legal and accounting output with a qualified person. LARIS does not give legal, tax or accounting advice. Electronic invoices and tax submissions generated through LARIS remain the responsibility of the business.</p>"""),
        ("Third-party services", """<p>LARIS works with services such as WhatsApp, Telegram, Stripe, email and AI providers. Your use of them is also subject to their terms (for example, WhatsApp's Business Terms and Commerce Policy), and you are responsible for keeping to them, including their rules on message templates, opt-in and permitted content. We are not responsible for outages, changes or decisions of those providers, such as a suspended WhatsApp number.</p>"""),
        ("Intellectual property", """<p>We and our licensors own the Service, its software, design and trademarks. These terms give you only a limited, non-exclusive, non-transferable right to use the Service for your own business during your subscription. Feedback you give us may be used by us freely without obligation.</p>"""),
        ("Privacy", """<p>Our handling of personal data is described in the <a href="/privacy">privacy policy</a>, which is part of these terms. To delete your data see <a href="/data-deletion">how to delete your data</a>.</p>"""),
        ("Suspension and ending", """<p>You may stop using the Service and close your account at any time. We may suspend or end your access if you materially breach these terms, if your use puts the Service or others at risk, if fees are overdue after notice, or if the law requires. Where we can, we will give notice and a chance to export your data first. After closure we delete or anonymise your data as described in the privacy policy, subject to legal retention duties. Sections that by their nature should continue (ownership, disclaimers, liability, law) survive ending.</p>"""),
        ("Disclaimers", """<p>To the extent the law allows, the Service is provided "as is" and "as available". We do not promise that it will be uninterrupted, error-free or fit for a particular purpose, or that AI output will be accurate. Nothing in these terms excludes rights you have under the Consumer Protection Act 1999 that cannot lawfully be excluded.</p>"""),
        ("Limit of liability", """<p>To the extent the law allows, we are not liable for indirect or consequential loss, loss of profit, revenue, goodwill or data, or loss caused by events outside our reasonable control. Our total liability to you for all claims arising from the Service in any 12 months is limited to the fees you paid us for the Service in the 12 months before the claim arose (or RM100 if you pay nothing). Nothing limits liability that cannot be limited by law, such as for fraud or for death or personal injury caused by negligence.</p>"""),
        ("Indemnity", """<p>You will compensate us for losses, claims and costs (including reasonable legal fees) that arise from your breach of these terms, your Content, or your use of the Service in breach of the law or of others' rights.</p>"""),
        ("Changes to these terms", """<p>We may update these terms. We will give notice of material changes in the Service or by email, and the changes apply from the date stated. If you continue to use the Service after that date you accept them; if you do not agree, you may close your account.</p>"""),
        ("Governing law and disputes", """<p>These terms are governed by the laws of Malaysia. Please first contact us to try to resolve any dispute informally. If it cannot be resolved, the courts of Malaysia have exclusive jurisdiction, except that nothing prevents either side from seeking urgent relief from any competent court.</p>"""),
        ("General", """<p>If a part of these terms is found unenforceable, the rest stays in force. Failure to enforce a right is not a waiver of it. You may not assign these terms without our consent; we may assign them to a successor of the Service. These terms, the privacy policy and any plan terms we give you are the whole agreement about the Service. In case of difference between language versions, the English version applies.</p>"""),
        ("Contact", """<p>Questions about these terms: """ + _mail() + ".</p>"),
    ]
    return shell("LARIS terms of service", _page("LARIS terms of service", "<p>Please read these terms before you use LARIS.</p>", S))


def deletion() -> str:
    S = [
        ("What you can ask for", """<p>You may ask for the personal data held about you in LARIS to be <b>erased</b>. This includes your name, phone number, WhatsApp or Telegram identifier, email, address, and the messages, files and photos you sent. If you only want something corrected, or want a copy of your data, you can ask for that instead (<a href="/privacy">privacy policy, section 11</a>).</p>"""),
        ("Customers: how to ask", f"""<ol><li><b>Ask the business you dealt with.</b> Message or email the business that sent you the quote, or that you chatted with, and ask it to erase your data. It can do this itself inside LARIS, which removes your details and message history from its records.</li>
<li><b>Or ask us.</b> Email {_mail()} with the subject <b>Data deletion request</b>.</li>
<li><b>Tell us who you are.</b> Include the phone number, WhatsApp or Telegram name, or email you used, and the name of the business if you know it, so the right records can be found. Please do not send identity documents or passwords by email.</li>
<li><b>We confirm it is you.</b> To protect you, we may reply to the number or email you used and ask you to confirm. We will not act on a request we cannot connect to you.</li></ol>
<p><b>Using WhatsApp or Telegram?</b> Meta and Telegram keep their own copy of your chats under their own policies. We cannot erase that; you can delete the chat in the app and use their privacy tools.</p>"""),
        ("Business users and staff", f"""<p>Business owners can erase a customer's data, and close their business account, from LARIS settings. A staff member can ask their owner to remove their access, or email {_mail()}. Owners who close an account can export their records first.</p>"""),
        ("What happens next", """<table><tr><th>Step</th><th>When</th></tr>
<tr><td>We acknowledge your request</td><td>Within 3 working days</td></tr>
<tr><td>We confirm your identity and find your records</td><td>Within 14 days</td></tr>
<tr><td>Your personal data is erased or anonymised in live systems, and we tell you</td><td>Within 21 days of the request, the period the PDPA sets, unless we tell you why more time or a refusal is needed</td></tr>
<tr><td>Copies in backups</td><td>Leave as backups are replaced on their normal cycle. They are not restored into live use.</td></tr></table>"""),
        ("What may be kept", """<p>Where the law requires a business to keep a record, for example invoices and payment records for tax (generally seven years in Malaysia), or where it is needed for a legal claim, that record is kept, but we remove or anonymise your personal details from it wherever the law allows. We tell you if we cannot erase something, and why.</p>"""),
        ("If you are not satisfied", """<p>Write to us again at the same address. You may also complain to the Personal Data Protection Commissioner of Malaysia at <a href="https://www.pdp.gov.my">www.pdp.gov.my</a>.</p>"""),
    ]
    return shell("Delete your data from LARIS", _page("Delete your data from LARIS", "<p>How to ask for your personal data to be deleted from LARIS, and what happens when you do.</p>", S))
