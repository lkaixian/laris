# LARIS User Manual

For owners and staff. Matches the app on master at build log row 174. A live, editable copy of this manual is kept as a Claude doc ("LARIS User Manual"); this file is its snapshot in the repository.

- **Who it is for:** owners and staff of a made-to-order shop (signage, printing, 3D printing) using LARIS to quote and track work.
- **Roles:** the **Owner** can do everything. **Staff** see what their role allows; a button you lack permission for says which permission is missing. Owners create custom roles under **Roles**. **Owner powers** (approving quotes, invoices, voiding, supplier prices, erasing a customer) can be switched on there one by one; the team, the roles and the settings always stay with the owner.
- **Demo data:** the public demo uses synthetic data only. The demo login is in the README.

## Chapter 1: System navigation

Everything is reached from the left sidebar or the search bar at the top; the user menu holds help, the tour, language and sign out.

### 1.1 Sign in

1. Open the LARIS web address in your browser.
2. Type your email and password, then select **Sign in**.
3. Forgot your password? Select **Forgot password?** on the sign-in screen and follow the emailed link.
4. To use another email, open **Account**, then **Your email**. Type the new address and your password, and enter the code we send to the new address. If you own the business, its licence moves with you.

> **Note:** before LARIS changes your password or email, the business name, address or bank details, or how customers pay you, it opens **Confirm it's you**. Approve it in the LARIS app on your phone, or enter a code from your authenticator app or your email. It then counts for 10 minutes.

### 1.2 Find your way with the sidebar

| Group | Pages |
| --- | --- |
| Work | Home, Tracker, Schedule, Jobs, Follow-ups |
| Suppliers | Contacts, Ask suppliers, Catalog photos, Cost changes |
| Audit Log | Audit log |
| Admin | Team, Roles, Settings, Privacy and data, API access, AI settings, System status, Licence |

1. Select a page name in the sidebar to open it.
2. Select the small **?** beside a page name, or **How to** beside a page title, for a step-by-step guide (see 1.3).
3. On a phone, open the menu button at the top left to show the sidebar.
4. **Ask Laris** is the round button at the bottom right of every page (Chapter 4); it has no sidebar entry.

### 1.3 Follow a step-by-step guide

1. Select **?** in the sidebar or **How to** on Home, Jobs, Follow-ups, Schedule, Catalog photos or Audit log.
2. The page is blurred and dimmed except the part the step is about, which has a green ring and the step number.
3. Read the step, then select **Next** (or **Back**). The dots at the top show where you are; select one to jump to that step.
4. Select **Done** on the last step, **Close**, or press **Esc**. Going to another page also closes the guide.

> **Pro-Tip:** the area you are shown stays usable during the guide, so you can try it as you read.

### 1.4 Jump anywhere with the command palette

