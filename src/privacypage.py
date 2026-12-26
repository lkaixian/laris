"""Public /privacy, /terms and /data-deletion, in the shared frame (src/sitepage.py). Plain HTML, no script.
Written against Malaysia's Personal Data Protection Act 2010 (as amended by Act A1727). It has not been reviewed by a lawyer: docs/lawyer-review-brief.md."""
import os
from html import escape

from .sitepage import shell

UPDATED = "24 December 2026"
UPDATED_MS = "24 Disember 2026"


def _who() -> str:
    """Who runs this installation (env OPERATOR_NAME, for self-hosted copies)."""
    return escape(os.environ.get("OPERATOR_NAME", "").strip() or "SPARK SURGE, a project team in Johor, Malaysia")


def _mail() -> str:
    m = os.environ.get("PRIVACY_EMAIL", "").strip()
    return f'<a href="mailto:{escape(m)}">{escape(m)}</a>' if m else "the contact details of the business that told you about LARIS"


def _toc(items):
    return '<ol class="toc">' + "".join(f'<li><a href="#s{i}">{t}</a></li>' for i, t in enumerate(items, 1)) + "</ol>"


def _switch(path, lang):
    to, words = (path, "Read this in English") if lang == "ms" else (path + "?lang=ms", "Baca dalam Bahasa Malaysia")
    return f'<p><a class="chip" href="{to}" hreflang="{"en" if lang == "ms" else "ms"}">{words}</a></p>'


def _page(title, intro, sections, path="", lang="en"):
    toc = _toc([t for t, _ in sections])
    back, updated, contents = ("Kembali ke kandungan", f"Kemas kini terakhir: {UPDATED_MS}", "Kandungan") if lang == "ms" else ("Back to contents", f"Last updated: {UPDATED}", "Contents")
    up = f'<p><a class="chip up" href="#contents">&uarr; {back}</a></p>'
    body = "".join(f'<h2 id="s{i}">{i}. {t}</h2>{b}{up}' for i, (t, b) in enumerate(sections, 1))
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")  # wide tables scroll on a phone, not the page
    return f'<h1>{title}</h1><p class="meta">{updated}</p>{_switch(path, lang)}{intro}<nav class="panel" id="contents" aria-label="{contents}" style="display:block"><h2>{contents}</h2>{toc}</nav>{body}'


