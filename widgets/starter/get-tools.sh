#!/bin/bash
# get-tools.sh <folder> : downloads the build tools (about 250 MB) from Google's and Maven Central's own repositories and checks each checksum.
set -euo pipefail
mkdir -p "$1"; cd "$1"
case "$(uname -s)" in Darwin) OS=osx;; Linux) OS=linux;; *) echo "Use macOS or Linux"; exit 1;; esac
G=https://dl.google.com/dl/android/maven2/com/android/tools; R=https://repo1.maven.org/maven2/org/robolectric/android-all
A=9.5.3-16666295; P=9.5.3; D=9.6.3
V=$(curl -sf "$R/maven-metadata.xml" | grep -oE '<version>13-robolectric[^<]+' | sed 's/<version>//' | tail -1)
get(){ [ -f "$1" ] || curl -sfLo "$1.part" "$2"; [ -f "$1" ] || mv "$1.part" "$1"
  [ "$(curl -sf "$2.sha1" | cut -c1-40)" = "$(shasum "$1" | cut -c1-40)" ] && echo "$1 checksum ok" || { echo "$1: checksum does not match"; rm -f "$1"; exit 1; }; }
get aapt2.jar "$G/build/aapt2/$A/aapt2-$A-$OS.jar" & a=$!; get r8.jar "$G/r8/$D/r8-$D.jar" & b=$!
get apksig.jar "$G/build/apksig/$P/apksig-$P.jar" & c=$!; get android13.jar "$R/$V/android-all-$V.jar" & d=$!
wait $a; wait $b; wait $c; wait $d
unzip -qo aapt2.jar aapt2; chmod +x aapt2; echo "tools ready in $PWD"
