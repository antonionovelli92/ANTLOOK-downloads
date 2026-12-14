#!/usr/bin/env bash
set -euo pipefail
tmpdir=$(mktemp -d)
cd "$tmpdir"
sdk="$ANDROID_HOME"
bt=$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d | grep -E '/[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1)
jar=$(find "$sdk/platforms" -name android.jar | grep -E '/android-[0-9]+/android.jar$' | sort -V | tail -1)
curl -fsSL --retry 3 'https://github.com/antonionovelli92/ANTLOOK-downloads/releases/download/v1.1.1/ANTLOOK-1.1.1-sorgenti.zip' -o sources.zip
echo '7731f4c73d1a190f89ad5e569f9b210553c1ed65816cc3cb79b8ee49e5273139  sources.zip' | sha256sum --check
unzip -p sources.zip 'ANTLOOK-1.1.1/legacy/storage/src/main/java/com/fsck/k9/preferences/MailCredentialProtector.kt' > MailCredentialProtector.kt
cat > AndroidManifest.xml <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="it.antlook.testvault">
    <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="36" />
    <application android:allowBackup="false" android:label="VaultCheck" />
    <instrumentation android:name="com.fsck.k9.preferences.VaultCheck" android:targetPackage="it.antlook.testvault" />
</manifest>
XML
kotlinc -cp "$jar" -include-runtime MailCredentialProtector.kt "$GITHUB_WORKSPACE/scripts/VaultCheck.kt" -d check.jar
"$bt/d8" --min-api 26 --lib "$jar" --output . check.jar
"$bt/aapt2" link -I "$jar" --manifest AndroidManifest.xml -o unsigned.apk
zip -q unsigned.apk classes.dex
"$bt/zipalign" -f 4 unsigned.apk aligned.apk
keytool -genkeypair -alias ephemeral -keystore test.jks -keyalg RSA -keysize 2048 -validity 1 -storepass android -keypass android -dname CN=Disposable
"$bt/apksigner" sign --ks test.jks --ks-pass pass:android --out "$GITHUB_WORKSPACE/vault-test.apk" aligned.apk