def privacy(host: str, lang: str = "en") -> str:
    if lang == "ms":
        return _privacy_ms(host)
    S = [
        ("Who we are and our role", f"""<p>LARIS is run by {_who()} ("we", "us"). It is business software for small and medium businesses in Malaysia and is currently in a test stage. It helps a business receive customer enquiries (through WhatsApp, Telegram, a web form or email), prepare quotes, track jobs, deliveries and stock, and issue invoices. This service runs at <b>{escape(host)}</b>.</p>
<p>There are two roles. The <b>business</b> that uses LARIS decides why and how your personal data is used for its dealings with you; it is the <b>data user</b> under the Personal Data Protection Act 2010 (the "PDPA"). We, the <b>operator</b> of this LARIS service, provide the software and servers and processes that data only on the business's instructions; for that we act as its <b>data processor</b>. For personal data of people who sign up to LARIS itself (such as business owners and their staff), and for the technical data described below, we are the data user.</p>
<p>Contact for anything in this policy: """ + _mail() + ".</p>"),
        ("What personal data we handle", """<table><tr><th>Group</th><th>Examples</th><th>Where it comes from</th></tr>
<tr><td>Customer and enquirer details</td><td>Name, phone number, WhatsApp or Telegram identifier, email, delivery address, company name, tax or registration number you give a business</td><td>You, when you contact a business or fill in its form</td></tr>
<tr><td>Messages and files</td><td>Text, voice notes, photos, documents and locations you send in a chat or form; transcripts and text read from them</td><td>You</td></tr>
<tr><td>Transaction records</td><td>Quotes, orders, jobs, delivery sign-offs and proof photos, invoices, payments, reviews and feedback</td><td>The business, and you when you approve, sign or pay</td></tr>
<tr><td>Account data</td><td>Name, email, username, role, a picture if you add one, a salted password hash, two-step sign-in settings, sign-in history</td><td>The person who signs in to LARIS</td></tr>
<tr><td>Technical data</td><td>IP address, browser and device type, time of each request, error records, security logs</td><td>Automatically, when you use LARIS</td></tr>
<tr><td>Payment data</td><td>Whether a payment succeeded, its amount, and the name, email and phone number put on the bill. Bank sign-ins and card numbers are entered with Billplz or your bank and never reach us.</td><td>Billplz, for LARIS plans and where a business takes deposits online</td></tr></table>
<p>We do not ask for, and ask businesses not to record, sensitive personal data (health, political opinions, religious beliefs, criminal records) unless the law allows it and you have given explicit consent. We do not knowingly collect data from children under 18 without a parent or guardian.</p>"""),
        ("Why we use it, and on what basis", """<p>Personal data is processed only for purposes directly related to the business's dealings with you:</p>
<ul><li>to answer your enquiry and prepare, send and follow up quotes;</li><li>to confirm, schedule, deliver and invoice work, and to record payments and warranties;</li>
<li>to keep the business's accounts and meet tax, e-invoicing and other legal duties;</li><li>to read your messages, voice notes and documents and draft replies, using artificial intelligence (see section 7);</li>
<li>to run, secure, back up, fix and improve LARIS, and to prevent fraud and abuse;</li><li>to send you messages you asked for or expect, such as a quote, a delivery update or a reminder.</li></ul>
<p>Giving your data is voluntary. If you do not give what is needed (for example a way to reach you and what you want quoted), the business cannot quote or deliver to you. You can limit how your data is used with the choices in your rights below. The legal basis is your consent (given when you contact the business, accept a quote, or tick a box), the performance of a contract or steps you asked for before one, a legal duty, or, for security and abuse prevention, the legitimate interests of the business and of us, as the PDPA allows. We do not use personal data for advertising, we do not sell it, and we do not use it to make decisions about you without a person in the business reviewing them: AI drafts, a person approves, and prices come from the business's own rules.</p>"""),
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
<tr><td>ILMU (Malaysia)</td><td>Turn voice notes into text, read messages and draft replies</td><td>The audio or text being read</td></tr>
<tr><td>RunPod (may process outside Malaysia, including the United States)</td><td>Read product photos and price lists</td><td>The picture being read</td></tr>
<tr><td>An AI provider the business chooses</td><td>Where an owner connects their own provider to the built-in assistant</td><td>The question asked, after e-mail, phone and identity numbers are masked</td></tr>
<tr><td>Mailtrap (United States)</td><td>Send quotes, invoices, reminders and sign-in emails</td><td>Recipient address and message</td></tr>
<tr><td>Billplz (Malaysia)</td><td>Online payments: LARIS plans, and deposits to a business that connects its own Billplz account</td><td>Name, email or phone number, the amount and what the bill is for; payment details you enter with Billplz or your bank</td></tr>
<tr><td>Stripe</td><td>Payment links made before we moved to Billplz</td><td>Payment details you enter with Stripe</td></tr>
<tr><td>Cloudflare</td><td>Secure network access to this service</td><td>Traffic passing to LARIS, including IP addresses</td></tr>
<tr><td>The server that runs this service (for larisniaga.com, a server we run in Malaysia)</td><td>Store the database and its backups</td><td>Stored records</td></tr>
<tr><td>Self-hosted copies of LARIS that use LARIS Cloud AI</td><td>Their AI requests pass through our service to the AI providers above; we count them and do not store the content</td><td>The content being read</td></tr></table>
<p>We may also disclose data where the law, a court or a competent authority requires it, to protect rights, safety or property, or in a sale or restructuring of the business, in which case this policy continues to apply to it. We do not sell personal data or share it for advertising.</p>"""),
        ("Transfers outside Malaysia", """<p>Several providers above process data outside Malaysia, including in Singapore, the United States and Europe. Under section 129 of the PDPA, personal data may be transferred abroad where you have consented, where it is needed to carry out your instructions or a contract with you, or where the place or provider has protections comparable to the PDPA. We choose providers with published security and privacy commitments and send them only what each task needs. By contacting a business through WhatsApp or Telegram you accept that those services operate internationally.</p>"""),
        ("Artificial intelligence", """<p>LARIS uses AI to read incoming messages, voice notes, photos and documents, to suggest which catalogue items or services you mean, and to draft replies. AI never sets a price and never sends a quote on its own: prices come from the business's rules, and an owner or authorised staff member reviews and approves quotes before they are sent. Content sent to an AI provider is used to produce the answer for that request. LARIS does not keep voice recordings, only the text. We do not use customers' messages to train models. ILMU states that it does not keep request content or train on it; other providers handle data under their own terms. Tell the business if you would prefer to deal with a person.</p>"""),
        ("How long we keep data", """<table><tr><th>Data</th><th>Kept for</th></tr>
<tr><td>Chat message text and transcripts</td><td>Blanked automatically after 180 days.</td></tr>
<tr><td>Supplier reply text, and names and numbers on past appointments</td><td>180 days</td></tr>
<tr><td>Catalogue photos</td><td>90 days (the catalogue entry stays)</td></tr>
<tr><td>Sign-ups that were never verified</td><td>7 days</td></tr>
<tr><td>An email address left on the download page to hear about the Mac version</td><td>Until we send that one email or you remove it; 7 days if you never confirm it. Used for nothing else.</td></tr>
<tr><td>Problem reports you send us, with their files and your e-mail address if you gave one</td><td>12 months after the report is closed. You can delete a report yourself, at any time, from its link.</td></tr>
<tr><td>Quotes, orders, jobs, deliveries, invoices and payments</td><td>As long as the business needs them for its accounts, warranties and tax duties. Malaysian tax law generally requires business records to be kept for seven years.</td></tr>
<tr><td>Account data</td><td>While the account is active, then removed or anonymised after closure unless a law requires it to be kept.</td></tr>
<tr><td>Server logs</td><td>Overwritten automatically as they reach a fixed size. The activity log inside a business stays while its account exists.</td></tr>
<tr><td>Backups</td><td>Made daily and deleted after 90 days. Erased data leaves backups as they expire and is not restored into live use.</td></tr></table>
<p>When data is no longer needed it is erased or anonymised so that it can no longer identify you.</p>"""),
        ("Security", """<ul><li>All connections to LARIS are encrypted (HTTPS) and the service sets strict browser protections.</li>
<li>Each business's records are isolated from every other business's inside the database itself, not only in the application.</li>
<li>Access is limited by role and permission. Passwords are stored only as salted hashes, sign-in attempts are rate-limited, and owners can turn on two-step sign-in.</li>
<li>Secrets and API keys are kept out of the code and stored encrypted where they must be kept. Incoming notifications from Meta, Telegram, Billplz and Stripe are verified before they are accepted.</li>
<li>Sensitive actions are recorded in an activity log. Daily database backups are taken and access to them is restricted to the operator.</li>
<li>The LARIS team has no permission to read what a business keeps in LARIS: its quotes, orders, customers, messages and files. Our own admin pages do not show them. The only exceptions are when the owner asks us in writing to look at something, or when the law requires it. The software itself reads records to do its work, such as making a quote or a reply.</li>
<li>The few people who hold access to the server could technically open the database. Doing so without that permission is forbidden, and they must keep confidential anything they see.</li></ul>
<p>No system is completely secure. If a personal data breach affects data we process for a business, we tell that business without delay so that it can meet its duties. Where we are the data user and the breach causes or is likely to cause significant harm, or is of significant scale, we notify the Personal Data Protection Commissioner within 72 hours, and where significant harm is likely we tell the affected people within 7 days after that.</p>"""),
        ("Cookies and similar storage", """<p>LARIS signed-in pages use a session token stored in your browser so that you stay signed in, and may store your language and display choices. When you sign in, a cookie may tell your business which device this is, so that its owner can allow only devices they approved. These are strictly necessary for the service and are not used for advertising or cross-site tracking. The public pages (status, privacy, terms, data deletion) set no cookies. We do not use third-party advertising or analytics trackers.</p>"""),
        ("Your rights and how to use them", f"""<p>Under the PDPA you may:</p>
<ul><li><b>Access</b> the personal data held about you and ask for a copy;</li><li><b>Correct</b> data that is inaccurate, incomplete or out of date;</li>
<li><b>Withdraw consent</b> to processing, in writing, understanding that some services may then be unavailable;</li>
<li><b>Limit</b> processing that is causing, or is likely to cause, you damage or distress;</li><li><b>Opt out</b> of direct marketing at any time;</li>
<li><b>Ask us to erase</b> your data, and, where the PDPA's data portability provisions apply, ask for it to be sent to you or another provider in a usable format.</li></ul>
<p>Make the request to the business you dealt with, or to """ + _mail() + """. For erasure see <a href="/data-deletion">how to delete your data</a>. We may need to confirm who you are first, and may charge a reasonable fee for copies as the law allows. We answer access and correction requests within 21 days (the PDPA allows a further 14 days if we tell you why), aim to handle other requests in the same time, and will tell you if we cannot act on a request and why.</p>
<p>If you are not satisfied, you may complain to the Personal Data Protection Commissioner of Malaysia (Jabatan Perlindungan Data Peribadi, <a href="https://www.pdp.gov.my">www.pdp.gov.my</a>).</p>"""),
        ("Privacy contact", """<p>LARIS is currently below the size at which the Commissioner's guideline requires a data protection officer. Send privacy questions and requests to the contact address in section 1. We will appoint and register an officer when the law requires it.</p>"""),
        ("Third-party sites", """<p>Links in a business's messages or in LARIS may lead to other sites. We do not control them and are not responsible for their privacy practices.</p>"""),
        ("Language", """<p>This policy is published in English and in <a href="/privacy?lang=ms">Bahasa Malaysia</a>. Both have equal standing; tell us if you find a difference.</p>"""),
        ("Changes to this policy", f"""<p>We update this policy when LARIS changes how it handles personal data or when the law changes. The date at the top shows the latest version. If a change significantly affects your rights we will tell account holders in LARIS or by email. Last updated: {UPDATED}.</p>"""),
    ]
    return shell("LARIS privacy policy", _page("LARIS privacy policy",
        '<p>This policy explains what personal data LARIS handles, why, who sees it, how long it is kept and what rights you have under the Personal Data Protection Act 2010 (Malaysia). It applies to customers who contact a business through LARIS, and to people who sign in to LARIS.</p>'
        '''<section class="panel" aria-labelledby="short"><h2 id="short">In short</h2><ul>
<li>The business you contact decides how your data is used. LARIS processes it for that business.</li>
<li>We do not sell personal data or use it for advertising.</li>
<li>AI helps read messages and draft replies. It never sets a price or sends a quote on its own.</li>
<li>Chat message text is blanked after 180 days.</li>
<li>You can ask to see, correct or erase your data.</li></ul>
<p class="actions"><a href="/data-deletion">Delete my data</a><a href="#s11">Your rights</a></p></section>''', S, "/privacy"), path="/privacy")


