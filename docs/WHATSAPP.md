# LARIS as the provider: WhatsApp and Telegram for businesses

A business connects its own WhatsApp number with one button (Settings, Channels, **Connect with Facebook**) and its own Telegram bot with one tap. For that LARIS is Meta's **Tech Provider**, and has one manager bot at Telegram. Until the values below are set on the server, the WhatsApp button does not show and the form for an own app at Meta stays.

On an own server (LARIS Enterprise) there is no button: our app secret never leaves our server. Those use their own app at Meta, or for Telegram a bot from @BotFather.

## Telegram: about 10 minutes

1. In Telegram open **@BotFather**, send `/newbot`, and make one bot for LARIS, for example `LarisNiagaBot`.
2. In @BotFather: your bot, **Bot Settings**, turn **Bot Management** on.
3. On this computer: `python scripts/set_chat_keys.py pi@<server>`. Skip WhatsApp with Enter, paste the bot token.

Then every business sees "Create my bot" under Channels: Telegram opens with the name filled in, one tap, and the bot is connected.

## WhatsApp: needs the SSM registration first

1. **business.facebook.com**: a business portfolio for LARIS. Settings, Business info, **Start verification**, with the SSM papers. Meta takes a few days up to a few weeks.
2. **developers.facebook.com**: Create app, type **Business**, choose that portfolio. Add the product **WhatsApp**.
3. App settings, Basic: privacy policy `https://larisniaga.com/privacy`, terms `https://larisniaga.com/terms`, data deletion `https://larisniaga.com/data-deletion`, an icon, category Business.
4. WhatsApp, **Become a Tech Provider** (Quickstart shows the button), and follow it.
5. Add **Facebook Login for Business**.
   - Settings: Client OAuth login, Web OAuth login, Enforce HTTPS, Embedded browser OAuth login, Strict mode and Login with the JavaScript SDK: all **Yes**. Allowed domains and Valid OAuth redirect URIs: `https://larisniaga.com/`.
   - Configurations: **Create from template, WhatsApp Embedded Signup**. Permissions `whatsapp_business_management` and `whatsapp_business_messaging`. Copy its **Configuration ID**.
6. `python scripts/set_chat_keys.py pi@<server>`: App ID, Configuration ID, app secret. It checks them with Meta and prints the callback address and verify token.
7. WhatsApp, Configuration: enter those two, subscribe to `messages` and `account_update`.
8. Try it: people with a role in the app (App roles) can connect already now.
9. **App review**: ask for advanced access to both permissions. Two short screen recordings: one connects a number in Settings, Channels and answers a customer's message, the other creates a message template.
10. Turn the app to **Live**. At first 10 new businesses in 7 days can connect; after Meta's checks 200.

## Good to know

- Each business pays Meta itself for the messages Meta bills. LARIS is not in between.
- **A number from the WhatsApp Business app** keeps working in the app. LARIS then answers every new customer message on it by itself, also when the owner is writing there. Old chats and contacts are not copied to LARIS.
- **Another number** is registered with a PIN that LARIS makes from SECRET_KEY. A number with two-step verification from before is refused by Meta until that is turned off; LARIS says where.
- More than 24 hours after the customer's last message only an approved template can be sent, and templates belong to the account of each business. Not solved yet: LARIS uses one template name for all.
- Nothing from the browser is believed: the code is turned into a token with our app secret, and the number has to be one that this token can see.
- When a business takes LARIS away at Meta, `account_update` tells us, and its token is deleted here. Disconnecting in LARIS also stops Meta from sending to us, unless the same account serves another business in LARIS.

Code: `src/api/whatsapp_account.py`, `src/api/webhooks.py` (`_through_us`, `_gone`), `web/whatsapp.html`, `web/src/whatsappPage.ts`, `web/src/WhatsAppCard.tsx`. Tests: `tests/test_own_channels.py`.
