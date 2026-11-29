#!/usr/bin/env bash
# Fabrica Panel.apk sin Android Studio ni Gradle: aapt2 -> javac -> d8 -> zipalign -> apksigner.
# Antes: correr ./preparar-herramientas.sh una vez (baja Java y las herramientas de Android a ./herramientas).
# Uso (Git Bash en Windows): ./build.sh   -> deja Panel.apk en esta carpeta.
set -euo pipefail
B="$(cd "$(dirname "$0")" && pwd)"
TOOLS="${PANEL_TOOLS:-$B/herramientas}"
SDK="$TOOLS/sdk"
BT="$SDK/build-tools/34.0.0"
JAR="$SDK/platforms/android-34/android.jar"
OUT="$B/out"
W() { cygpath -w "$1"; }
export JAVA_HOME="$(W "$TOOLS/jdk")"
export PATH="$TOOLS/jdk/bin:$PATH"

[ -f "$JAR" ] || { echo "Faltan las herramientas. Corre primero ./preparar-herramientas.sh"; exit 1; }
rm -rf "$OUT" && mkdir -p "$OUT/res" "$OUT/gen" "$OUT/classes" "$OUT/dex"

echo "1/5 recursos"
"$BT/aapt2.exe" compile --dir "$(W "$B/res")" -o "$(W "$OUT/res/res.zip")"
"$BT/aapt2.exe" link -o "$(W "$OUT/base.apk")" -I "$(W "$JAR")" --manifest "$(W "$B/AndroidManifest.xml")" \
  -A "$(W "$B/assets")" --java "$(W "$OUT/gen")" --min-sdk-version 21 --target-sdk-version 34 "$(W "$OUT/res/res.zip")"

echo "2/5 compilar java"
javac -nowarn -Xlint:-options -source 8 -target 8 -encoding UTF-8 -classpath "$(W "$JAR")" -d "$(W "$OUT/classes")" \
  $(find "$B/src" "$OUT/gen" -name '*.java' -exec cygpath -w {} \;)

echo "3/5 dex"
cmd //c "$(W "$BT/d8.bat")" --release --min-api 21 --lib "$(W "$JAR")" --output "$(W "$OUT/dex")" \
  $(find "$OUT/classes" -name '*.class' -exec cygpath -w {} \;)

echo "4/5 armar apk"
python - "$(W "$OUT/base.apk")" "$(W "$OUT/dex/classes.dex")" "$(W "$OUT/unaligned.apk")" <<'PY'
import sys, shutil, zipfile
base, dex, out = sys.argv[1:]
shutil.copy(base, out)
with zipfile.ZipFile(out, 'a', zipfile.ZIP_DEFLATED) as z:
    z.write(dex, 'classes.dex')
PY
"$BT/zipalign.exe" -f -p 4 "$(W "$OUT/unaligned.apk")" "$(W "$OUT/aligned.apk")"

echo "5/5 firmar"
# La primera vez crea una llave propia en ./firma (no la subas a ningun lado: con ella se firman las actualizaciones)
mkdir -p "$B/firma"; KS="$B/firma/panel.jks"; PASSF="$B/firma/panel.jks.pass"
if [ ! -f "$KS" ]; then
  python -c "import secrets;print(secrets.token_urlsafe(18))" > "$PASSF"
  keytool -genkeypair -keystore "$(W "$KS")" -alias panel -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass "$(cat "$PASSF")" -keypass "$(cat "$PASSF")" -dname "CN=Panel" >/dev/null 2>&1
fi
cmd //c "$(W "$BT/apksigner.bat")" sign --ks "$(W "$KS")" --ks-pass "pass:$(cat "$PASSF")" --out "$(W "$B/Panel.apk")" "$(W "$OUT/aligned.apk")"
echo "LISTO: $B/Panel.apk"