def terms(host: str, lang: str = "en") -> str:
    if lang == "ms":
        return _terms_ms(host)
    S = [
        ("Who these terms apply to", f"""<p>These terms form an agreement between you and {_who()}, the operator of LARIS ("we", "us"), for the service at <b>{escape(host)}</b> and any apps and pages that connect to it (the "Service"). They apply to business owners and staff who use LARIS ("Business Users") and to customers who use a business's LARIS links, forms or chats ("Customers"). By signing in, creating an account or using the Service you agree to them. If you use it for a business, you confirm you may bind that business. If you do not agree, do not use the Service.</p>"""),
        ("The Service", """<p>LARIS helps businesses handle enquiries, quotes, jobs, deliveries, stock, invoices and payments, and offers an AI assistant that reads messages and drafts replies. Features depend on the plan. We may change, add or remove features, and will give reasonable notice of changes that remove something you rely on. We aim for the Service to be available at all times, but do not guarantee it: it may be interrupted for maintenance, by faults, or by events outside our control. Current service status is at <a href="/status">/status</a>.</p>"""),
        ("Test stage", """<p>LARIS is in a test stage. Features may change or fail, and data could be lost despite our backups, so keep your own copy of anything important. While a payment page is in test mode no money is taken.</p>"""),
        ("Accounts and security", """<ul><li>Give accurate information and keep it up to date.</li><li>Keep passwords and access tokens secret. You are responsible for all activity under your account, so tell us at once if you suspect misuse.</li>
<li>Owners decide who in their business has access and at what role, and must remove access when someone leaves.</li><li>We may require stronger sign-in (such as two-step verification) where we think it is needed.</li></ul>"""),
        ("Plans, fees and payment", """<p>Paid plans, their prices and their limits are shown on the <a href="/#/pricing">pricing page</a>. Prices are in Malaysian ringgit unless stated and exclude taxes such as SST where they apply. A plan is paid for a month or a year at a time. Before each period ends we email a bill, 7 days ahead for a monthly plan and 14 days ahead for a yearly plan. You approve each payment yourself; nothing is taken automatically. If a bill is not paid by the end of the period, everything keeps working for 7 more days. After that the account becomes read-only until the bill is paid. You can cancel at any time and keep access to the end of the paid period. A move to a bigger plan is charged for the days left; a move to a smaller plan starts at the next bill. Fees already paid are not refunded except where the law requires or we say so in writing. The Free plan has no fee and has the limits shown on the pricing page. If a licence expires the account becomes read-only: your data stays available to view, but new records cannot be added until it is renewed. We may change prices for future periods with at least 30 days' notice. Payments are handled by Billplz under its own terms.</p>"""),
        ("Your content and data", """<p>Business Users own the records they put into LARIS ("Content"). You give us a licence to host, copy, process, transmit and display Content only as needed to provide and secure the Service, and as the privacy policy describes. You promise that you have the right to put Content into LARIS, including the right to record your customers' and suppliers' personal data and to message them. You will comply with the Personal Data Protection Act 2010, including giving your own privacy notice and honouring refusals of direct marketing, and with other laws that apply to you. You can download your documents and reports in LARIS, and ask us for a full copy of your data.</p>
<p><b>We have no permission to read your Content.</b> The software processes it automatically to provide the Service. No person on the LARIS team may open it unless you ask us to in writing, for example to solve a problem, or the law requires it. In that case we look only at what is needed.</p>"""),
        ("Processing personal data for you", """<p>For personal data you put into LARIS about your customers, suppliers and others, you are the data user and we are your data processor. We will:</p>
<ul><li>process it only to provide the Service and on your instructions;</li><li>protect it with the measures described in the <a href="/privacy">privacy policy</a> and keep it confidential;</li>
<li>use the providers listed there (you agree to them), pass on equivalent duties where their terms allow, and announce a new one before using it;</li>
<li>tell you without delay, and in any case within 48 hours of confirming it, about a personal data breach affecting your data, with what we know;</li>
<li>help you answer requests from the people concerned;</li><li>delete or return the data when your account is closed, except what the law requires us to keep and backup copies until they expire.</li></ul>"""),
        ("Acceptable use", """<p>You must not: use the Service for anything unlawful, deceptive, defamatory or abusive; send spam or unsolicited marketing, or message people who have not agreed to be contacted; upload malware or content that infringes others' rights; try to access another business's data, probe or test the Service's security without our written permission, overload it, or bypass limits; scrape, resell or sublicense the Service; use it to build a competing product; or use it to process data that the law forbids you to process. We may suspend content or access that breaches these rules.</p>"""),
        ("AI features and your responsibility for output", """<p>AI suggestions, readings of documents or voice notes, and draft replies may be wrong or incomplete. Prices come from the business's own rules, and a person in the business must review and approve quotes, invoices and other documents before they are sent or relied on. You are responsible for what you send to your customers and for checking tax, legal and accounting output with a qualified person. LARIS does not give legal, tax or accounting advice. Electronic invoices and tax submissions generated through LARIS remain the responsibility of the business.</p>"""),
        ("Third-party services", """<p>LARIS works with services such as WhatsApp, Telegram, Billplz, email and AI providers. Your use of them is also subject to their terms (for example, WhatsApp's Business Terms and Commerce Policy), and you are responsible for keeping to them, including their rules on message templates, opt-in and permitted content. We are not responsible for outages, changes or decisions of those providers, such as a suspended WhatsApp number.</p>"""),
        ("Intellectual property", """<p>We and our licensors own the Service, its software, design and trademarks. These terms give you only a limited, non-exclusive, non-transferable right to use the Service for your own business during your subscription. Feedback you give us may be used by us freely without obligation.</p>"""),
        ("Privacy", """<p>Our handling of personal data is described in the <a href="/privacy">privacy policy</a>, which is part of these terms. To delete your data see <a href="/data-deletion">how to delete your data</a>.</p>"""),
        ("Suspension and ending", """<p>You may stop using the Service at any time. An owner can delete the business in LARIS under Account, or ask us by e-mail. Deletion needs the password and a second code, happens 7 days later (it can be cancelled until then) and removes the data apart from backup copies until they expire. We may suspend or end your access if you materially breach these terms, if your use puts the Service or others at risk, if fees are overdue after notice, or if the law requires. Where we can, we will give notice and a chance to export your data first. After closure we delete or anonymise your data as described in the privacy policy, subject to legal retention duties. Sections that by their nature should continue (ownership, disclaimers, liability, law) survive ending.</p>"""),
        ("Disclaimers", """<p>To the extent the law allows, the Service is provided "as is" and "as available". We do not promise that it will be uninterrupted, error-free or fit for a particular purpose, or that AI output will be accurate. Nothing in these terms excludes rights you have under the Consumer Protection Act 1999 that cannot lawfully be excluded.</p>"""),
        ("Limit of liability", """<p>To the extent the law allows, we are not liable for indirect or consequential loss, loss of profit, revenue, goodwill or data, or loss caused by events outside our reasonable control. Our total liability to you for all claims arising from the Service in any 12 months is limited to the fees you paid us for the Service in the 12 months before the claim arose (or RM100 if you pay nothing). Nothing limits liability that cannot be limited by law, such as for fraud or for death or personal injury caused by negligence.</p>"""),
        ("Indemnity", """<p>You will compensate us for losses, claims and costs (including reasonable legal fees) that arise from your breach of these terms, your Content, or your use of the Service in breach of the law or of others' rights.</p>"""),
        ("Changes to these terms", """<p>We may update these terms. We will give notice of material changes in the Service or by email, and the changes apply from the date stated. If you continue to use the Service after that date you accept them; if you do not agree, you may close your account.</p>"""),
        ("Governing law and disputes", """<p>These terms are governed by the laws of Malaysia. Please first contact us to try to resolve any dispute informally. If it cannot be resolved, the courts of Malaysia have exclusive jurisdiction, except that nothing prevents either side from seeking urgent relief from any competent court.</p>"""),
        ("General", """<p>If a part of these terms is found unenforceable, the rest stays in force. Failure to enforce a right is not a waiver of it. You may not assign these terms without our consent; we may assign them to a successor of the Service. These terms, the privacy policy and any plan terms we give you are the whole agreement about the Service. These terms are also published in <a href="/terms?lang=ms">Bahasa Malaysia</a>. If the versions differ, the English version applies, except where the law says otherwise.</p>"""),
        ("Contact", """<p>Questions about these terms: """ + _mail() + ".</p>"),
    ]
    return shell("LARIS terms of service", _page("LARIS terms of service", "<p>Please read these terms before you use LARIS.</p>", S, "/terms"), path="/terms")


