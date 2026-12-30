# LARIS Builder: Forms (version 1)

A workspace of its own at `/builder`, in the same LARIS (same sign-in, database and update). Version 1 makes forms. The website and document builders come later.

Three rules, so that Builder can also be opened to people who use nothing else of LARIS:

1. A form works without a product catalog, prices or quotes.
2. An answer is saved as an answer first. The customer and the enquiry are an extra step on top (`to_enquiry`).
3. Builder has its own page, name and home screen.

## Addresses

| Address | What |
|---|---|
| `/builder` | the editor (`web/builder.html`, its own Vite entry), signed in |
| `/f/<slug>` | the public form: HTML from the server, no script, may be framed by any website |
| `/f/<slug>/item/<id>` | the picture of a product the form offers; only while the form is open and the product is in the online shop |
| `POST /api/public/form/<slug>` | where the form is sent; answers with the same HTML page (thank you, or the form again with what is wrong) |

`slug` is random and never changes, so a printed QR code keeps working. The old enquiry form (`/api/public/enquire/<token>`) stays as it is.

## What a form is

`draft` and `published` hold the same JSON. Customers only ever see `published`.

```json
{
  "title": "Banner order", "intro": "", "thanks": "", "button": "",
  "lang": "en|ms|zh|ta", "accent": "#0b6b4a", "design": "", "show_logo": true, "to_enquiry": true,
  "questions": [
    {"id": "q1a2b3", "type": "short|long|choice|choices|date|number|size|product|photo",
     "label": "Which size?", "help": "", "required": true, "options": ["A4", "A3"]}
  ]
}
```

- `id`: 4 to 12 of `[a-z0-9]`, unique in the form, made by the editor. `options`: only for `choice` and `choices`, 1 to 30, each up to 100 characters, no doubles.
- Limits: 50 forms in a business, 40 questions, title 120, intro and thanks 1000, label 200, help 300, button 40. A draft may have an empty label or no options; publishing may not (at least one question or `to_enquiry`).
- `product`: a choice of what is in the online shop (`SHOP_ITEMS`, names and sizes, never a price). Up to 24 products with at least one picture show as cards with their photo, more as a list. Nothing in the shop: a free text box, so that the form still works.
- `design`: "" (standard), the id of an online shop design (`src/shop_design.py`; `accent` may be changed on top), or `shop`: the colours, letters and corners the online shop has at that moment. A form carries the list as `designs`.
- `size`: width, height and a unit (mm, cm, m, in, ft). `photo`: 1 to 3 pictures, at most 3 in one answer.
- `to_enquiry`: the form starts with name, phone and email (name, and a phone or an email, are needed), and every answer also becomes a customer and an enquiry. Off: a plain form that asks for no contact.
- A question may not ask for a password, PIN, one-time code or card number (checked in the four languages when saving and publishing, in the title and texts too: `asks_secret`). Every form has a link to report it and a privacy notice in Malay and English.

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
| `DELETE /api/forms/{id}` | the form with its answers and pictures |
| `POST /api/forms/preview` `{draft}` | `{html}`: the public page drawn from a draft by the same code, for a sandboxed `srcdoc` frame. Product pictures are left as `data-src` for the editor to fill in as the signed-in owner. The parts carry `data-part="top"`, `data-part="contact"` or `data-part="<question id>"`. An unfinished draft is allowed. |
| `GET /api/forms/{id}/answers?before=<iso>` | `{answers: [{id, at, enquiry_id, name, items: [{label, type, value, files}]}], more}`, newest first, 50 at a time; `value` is text, `files` a list of picture ids |
| `GET /api/forms/{id}/answers.csv` | all answers, safe to open in a spreadsheet |
| `DELETE /api/forms/answers/{id}` | one answer with its pictures |
| `GET /api/forms/files/{id}` | a picture (WebP) |

Starting a quote: `POST /api/inbox/{enquiry_id}/draft`, which exists already. The enquiry's message is the answers as `label: value` lines.

An answer keeps the words of the questions as they were when it was sent, so a later change to the form does not change it.

## Against misuse

As the enquiry form: a hidden box for robots, 30 answers an hour from one address (people in one shop share its Wi-Fi) and a number in 24 hours for one business by its plan (Free 100, Lite 300, Standard 1,000, Pro 3,000, Enterprise and own servers no limit; `forms_day` in `src/license.py`), a size limit before the body is read. Pictures are written again by the server (nothing else in the file survives), two answers with pictures at a time, never above 40 million pixels (12 for PNG and WebP), and are refused when the business's storage is full. The owner gets one alert when the plan's number is used up.

## Not in version 1

Questions that depend on an earlier answer, several pages in one form, an address in own words, prices on the form, a sign-up for Builder alone, the desktop app's own editor (its button may open `/builder`).
