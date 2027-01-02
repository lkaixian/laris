"""Public /privacy, /terms and /data-deletion, in the shared frame (src/sitepage.py). Plain HTML, no script.
Written against Malaysia's Personal Data Protection Act 2010 (as amended by Act A1727). It has not been reviewed by a lawyer: docs/lawyer-review-brief.md."""
import os
from html import escape

from .sitepage import shell

UPDATED = "3 January 2027"
UPDATED_MS = "3 Januari 2027"


def _who() -> str:
    """Who runs this installation (env OPERATOR_NAME, for self-hosted copies)."""
    return escape(os.environ.get("OPERATOR_NAME", "").strip() or "Solventure Technologies (formerly SPARK SURGE), a project team in Johor, Malaysia")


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
<tr><td>What you write in the Forum</td><td>The name you choose for it, your topics, answers and reports. Everybody can read topics and answers, without an account; your account and your business are not shown</td><td>You</td></tr>
<tr><td>Technical data</td><td>IP address, browser and device type, time of each request, error records, security logs</td><td>Automatically, when you use LARIS</td></tr>
<tr><td>Payment data</td><td>Whether a payment succeeded, its amount, and the name, email and phone number put on the bill. Bank sign-ins and card numbers are entered with Billplz or your bank and never reach us. If an owner asks for a refund of a LARIS bill: the bank account to pay it to, deleted once it is paid.</td><td>Billplz, for LARIS plans and where a business takes deposits online</td></tr></table>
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
<tr><td>Meta Platforms (WhatsApp Business Platform)</td><td>Receive and send WhatsApp messages</td><td>Your number, name, messages and files on WhatsApp. For a business that connects its own number: its WhatsApp Business account, number and display name, and an access key that we keep encrypted and delete when it disconnects. Old chats and contacts are not copied</td></tr>
<tr><td>Telegram</td><td>Receive and send Telegram messages</td><td>Your Telegram identifier, name, messages and files</td></tr>
<tr><td>ILMU (Malaysia)</td><td>Turn voice notes into text, read messages, product photos and price lists, and draft replies</td><td>The audio, text or picture being read</td></tr>
<tr><td>An AI provider the business chooses</td><td>Where an owner connects their own provider to the built-in assistant</td><td>The question asked, after e-mail, phone and identity numbers are masked</td></tr>
<tr><td>Mailtrap (United States)</td><td>Send quotes, invoices, reminders and sign-in emails</td><td>Recipient address and message</td></tr>
<tr><td>Billplz (Malaysia)</td><td>Online payments: LARIS plans, and deposits to a business that connects its own Billplz account</td><td>Name, email or phone number, the amount and what the bill is for; payment details you enter with Billplz or your bank</td></tr>
<tr><td>Stripe</td><td>Payment links made before we moved to Billplz</td><td>Payment details you enter with Stripe</td></tr>
<tr><td>Google (LARIS Mobile on Android)</td><td>Deliver alerts to the phone, and open the QR code scanner</td><td>An identifier of the app on that phone and the short text of the alert, which names no customer and no amount. The phone itself reads the QR code; Google gets technical details about the phone and how the scanner worked</td></tr>
<tr><td>Cloudflare</td><td>Secure network access to this service. For larisniaga.com also a second copy of the backups</td><td>Traffic passing to LARIS, including IP addresses. The backup copies are encrypted before they leave our server, and Cloudflare does not have the key</td></tr>
<tr><td>The server that runs this service (for larisniaga.com, a server we run in Malaysia)</td><td>Store the database and its backups</td><td>Stored records</td></tr>
<tr><td>Self-hosted copies of LARIS that use LARIS Cloud AI</td><td>Their AI requests pass through our service to the AI providers above; we count them and do not store the content</td><td>The content being read</td></tr></table>
<p>We may also disclose data where the law, a court or a competent authority requires it, to protect rights, safety or property, or in a sale or restructuring of the business, in which case this policy continues to apply to it. We do not sell personal data or share it for advertising.</p>"""),
        ("Transfers outside Malaysia", """<p>Several providers above process data outside Malaysia, including in Singapore, the United States and Europe. Under section 129 of the PDPA, personal data may be transferred abroad where you have consented, where it is needed to carry out your instructions or a contract with you, or where the place or provider has protections comparable to the PDPA. We choose providers with published security and privacy commitments and send them only what each task needs. By contacting a business through WhatsApp or Telegram you accept that those services operate internationally.</p>"""),
        ("Artificial intelligence", """<p>LARIS uses AI to read incoming messages, voice notes, photos and documents, to suggest which catalogue items or services you mean, and to draft replies. AI never sets a price and never sends a quote on its own: prices come from the business's rules, and an owner or authorised staff member reviews and approves quotes before they are sent. Content sent to an AI provider is used to produce the answer for that request. LARIS does not keep voice recordings, only the text. We do not use customers' messages to train models. ILMU states that it does not keep request content or train on it; other providers handle data under their own terms. Tell the business if you would prefer to deal with a person.</p>"""),
        ("How long we keep data", """<table><tr><th>Data</th><th>Kept for</th></tr>
<tr><td>Chat message text and transcripts</td><td>Blanked automatically after 180 days.</td></tr>
<tr><td>Answers and pictures people send through a business's own form</td><td>As long as the business chose for that form, or until it deletes them. Ask the business to see, correct or delete yours.</td></tr>
<tr><td>Supplier reply text, and names and numbers on past appointments</td><td>180 days</td></tr>
<tr><td>Catalogue photos</td><td>90 days (the catalogue entry stays)</td></tr>
<tr><td>Sign-ups that were never verified</td><td>7 days</td></tr>
<tr><td>An email address left on the download page to hear about the Mac version</td><td>Until we send that one email or you remove it; 7 days if you never confirm it. Used for nothing else.</td></tr>
<tr><td>An email address left on the status page to hear about outages</td><td>Until you remove it, on the status page or with the link in every such email; 7 days if you never confirm it. Used for nothing else.</td></tr>
<tr><td>Problem reports you send us, with their files, and your e-mail address or Telegram chat number if you wrote from there or follow the report there</td><td>12 months after the report is closed. You can delete a report yourself, at any time, from its link.</td></tr>
<tr><td>What you write in the Forum</td><td>Until you delete it there. When your account is deleted, the name you chose and your reports go; your topics and answers stay without a name, so delete them first if you do not want that.</td></tr>
<tr><td>A Telegram bot that the LARIS bot made for your own server (LARIS Enterprise): your Telegram chat number, the bot's name, the business name and the licence number. Customers' messages go straight to that server, not to us</td><td>Until that server tells us it no longer uses the bot. Then only the numbers of the bot and the licence stay</td></tr>
<tr><td>Quotes, orders, jobs, deliveries, invoices and payments</td><td>As long as the business needs them for its accounts, warranties and tax duties. Malaysian tax law generally requires business records to be kept for seven years.</td></tr>
<tr><td>The standing of a business's LARIS account: a warning or limit from our team, its reason and its date</td><td>While the account exists. Set by a person, never worked out by a computer.</td></tr>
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
        ("Cookies and similar storage", """<p>LARIS signed-in pages use a session token stored in your browser so that you stay signed in, and may store your language and display choices. When you sign in, a cookie may tell your business which device this is, so that its owner can allow only devices they approved, and your own list of devices shows each browser once. These are strictly necessary for the service and are not used for advertising or cross-site tracking. The public pages (status, privacy, terms, data deletion) set no cookies. We do not use third-party advertising or analytics trackers.</p>
<p>If you choose to sign in with Google or to connect WhatsApp, a window of Google or Meta opens, and that company may set its own cookies there under its own policy. Nothing of theirs is loaded before you press the button. A shop website that a business uploads to LARIS cannot set cookies.</p>"""),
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