def deletion(lang: str = "en") -> str:
    if lang == "ms":
        return _deletion_ms()
    S = [
        ("What you can ask for", """<p>You may ask for the personal data held about you in LARIS to be <b>erased</b>. This includes your name, phone number, WhatsApp or Telegram identifier, email, address, and the messages, files and photos you sent. If you only want something corrected, or want a copy of your data, you can ask for that instead (<a href="/privacy">privacy policy, section 11</a>).</p>"""),
        ("Customers: how to ask", f"""<ol><li><b>Ask the business you dealt with.</b> Message or email the business that sent you the quote, or that you chatted with, and ask it to erase your data. It can do this itself inside LARIS, which removes your details and message history from its records.</li>
<li><b>Or ask us.</b> Email {_mail()} with the subject <b>Data deletion request</b>.</li>
<li><b>Tell us who you are.</b> Include the phone number, WhatsApp or Telegram name, or email you used, and the name of the business if you know it, so the right records can be found. Please do not send identity documents or passwords by email.</li>
<li><b>We confirm it is you.</b> To protect you, we may reply to the number or email you used and ask you to confirm. We will not act on a request we cannot connect to you.</li></ol>
<p><b>Using WhatsApp or Telegram?</b> Meta and Telegram keep their own copy of your chats under their own policies. We cannot erase that; you can delete the chat in the app and use their privacy tools.</p>"""),
        ("Business users and staff", f"""<p>Business owners can erase a customer's data inside LARIS. An owner can delete the whole business under Account (password and a second code; it happens after 7 days and can be cancelled until then), or email {_mail()} from the owner's address. Download the records you need first. A staff member can ask their owner to remove their access, or email us.</p>"""),
        ("What happens next", """<table><tr><th>Step</th><th>When</th></tr>
<tr><td>We acknowledge your request</td><td>Within 3 working days</td></tr>
<tr><td>We confirm your identity and find your records</td><td>Within 14 days</td></tr>
<tr><td>Your personal data is erased or anonymised in live systems, and we tell you</td><td>We aim for 21 days from the request, and tell you why if we need more time or cannot do it</td></tr>
<tr><td>Copies in backups</td><td>Deleted when the backup is 90 days old. They are not restored into live use.</td></tr></table>"""),
        ("What may be kept", """<p>Where the law requires a business to keep a record, for example invoices and payment records for tax (generally seven years in Malaysia), or where it is needed for a legal claim, that record is kept, but we remove or anonymise your personal details from it wherever the law allows. We tell you if we cannot erase something, and why.</p>"""),
        ("If you are not satisfied", """<p>Write to us again at the same address. You may also complain to the Personal Data Protection Commissioner of Malaysia at <a href="https://www.pdp.gov.my">www.pdp.gov.my</a>.</p>"""),
    ]
    return shell("Delete your data from LARIS", _page("Delete your data from LARIS", "<p>How to ask for your personal data to be deleted from LARIS, and what happens when you do.</p>", S, "/data-deletion"), path="/data-deletion")


