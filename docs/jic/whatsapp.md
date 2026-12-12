# Connecting WhatsApp: what is needed from Meta

Not connected. The code is in place and tested against fakes only (`src/channels/whatsapp.py`, `tests/test_channels.py`). Only the business owner can get these.

## You supply
1. A Meta Business account (business verification is needed to go past test numbers).
2. A Meta developer app with the WhatsApp product added.
3. A phone number for WhatsApp Business that is not already used in the ordinary WhatsApp app (Meta's test number works for a trial).
4. Server `.env` values (never paste them into chat or the repository):

| Variable | From |
|---|---|
| `WHATSAPP_TOKEN` | A permanent access token from a system user in Meta Business settings |
| `WHATSAPP_PHONE_NUMBER_ID` | The app's WhatsApp API setup page |
| `WHATSAPP_APP_SECRET` | The app's basic settings |
| `WHATSAPP_VERIFY_TOKEN` | Any long random text you choose; type the same into Meta |
| `WHATSAPP_TENANT_ID` | The LARIS business that receives the messages |

## Then
5. In the Meta app, set the webhook to `https://laris.larmkx.com/webhooks/whatsapp` with the verify token, and subscribe to `messages`.
6. Send one synthetic message to the number and check that it appears under Enquiries.
7. Optional: get two templates approved, for follow-ups and supplier questions after 24 hours (`WHATSAPP_FOLLOWUP_TEMPLATE`, `WHATSAPP_RFQ_TEMPLATE`, `WHATSAPP_TEMPLATE_LANG`).

Meta charges for some message types; check Meta's current rate card.