def _details(lang="en") -> str:
    """What an online seller must show (P.U.(A) 449/2024, Schedule): each line once its setting is filled in."""
    names = {"OPERATOR_REG": ("Registration number", "Nombor pendaftaran"), "OPERATOR_ADDRESS": ("Business address", "Alamat perniagaan"), "OPERATOR_PHONE": ("Phone", "Telefon")}
    rows = [(n[lang == "ms"], v) for k, n in names.items() if (v := os.environ.get(k, "").strip())]
    return "<ul>" + "".join(f"<li>{n}: {escape(v)}</li>" for n, v in rows) + "</ul>" if rows else ""


def terms(host: str, lang: str = "en") -> str:
    if lang == "ms":
        return _terms_ms(host)
    S = [
        ("Who these terms are for", f"""<p>These terms are an agreement between you and {_who()}, the operator of LARIS ("we", "us"), for the service at <b>{escape(host)}</b> and the apps and pages that connect to it (the "Service"). They apply to owners and staff of a business that uses LARIS ("Business Users") and to people who use a business's LARIS links, forms or chats ("Customers"). Sections 5 to 7 are only for Business Users.</p>
<p>By creating an account, signing in or using the Service you agree to these terms. If you do so for a business, you confirm that you may bind it. To open an account you must be at least 18. If you do not agree, do not use the Service.</p>"""),
        ("The Service", """<p>LARIS helps businesses handle enquiries, quotes, jobs, deliveries, stock, invoices and payments, and has an AI assistant that reads messages and drafts replies. What you get depends on your plan.</p>
<p>We may change or improve features. If we remove something you are likely to rely on, we tell you at least 30 days before, unless the law, security or another provider forces us to act sooner. We work to keep LARIS available but do not promise a fixed uptime: maintenance, faults and events outside our control can interrupt it. Current status: <a href="/status">/status</a>.</p>"""),
        ("Test stage", """<p>LARIS is in a test stage. Features may change or fail. We make a backup every day, but data could still be lost, so keep your own copy of anything important. While a payment page says it is in test mode, no real money is taken.</p>"""),
        ("Accounts and security", """<ul><li>Give accurate information and keep it up to date.</li><li>Keep passwords, codes and access tokens secret, and tell us at once if you think someone else has used them.</li>
<li>The owner decides who in the business has access and in what role, and removes access when someone leaves. You are responsible for what is done through your account, except where the fault is ours.</li><li>We may ask for stronger sign-in, such as two-step verification.</li></ul>"""),
        ("Plans, bills and payment", """<p><b>Prices.</b> Plans, prices and limits are on the <a href="/#/pricing">pricing page</a>, in Malaysian ringgit. You see the full amount before you pay, and can change your choice or leave at any time until you pay. We confirm every payment by email. No SST is added at present; if a tax becomes payable, the total shows it before you pay.</p>
<p><b>Nothing is taken automatically.</b> A plan is paid for one month or one year at a time. We email a bill 7 days before a monthly plan ends and 14 days before a yearly plan ends, and you approve each payment yourself.</p>
<p><b>If a bill is not paid.</b> Everything keeps working for 7 days after the paid time ends. After that the account is read-only until the bill is paid: you can open and download your records but not add new ones. We do not delete your records because a bill is unpaid. If we ever need to close an account that has stayed unpaid, we tell you at least 30 days before.</p>
<p><b>Changing or cancelling.</b> A bigger plan starts at once and you pay the difference for the days left. A smaller plan starts with the next bill. You can cancel at any time under Licence; the plan then works until the paid time ends, and no further bill is made.</p>
<p><b>Price changes.</b> We tell you at least 30 days before a new price applies. It never changes a period you have already paid for.</p>
<p>Payments are handled by Billplz under its own terms. The Free plan has no fee.</p>"""),
        ("AI messages, photo reads and voice notes", """<p>Each plan includes a number of AI messages, photo reads and voice note minutes a month. A month here is a calendar month in Malaysia time. When a number is used up, that feature waits until the 1st, a bigger plan or, for photos, extra reads.</p>
<p><b>Your own AI tools.</b> When you connect an AI tool of your own, such as Claude or ChatGPT, its lookups in LARIS have a monthly number of their own, shown on the Pricing page. They do not use up your AI messages. What that AI tool costs is between you and its provider.</p>
<ul><li><b>Order of use.</b> Photo reads are taken first from the plan's monthly number, then from the reads you saved, and last from the reads you bought.</li>
<li><b>Saved reads.</b> Monthly photo reads you do not use are saved, up to half of the monthly number. If you move to a smaller plan, only half of its number is kept. AI messages are not saved.</li>
<li><b>Bought reads.</b> They are bought once, at the price shown, and do not expire while your business has a LARIS account.</li>
<li><b>Voice notes.</b> The minutes are the length of the voice notes customers send, added up by the second. A voice note longer than 5 minutes is not read. Minutes are not saved.</li>
<li>One photo sent for reading counts as one read. Reads have no cash value, and cannot be sold or moved to another business.</li></ul>"""),
        ("Refunds", """<p id="refunds">All times count from the moment the payment was confirmed, by our server's clock.</p>
<table><tr><th>What happened</th><th>What you get back</th></tr>
<tr><td>You were charged twice, or the wrong amount</td><td>Everything you should not have paid, whenever it is found</td></tr>
<tr><td>Your first payment for a plan, and you ask within 7 days</td><td>All of it. The plan ends at once. This is once for each business.</td></tr>
<tr><td>You cancel a monthly plan later</td><td>Nothing. The plan works until the paid month ends.</td></tr>
<tr><td>You cancel a yearly plan later</td><td>The price of the year, less the monthly price for each month that has begun. The plan ends when the current month ends.</td></tr>
<tr><td>Bought photo reads, none of them used, and you ask within 7 days</td><td>All of it. The reads are taken back at once.</td></tr>
<tr><td>Bought photo reads after 7 days, or when some of them are used</td><td>Nothing. The rest stay yours to use.</td></tr>
<tr><td>AI messages, voice note minutes and monthly or saved photo reads you did not use</td><td>Nothing. They are part of the plan and have no cash value.</td></tr>
<tr><td>We close LARIS, or end your account although you kept to these terms</td><td>The unused part of the time you paid for, and the bought photo reads you did not use</td></tr></table>
<p><b>Example for a yearly plan.</b> A year costs ten months. You paid RM390 for a year of Lite, where a month is RM39, and you cancel in the third month. Three months have begun: 3 x RM39 = RM117. You get RM390 - RM117 = RM273 back. From the tenth month on nothing is left to pay back.</p>
<p><b>How to ask.</b> The owner opens Licence, then Bills, and presses Get a refund, or writes to us. We pay by bank transfer within 14 days, to an account in the name of the business or its owner. We use the bank details only for this and delete them once it is paid.</p>
<p>These rules do not take away any right to a refund that the law gives you.</p>"""),
        ("Your content and data", """<p>You own the records you put into LARIS ("Content"). You let us host, copy, process, send and show Content only as far as needed to run and protect the Service, and as the privacy policy says. You confirm that you may put it there, including your customers' and suppliers' personal data, and that you may message them. You will follow the Personal Data Protection Act 2010, give your own privacy notice, respect people who refuse marketing, and follow the other laws that apply to you.</p>
<p><b>We have no permission to read your Content.</b> The software processes it automatically to provide the Service. No person on the LARIS team may open it unless you ask us to in writing, for example to solve a problem, or the law requires it. Then we look only at what is needed.</p>
<p><b>We do not train AI with your Content</b>, and do not sell it.</p>
<p><b>Taking your data with you.</b> You can download your documents and reports at any time, also while the account is read-only, and ask us for a full copy at no charge.</p>"""),
        ("Processing personal data for you", """<p>For personal data about your customers, suppliers and others that you put into LARIS, you are the data controller (the "data user" in older wording of the Act) and we are your data processor. We will:</p>
<ul><li>process it only to provide the Service and on your instructions;</li><li>protect it with the measures described in the <a href="/privacy">privacy policy</a> and keep it confidential;</li>
<li>use the providers listed there, which you agree to, pass on equivalent duties where their terms allow, and announce a new one before we use it. If you object, you may close your account;</li>
<li>tell you without delay, and in any case within 48 hours of confirming it, about a personal data breach that affects your data, with what we know;</li>
<li>help you answer requests from the people concerned;</li><li>delete or return the data when your account is closed, except what the law requires us to keep and backup copies until they expire.</li></ul>"""),
        ("Acceptable use", """<p>Do not:</p><ul><li>use the Service for anything unlawful, deceptive, defamatory or abusive;</li><li>send spam, or message people who have not agreed to be contacted;</li>
<li>write in the Forum what is rude, false, advertising, or private to somebody else. Everybody can read the Forum; our team may hide or delete posts and stop an account from writing there;</li>
<li>upload malware, or content that infringes the rights of others;</li><li>try to reach another business's data, overload the Service, get around its limits, or test its security without our written permission;</li>
<li>resell, sublicense or scrape the Service, or copy it to build a competing product;</li><li>use it for data that the law forbids you to process.</li></ul>
<p>We may block content or access that breaks these rules, as section 17 describes.</p>"""),
        ("AI features and your responsibility for output", """<p>AI suggestions, readings of photos, documents and voice notes, and draft replies can be wrong or incomplete. AI never sets a price: prices come from the business's own rules. A person in the business must check and approve quotes, invoices and other documents before they are sent or relied on.</p>
<p>You are responsible for what you send to your customers, and for having tax, legal and accounting output checked by a qualified person. LARIS does not give legal, tax or accounting advice. Electronic invoices and tax submissions made with LARIS remain the responsibility of the business.</p>"""),
        ("Third-party services", """<p>LARIS works with services such as WhatsApp, Telegram, Billplz, email and AI providers. Their own terms also apply to your use of them, for example WhatsApp's rules on message templates and opt-in. We are not responsible for what those providers decide or for their outages, such as a suspended WhatsApp number.</p>
<p>Money that your customers pay you goes to your own account with your bank or payment provider. It never passes through LARIS.</p>"""),
        ("LARIS Enterprise and LARIS Desktop", """<p>LARIS Enterprise runs on a server you control. You look after that server, its security and its backups. The <a href="/terms/enterprise">LARIS Enterprise licence agreement</a> applies to that program, and the <a href="/terms/desktop">LARIS Desktop licence agreement</a> to the app for computers. Where one of them, or an agreement signed with us, says something different from these terms, it applies.</p>"""),
        ("Intellectual property", """<p>We and our licensors own the Service, its software, design and names. While you may use the Service, you have a limited, non-exclusive, non-transferable right to use it for your own business. Parts that we publish under an open-source licence follow that licence. We may use suggestions you send us, without payment; that never includes your Content.</p>"""),
        ("Privacy", """<p>How we handle personal data is in the <a href="/privacy">privacy policy</a>. To have data deleted, see <a href="/data-deletion">how to delete your data</a>.</p>"""),
        ("Leaving LARIS", """<p>You may stop at any time. An owner can delete the business in LARIS under Account, or ask us by email. It needs the password and a second code and happens 7 days later; until then you can undo it. It removes the data, apart from backup copies until they expire and what the law requires us to keep. Saved and bought photo reads end with the account, so ask for any refund first.</p>"""),
        ("When we suspend or end access", """<p>We may suspend or end your access if you seriously break these terms, if your use puts the Service or other people at risk, or if the law requires it. Unless there is danger or the law forbids it, we first tell you why, give you at least 7 days to put it right, and give you time to download your data.</p>
<p>A person decides each step and writes the reason: a warning, then a limited account (nothing can be sent to customers and your public pages are closed), then a suspended one (read-only). You see the step and the reason under Licence and by email, and you can appeal there. We do not use a hidden score, and we do not read your Content to decide.</p>
<p>If we decide to close LARIS, we tell you at least 30 days before, so you can take your data with you, and pay back what section 7 says.</p>
<p>Sections that must continue to make sense, such as those on refunds, ownership, liability and law, stay in force after the end.</p>"""),
        ("What we do not promise", """<p>We provide the Service with reasonable care and skill. Beyond that, and as far as the law allows, it is provided "as is" and "as available": we do not promise that it is never interrupted or free of errors, that it fits a particular purpose, or that AI output is correct.</p>"""),
        ("Limit of liability", """<p>As far as the law allows, neither you nor we are liable to the other for indirect loss, or for lost profit, revenue or goodwill. We are not liable for loss of data that a copy of your own would have prevented.</p>
<p>As far as the law allows, our total liability for all claims about the Service in any 12 months is limited to the fees you paid us in the 12 months before the claim arose, or RM100 if that is more.</p>
<p>These limits do not apply to refunds under section 7, to fraud, to death or personal injury caused by negligence, or to anything else that the law does not let us limit. Neither side is liable for failing to do something because of an event outside its reasonable control, such as a flood, a power or network failure or an act of government.</p>"""),
        ("Claims by other people", """<p>If someone claims against us because your Content broke the law or their rights, or because you used the Service against these terms, you will pay our reasonable loss and costs from that claim, except the part we caused. We tell you about the claim promptly and do not settle it without asking you first.</p>"""),
        ("Your rights as a consumer", """<p>If you are a consumer under the Consumer Protection Act 1999, you keep every right that Act gives you. Nothing in these terms excludes or limits those rights, and sections 18 to 20 apply to you only as far as the Act allows. You may also bring a claim to the Tribunal for Consumer Claims.</p>"""),
        ("Changes to these terms", """<p>We may update these terms. We tell you about an important change in LARIS or by email at least 30 days before it starts, unless the law needs it sooner. A change never applies to the past and does not make the refund rules worse for something you have already paid for. If you do not agree, you may cancel before the change starts; if you go on using the Service after that, the new terms apply.</p>"""),
        ("Law and disputes", """<p>The laws of Malaysia apply. Please write to us first: we reply within 7 days and try to settle it with you. If that fails, the courts of Malaysia decide. Either side may ask a court for urgent help at any time.</p>"""),
        ("General", """<p>If one part of these terms cannot be enforced, the rest stays in force. Not using a right at once does not give it up. You may not hand these terms over to someone else without our consent. We may hand them over to a business that takes over the Service, if it keeps to them; we tell you before. These terms, the prices and limits shown when you paid, and the privacy policy are the whole agreement about the Service.</p>
<p>These terms are published in English and in <a href="/terms?lang=ms">Bahasa Malaysia</a> and are meant to say the same. If you find a difference, tell us; until it is corrected, the version that is better for you applies.</p>"""),
        ("Contact", f"""<p>LARIS is operated by {_who()}. Questions about these terms: {_mail()}.</p>{_details()}"""),
    ]
    return shell("LARIS terms of service", _page("LARIS terms of service", """<p>Please read these terms before you use LARIS. The main points:</p>
<ul><li>Your records are yours. We have no permission to read them and do not train AI with them.</li><li>Nothing is taken from your bank automatically. You approve every payment.</li>
<li>Your first plan payment, and photo reads you bought and did not use, can be paid back within 7 days. See <a href="#refunds">Refunds</a>.</li><li>AI can be wrong. Check documents before you send them.</li></ul>""", S, "/terms"), path="/terms")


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
<li><b>Data bayaran:</b> status dan jumlah bayaran daripada Billplz, serta nama, e-mel dan nombor telefon pada bil. Log masuk bank dan nombor kad tidak sampai kepada kami. Jika pemilik memohon bayaran balik bil LARIS: akaun bank untuk dibayar, dipadam selepas dibayar.</li></ul>
<p>Kami tidak meminta data peribadi sensitif dan meminta perniagaan tidak merekodkannya kecuali dibenarkan undang-undang dengan persetujuan jelas anda.</p>"""),
        ("Tujuan, asas dan pilihan anda", """<p>Data diproses untuk menjawab pertanyaan, menyediakan dan menyusuli sebut harga, mengesahkan dan menghantar kerja, mengeluarkan invois, menyimpan akaun, memenuhi kewajipan undang-undang, membaca mesej dengan kecerdasan buatan (AI), serta menjalankan, melindungi dan membaiki LARIS.</p>
