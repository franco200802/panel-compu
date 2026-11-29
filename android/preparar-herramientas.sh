#!/usr/bin/env bash
# Baja (una sola vez) Java 17 de Microsoft y las herramientas de linea de comandos de Android de Google
# a la carpeta ./herramientas. No instala nada en Windows: para borrarlo alcanza con borrar la carpeta.
# sdkmanager te va a mostrar la licencia del SDK de Android para que la leas y aceptes vos.
set -euo pipefail
B="$(cd "$(dirname "$0")" && pwd)"; T="$B/herramientas"; mkdir -p "$T/dl"; cd "$T"
W() { cygpath -w "$1"; }
[ -d jdk ] || { curl -fSL -o dl/jdk.zip "https://aka.ms/download-jdk/microsoft-jdk-17-windows-x64.zip"; unzip -q dl/jdk.zip -d .; mv jdk-17* jdk; }
if [ ! -d sdk/cmdline-tools/latest ]; then
  curl -fSL -o dl/cmdline.zip "https://dl.google.com/android/repository/commandlinetools-win-13114758_latest.zip"
  mkdir -p sdk/cmdline-tools && unzip -q dl/cmdline.zip -d sdk/cmdline-tools && mv sdk/cmdline-tools/cmdline-tools sdk/cmdline-tools/latest
fi
export JAVA_HOME="$(W "$T/jdk")"; export PATH="$T/jdk/bin:$PATH"
SM="$(W "$T/sdk/cmdline-tools/latest/bin/sdkmanager.bat")"
cmd //c "$SM" --sdk_root="$(W "$T/sdk")" --licenses
cmd //c "$SM" --sdk_root="$(W "$T/sdk")" "build-tools;34.0.0" "platforms;android-34" "platform-tools"
echo "Listo. Ahora corre ./build.sh"
