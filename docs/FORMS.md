# LARIS Forms

A workspace of its own at `/builder`, in the same LARIS (same sign-in, database and update). Version 1 makes forms. The website and document builders come later.

Three rules, so that Builder can also be opened to people who use nothing else of LARIS:

1. A form works without a product catalog, prices or quotes.
2. An answer is saved as an answer first. The customer and the enquiry are an extra step on top (`to_enquiry`).
3. Builder has its own page, name and home screen.

## Addresses

| Address | What |
|---|---|
| `/builder` | the editor (`web/builder.html`, its own Vite entry), signed in |
| `builder.<the site>` | the short address of the builder: put it in `OLD_ADDRESSES` (and in the tunnel) and a browser is sent on to `/builder`. Not a site of its own, or everybody would sign in twice |
| `/f/<slug>` | the public form: HTML from the server, no script, may be framed by any website |
| `/f/<slug>/item/<id>` | the picture of a product the form offers; only while the form is open and the product is in the online shop |
| `POST /api/public/form/<slug>` | where the form is sent; answers with the same HTML page (thank you, or the form again with what is wrong) |

`slug` is random and never changes, so a printed QR code keeps working. The old enquiry form (`/api/public/enquire/<token>`) stays as it is.

## What a form is

`draft` and `published` hold the same JSON. Customers only ever see `published`.

```json
{
  "title": "Banner order", "intro": "", "thanks": "", "button": "",
  "lang": "en|ms|zh|ta", "accent": "#0b6b4a", "design": "", "show_logo": true, "to_enquiry": true, "need": "either|phone|email|both", "code": "60",
  "questions": [
    {"id": "q1a2b3", "type": "short|long|choice|choices|date|number|size|product|photo",
     "label": "Which size?", "help": "", "required": true, "options": ["A4", "A3"],
     "check": "|digits|email|phone|link", "must": ["banner"], "min": null, "max": null}
  ]
}
```

- `id`: 4 to 12 of `[a-z0-9]`, unique in the form, made by the editor. `options`: only for `choice` and `choices`, 1 to 30, each up to 100 characters, no doubles.
- Limits: 50 forms in a business, 40 questions, title 120, intro and thanks 1000, label 200, help 300, button 40. A draft may have an empty label or no options; publishing may not (at least one question or `to_enquiry`).
- What an answer must look like: `check` for a short answer; `must` (up to 20, 50 characters each) for short and long ones: one of these words must be in it, capitals make no difference; with `check: "email"` the address must end with one of them (".com", "@company.com"). `min` and `max` for a number. The server decides; the page says the rule under the question before anything is typed.
- Phone numbers (the contact part and `check: "phone"`): the page shows a fixed "+" and the form's country code (`code`), which the visitor may delete and type another. Kept as `+60123456789` whatever way it was typed ("012-345 6789", "0065 ..."); only the code left in the box counts as empty (`_phone`). A customer who is known under "012-345 6789" is still the same customer.
- `product`: a choice of what is in the online shop (`SHOP_ITEMS`, names and sizes, never a price). Up to 24 products with at least one picture show as cards with their photo, more as a list. Nothing in the shop: a free text box, so that the form still works.
  With `many: true` every size of every product is a row with a box for how many (field `q_<id>:<product id>:<size>`; at most 400 rows, one such question in a form). The answer keeps `value` as text
  and `picks: [{item, name, size, qty}]`. `POST /api/inbox/{id}/draft` makes the quote from the picks with the shop's own price rules (`availability.catalog_quote`): no model is asked, every line waits for
  a person, and a size without a price, or a product that is gone, has an empty price.
- `design`: "" (standard), the id of an online shop design (`src/shop_design.py`; `accent` may be changed on top), or `shop`: the colours, letters and corners the online shop has at that moment. A form carries the list as `designs`.
- `size`: width, height and a unit (mm, cm, m, in, ft). `photo`: 1 to 3 pictures, at most 3 in one answer.
- `to_enquiry`: the form starts with name, phone and email (the name is always needed; of the rest what `need` says), and every answer also becomes a customer and an enquiry. Off: a plain form that asks for no contact.
- A question may not ask for a password, PIN, one-time code or card number (checked in the four languages when saving and publishing, in the title and texts too: `asks_secret`). Every form has a link to report it and a privacy notice in Malay and English.

## A form as a file

`src/form_file.py`, for the owner: `GET /api/forms/{id}/file?format=json|yaml|xlsx` gives the draft without any answer; `POST /api/forms/import` (multipart `file`) makes new drafts from a file with one form or a list of up to 20, all of them
or none (422 `bad_form_file` says which form and which question). `GET /api/public/form-sample?format=` is a sample without a sign-in. The names are those of `Draft` and `Question`; `id` may be left out. In Excel a question is a row,
a sheet `Form` with `setting` and `value` holds the form's own texts, and a column `form` sorts the rows into several forms. In YAML every value is read as the word that was typed, so a choice called No stays No.
Refused: over 1 MB (413), JSON or YAML over 400 KB, a zip that unpacks to too much, references in YAML, nesting deeper than a form, unknown names, and questions that ask for a secret. A cell is written as words, never as a formula.

## AI tools and other programs

- MCP (`src/api/mcp.py`, used by the LARIS plugin too): `list_forms`, `get_form`, `save_form` need the tick `forms`; `list_form_answers` needs `form_answers`. Both are off until the owner ticks them. `save_form` only writes a draft, keeps what was there as a
  save point, and customers see nothing before the owner publishes. Answers come without name and contact, masked like everything an AI tool gets, and pictures are only counted.