1. Press **Ctrl+K** (Cmd+K on a Mac) or **/**, or select the search field at the top.
2. Type a few letters of a page, an action, a quote number or a customer name.
3. Use the **Up** and **Down** arrow keys to pick a result, then press **Enter**. **Esc** closes it.

> **Pro-Tip:** the palette understands English and Bahasa Melayu: "sebut harga" finds the same pages as "quote".

### 1.5 Home at a glance

**Home** opens with a greeting, today's date and how many things need your attention, then two buttons: **Activity log** and **Upload quote**. Below that, from top to bottom:

| Part | What it shows |
| --- | --- |
| Recent quotes | A bar chart of your latest documents and what each is worth. Choose **3 quotes**, **6 quotes** or **8 quotes**; select a bar to open that document |
| Contacts | A ring with your customers, suppliers and contractors and the total |
| Number tiles | Waiting for review, Open quotes, Jobs overdue, Jobs to do, In progress, Jobs done, Follow-ups, Time to first quote (median of the last 30 days) and Customer replies. Select a tile to open the list behind it |
| Quick actions | Review quotes, Answer enquiries, Open the jobs board, See customers, Send follow-ups, Ask LARIS |
| Jobs pipeline | Where every job stands, stage by stage |
| Needs you | Things waiting on a person, as a ring with the three biggest groups |
| Waiting for details | Customers LARIS asked for a size or another detail (for example colour or delivery date) who have not answered in the last three days. LARIS sends nothing more by itself; you may want to message them yourself |
| Recently active | The contacts you dealt with most recently |

**Edit layout**, at the top right, lets you move, resize and hide any card, or bring in more of them (work, suppliers, latest documents, overdue jobs and others). It is saved to your account, so you see the same Home on every computer. The owner can also set the starting layout for a role; when they do, everybody in that role sees it first and can change theirs again.

Under **Settings > Business**, the owner's brand colour colours the menu, the main buttons and the charts for the whole business, and the owner can choose the background and glass everybody starts with, one of them made from that colour. Anybody can still choose their own background under **Settings > General**, and go back to the business's look there.

### 1.6 Help, tour, language and theme

1. Select your avatar at the top right to open the user menu.
2. Choose **Help** for the 17 help articles, or **Take the tour** for a guided walk through the main screens.
3. Under **Language**, choose **English**, **Bahasa Melayu**, **中文** or **தமிழ்**. The page redraws in that language and the choice is remembered on this browser.
4. Select the moon or sun button in the header to switch between dark and light themes.
5. Select the palette button in the header to open **Background & glass**. Choose one of five backgrounds and one of seven glass tints (35 combinations); the picture on the page changes at once and the choice is remembered on this browser. The same two choices are under **Settings, General**. Light and dark themes both work with every combination.
6. Select **Sign out** when you finish on a shared computer.

> **Note:** Chinese and Tamil cover the menus, status labels and the Jobs, Follow-ups, Schedule, Audit log and Ask Laris screens. Other pages, server messages and Ask Laris answers stay in English; help, tour and palette are in English and Malay. The translations have not yet been reviewed by native speakers.

## Chapter 2: Managing jobs

A job is the work you owe a customer; the Jobs page shows every job as a card on a three-column board or a one-week agenda.

### 2.1 How a job is created from a quote

1. Open the quote from **Tracker**.
2. When the customer says yes, select **Record customer accepted** (the owner, or a role the owner allows to approve quotes).
3. Select **Create job from quote**. The quote moves to **Job created** and a card appears in **To do** on **Jobs**.
4. If you sent the customer an accept link, the job is created by itself when they type their name and accept.

> **Note:** the accept link is a simulated e-signature, labelled so in the app, not a legally binding signature.

### 2.2 Create a job by hand

For work that did not start as a quote, such as a repair or a site visit.

1. Open **Jobs** and select **New job** at the top right.
2. Type a **Title** (required, up to 200 characters).
3. Optionally choose a **Customer**, type an **Amount in RM**, pick a **Due date**, an **Assignee** and a **Priority**, and add **Notes**.
4. Select **Create job**. It appears in **To do** with a **Made by hand** badge.

> **Note:** the amount is what you type; the rules engine does not price it, and the job has no quote, PDF or accept link. Needs the **manage contacts** permission.

### 2.3 Read a job card

- the quote number (opens the quote) and the customer, or the title for a job made by hand
- a short summary and the total
- the due date in words: **Due in 3 days**, **Due today**, or **Overdue by 2 days** with an **Overdue** chip
- a coloured left edge and chip by due date (legend above the board):

| Colour | Name | When |
| --- | --- | --- |
| Green | On track | due in 4 days or more |
| Yellow | Due soon | due in 1 to 3 days |
| Orange | Due today | due today |
| Red | Overdue | past the due date |

Jobs that are done or have no due date have no colour.
- the priority and who it is assigned to
- buttons to move it, and **Edit**

### 2.4 Move a job through its stages

1. On the card, select **Move [job] to In progress** when work starts.
2. Select **Move [job] to Done** when it is delivered. A message confirms the move.

> **Pro-Tip:** moving needs **manage contacts**. Without it you can still see the board.

### 2.5 Set the due date, assignee, priority and notes

1. On the card, select **Edit**.
2. Set **Due date**, **Assignee** (staff can only pick themselves or Unassigned), **Priority** and **Notes** (up to 2,000 characters).
3. Select **Save [job]**. Only the fields you changed are sent.

### 2.6 Filter the board and plan the week

1. **Mine** shows jobs assigned to you; **Overdue** shows late jobs; **Status** shows one column.
2. Select the cross on a filter chip to remove it, or **Clear all**.
3. Select **Agenda** for a Monday-to-Sunday week (the time zone of your business). Use **Previous week**, **This week** and **Next week**.

## Chapter 3: Tracking follow-ups

When a customer has not answered a sent quote within the follow-up window (48 hours for made-to-order), the quote lands on **Follow-ups** with a ready message for you to send or skip.

### 3.1 See what is overdue on Track

1. Open **Track**. Choose a **Kind**: All, Quotes, Supplier documents, Asks or Catalog.
2. Select **Overdue** to show only late items; each carries an **Overdue** chip with its reason.
3. The **Time in stage** column shows each open item's age colour and days, for example "Late, 5 days".
4. Select **Board** to see customer quotes as columns.

| Reason shown | When it appears |
| --- | --- |
| expires soon | the quote's valid-until date is 3 days away or has passed |
| quote waiting for approval/sending | a draft or approved quote is more than 3 days old |
| no reply since sent | sent or opened, no decision after the follow-up window |

### 3.2 Read the age colours

| Colour | Band | Days waiting |
| --- | --- | --- |
| Green | Fresh | 0 to 1 |
| Yellow | Waiting | 2 to 3 |
| Orange | Late | 4 to 7 |
| Red | Stale | 8 or more |

1. The **Age colours** legend above the list shows the bands; on Track it also counts items in each.
2. On **Track**, choose a band in the **Age** filter.
3. On the Track board and on **Follow-ups**, each card has a coloured left edge in its band.
4. On **Follow-ups**, select **Fresh**, **Waiting**, **Late** or **Stale** to show one band.

> **Pro-Tip:** work the red cards first. The chip always names the band and the days, so the colours also work for colour-blind readers and in dark mode.

> **Note:** age colours only count days; the **Overdue** chip follows the rules in 3.1.

### 3.3 Act on a follow-up

1. Open **Follow-ups**. Cards are sorted longest wait first.
2. Read the suggested message; select the quote number to check the quote first.
3. Select **Send follow-up for [quote]**, or **Skip [quote]** if you already called the customer.

> **Pro-Tip:** nothing is sent without you. "No chat contact on file" means call the customer, then **Skip**.

### 3.4 Close the loop

1. Customer says yes: **Record customer accepted**, then **Create job from quote**.
2. Customer says no: **Record customer rejected**, with a reason if you have one.

## Chapter 4: The AI guide and Ask Laris

The **AI guide** answers "where do I click?" from the Ctrl+K palette. **Ask Laris** (the chat assistant) answers questions about your own quotes, contacts, costs and jobs, and can move a job or skip a follow-up only after you confirm. Neither prices, approves, sends or deletes anything.

### 4.1 Switch the AI guide on (owner)

1. Open **AI settings** under Admin.
2. Under **What the helper may do**, choose off, **Guide only**, or **Guide plus my data**.
3. Under **Which AI service**, choose **LARIS hosted ILMU**, or **My own AI server** (https on port 443 or 8443, OpenAI format).
4. Select **Test connection**, read **What is sent**, tick the privacy-notice box, and select **Save**.

### 4.2 Ask the AI guide

1. Press **Ctrl+K**, type a question (3 characters or more), choose **Ask the AI guide: [question]**, press **Enter**.

> **Pro-Tip:** the guide sees only your question, with long numbers and personal details removed. It never sees your records.

### 4.3 Ask Laris

1. Select **Ask Laris** at the bottom right of any page (or open #/assistant for the full page).
2. Pick a suggested question or type your own, then press **Enter**.
3. Select a link in the answer to open that quote, contact or job.

### 4.4 Let Ask Laris move a job or skip a follow-up

1. Ask, for example **move job QT-2026-0005 to done** or **skip the follow-up for Kopi Corner**.
2. Select the proposal you mean. A box asks **Do this now?**
3. Select **Yes, do it**, or **Cancel**. The change is saved under your name in the Audit log.

| Can do after you confirm | Will never do |
| --- | --- |
| Move a job to To do, In progress or Done | Set or change a price |
| Skip a pending follow-up | Approve or send a quote or a follow-up |
| | Delete anything |

## Chapter 5: The Audit log

### 5.1 Read the log by day

1. Open **Audit log** (needs **view audit**). Days are listed newest first as simple buttons, each with its number of entries.
2. Select a day to see only that day's entries: time, what happened and who. Select it again to close it.
3. Select an entry to open its details: when, who, module, action, the record, and a **What changed** table with each field **Before** and **After**.
4. Select **Refresh** for the latest; counts also refresh every 15 seconds.

> **Note:** secrets, passwords and logos always read **[hidden]**; costs and margins are hidden from people without **view costs**.

### 5.2 Filter

1. Select **Filters**. Search the event words, pick **From** and **To** dates (the time zone of your business), and choose **Person**, **Module** and **Action** (Created, Status changed, Other changes).
2. The days list now shows only days with matching entries. Remove a chip, or **Clear all**, to go back.

### 5.3 Choose entries and download them

1. Open a day, tick the entries you want, or **Choose all [n] shown**.
2. Select **Download chosen as CSV** or **Download chosen as PDF**.
3. Or select **All matching as CSV/PDF**: everything matching the filters, or with no filters the open day (up to 1,000 entries).

> **Note:** downloading needs **export data** as well as **view audit**. Entries cannot be edited or deleted, and each download is itself recorded.

## Chapter 6: Catalog photos and your logo

### 6.1 See a photo and its products quickly

1. Open **Catalog photos**. Recent photos show as cards.
2. Select **View** beside a card's date. A box shows the whole photo and each product with its SKU, sizes, price (if you may see costs), stock and review status.
3. Select **Open to review and edit** for the full page, or **Close**.

### 6.2 Add your logo (owner)

1. Open **Settings** and the **Business** tab, then choose a PNG, JPEG or WebP **Logo** up to 10 MB.
2. LARIS shrinks it in your browser (longest side 512 pixels) so the saved logo stays under 200 KB. Select **Save**.

### 6.3 Your own paper numbers (owner)

1. Open **Settings**, **Quotes**, **Numbers on your papers**, and select **Change** beside a paper.
2. Type the format. Letters, digits, spaces and `- / . _ # ( )` are allowed; the buttons add the running number, year, month and day.
3. Enter the next running number and choose when it starts again at 1: every year, every month or never.
4. Check the example and select **Save**. Papers already made keep their number.

### 6.4 Your own Word paper (owner)

Open **Document templates**. Get the starter file, change its look in Word, keep the words in double braces such as `{{customer_name}}`, and upload it. The list of words is on the same page and in the guide **Use your own Word paper for invoices and other documents** under Support.

## Chapter 7: The JS-SEZ readiness check in Telegram

Firms that sell, or want to sell, to big buyers in the Johor-Singapore Special Economic Zone can check how ready they are from the chat app, with no account.

### 7.1 Run the check (anyone who messages your bot)

1. Send **/ready** (English) or **/siap** (Bahasa Malaysia) to the bot, or tap **Check JS-SEZ readiness** on the keyboard that **/start** shows. The language of the command is the language of the whole check.
2. If this chat has not seen your privacy notice yet, the bot sends it first.
3. Answer ten questions with the buttons **Yes**, **No** and **Not sure**. Each question says in one line why buyers ask it. A message that is not one of the buttons gets the same question again.
4. Last, an optional question: the district. Tap **Skip** to leave it out.
5. The bot replies with the score out of 10 (only Yes counts), the three most important gaps with one next step each, and a link to sign up for LARIS. This is a self-check, not a certification.