<p>Memberi data adalah <b>sukarela</b>. Jika anda tidak memberikan data yang diperlukan (contohnya cara menghubungi anda dan apa yang hendak disebut harga), perniagaan tidak dapat memberi sebut harga atau menghantar kepada anda. Anda boleh menarik balik persetujuan atau mengehadkan pemprosesan (lihat bahagian hak anda). Kami tidak menjual data atau menggunakannya untuk pengiklanan. AI menyediakan draf; orang di perniagaan itu meluluskannya.</p>"""),
        ("Kepada siapa data didedahkan", """<ul><li>Meta (WhatsApp) dan Telegram: menerima dan menghantar mesej.</li>
<li>ILMU (Malaysia): menukar nota suara kepada teks, membaca mesej, gambar produk dan senarai harga, dan menyediakan draf balasan.</li>
<li>Penyedia AI yang dipilih perniagaan untuk pembantu terbina dalam (e-mel, telefon dan nombor pengenalan disembunyikan).</li>
<li>Mailtrap (Amerika Syarikat): menghantar e-mel. Billplz (Malaysia): bayaran dalam talian untuk pelan LARIS dan deposit perniagaan yang menyambung akaunnya sendiri. Stripe: pautan bayaran yang dibuat sebelum kami beralih ke Billplz. Cloudflare: capaian rangkaian selamat, dan untuk larisniaga.com juga salinan kedua sandaran, yang disulitkan sebelum meninggalkan pelayan kami; Cloudflare tidak memegang kuncinya.</li>
<li>Pelayan yang menjalankan perkhidmatan ini (bagi larisniaga.com, pelayan kami di Malaysia).</li>
<li>Pihak berkuasa atau mahkamah apabila dikehendaki undang-undang.</li></ul>"""),
        ("Pemindahan ke luar Malaysia", """<p>Sesetengah penyedia memproses data di luar Malaysia, termasuk Singapura, Amerika Syarikat dan Eropah. Di bawah seksyen 129 APDP, data boleh dipindahkan dengan persetujuan anda, apabila perlu untuk melaksanakan kontrak atau permintaan anda, atau apabila tempat atau penerima memberi perlindungan yang setara.</p>"""),
        ("Berapa lama data disimpan", """<ul><li>Teks mesej dan transkrip: dikosongkan selepas 180 hari. Rakaman suara tidak disimpan.</li>
