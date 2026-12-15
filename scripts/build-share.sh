#!/usr/bin/env bash
set -euo pipefail
tmpdir=$(mktemp -d)
cd "$tmpdir"
sdk="$ANDROID_HOME"
bt=$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -type d | grep -E '/[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1)
jar=$(find "$sdk/platforms" -name android.jar | grep -E '/android-[0-9]+/android.jar$' | sort -V | tail -1)
cat > AndroidManifest.xml <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="it.antlook.attachmentfixture">
    <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="36" />
    <application android:allowBackup="false" android:label="Test files">
        <activity android:name=".Share" android:exported="true"/>
    </application>
</manifest>
XML
unzip -p "$GITHUB_WORKSPACE/sources.zip" 'ANTLOOK-*/legacy/ui/legacy/src/main/java/com/fsck/k9/ui/messagelist/MailPanelOptics.kt' | awk '/private const val SOURCE/{active=1; next} /"""/{active=0} active' > lens.agsl
test -s lens.agsl
cat > Share.java <<'JAVA'
package it.antlook.attachmentfixture;
import android.app.Activity;
import android.content.*;
import android.net.Uri;
import android.provider.MediaStore;
import java.io.*;
import java.util.ArrayList;

public class Share extends Activity {
    private Uri make(String name,String type,byte[] bytes) throws IOException {
        ContentValues fields = new ContentValues();
        fields.put(MediaStore.MediaColumns.DISPLAY_NAME,name);
        fields.put(MediaStore.MediaColumns.MIME_TYPE,type);
        Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI,fields);
        try(OutputStream out=getContentResolver().openOutputStream(uri)){out.write(bytes);}
        return uri;
    }
    @Override protected void onCreate(android.os.Bundle state) {
        super.onCreate(state);
        try {
            try(InputStream stream=getAssets().open("lens.agsl")) {
                android.graphics.RuntimeShader shader=new android.graphics.RuntimeShader(new String(stream.readAllBytes(),"UTF-8"));
                shader.setFloatUniform("frame",200f,300f,110f,200f);
                shader.setFloatUniform("radius",45f);
                android.graphics.RenderEffect.createRuntimeShaderEffect(shader,"content");
            }
            ArrayList<Uri> data = new ArrayList<>();
            data.add(make("allegato.txt","text/plain","Canale di prova".getBytes("UTF-8")));
            data.add(make("foto.png","image/png",android.util.Base64.decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",0)));
            Intent mail = new Intent(Intent.ACTION_SEND_MULTIPLE).setPackage("it.antlook.app").setType("*/*");
            mail.putParcelableArrayListExtra(Intent.EXTRA_STREAM,data);
            mail.putExtra(Intent.EXTRA_SUBJECT,"Allegati");
            mail.putExtra(Intent.EXTRA_TEXT,"Documenti https://example.test/agenda");
            mail.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivity(mail);
        } catch(Exception e){throw new RuntimeException(e);}
        finish();
    }
}
JAVA
javac -source 11 -target 11 -classpath "$jar" -d . Share.java
jar cf check.jar it
"$bt/d8" --min-api 26 --lib "$jar" --output . check.jar
"$bt/aapt2" link -I "$jar" --manifest AndroidManifest.xml -o unsigned.apk
mkdir -p assets
cp lens.agsl assets/
zip -q unsigned.apk classes.dex assets/lens.agsl
"$bt/zipalign" -f 4 unsigned.apk aligned.apk
keytool -genkeypair -alias ephemeral -keystore test.jks -keyalg RSA -keysize 2048 -validity 1 -storepass android -keypass android -dname CN=Disposable
"$bt/apksigner" sign --ks test.jks --ks-pass pass:android --out "$GITHUB_WORKSPACE/share-test.apk" aligned.apk