Send **/forget** at any time to throw the unfinished answers away. An unfinished check also disappears after 30 minutes, or if the server restarts.

### 7.2 What is kept

Only a finished check is stored: the language, the answers, the score, the district if given, and which business and bot it came through. No name, phone number or Telegram id is stored with it, and the answers are not kept as chat messages.

### 7.3 See the totals (owner)

The owner can read the totals from the API: `GET /api/jssez/chat-checks/summary` gives the number of checks, the average score, the share of "No" for each question, and counts and averages by district and by month. It never shows one person's answers. There is no screen for it yet.

## Chapter 8: Readiness over time, and programme cohorts

### 8.1 See your progress (owner)

Open **Readiness**. At the top, a small chart shows your score each week from 0 to 100, and a line says **Since you started**: your first score and your latest, and quote turnaround and on-time delivery, first and latest. LARIS saves one snapshot a week by itself. Select **Save snapshot now** to save today's; saving twice in one week replaces that week's snapshot and nothing else. Saved snapshots are never edited.

### 8.2 Join a cohort (owner)

A programme partner (an agency or a chamber) may give you a join code. In **Settings**, **Business**, open **Programme cohort**.

1. Type the code and select **Check the code**. You see the cohort and who runs it.
2. Read what the partner will see: that you are one of the group; your weekly score, as an average and median with the others; which readiness checks you pass; your business name and district only if you tick the box. It never sees prices, costs, customers, quotes or personal data.
3. Tick **Show my business name to the partner** only if you want to. Otherwise you appear as "SME 1", "SME 2".
4. Select **I agree, join the cohort**.