# ---- Bahasa Malaysia (PDPA s.7: the notice must be in both languages). Keep the meaning in step with the English above.
def _ms_page(title, intro, sections, path):
    return shell(title, _page(title, intro, sections, path, "ms"), path=path).replace('<html lang="en">', '<html lang="ms">', 1)


def _privacy_ms(host: str) -> str:
    S = [
        ("Siapa kami dan peranan kami", f"""<p>LARIS dikendalikan oleh {_who()} ("kami"). Ia ialah perisian perniagaan untuk perusahaan kecil dan sederhana di Malaysia dan kini dalam peringkat percubaan. Perkhidmatan ini berada di <b>{escape(host)}</b>.</p>
<p><b>Perniagaan</b> yang menggunakan LARIS menentukan mengapa dan bagaimana data peribadi anda digunakan; ia ialah pengawal data di bawah Akta Perlindungan Data Peribadi 2010 ("APDP"). Kami menyediakan perisian dan pelayan dan memproses data itu atas arahan perniagaan sahaja, sebagai pemproses data. Bagi data orang yang mendaftar dengan LARIS sendiri, dan data teknikal, kami ialah pengawal data.</p>
<p>Hubungi: {_mail()}.</p>"""),
        ("Data peribadi yang dikendalikan dan sumbernya", """<ul><li><b>Pelanggan dan penanya:</b> nama, nombor telefon, pengenal WhatsApp atau Telegram, e-mel, alamat, nama syarikat, nombor cukai atau pendaftaran (daripada anda).</li>
<li><b>Mesej dan fail:</b> teks, nota suara, gambar, dokumen, lokasi serta transkripnya (daripada anda).</li>
<li><b>Rekod urus niaga:</b> sebut harga, pesanan, kerja, tandatangan penghantaran, invois, bayaran, ulasan (daripada perniagaan dan anda).</li>
<li><b>Data akaun:</b> nama, e-mel, peranan, gambar jika anda menambahnya, cincangan kata laluan, sejarah log masuk (daripada orang yang log masuk).</li>
<li><b>Data teknikal:</b> alamat IP, jenis pelayar, masa permintaan, log ralat dan keselamatan (secara automatik).</li>
<li><b>Data bayaran:</b> status dan jumlah bayaran daripada Billplz, serta nama, e-mel dan nombor telefon pada bil. Butiran bank dan nombor kad tidak sampai kepada kami.</li></ul>
<p>Kami tidak meminta data peribadi sensitif dan meminta perniagaan tidak merekodkannya kecuali dibenarkan undang-undang dengan persetujuan jelas anda.</p>"""),
        ("Tujuan, asas dan pilihan anda", """<p>Data diproses untuk menjawab pertanyaan, menyediakan dan menyusuli sebut harga, mengesahkan dan menghantar kerja, mengeluarkan invois, menyimpan akaun, memenuhi kewajipan undang-undang, membaca mesej dengan kecerdasan buatan (AI), serta menjalankan, melindungi dan membaiki LARIS.</p>
<p>Memberi data adalah <b>sukarela</b>. Jika anda tidak memberikan data yang diperlukan (contohnya cara menghubungi anda dan apa yang hendak disebut harga), perniagaan tidak dapat memberi sebut harga atau menghantar kepada anda. Anda boleh menarik balik persetujuan atau mengehadkan pemprosesan (lihat bahagian hak anda). Kami tidak menjual data atau menggunakannya untuk pengiklanan. AI menyediakan draf; orang di perniagaan itu meluluskannya.</p>"""),
        ("Kepada siapa data didedahkan", """<ul><li>Meta (WhatsApp) dan Telegram: menerima dan menghantar mesej.</li>
<li>ILMU (Malaysia): menukar nota suara kepada teks dan membaca mesej.</li>
<li>RunPod (mungkin di luar Malaysia termasuk Amerika Syarikat): membaca gambar produk dan senarai harga.</li>
<li>Penyedia AI yang dipilih perniagaan untuk pembantu terbina dalam (e-mel, telefon dan nombor pengenalan disembunyikan).</li>
<li>Mailtrap (Amerika Syarikat): menghantar e-mel. Billplz (Malaysia): bayaran dalam talian untuk pelan LARIS dan deposit perniagaan yang menyambung akaunnya sendiri. Stripe: pautan bayaran yang dibuat sebelum kami beralih ke Billplz. Cloudflare: capaian rangkaian selamat.</li>
<li>Pelayan yang menjalankan perkhidmatan ini (bagi larisniaga.com, pelayan kami di Malaysia).</li>
<li>Pihak berkuasa atau mahkamah apabila dikehendaki undang-undang.</li></ul>"""),
        ("Pemindahan ke luar Malaysia", """<p>Sesetengah penyedia memproses data di luar Malaysia, termasuk Singapura, Amerika Syarikat dan Eropah. Di bawah seksyen 129 APDP, data boleh dipindahkan dengan persetujuan anda, apabila perlu untuk melaksanakan kontrak atau permintaan anda, atau apabila tempat atau penerima memberi perlindungan yang setara.</p>"""),
        ("Berapa lama data disimpan", """<ul><li>Teks mesej dan transkrip: dikosongkan selepas 180 hari. Rakaman suara tidak disimpan.</li>
<li>Balasan pembekal serta nama dan nombor temu janji lepas: 180 hari. Gambar katalog: 90 hari. Pendaftaran tidak disahkan: 7 hari.</li>
<li>Alamat e-mel yang ditinggalkan di halaman muat turun untuk berita versi Mac: sehingga kami menghantar satu e-mel itu atau anda membuangnya; 7 hari jika tidak disahkan. Tidak digunakan untuk tujuan lain.</li>
<li>Laporan masalah yang anda hantar kepada kami, bersama fail dan alamat e-mel jika diberi: 12 bulan selepas laporan ditutup. Anda boleh memadamnya sendiri pada bila-bila masa melalui pautannya.</li>
<li>Rekod perniagaan (sebut harga, invois, bayaran): selagi diperlukan untuk akaun dan cukai, lazimnya tujuh tahun.</li>
<li>Data akaun: selagi akaun aktif. Sandaran harian dipadam selepas 90 hari.</li></ul>"""),
        ("Hak anda", f"""<p>Anda boleh <b>mengakses</b> dan <b>membetulkan</b> data anda, <b>menarik balik persetujuan</b>, menghalang pemprosesan yang mungkin menyebabkan kerosakan atau kesusahan, <b>menolak pemasaran langsung</b>, meminta data dipindahkan (jika boleh dari segi teknikal), dan meminta data dipadam.</p>
<p>Buat permintaan kepada perniagaan yang anda berurusan, atau kepada {_mail()}. Permintaan akses dan pembetulan dijawab dalam 21 hari (boleh dilanjutkan 14 hari dengan sebab). Lihat <a href="/data-deletion?lang=ms">cara memadam data anda</a>. Anda juga boleh mengadu kepada Pesuruhjaya Perlindungan Data Peribadi di <a href="https://www.pdp.gov.my">www.pdp.gov.my</a>.</p>"""),
        ("Keselamatan dan pelanggaran data", """<p>Sambungan disulitkan (HTTPS), data setiap perniagaan diasingkan dalam pangkalan data, capaian dihadkan mengikut peranan dan kata laluan dicincang. Pasukan LARIS tiada kebenaran untuk membaca sebut harga, pesanan, pelanggan, mesej dan fail sesebuah perniagaan, kecuali pemilik memintanya secara bertulis atau undang-undang menghendakinya. Beberapa orang yang memegang akses pelayan secara teknikal boleh membuka pangkalan data; berbuat demikian tanpa kebenaran itu adalah dilarang. Tiada sistem yang selamat sepenuhnya. Jika berlaku pelanggaran data, kami memaklumkan perniagaan berkenaan tanpa lengah. Bagi data yang kami kawal, jika pelanggaran menyebabkan atau mungkin menyebabkan kemudaratan ketara, atau berskala besar, kami memberitahu Pesuruhjaya dalam 72 jam, dan orang yang terjejas dalam 7 hari selepas itu jika kemudaratan ketara mungkin berlaku.</p>"""),
        ("Kuki, pegawai perhubungan dan perubahan", f"""<p>LARIS menyimpan token sesi, pilihan bahasa dan paparan dalam pelayar anda. Apabila anda log masuk, satu kuki boleh memberitahu perniagaan anda peranti yang mana ini, supaya pemiliknya boleh membenarkan hanya peranti yang diluluskan. Tiada kuki pengiklanan atau penjejak pihak ketiga.</p>
<p>LARIS kini di bawah had yang mewajibkan Pegawai Perlindungan Data. Soalan privasi boleh dihantar kepada {_mail()}.</p>
<p>Kami mengemas kini notis ini apabila amalan atau undang-undang berubah. Versi <a href="/privacy">Bahasa Inggeris</a> mempunyai kedudukan yang sama.</p>"""),
    ]
    return _ms_page("Notis privasi LARIS", "<p>Notis ini menerangkan data peribadi yang dikendalikan LARIS, sebabnya, siapa yang melihatnya, tempoh simpanan dan hak anda di bawah APDP 2010.</p>", S, "/privacy")