<li>Balasan pembekal serta nama dan nombor temu janji lepas: 180 hari. Gambar katalog: 90 hari. Pendaftaran tidak disahkan: 7 hari.</li>
<li>Alamat e-mel yang ditinggalkan di halaman muat turun untuk berita versi Mac: sehingga kami menghantar satu e-mel itu atau anda membuangnya; 7 hari jika tidak disahkan. Tidak digunakan untuk tujuan lain.</li>
<li>Laporan masalah yang anda hantar kepada kami, bersama fail, dan alamat e-mel atau nombor sembang Telegram jika anda menulis dari situ atau mengikuti laporan di situ: 12 bulan selepas laporan ditutup. Anda boleh memadamnya sendiri pada bila-bila masa melalui pautannya.</li>
<li>Bot Telegram yang dicipta oleh bot LARIS untuk pelayan anda sendiri (LARIS Enterprise): nombor sembang Telegram anda, nama bot, nama perniagaan dan nombor lesen, sehingga pelayan itu memberitahu kami bahawa bot tidak lagi digunakan. Selepas itu hanya nombor bot dan lesen yang kekal. Mesej pelanggan pergi terus ke pelayan itu, bukan kepada kami.</li>
<li>Rekod perniagaan (sebut harga, invois, bayaran): selagi diperlukan untuk akaun dan cukai, lazimnya tujuh tahun.</li>
<li>Kedudukan akaun LARIS sesebuah perniagaan (amaran atau had daripada pasukan kami, sebabnya dan tarikhnya): selagi akaun itu wujud. Ditetapkan oleh manusia, tidak pernah dikira oleh komputer.</li>
<li>Apa yang anda tulis dalam Forum (boleh dibaca semua orang, di bawah nama yang anda pilih): sehingga anda memadamnya di situ. Apabila akaun anda dipadam, nama pilihan dan laporan anda turut dipadam; topik dan jawapan anda kekal tanpa nama.</li>
<li>Data akaun: selagi akaun aktif. Sandaran harian dipadam selepas 90 hari.</li></ul>"""),
        ("Hak anda", f"""<p>Anda boleh <b>mengakses</b> dan <b>membetulkan</b> data anda, <b>menarik balik persetujuan</b>, menghalang pemprosesan yang mungkin menyebabkan kerosakan atau kesusahan, <b>menolak pemasaran langsung</b>, meminta data dipindahkan (jika boleh dari segi teknikal), dan meminta data dipadam.</p>