You can change the name tickbox at any time. Select **Leave the cohort** to stop: sharing stops from that day and you are no longer counted.

### 8.3 For the platform admin: make a cohort and invite a partner

There is no screen for this yet; use the API as the signed-in platform admin (an owner whose verified email is `LICENSE_ISSUER_EMAIL`).

1. `POST /api/admin/cohorts` with `{"name": "...", "partner": "..."}`. The reply shows the join code once. Give it to the businesses.
2. `POST /api/admin/cohorts/{id}/partner-invites` with `{"email": "..."}`. The partner gets an email with a link.
3. `POST /api/admin/cohorts/{id}/join-code` makes a new code and stops the old one.
4. `POST /api/admin/cohorts/demo` loads a **synthetic** cohort of 10 invented SMEs with 12 weeks of snapshots, for demonstrations only.

### 8.4 For the partner

Open the link in the invitation, enter your name and a password (at least 10 characters), then sign in at `#/partner`. You see the number of businesses, the average and median score by week, the share passing each check, the top three gaps, and the average before and after (from joining to now). Group figures appear once at least 3 businesses have joined. **Download the one-page report (PDF)** for a printable "Cohort impact report". The page has a language list and a dark-mode switch. The figures come from each business's own LARIS records and are not audited.

## Chapter 9: Government checks and the SST worksheet