def _terms_ms(host: str) -> str:
    S = [
        ("Pihak dan penerimaan", f"""<p>Terma ini ialah perjanjian antara anda dengan {_who()}, pengendali LARIS ("kami"), bagi perkhidmatan di <b>{escape(host)}</b>. Dengan log masuk, mencipta akaun atau menggunakan perkhidmatan, anda bersetuju. Jika anda menggunakannya untuk perniagaan, anda mengesahkan anda boleh mengikat perniagaan itu.</p>"""),
        ("Perkhidmatan dan peringkat percubaan", """<p>LARIS membantu mengurus pertanyaan, sebut harga, kerja, penghantaran, stok, invois dan bayaran. Ia dalam peringkat percubaan: ciri boleh berubah atau gagal dan data boleh hilang walaupun ada sandaran, jadi simpan salinan anda sendiri. Semasa halaman bayaran dalam mod ujian, tiada wang diambil.</p>"""),
        ("Akaun", """<p>Berikan maklumat yang tepat, rahsiakan kata laluan, dan maklumkan kami segera jika ada penyalahgunaan. Pemilik menentukan siapa mempunyai akses.</p>"""),
        ("Pelan dan bayaran", """<p>Harga dan had ditunjukkan di <a href="/#/pricing">halaman harga</a>, dalam ringgit Malaysia, tidak termasuk cukai jika dikenakan. Pelan Percuma tanpa bayaran. Pelan dibayar untuk sebulan atau setahun. Bil dihantar melalui e-mel 7 hari (bulanan) atau 14 hari (tahunan) sebelum tempoh tamat. Anda meluluskan setiap bayaran sendiri; tiada apa ditolak secara automatik. Jika bil tidak dibayar apabila tempoh tamat, semuanya berfungsi 7 hari lagi, kemudian akaun menjadi baca sahaja sehingga bil dibayar. Anda boleh membatalkan pada bila-bila masa dan terus menggunakan LARIS hingga tempoh berbayar tamat. Bayaran yang telah dibuat tidak dikembalikan kecuali dikehendaki undang-undang. Pembayaran dikendalikan oleh Billplz di bawah termanya sendiri. Perubahan harga dimaklumkan sekurang-kurangnya 30 hari lebih awal.</p>"""),
        ("Kandungan dan pemprosesan data anda", """<p>Rekod yang anda masukkan adalah milik anda. <b>Kami tiada kebenaran untuk membaca kandungan anda.</b> Perisian memprosesnya secara automatik; tiada sesiapa dalam pasukan LARIS boleh membukanya kecuali anda memintanya secara bertulis atau undang-undang menghendakinya. Anda mengesahkan anda berhak memasukkannya dan akan mematuhi APDP 2010, termasuk memberi notis privasi anda sendiri. Bagi data pelanggan dan pembekal anda, anda ialah pengawal data dan kami pemproses data. Kami memprosesnya hanya untuk memberikan perkhidmatan dan mengikut arahan anda; melindunginya; menggunakan penyedia yang disenaraikan dalam <a href="/privacy?lang=ms">notis privasi</a>; memaklumkan anda tentang pelanggaran data dalam 48 jam selepas disahkan; membantu anda menjawab permintaan; dan memadam atau memulangkan data apabila akaun ditutup, kecuali yang dikehendaki undang-undang dan salinan sandaran sehingga luput.</p>"""),
        ("Penggunaan yang dilarang", """<p>Jangan gunakan perkhidmatan untuk perkara yang menyalahi undang-undang, menipu atau kesat; menghantar spam; memuat naik perisian hasad; mengakses data perniagaan lain; menguji keselamatan tanpa kebenaran bertulis; atau menjual semula perkhidmatan.</p>"""),
        ("Ciri AI", """<p>Cadangan dan draf AI mungkin salah. Harga datang daripada peraturan perniagaan, dan seseorang di perniagaan mesti menyemak dan meluluskan dokumen. LARIS tidak memberi nasihat undang-undang, cukai atau perakaunan.</p>"""),
        ("Penamatan", """<p>Anda boleh berhenti bila-bila masa. Pemilik boleh memadam perniagaan dalam LARIS di bawah Akaun, atau meminta melalui e-mel. Pemadaman memerlukan kata laluan dan kod kedua, berlaku 7 hari kemudian (boleh dibatalkan sebelum itu) dan membuang data kecuali salinan sandaran sehingga luput. Kami boleh menggantung akses jika terma dilanggar dengan serius atau undang-undang menghendakinya.</p>"""),
        ("Penafian, had liabiliti dan ganti rugi", """<p>Setakat yang dibenarkan undang-undang, perkhidmatan disediakan "seadanya". Kami tidak bertanggungjawab atas kerugian tidak langsung, kehilangan keuntungan atau data. Jumlah liabiliti kami dalam mana-mana 12 bulan terhad kepada bayaran yang anda bayar dalam 12 bulan sebelum tuntutan (atau RM100 jika tiada). Tiada apa-apa di sini mengecualikan hak di bawah Akta Pelindungan Pengguna 1999 atau liabiliti yang tidak boleh dihadkan. Anda menanggung kerugian kami akibat pelanggaran terma atau undang-undang oleh anda.</p>"""),
        ("Undang-undang dan hubungan", f"""<p>Terma ini tertakluk kepada undang-undang Malaysia dan mahkamah Malaysia. Sila hubungi kami dahulu untuk menyelesaikan pertikaian: {_mail()}. Jika versi berbeza, versi <a href="/terms">Bahasa Inggeris</a> terpakai kecuali undang-undang menyatakan sebaliknya.</p>"""),
    ]
    return _ms_page("Terma perkhidmatan LARIS", "<p>Sila baca terma ini sebelum menggunakan LARIS.</p>", S, "/terms")


