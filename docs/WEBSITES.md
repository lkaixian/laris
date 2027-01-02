# LARIS Websites

A business's website, made in LARIS Builder (`/builder#/website`, `web/src/builder/Site.tsx`) or by an AI tool, and the pages its customers open at `/shop/<name>/`.

## Two kinds, one address

| | made in LARIS | uploaded files |
|---|---|---|
| where | `tenants.shop_page` (what customers see), `websites.draft` (what the owner works on) | `shop_sites`, `shop_site_files` |
| code | `src/site_doc.py` (the data), `src/api/websites.py` (routes and pages) | `src/api/shop_site.py` |
| at `/shop/<name>/` | shown while no uploaded website is live | takes its place while it is live |

`PUT /api/settings/shop {enabled}` opens and closes both. `<name>` is `tenants.shop_slug`, or the random `shop_token` until the owner chooses a name. The older `/#/shop/<name>` of printed QR codes leads to the same page.

## What a website is

`Site` in `src/site_doc.py`: the front page (`blocks`), up to 19 more pages (`pages`: id, name, address, place in the menu, at the bottom or nowhere, description for search engines), and what every page shares (colours, look, notice, cover picture, footer). A section is one of: heading, text, banner, products, contact, image, gallery, faq, button, columns, hours, reviews, form, links. There is no free HTML, script or address of a stranger: links go only to the sites in `LINK_SITES`, and a button only to what LARIS has. Whoever needs more uploads files of their own, which run without a right to LARIS's cookies and pages (docs/api-contract.md, "Own shop website").

A draft may be unfinished. `problems()` says what is still missing and where; publishing answers 422 `unfinished` with the same list. `web/src/shopLogic.ts` has the same rules so that the editor can lead to the spot; the server decides.

## Draft, publish, save points

- The editor saves the draft by itself. Customers never see it.
- `publish`: the draft is checked, kept as a save point, and copied to `tenants.shop_page`.
- Save points: at most 50. The oldest one without a name makes room for a new one; one with a name is only deleted by hand.
- `preview`: an address that nobody can guess and that shows the draft, for a partner or a customer to look at. Switching it off ends that address for ever. Search engines are told to leave it out.
- LARIS Desktop still has the older editor (`PUT /api/settings/shop-page`), which saves and publishes in one. It changes only the front page and the look; the other pages stay, and a draft that was waiting becomes a save point.

## The page a browser gets

`shell()` puts the title, the description, the picture for shared links and the words of the page into `web/dist/site.html` (its own Vite entry, `web/src/site/main.tsx`, without the staff app), so a search engine and WhatsApp can read it without running a script. `?item=<id>` opens one product, so that a product can be shared. The editor and the customer's page draw the same component (`web/src/ShopView.tsx`).

## AI tools

`src/api/ai_site.py`, listed by `/api/mcp` with the other tools (the LARIS plugin uses the same). Two ticks of the owner, both off until ticked, for a connection that is not limited too:

| Tick | Tools |
|---|---|
| `website` | `get_website`, `save_website` (the whole draft; a save point first), `get_website_files`, `upload_website_files` (text files), `website_upload_link` (one .zip or picture, once, within 10 minutes, `curl --upload-file`) |
| `website_publish` | `publish_website` (`made_in_laris` or `own_files`), `share_website` (`website` or `draft`, on or off) |

Files that customers see already are only changed with the second tick. Everything goes through the same code as the editor and the upload page: `site_doc.Site`, `problems()`, `shop_site.unpack()` (size, zip bombs, paths, fields for passwords and cards), the plan's pages and storage, a limited account. The address of `website_upload_link` is the permission, so the connection is looked at again when the file arrives. Every step is in the activity log as `AI tool: <name>`.

## Limits

20 sections a page, 20 pages (1 on the Free plan), 200 pictures of 5 MB or less, which are made smaller and lose the place a phone stored in them. Visits: 600 pages in 10 minutes from one address.

## Not there yet

A domain of the shop's own, visitor numbers, a cart with payment, a blog, moving an old address to a new one. A form on the page (LARIS Forms, "Products and how many") takes orders in the place of a cart: it ends in a draft quote.
