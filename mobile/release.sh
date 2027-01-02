#!/usr/bin/env bash
# Builds the Android app that people download and puts it, with its latest.json, in mobile/build/download. It publishes nothing.
#   bash mobile/release.sh           needs the key from make-key.ps1
# To publish, copy the folder to the server:  scp mobile/build/download/* <server>:LARIS/downloads/android/   (latest.json last)
set -euo pipefail
cd "$(dirname "$0")"
[ -f android/key.properties ] || { echo "There is no signing key: run make-key.ps1 first. A copy signed with the debug key must not be published."; exit 1; }
sdk="$(sed -n 's/^sdk.dir=//p' android/local.properties | tr -d '\r' | sed 's/\\\\/\//g')"
ver="$(sed -n 's/^version: \([^+]*\)+.*/\1/p' pubspec.yaml | tr -d '\r')"; [ -n "$ver" ]
flutter test
flutter build apk --release --target-platform android-arm64,android-arm
apk=build/app/outputs/flutter-apk/app-release.apk
signer="$(ls -d "$sdk"/build-tools/*/lib/apksigner.jar | sort -V | tail -1)"
cert="$(java -jar "$signer" verify --print-certs "$apk")"
echo "$cert" | grep -q 'CN=LARIS' || { echo "This build is not signed with the LARIS key:"; echo "$cert"; exit 1; }
rm -rf build/download; mkdir -p build/download
name="LARIS-Android-$ver.apk"; cp "$apk" "build/download/$name"
sum="$(sha256sum "build/download/$name" | cut -d' ' -f1)"
printf '{"version": "%s", "name": "%s", "size": %s, "sha256": "%s"}\n' "$ver" "$name" "$(wc -c < "build/download/$name" | tr -d ' ')" "$sum" > build/download/latest.json
echo "$cert" | grep 'SHA-256'; cat build/download/latest.json