def _deletion_ms() -> str:
    S = [
        ("Cara meminta", f"""<ol><li>Minta perniagaan yang anda berurusan memadam data anda; ia boleh melakukannya dalam LARIS.</li>
<li>Atau e-mel {_mail()} dengan tajuk <b>Permintaan pemadaman data</b>.</li>
<li>Nyatakan nombor telefon, nama WhatsApp atau Telegram, atau e-mel yang anda gunakan, dan nama perniagaan jika tahu. Jangan hantar dokumen pengenalan atau kata laluan.</li>
<li>Kami mungkin meminta anda mengesahkan diri.</li></ol>
<p>Meta dan Telegram menyimpan salinan sembang mereka sendiri; kami tidak boleh memadamnya.</p>"""),
        ("Pengguna perniagaan", f"""<p>Pemilik boleh memadam data pelanggan dalam LARIS. Pemilik boleh memadam seluruh perniagaan di bawah Akaun (kata laluan dan kod kedua; berlaku selepas 7 hari dan boleh dibatalkan sebelum itu), atau e-mel {_mail()} daripada alamat pemilik. Muat turun rekod yang anda perlukan dahulu.</p>"""),
        ("Selepas itu", """<p>Kami mengakui permintaan dalam 3 hari bekerja dan berusaha menyelesaikannya dalam 21 hari, atau memberitahu sebabnya. Salinan sandaran dipadam apabila berumur 90 hari. Rekod yang dikehendaki undang-undang (contohnya invois untuk cukai) disimpan, dengan butiran peribadi dinyahkenal jika dibenarkan.</p>"""),
    ]
    return _ms_page("Padam data anda daripada LARIS", "<p>Cara meminta data peribadi anda dipadam dan apa yang berlaku selepas itu.</p>", S, "/data-deletion")