<p>Buat permintaan kepada perniagaan yang anda berurusan, atau kepada {_mail()}. Permintaan akses dan pembetulan dijawab dalam 21 hari (boleh dilanjutkan 14 hari dengan sebab). Lihat <a href="/data-deletion?lang=ms">cara memadam data anda</a>. Anda juga boleh mengadu kepada Pesuruhjaya Perlindungan Data Peribadi di <a href="https://www.pdp.gov.my">www.pdp.gov.my</a>.</p>"""),
        ("Keselamatan dan pelanggaran data", """<p>Sambungan disulitkan (HTTPS), data setiap perniagaan diasingkan dalam pangkalan data, capaian dihadkan mengikut peranan dan kata laluan dicincang. Pasukan LARIS tiada kebenaran untuk membaca sebut harga, pesanan, pelanggan, mesej dan fail sesebuah perniagaan, kecuali pemilik memintanya secara bertulis atau undang-undang menghendakinya. Beberapa orang yang memegang akses pelayan secara teknikal boleh membuka pangkalan data; berbuat demikian tanpa kebenaran itu adalah dilarang. Tiada sistem yang selamat sepenuhnya. Jika berlaku pelanggaran data, kami memaklumkan perniagaan berkenaan tanpa lengah. Bagi data yang kami kawal, jika pelanggaran menyebabkan atau mungkin menyebabkan kemudaratan ketara, atau berskala besar, kami memberitahu Pesuruhjaya dalam 72 jam, dan orang yang terjejas dalam 7 hari selepas itu jika kemudaratan ketara mungkin berlaku.</p>"""),
        ("Kuki, pegawai perhubungan dan perubahan", f"""<p>LARIS menyimpan token sesi, pilihan bahasa dan paparan dalam pelayar anda. Apabila anda log masuk, satu kuki boleh memberitahu perniagaan anda peranti yang mana ini, supaya pemiliknya boleh membenarkan hanya peranti yang diluluskan. Tiada kuki pengiklanan atau penjejak pihak ketiga. Jika anda memilih untuk log masuk dengan Google atau menyambung WhatsApp, tetingkap Google atau Meta dibuka dan syarikat itu mungkin menetapkan kukinya sendiri di situ. Laman web kedai yang dimuat naik oleh perniagaan tidak boleh menetapkan kuki.</p>
<p>LARIS kini di bawah had yang mewajibkan Pegawai Perlindungan Data. Soalan privasi boleh dihantar kepada {_mail()}.</p>
<p>Kami mengemas kini notis ini apabila amalan atau undang-undang berubah. Versi <a href="/privacy">Bahasa Inggeris</a> mempunyai kedudukan yang sama.</p>"""),
    ]
    return _ms_page("Notis privasi LARIS", "<p>Notis ini menerangkan data peribadi yang dikendalikan LARIS, sebabnya, siapa yang melihatnya, tempoh simpanan dan hak anda di bawah APDP 2010.</p>", S, "/privacy")


def _terms_ms(host: str) -> str:
    S = [
        ("Terma ini untuk siapa", f"""<p>Terma ini ialah perjanjian antara anda dengan {_who()}, pengendali LARIS ("kami"), bagi perkhidmatan di <b>{escape(host)}</b> serta aplikasi dan halaman yang bersambung dengannya ("Perkhidmatan"). Ia terpakai kepada pemilik dan staf perniagaan yang menggunakan LARIS ("Pengguna Perniagaan") dan kepada orang yang menggunakan pautan, borang atau sembang LARIS sesebuah perniagaan ("Pelanggan"). Seksyen 5 hingga 7 hanya untuk Pengguna Perniagaan.</p>
<p>Dengan membuka akaun, log masuk atau menggunakan Perkhidmatan, anda bersetuju dengan terma ini. Jika anda berbuat demikian bagi pihak sebuah perniagaan, anda mengesahkan bahawa anda boleh mengikatnya. Anda mesti berumur sekurang-kurangnya 18 tahun untuk membuka akaun. Jika anda tidak bersetuju, jangan gunakan Perkhidmatan.</p>"""),
        ("Perkhidmatan", """<p>LARIS membantu perniagaan mengurus pertanyaan, sebut harga, kerja, penghantaran, stok, invois dan bayaran, dan mempunyai pembantu AI yang membaca mesej dan menyediakan draf balasan. Apa yang anda terima bergantung pada pelan anda.</p>
<p>Kami boleh mengubah atau menambah baik ciri. Jika kami membuang sesuatu yang mungkin anda bergantung padanya, kami memaklumkan anda sekurang-kurangnya 30 hari lebih awal, kecuali undang-undang, keselamatan atau penyedia lain memaksa kami bertindak lebih cepat. Kami berusaha memastikan LARIS sentiasa tersedia tetapi tidak menjanjikan masa operasi tertentu: penyelenggaraan, kerosakan dan kejadian di luar kawalan kami boleh mengganggunya. Status semasa: <a href="/status">/status</a>.</p>"""),
        ("Peringkat percubaan", """<p>LARIS dalam peringkat percubaan. Ciri boleh berubah atau gagal. Kami membuat sandaran setiap hari, tetapi data masih boleh hilang, jadi simpan salinan anda sendiri bagi perkara penting. Selagi halaman bayaran menyatakan mod ujian, tiada wang sebenar diambil.</p>"""),
        ("Akaun dan keselamatan", """<ul><li>Beri maklumat yang tepat dan pastikan ia terkini.</li><li>Rahsiakan kata laluan, kod dan token akses, dan maklumkan kami segera jika anda rasa orang lain telah menggunakannya.</li>
<li>Pemilik menentukan siapa dalam perniagaan mempunyai akses dan apa peranannya, dan membuang akses apabila seseorang berhenti. Anda bertanggungjawab atas apa yang dilakukan melalui akaun anda, kecuali jika kesilapan itu daripada kami.</li><li>Kami boleh meminta cara log masuk yang lebih kukuh, seperti pengesahan dua langkah.</li></ul>"""),
        ("Pelan, bil dan bayaran", """<p><b>Harga.</b> Pelan, harga dan had ada di <a href="/#/pricing">halaman harga</a>, dalam ringgit Malaysia. Anda melihat jumlah penuh sebelum membayar, dan boleh menukar pilihan atau keluar pada bila-bila masa sehingga anda membayar. Kami mengesahkan setiap bayaran melalui e-mel. Buat masa ini tiada SST ditambah; jika cukai perlu dibayar, jumlah itu menunjukkannya sebelum anda membayar.</p>