Open **Government** in the menu (owner only).

- **Tax number check.** In Settings, Business, after you fill in your TIN and SSM number, press **Check with LHDN**. The page then says "Verified by LHDN on <date>". The same button sits next to each customer's tax number. LHDN is asked only when you press it; pressing again within 24 hours shows the saved answer. Without MyInvois credentials it says "Connect MyInvois to verify". Before you send an e-invoice, LARIS warns you if the buyer's number was never verified or failed. It does not stop you.
- **Readiness.** The e-invoice item on the readiness page is done only when the fields are filled and LHDN confirmed your pair (in the live environment) within the last 180 days.
- **SST worksheet.** Choose your SST cycle once (January-February or February-March). Pick a period to see taxable sales by rate, SST charged, sales without SST, credit notes taken off, and the SST to declare; open any line to see its invoices. Download CSV or PDF. LARIS does not file anything: key the figures into MySST yourself and check with your tax agent. The layout of the official form is marked TO VERIFY. You get an email 7 days before each filing deadline.
- **Not connected:** SSM direct, KWSP, PERKESO and MyDigital ID. They cost money or need government approval.

## Chapter 10: ESG records and the financing evidence pack

- **ESG records.** In the ESG starter report, an electricity entry in kWh can use the official Energy Commission grid emission factor (0.740 kg CO2e per kWh, Peninsular Malaysia 2024, provisional). It is offered with its source and used only when you tick "Use this factor". The report lists four SEDG Basic items as answered or empty (the guide's item codes read TO VERIFY). The readiness page has an ESG check: electricity entered for at least 3 of the last 12 months and a waste entry.
- **Financing evidence pack** (when switched on, `JSSEZ_FINPACK=1`). On the Government page, download a PDF with your letterhead and company chop: 12 months of invoiced sales, credit notes and money received, money owed by age, on-time delivery, complete paperwork, SST and e-invoice status (with the LHDN check date), the readiness score and its weekly trend, and a one-line ESG summary. Funding schemes are listed for information only; check eligibility with the provider. Nothing is audited.

## Chapter 11: The opportunity board

Needs `JSSEZ_OPPORTUNITIES=1`. Open **Government**, then **Opportunities**.
1. **Join.** Read the consent line, tick the categories you serve (at least one) and press **Save**. Press **×** to leave on any day.
2. **When a buyer posts a need** in one of your categories, you get an email (and a Telegram line if you linked the helper bot). It never carries the buyer's name or contact. Up to 20 businesses are told, the best fit first.
3. **Quote this** opens a normal enquiry with the buyer's text. Quote it as usual. The buyer's email appears only when you send the quote.
4. The buyer sees your business name, the date you quoted and whether LHDN confirmed your tax number. Never your prices.
5. **Buyers:** post at `#/opportunities/new`, confirm the email link, keep the private link to read replies and close or fill the posting. The posting ends on its date.
Limit: the buyer's details are self-declared and not checked by LARIS.

## Chapter 12: Buying from overseas

**Not fully confirmed:** the rules are still TO VERIFY against official sources, shipping companies shown may be demo data, and the declaration worksheet has not been checked by a customs agent (a future improvement).

Needs `JSSEZ_CROSSBORDER_GUIDE=1` (guide) and `JSSEZ_CROSSBORDER_SHIPPING=1` (shipping). LARIS is a guidance and connection platform. It does not ship goods, is not a freight forwarder or customs agent, does not submit customs declarations, does not classify goods and does not give legal or tax advice.
1. **Overseas supplier.** Open a supplier, then **Overseas**: country, currency, foreign tax ID, usual Incoterm and loading place. A purchase order to this supplier takes its currency, Incoterm and place; press the Incoterm to see who pays for what. **PO PDF** makes a bilingual PO.
2. **What to declare and pay** (on the order). Six steps, each with its rule card, official source and a TO VERIFY or VERIFIED label: before ordering, landed-cost estimate, customs declaration, after clearance, self-billed e-invoice, keep your records. You type the HS code and every rate yourself; LARIS never looks one up or guesses. Download the declaration worksheet (CSV) for your customs agent. The self-billed e-invoice preview is free; sending to LHDN is owner-only and works only when MyInvois is connected.
3. **Find shipping.** Fill in the shipment, tick up to 5 companies from the directory and send. Each company gets an email with a private link, replies once, and never sees your business name. A quote in another currency is converted only at the rate, date and source you type.
4. **Recommendation.** Quotes are ranked by price, speed and reliability (default 50, 30, 20; change the weights). "Why this rank" shows the working. Reliability comes only from shipments recorded on LARIS and needs 5 shipments from 3 different businesses, otherwise it says "Not enough history" and is left out. A quote with no transit time is flagged and scores 0 on speed. Ties go to the earliest quote. Nobody can pay for a better rank.
5. **Choose, then record.** Choosing records the shipment and shows the company's own contact: book and pay with them directly. LARIS does not book, pay or track. After delivery, record the real dates, what you paid, any problems and an optional rating and short text, once, without names or contact details. The company may reply once, publicly.
Limit: every rule card is still TO VERIFY, and shipments, dates and ratings are typed by owners; LARIS does not verify delivery.

## Appendix: Limits

| Feature | Limit |
| --- | --- |
| Age colours | Fixed bands; a business cannot set its own yet |
| Ask Laris | Actions tested with a mocked model only, not a live one |
| Audit log download | At most 1,000 entries per file; the PDF is a plain table |
| Jobs made by hand | No quote, PDF or accept link; the amount is typed |
| Languages | Every page is in English, Malay, Chinese and Tamil; server messages, AI answers and customer data stay English; not reviewed by native speakers |
| Readiness check in Telegram | English and Malay only; a Chinese or Tamil bot gets English; works on Telegram, not WhatsApp; no screen for the totals yet |
| Glass Home tiles | Blur needs a recent browser; older ones show plain tiles |


## Menu hints

Point at any item in the left menu, or tab to it, and a small pop-up says in one line what that page is for. Press Esc to close it.
