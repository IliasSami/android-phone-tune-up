#!/bin/bash
# build.sh <tools folder> : makes widgets.apk. Needs Java 11 or later; no Android Studio or Gradle.
set -euo pipefail
T="$(cd "$1" && pwd)"; cd "$(dirname "$0")"; B=$(mktemp -d); trap 'rm -rf "$B"' EXIT; mkdir -p "$B"/{gen,classes,dex}
"$T/aapt2" compile --dir res -o "$B/res.zip"
"$T/aapt2" link -I "$T/android13.jar" --manifest AndroidManifest.xml --java "$B/gen" --min-sdk-version 31 --target-sdk-version 35 -o "$B/base.apk" "$B/res.zip"
find "$B/gen" src -name '*.java' > "$B/sources"
javac -nowarn --release 11 -cp "$T/android13.jar" -d "$B/classes" @"$B/sources"
find "$B/classes" -name '*.class' | sed "s/.*/'&'/" > "$B/list"
java -cp "$T/r8.jar" com.android.tools.r8.D8 --release --min-api 31 --lib "$T/android13.jar" --output "$B/dex" $(find "$B/classes" -name '*.class')
(cd "$B/dex" && zip -q "$B/base.apk" classes.dex)
if [ ! -f signing/key.p12 ]; then   # keep this folder: without it the phone refuses every update
  mkdir -p signing; chmod 700 signing; (umask 077; openssl rand -hex 24 > signing/password.txt)
  keytool -genkeypair -alias widgets -keyalg RSA -keysize 3072 -validity 10000 -dname "CN=widgets" -storetype PKCS12 -keystore signing/key.p12 -storepass:file signing/password.txt 2>/dev/null
fi
java -cp "$T/apksig.jar" tools/Sign.java "$B/base.apk" widgets.apk signing/key.p12 signing/password.txt
ls -la widgets.apk