<p><b>Tiada apa ditolak secara automatik.</b> Pelan dibayar untuk sebulan atau setahun setiap kali. Kami menghantar bil melalui e-mel 7 hari sebelum pelan bulanan tamat dan 14 hari sebelum pelan tahunan tamat, dan anda meluluskan setiap bayaran sendiri.</p>
<p><b>Jika bil tidak dibayar.</b> Semuanya terus berfungsi selama 7 hari selepas tempoh berbayar tamat. Selepas itu akaun menjadi baca sahaja sehingga bil dibayar: anda boleh membuka dan memuat turun rekod tetapi tidak boleh menambah yang baharu. Kami tidak memadam rekod anda kerana bil belum dibayar. Jika kami perlu menutup akaun yang lama tidak dibayar, kami memaklumkan anda sekurang-kurangnya 30 hari lebih awal.</p>
<p><b>Menukar atau membatalkan.</b> Pelan yang lebih besar bermula serta-merta dan anda membayar beza bagi hari yang tinggal. Pelan yang lebih kecil bermula dengan bil seterusnya. Anda boleh membatalkan pada bila-bila masa di bawah Lesen; pelan itu berfungsi sehingga tempoh berbayar tamat, dan tiada bil lagi dibuat.</p>
<p><b>Perubahan harga.</b> Kami memaklumkan anda sekurang-kurangnya 30 hari sebelum harga baharu terpakai. Ia tidak mengubah tempoh yang telah anda bayar.</p>
<p>Bayaran dikendalikan oleh Billplz di bawah termanya sendiri. Pelan Percuma tiada bayaran.</p>"""),
        ("Mesej AI, bacaan foto dan nota suara", """<p>Setiap pelan termasuk sejumlah mesej AI, bacaan foto dan minit nota suara sebulan. Sebulan di sini ialah bulan kalendar mengikut waktu Malaysia. Apabila jumlah itu habis, ciri itu menunggu sehingga 1 hari bulan, pelan yang lebih besar atau, untuk foto, bacaan tambahan.</p>
<p><b>Alat AI anda sendiri.</b> Apabila anda menyambungkan alat AI anda sendiri, seperti Claude atau ChatGPT, carian alat itu dalam LARIS mempunyai jumlah bulanan tersendiri, seperti di halaman Harga. Ia tidak menggunakan mesej AI anda. Kos alat AI itu adalah antara anda dengan penyedianya.</p>
<ul><li><b>Urutan penggunaan.</b> Bacaan foto diambil dahulu daripada jumlah bulanan pelan, kemudian daripada bacaan yang anda simpan, dan akhir sekali daripada bacaan yang anda beli.</li>
<li><b>Bacaan disimpan.</b> Bacaan foto bulanan yang tidak digunakan disimpan, sehingga separuh jumlah bulanan. Jika anda bertukar ke pelan yang lebih kecil, hanya separuh jumlah pelan itu dikekalkan. Mesej AI tidak disimpan.</li>
<li><b>Bacaan dibeli.</b> Ia dibeli sekali, pada harga yang ditunjukkan, dan tidak tamat tempoh selagi perniagaan anda mempunyai akaun LARIS.</li>
<li><b>Nota suara.</b> Minit ialah panjang nota suara yang dihantar pelanggan, dijumlahkan mengikut saat. Nota suara melebihi 5 minit tidak dibaca. Minit tidak disimpan.</li>
<li>Satu foto yang dihantar untuk dibaca dikira satu bacaan. Bacaan tiada nilai tunai, dan tidak boleh dijual atau dipindahkan kepada perniagaan lain.</li></ul>"""),
        ("Bayaran balik", """<p id="refunds">Semua tempoh dikira dari saat bayaran disahkan, mengikut jam pelayan kami.</p>
<table><tr><th>Apa yang berlaku</th><th>Apa yang anda dapat balik</th></tr>
<tr><td>Anda dicaj dua kali, atau dengan jumlah yang salah</td><td>Semua yang tidak sepatutnya anda bayar, pada bila-bila masa ia ditemui</td></tr>
<tr><td>Bayaran pertama anda untuk pelan, dan anda memohon dalam 7 hari</td><td>Semuanya. Pelan tamat serta-merta. Ini sekali bagi setiap perniagaan.</td></tr>
<tr><td>Anda membatalkan pelan bulanan selepas itu</td><td>Tiada. Pelan berfungsi sehingga bulan berbayar tamat.</td></tr>
<tr><td>Anda membatalkan pelan tahunan selepas itu</td><td>Harga setahun, ditolak harga bulanan bagi setiap bulan yang telah bermula. Pelan tamat apabila bulan semasa tamat.</td></tr>
<tr><td>Bacaan foto dibeli, belum digunakan langsung, dan anda memohon dalam 7 hari</td><td>Semuanya. Bacaan itu diambil balik serta-merta.</td></tr>
<tr><td>Bacaan foto dibeli selepas 7 hari, atau apabila sebahagiannya telah digunakan</td><td>Tiada. Bakinya kekal untuk anda gunakan.</td></tr>
<tr><td>Mesej AI, minit nota suara dan bacaan foto bulanan atau disimpan yang tidak anda gunakan</td><td>Tiada. Ia sebahagian daripada pelan dan tiada nilai tunai.</td></tr>
<tr><td>Kami menutup LARIS, atau menamatkan akaun anda walaupun anda mematuhi terma ini</td><td>Bahagian tempoh berbayar yang belum digunakan, dan bacaan foto dibeli yang belum digunakan</td></tr></table>
<p><b>Contoh bagi pelan tahunan.</b> Harga setahun ialah sepuluh bulan. Anda membayar RM390 untuk setahun Lite, dengan harga sebulan RM39, dan anda membatalkan pada bulan ketiga. Tiga bulan telah bermula: 3 x RM39 = RM117. Anda mendapat balik RM390 - RM117 = RM273. Mulai bulan kesepuluh tiada lagi baki untuk dibayar balik.</p>
<p><b>Cara memohon.</b> Pemilik membuka Lesen, kemudian Bil, dan menekan Dapatkan bayaran balik, atau menulis kepada kami. Kami membayar melalui pindahan bank dalam 14 hari, ke akaun atas nama perniagaan atau pemiliknya. Kami menggunakan butiran bank hanya untuk tujuan ini dan memadamnya selepas dibayar.</p>
<p>Peraturan ini tidak menghapuskan apa-apa hak mendapat bayaran balik yang diberikan undang-undang kepada anda.</p>"""),
        ("Kandungan dan data anda", """<p>Rekod yang anda masukkan ke dalam LARIS ("Kandungan") adalah milik anda. Anda membenarkan kami menyimpan, menyalin, memproses, menghantar dan memaparkan Kandungan hanya setakat yang perlu untuk menjalankan dan melindungi Perkhidmatan, dan seperti dinyatakan dalam notis privasi. Anda mengesahkan bahawa anda berhak memasukkannya, termasuk data peribadi pelanggan dan pembekal anda, dan berhak menghantar mesej kepada mereka. Anda akan mematuhi Akta Perlindungan Data Peribadi 2010, memberi notis privasi anda sendiri, menghormati orang yang menolak pemasaran, dan mematuhi undang-undang lain yang terpakai kepada anda.</p>