- `GET /api/v1/form-answers` (`src/api/read_api.py`) with a key whose `reads` has `form_answers`: every answer with its name and contact, for the business's own programs. `GET /api/forms/{id}/export?format=json` is the same for a person.

## API

Making forms is for the owner. Answers need `manage_contacts`.

| Call | Answer |
|---|---|
| `GET /api/forms` | `{forms: [{id, title, slug, url, open, published, changed, answers, updated_at}]}`; `changed` = the draft differs from what customers see |
| `POST /api/forms` `{draft}` | 201, one form (below) |
| `GET /api/forms/{id}` | `{id, slug, url, embed, qr_svg, open, published, changed, answers, updated_at, draft}` |
| `PUT /api/forms/{id}` `{draft}` | the form; customers see no change |
| `POST /api/forms/{id}/publish` | the draft becomes what customers see, and the form opens |
| `POST /api/forms/{id}/open` `{open}` | takes answers or not; 409 `not_published` before the first publish |
| `PUT /api/forms/{id}/rules` `{keep_days, day_max}` | how many days answers stay (1 to 3650) and how many may come in 24 hours; null: until deleted, and what the plan allows. Counts at once. 422 `over_plan`. A form also carries `plan_max` (null: no limit) |
| `GET /api/forms/{id}/versions` | `{versions: [{number, name, at, by, published_at, live, added, removed, changed, moved, other}], current}`, newest first; what each changed since the one before, in the words of its questions; `current` = the one the draft is exactly like |
| `POST /api/forms/{id}/versions` `{name}` | a save point of the draft as it is; the same list |
| `GET /api/forms/{id}/versions/{number}` | `{draft}`: to go back to. The editor saves it as its next change, after making a save point of what was there |
| `DELETE /api/forms/{id}/versions/{number}` | the same list; 409 `live_version` for the one customers see |
| `DELETE /api/forms/{id}` | the form with its answers and pictures |
| `POST /api/forms/preview` `{draft}` | `{html}`: the public page drawn from a draft by the same code, for a sandboxed `srcdoc` frame. Product pictures are left as `data-src` for the editor to fill in as the signed-in owner. The parts carry `data-part="top"`, `data-part="contact"` or `data-part="<question id>"`. An unfinished draft is allowed. |
| `GET /api/forms/{id}/answers?before=<iso>` | `{answers: [{id, at, enquiry_id, name, version, party_id, customer, ask_same, items: [{id, label, type, value, files}]}], more, questions: [{id, label}]}`, newest first, 50 at a time; `value` is text, `files` a list of picture ids |
| `GET /api/forms/{id}/export?format=csv\|xlsx\|pdf` | all answers; csv and xlsx one row each, safe to open in a spreadsheet; pdf to read, the newest 4,000 lines |
| `DELETE /api/forms/answers/{id}` | one answer with its pictures |
| `GET /api/forms/files/{id}` | a picture (WebP) |

Starting a quote: `POST /api/inbox/{enquiry_id}/draft`, which exists already. The enquiry's message is the answers as `label: value` lines.

An answer keeps the words of the questions as they were when it was sent, so a later change to the form does not change it.

## Save points

Every change saves itself into the draft within a second, in the business that is signed in. A save point is a copy of the draft to come back to: made by hand with a name, and by itself at every publishing (the same one is used again when nothing changed). At most 50 in a form; the oldest one without a name makes room, one with a name never does. Going back changes the draft only, never what customers see and never an answer.

An answer knows the version it was given in and has an item for every question of that version, empty or not. So a question that is missing among its items **was not asked** (it was added later), which is not the same as **left empty**: the answers page lists it under "Not asked in that version", the spreadsheets write "(not asked)" against an empty cell. Columns go by the id of a question, so a question that got new words stays one column.

## Is this the same person?

A form believes what a visitor types, so it only attaches an answer to a customer who has the same name, phone and email. Anybody else becomes a customer of their own, and when the phone (however it is written, `laris_phone`) or the email is the same, LARIS asks: beside the answer and on the customer's page (`src/api/same_person.py`, `web/src/SamePerson.tsx`). It never joins by itself.

| Call (`manage_contacts`) | Answer |
|---|---|
| `GET /api/contacts/{id}/same` | `{id, name, maybe: [{id, name, phone, email, same_phone}], done: [{id, joined, name, at}]}` |
| `POST /api/contacts/{id}/same` `{other, same}` | `same: true` joins; the answer is about the customer that is left. `false`: never ask about these two again. 409 `no_match` / `both_in_use` |
| `DELETE /api/contacts/same/{id}` | takes back a join (two customers again, each with what it had; what came in later stays with the kept one) or a "different people" |

Joining moves web enquiries (with their answers) and quotes nobody approved yet, and fills empty fields of the kept customer. A customer with a chat, an approved quote, an order, an invoice or anything else that points at it is always the one that stays; two such customers cannot be joined, so nothing that was issued to a name changes hands. Erasing the kept customer erases what is held for undoing.

## Against misuse

As the enquiry form: a hidden box for robots, 30 answers an hour from one address (people in one shop share its Wi-Fi) and a number in 24 hours for one business by its plan (Free 100, Lite 300, Standard 1,000, Pro 3,000, Enterprise and own servers no limit; `forms_day` in `src/license.py`), a size limit before the body is read. Pictures are written again by the server (nothing else in the file survives), two answers with pictures at a time, never above 40 million pixels (12 for PNG and WebP), and are refused when the business's storage is full. The owner gets one alert when the plan's number is used up.

## Not in version 1

Questions that depend on an earlier answer, several pages in one form, an address in own words, prices on the form, a sign-up for Builder alone, the desktop app's own editor (its button may open `/builder`).
