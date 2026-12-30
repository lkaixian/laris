# LARIS for Android (beta)

Signs in to LARIS cloud or a company's own server with the phone's fingerprint. Then: customers waiting for an answer (call, WhatsApp, draft quote), this week's jobs, deliveries the customer signs on the phone, a photo of a payment slip, and approving sign-ins on other devices. Android 11 or newer. Approving is the second step of "Two-step sign-in" on the web and desktop apps.

## Signing in

1. The app opens `#/connect?key=<SHA-256 of its public key>` on the chosen server in the phone's browser. The person signs in there with everything the website offers and presses **Connect this phone**.
2. The page hands a one-time code to the app on the same phone (`my.laris.app://connected`, by package name). Only this phone's key can use it, for two minutes.
3. From then on each sign-in is one request signed by the key behind the fingerprint. The session stays in memory; after five minutes away the app asks for the fingerprint again. No password or long-lived token is stored.

## A phone that is easier to break into

`lib/safety.dart` shows a warning above every page, with no button to close it, while the phone is rooted (red) or developer options are on (yellow). On a rooted phone each approval asks one question more. It is a warning, not a lock: a hidden root is not found, the phone still works, and nothing about it is sent to the server.

## QR codes

In the app, **Scan the QR code on your computer** (first screen) or **Scan QR code** (the big button on Home, an icon at the top of the other tabs) opens the scanner of Google Play services, so the app needs no camera permission. Play services may fetch the scanner the first time. A phone without Play services gets its camera app instead.

The phone's own camera reads them too: each opens `#/scan` on the server that made it, and that page hands it to the app (`my.laris.app://scan`, by package name; without the app, the download page opens).

| QR code | Where | What the app does |
|---|---|---|
| Sign in a computer | Sign-in screen of the website and LARIS Desktop: Scan with the LARIS app | Shows which computer it is, warns when it is on another internet connection, then signs it in after the fingerprint. Works once, for two minutes |
| Open this LARIS | Account, LARIS on your phone | Fills in the server's address. Holds nothing secret |
| Pair a phone | Account, Approve sign-ins on your phone | Fills in the address and the 9-digit code |
| Supplier link | A supplier's page, Supplier link | Links that shop in LARIS Connect, for an owner |

A debug build may talk to a server on this computer: `flutter run --dart-define=LARIS_SERVER=http://localhost:5177` after `adb reverse tcp:5177 tcp:5177`.

## Approving sign-ins, with a 9-digit code

1. On the website (Account, Two-step sign-in, Approve sign-ins on your phone) choose **Pair a phone** and type the password. A 9-digit code shows for 10 minutes.
2. In this app type the server address, the code and a name for the phone. The phone makes two keys in the Android Keystore and sends only their public halves, with a signature from each to prove it holds them.
3. On the website choose **Switch on**. From then on, after the password, the sign-in screen shows a number. Type it into the app, then confirm with your fingerprint or screen lock.

A wrong number, or "No, it was not me", refuses the sign-in. The key that signs the answer only works for 20 seconds after you confirm, so nothing running in the background can approve a request.

## What it trusts

- Only `https`, only certificates the phone itself trusts (not ones a person added), and it follows no redirect. `flutter test test/bad_tls.dart` tries it against servers with bad certificates.
- No cookies and no saved password or session. The session is in memory and goes after five minutes away; open customer pages close with it.
- The camera and the gallery are the phone's own apps, so LARIS asks for neither permission. A photo goes to your server and is not kept on the phone.

## Push (needs your Firebase project)

When a sign-in waits for approval the server can push "A sign-in is waiting" to the phone through Firebase Cloud Messaging. It carries no number and no answer: tap it, open the app, type the number, confirm with the fingerprint. To switch it on:

1. Put `google-services.json` in `mobile/android/app/` (it is git-ignored): `docs/FIREBASE_SETUP.md` section 3 has the command.
2. Give the server a service account key: `FIREBASE_SERVICE_ACCOUNT` in `.env` (see `.env.example`).
3. Build the app again. Without the file the app builds and works, and only looks every 3 seconds while it is open.

A new enquiry, an accepted quote and a payment send a quieter alert to phones that sign in, for people whose role may see it. It names no customer and no amount.

## What it does not do yet

- Without the Firebase setup above there is no push: keep the app open when signing in.
- English, Malay, Chinese and Tamil; the Chinese and Tamil texts are not reviewed by native speakers. The date picker is in English.
- iPhone: a first version builds, see below. It is not released.
- Editing quotes, contacts, reports and settings opens in the browser.
- It needs the internet: nothing is kept on the phone.

## iPhone (first attempt, not released)

The same app. What Android does in `MainActivity.kt`, `ios/Runner/Keys.swift` does with Apple's parts: keys in the Secure Enclave, Face ID, Touch ID or the passcode, a QR scanner of its own (this one does ask for the camera), Apple's photo picker, the app covered in the list of recent apps. GitHub builds it on a Mac and runs `ios/RunnerTests` (`.github/workflows/mobile.yml`, job `iphone`).

What differs: on Android the key itself allows 20 seconds after a fingerprint; here the app keeps Apple's answer for 20 seconds and drops it when it leaves the screen. A jailbreak shows the red warning; there is no developer-options warning.

Still to do before anybody can install it:

1. An Apple Developer account (99 US dollars a year) and its signing certificate. Without it an app only runs in the simulator.
2. A try on a real iPhone: Face ID, the scanner, signing in through the website and back.
3. Push: an iOS app in the Firebase project, `GoogleService-Info.plist`, an APNs key, and the iPhone part of `src/fcm.py`. Until then it looks every 3 seconds while it is open.
4. App Store: privacy labels, a test account for Apple's reviewer, and deleting an account from the app.
5. The website's `#/scan` page (phone camera to app) knows only Android; the scanner inside the app works.

## Build

    cd mobile
    flutter pub get
    flutter test
    flutter build apk --release     # build/app/outputs/flutter-apk/app-release.apk

Without a key of its own the release build is signed with this computer's debug key: fine for your own phone, never for publishing. The server API it talks to is `src/api/app_auth.py`, tested in `tests/test_app_approval.py`.

## Publish a test version

1. Once: `powershell -ExecutionPolicy Bypass -File mobile\make-key.ps1` makes the signing key. Keep a copy of both files it names away from this computer: without them no phone can be updated.
2. Raise `version:` in `pubspec.yaml` (the number after `+` too) and `versionName` in `android/app/build.gradle.kts`.
3. `bash mobile/release.sh` tests, builds, checks the signature and writes `mobile/build/download/`.
4. Copy the `.apk` and then `latest.json` to `downloads/android/` on the server. `/download/android` shows the button at once.

From 2027 Android asks for a registered developer behind every app, also one downloaded from a website (developer.android.com/developer-verification). Until LARIS is registered, people will then have to go through a one-day wait to install it.