<p><b>Kami tiada kebenaran untuk membaca kandungan anda.</b> Perisian memprosesnya secara automatik untuk memberikan Perkhidmatan. Tiada sesiapa dalam pasukan LARIS boleh membukanya kecuali anda memintanya secara bertulis, contohnya untuk menyelesaikan masalah, atau undang-undang menghendakinya. Ketika itu kami melihat hanya apa yang perlu.</p>
<p><b>Kami tidak melatih AI dengan Kandungan anda</b>, dan tidak menjualnya.</p>
<p><b>Membawa data anda.</b> Anda boleh memuat turun dokumen dan laporan pada bila-bila masa, termasuk semasa akaun baca sahaja, dan meminta salinan penuh daripada kami tanpa bayaran.</p>"""),
        ("Pemprosesan data peribadi bagi pihak anda", """<p>Bagi data peribadi pelanggan, pembekal dan orang lain yang anda masukkan ke dalam LARIS, anda ialah pengawal data ("pengguna data" dalam versi lama Akta) dan kami pemproses data anda. Kami akan:</p>
<ul><li>memprosesnya hanya untuk memberikan Perkhidmatan dan mengikut arahan anda;</li><li>melindunginya dengan langkah yang diterangkan dalam <a href="/privacy?lang=ms">notis privasi</a> dan merahsiakannya;</li>
<li>menggunakan penyedia yang disenaraikan di sana, yang anda persetujui, mengenakan kewajipan yang setara jika terma mereka membenarkan, dan mengumumkan penyedia baharu sebelum menggunakannya. Jika anda membantah, anda boleh menutup akaun;</li>
<li>memaklumkan anda tanpa berlengah, dan selewat-lewatnya dalam 48 jam selepas disahkan, tentang pelanggaran data peribadi yang melibatkan data anda, dengan apa yang kami ketahui;</li>
<li>membantu anda menjawab permintaan orang yang berkenaan;</li><li>memadam atau memulangkan data apabila akaun anda ditutup, kecuali yang dikehendaki undang-undang untuk disimpan dan salinan sandaran sehingga luput.</li></ul>"""),
        ("Penggunaan yang dibenarkan", """<p>Jangan:</p><ul><li>menggunakan Perkhidmatan untuk perkara yang menyalahi undang-undang, menipu, memfitnah atau kesat;</li><li>menghantar spam, atau mesej kepada orang yang tidak bersetuju dihubungi;</li>
<li>memuat naik perisian hasad, atau kandungan yang melanggar hak orang lain;</li><li>cuba mencapai data perniagaan lain, membebankan Perkhidmatan, mengelak hadnya, atau menguji keselamatannya tanpa kebenaran bertulis kami;</li>
<li>menjual semula, memberi sublesen atau mengikis Perkhidmatan, atau menyalinnya untuk membina produk pesaing;</li><li>menggunakannya untuk data yang dilarang undang-undang untuk anda proses.</li></ul>
<p>Kami boleh menyekat kandungan atau akses yang melanggar peraturan ini, seperti dinyatakan dalam seksyen 17.</p>"""),
        ("Ciri AI dan tanggungjawab anda atas hasilnya", """<p>Cadangan AI, bacaan foto, dokumen dan nota suara, serta draf balasan boleh salah atau tidak lengkap. AI tidak menetapkan harga: harga datang daripada peraturan perniagaan itu sendiri. Seseorang dalam perniagaan mesti menyemak dan meluluskan sebut harga, invois dan dokumen lain sebelum ia dihantar atau dijadikan pegangan.</p>
<p>Anda bertanggungjawab atas apa yang anda hantar kepada pelanggan, dan untuk mendapatkan orang yang berkelayakan menyemak hasil berkaitan cukai, undang-undang dan perakaunan. LARIS tidak memberi nasihat undang-undang, cukai atau perakaunan. E-invois dan penyerahan cukai yang dibuat dengan LARIS kekal tanggungjawab perniagaan.</p>"""),
        ("Perkhidmatan pihak ketiga", """<p>LARIS berfungsi dengan perkhidmatan seperti WhatsApp, Telegram, Billplz, e-mel dan penyedia AI. Terma mereka sendiri juga terpakai kepada penggunaan anda, contohnya peraturan WhatsApp tentang templat mesej dan persetujuan. Kami tidak bertanggungjawab atas keputusan atau gangguan penyedia itu, seperti nombor WhatsApp yang digantung.</p>
<p>Wang yang dibayar pelanggan kepada anda masuk ke akaun anda sendiri di bank atau penyedia pembayaran anda. Ia tidak melalui LARIS.</p>"""),
        ("LARIS Enterprise dan LARIS Desktop", """<p>LARIS Enterprise berjalan di pelayan yang anda kawal. Anda menjaga pelayan itu, keselamatannya dan sandarannya. <a href="/terms/enterprise?lang=ms">Perjanjian lesen LARIS Enterprise</a> terpakai kepada program itu, dan <a href="/terms/desktop?lang=ms">perjanjian lesen LARIS Desktop</a> kepada aplikasi komputer. Jika salah satunya, atau perjanjian yang ditandatangani dengan kami, menyatakan sesuatu yang berbeza daripada terma ini, ia terpakai.</p>"""),
        ("Harta intelek", """<p>Kami dan pemberi lesen kami memiliki Perkhidmatan, perisian, reka bentuk dan namanya. Selagi anda boleh menggunakan Perkhidmatan, anda mempunyai hak terhad, tidak eksklusif dan tidak boleh dipindah milik untuk menggunakannya bagi perniagaan anda sendiri. Bahagian yang kami terbitkan di bawah lesen sumber terbuka mengikut lesen itu. Kami boleh menggunakan cadangan yang anda hantar tanpa bayaran; itu tidak sekali-kali termasuk Kandungan anda.</p>"""),
        ("Privasi", """<p>Cara kami mengendalikan data peribadi ada dalam <a href="/privacy?lang=ms">notis privasi</a>. Untuk memadam data, lihat <a href="/data-deletion?lang=ms">cara memadam data anda</a>.</p>"""),
        ("Berhenti menggunakan LARIS", """<p>Anda boleh berhenti pada bila-bila masa. Pemilik boleh memadam perniagaan dalam LARIS di bawah Akaun, atau meminta melalui e-mel. Ia memerlukan kata laluan dan kod kedua dan berlaku 7 hari kemudian; sebelum itu anda boleh membatalkannya. Ia membuang data, kecuali salinan sandaran sehingga luput dan apa yang dikehendaki undang-undang untuk disimpan. Bacaan foto yang disimpan dan dibeli tamat bersama akaun, jadi mohon apa-apa bayaran balik dahulu.</p>"""),
        ("Apabila kami menggantung atau menamatkan akses", """<p>Kami boleh menggantung atau menamatkan akses anda jika anda melanggar terma ini dengan serius, jika penggunaan anda membahayakan Perkhidmatan atau orang lain, atau jika undang-undang menghendakinya. Melainkan ada bahaya atau undang-undang melarangnya, kami memberitahu sebabnya dahulu, memberi anda sekurang-kurangnya 7 hari untuk membetulkannya, dan memberi masa untuk memuat turun data anda.</p>
