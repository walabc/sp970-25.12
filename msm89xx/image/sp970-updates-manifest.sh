#!/bin/sh
# Emit the package manifest for the baked self-contained rootfs.
set -eu
HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
tar -xOzf "$HERE/sp970-updates-payload.tar.gz" ./meta/installed | awk '
/^P:/ { p = substr($0, 3); next }
/^V:/ { v = substr($0, 3); if (p != "") { print p " - " v; p = "" } }
' | sort
