#!/bin/sh
# Host-side fail-closed regression test for rootfs-perm-gate.py (task-42).
# Uses the preserved baseline squashfs (extracted to /tmp) so it never touches
# the device or the build tree.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
GATE="$HERE/rootfs-perm-gate.py"
UNSQ="${UNSQUASHFS4:-/vol1/1000/AI/DSH/lede/sp970/build/msm8916-openwrt/openwrt/staging_dir/host/bin/unsquashfs4}"
BASE="${BASE_ROOTFS_IMG:-/vol1/1000/AI/DSH/lede/sp970/out/sp970-25.12.6-r10/msm8916-openwrt-msm89xx-msm8916-generic-sp970-squashfs-system.img}"
[ -f "$BASE" ] || { echo "FAIL: baseline image missing: $BASE"; exit 2; }
T=$(mktemp -d /tmp/sp970-gate-test.XXXXXX) || exit 2
trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
ok() { PASS=$((PASS+1)); echo "  ok   $*"; }
bad() { FAIL=$((FAIL+1)); echo "  FAIL $*"; }
expect_fail() { # desc path mode
  old=$(stat -c %a "$2")
  chmod "$3" "$2"
  if "$GATE" check "$T/root" >/dev/null 2>&1; then bad "gate accepted $1"; else ok "gate rejects $1"; fi
  chmod "$old" "$2"
}
"$UNSQ" -d "$T/root" "$BASE" >/dev/null 2>&1
if "$GATE" check "$T/root" >/dev/null 2>&1; then bad "baseline 0700 tree should fail"; else ok "baseline 0700 tree rejected"; fi
"$GATE" fix "$T/root" >/dev/null
if "$GATE" check "$T/root" >/dev/null 2>&1; then ok "fixed tree passes pre-mksquashfs gate"; else bad "fixed tree failed gate"; fi
for spec in "bin 755" "sbin/ubusd 755" "bin/busybox 755" "sbin/procd 755" \
            "etc/shadow 600" "etc/config/sp970-sim-init 600" "etc/dropbear 700" \
            "etc/ppp/chap-secrets 600"; do
  set -- $spec
  m=$(stat -c %a "$T/root/$1" 2>/dev/null || true)
  [ "$m" = "$2" ] && ok "/$1 mode $m" || bad "/$1 mode $m != $2"
done
m=$(stat -c %a "$T/root"); [ "$m" = 755 ] && ok "/ mode 755" || bad "/ mode $m != 755"
m=$(stat -c %a "$T/root/root"); [ "$m" = 700 ] && ok "/root mode 700" || bad "/root mode $m != 700"
m=$(stat -c %a "$T/root/tmp"); [ "$m" = 1777 ] && ok "/tmp mode 1777" || bad "/tmp mode $m != 1777"
m=$(stat -c %a "$T/root/etc/passwd"); [ "$m" = 644 ] && ok "/etc/passwd mode 644" || bad "/etc/passwd mode $m != 644"
for u in "$T"/root/usr/share/hostap/*.uc; do
  [ -e "$u" ] || continue
  rel=${u#"$T/root/"}
  m=$(stat -c %a "$u"); [ "$m" = 755 ] && ok "/$rel mode 755" || bad "/$rel mode $m != 755"
done
# fail-closed mutations
expect_fail "0755 root dir" "$T/root" 700
expect_fail "/sbin/ubusd 0700" "$T/root/sbin/ubusd" 700
expect_fail "/sbin/procd 0700" "$T/root/sbin/procd" 700
expect_fail "/etc/shadow 0644" "$T/root/etc/shadow" 644
expect_fail "/etc/config file 0644" "$T/root/etc/config/sp970-sim-init" 644
expect_fail "/root 0755" "$T/root/root" 755
expect_fail "/tmp 0755" "$T/root/tmp" 755
expect_fail "/etc/dropbear 0755" "$T/root/etc/dropbear" 755
expect_fail "/etc/init.d/boot 0644" "$T/root/etc/init.d/boot" 644
expect_fail "hostap .uc 0644" "$T/root/usr/share/hostap/common.uc" 644
# post-mksquashfs gate: good tree passes check-image; broken tree fails
MKS="${MKSQUASHFS4:-/vol1/1000/AI/DSH/lede/sp970/build/msm8916-openwrt/openwrt/staging_dir/host/bin/mksquashfs4}"
if [ -x "$MKS" ]; then
  "$MKS" "$T/root" "$T/good.sqfs" -nopad -noappend -root-owned -comp xz -Xpreset 9 -Xe -Xlc 0 -Xlp 2 -Xpb 2 -b 256k -no-xattrs -block-readers 4 -small-readers 4 >/dev/null 2>&1
  if "$GATE" check-image --unsquashfs "$UNSQ" "$T/good.sqfs" >/dev/null 2>&1; then ok "post-mksquashfs check-image passes good image"; else bad "post-mksquashfs check-image failed good image"; fi
  chmod 700 "$T/root/sbin/ubusd"
  "$MKS" "$T/root" "$T/bad.sqfs" -nopad -noappend -root-owned -comp xz -Xpreset 9 -Xe -Xlc 0 -Xlp 2 -Xpb 2 -b 256k -no-xattrs -block-readers 4 -small-readers 4 >/dev/null 2>&1
  if "$GATE" check-image --unsquashfs "$UNSQ" "$T/bad.sqfs" >/dev/null 2>&1; then bad "post-mksquashfs check-image accepted broken image"; else ok "post-mksquashfs check-image rejects broken image"; fi
  chmod 755 "$T/root/sbin/ubusd"
else
  bad "mksquashfs4 missing; post-image test skipped"
fi
echo "rootfs-perm-gate tests: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
