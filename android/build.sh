#!/bin/bash
# Builds the test APK of demo.py for phones: bash android/build.sh
# Needs ANDROID_HOME (with platform 35, build-tools 35 and the NDK below), Java 17+
# and pip install python-for-android==2026.5.9. .github/workflows/android.yml sets all of that up.
# The result: dist/android/ClestAndPine-test.apk
set -e
cd "$(dirname "$0")/.."
ARCH=${ARCH:-arm64-v8a}
WORK=${WORK:-$HOME/clest-android}
NUMBER=${NUMBER:-1}                      # has to grow, or the phone won't take it as an update
export VERSION_python3=3.13.9 VERSION_hostpython3=3.13.9
export URL_openssl='https://github.com/openssl/openssl/releases/download/openssl-{version}/openssl-{version}.tar.gz'

# The game without what a phone has no use for, and main.py that starts it there
rm -rf "$WORK/stage"
mkdir -p "$WORK/stage" dist/android
tar c --exclude=__pycache__ --exclude='test_*.py' --exclude='*.ase' --exclude='*.aseprite' --exclude='*.before' \
    ./*.py images music ambience sounds \
    testcontent window tui items enemies quests effects | tar x -C "$WORK/stage"
rm -f "$WORK/stage/"{demo,demo_menu,demo_old,testing,quest_editor,item_editor,home_walk,export_conversations}.py
cp -r android/main.py android/phone.py android/fonts "$WORK/stage/"

HERE=$PWD
cd "$WORK"
rm -f ./*.apk
p4a apk --color never --sdk-dir "$ANDROID_HOME" --ndk-dir "$ANDROID_HOME/ndk/28.2.13676358" \
    --android-api 35 --ndk-api 24 --arch "$ARCH" --storage-dir "$WORK/store" --dist-name clest \
    --bootstrap sdl2 --requirements python3,pygame,setuptools --local-recipes "$HERE/android/recipes" \
    --add-source "$HERE/android/java" --android-entrypoint org.keptsought.LogActivity \
    --private stage --package org.keptsought.clestandpine --name 'Clest &amp; Pine' \
    --version "0.$NUMBER" --numeric-version "$NUMBER" --icon "$HERE/android/icon.png" \
    --orientation landscape --orientation landscape-reverse --presplash-color '#0C0C0C'
cp ./*.apk "$HERE/dist/android/ClestAndPine-test.apk"
