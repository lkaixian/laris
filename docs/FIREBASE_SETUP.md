# Firebase setup (Google sign-in and phone push)

LARIS uses one Firebase project for two things. Both are off until you do the steps here, and nothing else breaks while they are off.

| Feature | Where | Needs |
|---|---|---|
| Sign in with Google (web and desktop) | `src/api/google_auth.py`, `web/google.html`, desktop sign-in screen | `FIREBASE_PROJECT_ID`, `FIREBASE_WEB_CONFIG` |
| Push "a sign-in is waiting" to the Android app | `src/fcm.py`, `mobile/` | `FIREBASE_SERVICE_ACCOUNT`, `google-services.json` in the app build |

## 1. Create the project

1. In the Firebase console create a project (the free Spark plan is enough: Google sign-in and push have no per-use fee).
2. **Authentication > Sign-in method**: switch on **Google**.
3. **Authentication > Settings > Authorized domains**: add your site's domain (for example `laris.larmkx.com`). `localhost` is already there for testing.

## 2. Google sign-in (server)

In **Project settings > General > Your apps** add a **Web app** and copy its config. Put in the server's `.env`:

    FIREBASE_PROJECT_ID=your-project-id
    FIREBASE_WEB_CONFIG={"apiKey":"...","authDomain":"your-project-id.firebaseapp.com","projectId":"your-project-id"}

The web config is public by design (it ships in every Firebase web page); it is not a secret. Restart the server, rebuild the web app (`npm run build` in `web/`: it now makes `index.html` and `google.html`).

How it stays safe: the server checks Google's signed token itself (`src/firebase_id.py`); a Google account only signs in to a LARIS account whose owner linked it while signed in with the password (Account > Sign in with Google); any two-step sign-in the account has is still asked for. Only `/google.html` gets the looser Content-Security-Policy that Google's window needs.

Try it: sign in with the password, link Google under Account, sign out, then **Sign in with Google**. For the desktop app press **Sign in with Google** on its sign-in screen: it opens `/google.html` in the browser.

## 3. Push to the phone app

1. **Project settings > Service accounts > Generate new private key**. Then run `python scripts/set_push_key.py pi@<server>` on the same computer: it tries the key with Google, saves it as `FIREBASE_SERVICE_ACCOUNT` in the server's `.env` and restarts LARIS. It is a secret: never commit it, and delete the downloaded file afterwards.
2. The app needs `mobile/android/app/google-services.json` (git-ignored). In the LARIS team's project the Android app `my.laris.app` is registered: `firebase apps:sdkconfig ANDROID --project laris-malaysia --out mobile/android/app/google-services.json`. With a project of your own, add an **Android app** with that package first.
3. Add the fingerprints (SHA-1 and SHA-256) of the key that signs the app: `keytool -list -v -keystore <key file>`, then `firebase apps:android:sha:create <app id> <fingerprint>` for each. In the LARIS team's project the test key is registered; add the official key's after `mobile/make-key.ps1`, and Google Play's own if the app goes there.
4. Build the phone app again (`flutter build apk --release` in `mobile/`) and pair the phone again if it was already paired (the app registers its push address after it is open).

A push only says a sign-in is waiting. The number and the answer never travel in it.

## What this does not cover

- Signing in **inside the phone app** with Google: the phone app approves sign-ins, it has no sign-in of its own.
- Apple sign-in: not built.
- iPhone: there is no iPhone app.