<p>Seorang manusia membuat keputusan bagi setiap langkah dan menulis sebabnya: amaran, kemudian akaun yang dihadkan (tiada apa boleh dihantar kepada pelanggan dan halaman awam anda ditutup), kemudian akaun yang digantung (baca sahaja). Anda melihat langkah itu dan sebabnya di Lesen dan melalui e-mel, dan anda boleh merayu di situ. Kami tidak menggunakan skor tersembunyi, dan kami tidak membaca kandungan anda untuk membuat keputusan.</p>
<p>Jika kami memutuskan untuk menutup LARIS, kami memaklumkan anda sekurang-kurangnya 30 hari lebih awal supaya anda boleh membawa data anda, dan membayar balik seperti dalam seksyen 7.</p>
<p>Seksyen yang perlu diteruskan, seperti tentang bayaran balik, pemilikan, liabiliti dan undang-undang, kekal berkuat kuasa selepas penamatan.</p>"""),
        ("Apa yang tidak kami janjikan", """<p>Kami memberikan Perkhidmatan dengan jagaan dan kemahiran yang munasabah. Selain itu, dan setakat yang dibenarkan undang-undang, ia disediakan "seadanya" dan "apabila tersedia": kami tidak menjanjikan bahawa ia tidak pernah terganggu atau bebas ralat, bahawa ia sesuai untuk tujuan tertentu, atau bahawa hasil AI adalah betul.</p>"""),
        ("Had liabiliti", """<p>Setakat yang dibenarkan undang-undang, anda dan kami tidak bertanggungjawab antara satu sama lain atas kerugian tidak langsung, atau kehilangan keuntungan, hasil atau nama baik. Kami tidak bertanggungjawab atas kehilangan data yang dapat dielakkan dengan salinan anda sendiri.</p>
<p>Setakat yang dibenarkan undang-undang, jumlah liabiliti kami bagi semua tuntutan tentang Perkhidmatan dalam mana-mana 12 bulan terhad kepada bayaran yang anda buat kepada kami dalam 12 bulan sebelum tuntutan itu timbul, atau RM100 jika itu lebih tinggi.</p>
<p>Had ini tidak terpakai kepada bayaran balik di bawah seksyen 7, penipuan, kematian atau kecederaan akibat kecuaian, atau apa-apa lagi yang tidak dibenarkan undang-undang untuk dihadkan. Mana-mana pihak tidak bertanggungjawab kerana gagal melakukan sesuatu akibat kejadian di luar kawalan munasabahnya, seperti banjir, kegagalan elektrik atau rangkaian, atau tindakan kerajaan.</p>"""),
        ("Tuntutan oleh orang lain", """<p>Jika seseorang membuat tuntutan terhadap kami kerana Kandungan anda melanggar undang-undang atau hak mereka, atau kerana anda menggunakan Perkhidmatan bertentangan dengan terma ini, anda akan membayar kerugian dan kos munasabah kami daripada tuntutan itu, kecuali bahagian yang kami sebabkan. Kami memaklumkan anda tentang tuntutan itu dengan segera dan tidak menyelesaikannya tanpa bertanya kepada anda dahulu.</p>"""),
        ("Hak anda sebagai pengguna", """<p>Jika anda seorang pengguna di bawah Akta Pelindungan Pengguna 1999, anda mengekalkan semua hak yang diberikan Akta itu. Tiada apa-apa dalam terma ini mengecualikan atau mengehadkan hak tersebut, dan seksyen 18 hingga 20 terpakai kepada anda hanya setakat yang dibenarkan Akta itu. Anda juga boleh membawa tuntutan ke Tribunal Tuntutan Pengguna.</p>"""),
        ("Perubahan terma ini", """<p>Kami boleh mengemas kini terma ini. Kami memaklumkan anda tentang perubahan penting dalam LARIS atau melalui e-mel sekurang-kurangnya 30 hari sebelum ia bermula, kecuali undang-undang memerlukannya lebih awal. Perubahan tidak terpakai kepada perkara yang telah lalu dan tidak menjadikan peraturan bayaran balik lebih buruk bagi sesuatu yang telah anda bayar. Jika anda tidak bersetuju, anda boleh membatalkan sebelum perubahan bermula; jika anda terus menggunakan Perkhidmatan selepas itu, terma baharu terpakai.</p>"""),
        ("Undang-undang dan pertikaian", """<p>Undang-undang Malaysia terpakai. Sila tulis kepada kami dahulu: kami membalas dalam 7 hari dan cuba menyelesaikannya dengan anda. Jika gagal, mahkamah Malaysia memutuskannya. Mana-mana pihak boleh memohon bantuan segera daripada mahkamah pada bila-bila masa.</p>"""),
        ("Am", """<p>Jika satu bahagian terma ini tidak boleh dikuatkuasakan, yang lain kekal berkuat kuasa. Tidak menggunakan sesuatu hak dengan segera tidak bermakna melepaskannya. Anda tidak boleh menyerahkan terma ini kepada orang lain tanpa persetujuan kami. Kami boleh menyerahkannya kepada perniagaan yang mengambil alih Perkhidmatan, jika ia mematuhinya; kami memaklumkan anda sebelum itu. Terma ini, harga dan had yang ditunjukkan semasa anda membayar, dan notis privasi ialah keseluruhan perjanjian tentang Perkhidmatan.</p>
<p>Terma ini diterbitkan dalam Bahasa Malaysia dan <a href="/terms">Bahasa Inggeris</a> dan bertujuan menyatakan perkara yang sama. Jika anda menemui perbezaan, beritahu kami; sehingga ia dibetulkan, versi yang lebih baik untuk anda terpakai.</p>"""),
        ("Hubungi kami", f"""<p>LARIS dikendalikan oleh {_who()}. Soalan tentang terma ini: {_mail()}.</p>{_details("ms")}"""),
    ]
    return _ms_page("Terma perkhidmatan LARIS", """<p>Sila baca terma ini sebelum menggunakan LARIS. Perkara utama:</p>
<ul><li>Rekod anda milik anda. Kami tiada kebenaran untuk membacanya dan tidak melatih AI dengannya.</li><li>Tiada apa ditolak dari bank anda secara automatik. Anda meluluskan setiap bayaran.</li>
<li>Bayaran pertama anda untuk pelan, dan bacaan foto yang dibeli tetapi belum digunakan, boleh dibayar balik dalam 7 hari. Lihat <a href="#refunds">Bayaran balik</a>.</li><li>AI boleh salah. Semak dokumen sebelum menghantarnya.</li></ul>""", S, "/terms")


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
