#!/bin/sh
# Bake the production7 + follow-up package updates into the clean SP970 rootfs.
# The payload is generated from the verified production7/81-update package DB:
# it contains the newer package files, the merged APK DB/world/scripts metadata
# and the obsolete-file removal list.  It contains no device configs/keys.
set -eu
ROOT="${1:?usage: sp970-bake-updates.sh ROOTFS_DIR}"
HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PAYLOAD="$HERE/sp970-updates-payload.tar.gz"
[ -f "$PAYLOAD" ] || { echo "sp970-bake-updates: payload missing: $PAYLOAD" >&2; exit 1; }
TMP="$(mktemp -d /tmp/sp970-updates81.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
tar -xzf "$PAYLOAD" -C "$TMP"
while IFS= read -r rel; do
	[ -n "$rel" ] || continue
	rm -f "$ROOT/$rel"
done < "$TMP/removed.list"
cp -a "$TMP/files/." "$ROOT/"
install -d "$ROOT/lib/apk/db" "$ROOT/lib/apk/packages" "$ROOT/etc/apk"
cp -a "$TMP/meta/installed" "$ROOT/lib/apk/db/installed"
cp -a "$TMP/meta/scripts.tar.gz" "$ROOT/lib/apk/db/scripts.tar.gz"
cp -a "$TMP/meta/triggers" "$ROOT/lib/apk/db/triggers"
cp -a "$TMP/meta/world" "$ROOT/etc/apk/world"
cp -a "$TMP/meta/pkglists/." "$ROOT/lib/apk/packages/"
rm -f "$ROOT/lib/apk/db/lock"
n="$(grep -c '^P:' "$ROOT/lib/apk/db/installed" || true)"
[ "$n" -eq 365 ] || { echo "sp970-bake-updates: DB count $n != 365" >&2; exit 1; }
[ "$(grep -c . "$ROOT/etc/apk/world" || true)" -eq 365 ] || { echo "sp970-bake-updates: world count != 365" >&2; exit 1; }
python3 "$HERE/rootfs-perm-gate.py" fix "$ROOT"
echo "sp970-bake-updates: applied self-contained package updates; DB=$n world=365"
