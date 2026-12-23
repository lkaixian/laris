# LARIS for Android (beta)

Approves LARIS sign-ins from a paired phone. Android 11 or newer. This is the first part of the phone app: it does one job, approving sign-ins, and it is the second step of "Two-step sign-in" on the web and desktop apps.

## How it works

1. On the website (Account, Two-step sign-in, Approve sign-ins on your phone) choose **Pair a phone** and type the password. A 9-digit code shows for 10 minutes.
2. In this app type the server address, the code and a name for the phone. The phone makes two keys in the Android Keystore and sends only their public halves, with a signature from each to prove it holds them.
3. On the website choose **Switch on**. From then on, after the password, the sign-in screen shows a number. The app shows three numbers; tap the one on the screen, then confirm with your fingerprint or screen lock.

A wrong number, or "No, it was not me", refuses the sign-in. The key that signs the answer only works for 20 seconds after you confirm, so nothing running in the background can approve a request.

## Push (needs your Firebase project)

When a sign-in waits for approval the server can push "A sign-in is waiting" to the phone through Firebase Cloud Messaging. It carries no number and no answer: tap it, open the app, tap the number, confirm with the fingerprint. To switch it on:

1. In the Firebase console add an Android app with the package `my.laris.laris_approve`, download `google-services.json` and put it in `mobile/android/app/` (it is git-ignored).
2. Give the server a service account key: `FIREBASE_SERVICE_ACCOUNT` in `.env` (see `.env.example`).
3. Build the app again. Without the file the app builds and works, and only looks every 3 seconds while it is open.

## What it does not do yet

- Without the Firebase setup above there is no push: keep the app open when signing in.
- Only English and Malay.
- Android only, no iPhone version.
- Unpairing in the app does not remove the phone on the server: remove it on the website too, or switch phone approval off there.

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
