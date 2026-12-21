#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""SP970 OpenWrt 25.12 rootfs permission fixer + fail-closed gate (task-42).

Why this exists
---------------
The 25.12 worktree source files and the rootfs assembly environment were
0700 (hidden by git core.filemode=false).  The resulting rootfs had `/`,
`/bin`, `/sbin`, `/lib`, busybox, procd and ubusd at 0700, so procd (as user
ubus, uid 81) could not traverse `/` or exec `/sbin/ubusd` and normal boot
hung at `procd: - ubus -`.

Policy (per path, never a blanket chmod -R a+rX):
  * root dir 0755, all other directories 0755 except /root 0700 and /tmp 1777
  * regular files: ELF binaries and shebang scripts 0755, data files 0644
  * sensitive paths are tightened instead of taking the general rule:
      /etc/shadow*, /etc/gshadow*                 0600
      /etc/config/* (files; dir 0755)             0600
      /etc/dropbear (dir 0700) / files below      0600
      /etc/ppp/{chap,pap}-secrets                 0600
      /etc/ssl/private (dir 0700) / files below   0600
      private-key-like names (*_key, *.key,       0600
        *.p12, *.pfx, ssh_host_*_key; *.pub 0644)
      /etc/apk/keys/*.pem (public keys)           0644
      /root                                       0700
      /tmp                                        1777
      /dev/console                                0600
  * symlinks are never chmod'ed

Usage:
  rootfs-perm-gate.py fix        DIR     # normalize modes after rootfs assembly
  rootfs-perm-gate.py check      DIR     # fail-closed pre-mksquashfs gate
  rootfs-perm-gate.py check-image IMG     # extract squashfs + check (post gate)
"""

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

PRIVATE_RE = re.compile(
    r"(^|/)(id_(rsa|dsa|ecdsa|ed25519)(\.pub)?|ssh_host_[^/]*_key(\.pub)?|"
    r"[^/]*_key|[^/]*\.key|[^/]*\.p12|[^/]*\.pfx)$"
)
REQUIRED_DIRS = [
    "", "bin", "sbin", "lib", "etc", "usr", "usr/bin", "usr/sbin", "usr/lib",
    "lib/preinit", "etc/init.d", "etc/rc.d", "lib/firmware", "usr/libexec",
]
REQUIRED_EXEC = [
    "bin/busybox", "sbin/ubusd", "sbin/procd", "etc/init.d/boot",
]
DATA_0644 = ["etc/passwd", "etc/group"]
CONFIG_DIR = "etc/config"


def is_exec_content(path):
    try:
        with open(path, "rb") as f:
            head = f.read(4)
    except OSError:
        return False
    return head.startswith(b"#!") or head == b"\x7fELF"


def sensitive_mode(rel, st):
    """Return (mode, policy) for policy-tightened paths, else None."""
    kind_dir = stat.S_ISDIR(st.st_mode)
    if rel == "dev/console":
        return 0o600, "sensitive-dev-console"
    if rel in ("etc/shadow", "etc/shadow-", "etc/gshadow", "etc/gshadow-"):
        return 0o600, "sensitive-shadow"
    if rel == CONFIG_DIR:
        return None, None
    if rel.startswith(CONFIG_DIR + "/"):
        return (0o755, "sensitive-config-dir") if kind_dir else (0o600, "sensitive-config-file")
    if rel in ("etc/ppp/chap-secrets", "etc/ppp/pap-secrets"):
        return 0o600, "sensitive-ppp-secrets"
    if rel == "etc/dropbear":
        return 0o700, "sensitive-dropbear-dir"
    if rel.startswith("etc/dropbear/"):
        return (0o700 if kind_dir else 0o600), "sensitive-dropbear"
    if rel == "etc/ssl/private":
        return 0o700, "sensitive-ssl-private"
    if rel.startswith("etc/ssl/private/"):
        return (0o700 if kind_dir else 0o600), "sensitive-ssl-private"
    if rel.startswith("etc/apk/keys/") and rel.endswith(".pem"):
        return 0o644, "sensitive-apk-public-key"
    if not kind_dir and PRIVATE_RE.search("/" + rel):
        if rel.endswith(".pub"):
            return 0o644, "sensitive-public-key"
        return 0o600, "sensitive-private-key"
    return None, None


def wanted_mode(rel, st):
    """Desired mode for one non-symlink path (rel '' = root itself)."""
    if rel == "":
        return 0o755, "root-dir"
    m, p = sensitive_mode(rel, st)
    if m is not None:
        return m, p
    if stat.S_ISDIR(st.st_mode):
        if rel == "root":
            return 0o700, "sensitive-root-dir"
        if rel == "tmp":
            return 0o1777, "tmp-dir"
        return 0o755, "dir"
    if stat.S_ISCHR(st.st_mode) or stat.S_ISBLK(st.st_mode):
        return 0o600, "device"
    if stat.S_ISREG(st.st_mode):
        # /usr/share/hostap/*.uc are loaded by hostapd/wifi-scripts; the SP970
        # field test requires all of them executable (even those without a
        # shebang, e.g. common.uc/hostapd.uc/wpa_supplicant.uc).
        if rel.startswith("usr/share/hostap/") and rel.endswith(".uc"):
            return 0o755, "hostap-uc"
        if is_exec_content(os.path.join(CURRENT_ROOT, rel)):
            return 0o755, "exec"
        return 0o644, "data"
    return stat.S_IMODE(st.st_mode), "other"


CURRENT_ROOT = ""


def walk_paths(root):
    root_st = os.lstat(root)
    yield "", root_st
    for dp, dn, fn in os.walk(root):
        dn.sort()
        for n in sorted(dn + fn):
            p = os.path.join(dp, n)
            rel = os.path.relpath(p, root)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            yield rel, st


def do_fix(root):
    global CURRENT_ROOT
    CURRENT_ROOT = root
    changed = total = 0
    for rel, st in walk_paths(root):
        if stat.S_ISLNK(st.st_mode):
            continue
        total += 1
        p = root if rel == "" else os.path.join(root, rel)
        want, _policy = wanted_mode(rel, st)
        old = stat.S_IMODE(st.st_mode)
        if old != want:
            os.chmod(p, want)
            changed += 1
    print(f"rootfs-perm-gate: fix {root}: {total} entries, {changed} mode(s) normalized")
    return 0


def check_tree(root, label):
    global CURRENT_ROOT
    CURRENT_ROOT = root
    problems = []

    def bad(msg):
        if len(problems) < 200:
            problems.append(msg)

    if not os.path.isdir(root):
        print(f"rootfs-perm-gate: FAIL {label}: not a directory: {root}", file=sys.stderr)
        return 1

    entries = {}
    for rel, st in walk_paths(root):
        entries[rel] = st

    # 1. required directories and executables
    for rel in REQUIRED_DIRS:
        st = entries.get(rel)
        if st is None:
            if rel in ("", "bin", "sbin", "lib", "etc", "usr"):
                bad(f"missing required directory /{rel}")
            continue
        if not stat.S_ISDIR(st.st_mode):
            bad(f"/{rel} is not a directory")
            continue
        mode = stat.S_IMODE(st.st_mode)
        if mode != 0o755:
            bad(f"/{rel} directory mode {mode:04o} != 0755")
    for rel in REQUIRED_EXEC + ["sbin/init"]:
        st = entries.get(rel)
        if st is None:
            if rel in REQUIRED_EXEC:
                bad(f"missing required executable /{rel}")
            continue
        mode = stat.S_IMODE(st.st_mode)
        if not stat.S_ISREG(st.st_mode) or mode != 0o755:
            bad(f"/{rel} mode {mode:04o} (want regular file 0755)")

    # 2. non-root access for procd -> ubus user -> /sbin/ubusd
    for rel in ("", "bin", "sbin", "lib", "sbin/ubusd", "bin/busybox"):
        st = entries.get(rel)
        if st is None:
            continue
        if not (stat.S_IMODE(st.st_mode) & 0o001):
            bad(f"/{rel} lacks other-execute/traverse bit (mode {stat.S_IMODE(st.st_mode):04o}); user ubus cannot use it")

    # 3. all directories / files / devices policy
    for rel, st in entries.items():
        if stat.S_ISLNK(st.st_mode):
            continue
        mode = stat.S_IMODE(st.st_mode)
        want, policy = wanted_mode(rel, st)
        if mode != want:
            bad(f"/{rel} mode {mode:04o} != {want:04o} (policy {policy})")
        if stat.S_ISREG(st.st_mode) and (mode & 0o022):
            bad(f"/{rel} mode {mode:04o} is group/world-writable")

    # 4. explicit data / sensitive checks (redundant with policy but clear evidence)
    for rel in DATA_0644:
        st = entries.get(rel)
        if st and stat.S_IMODE(st.st_mode) != 0o644:
            bad(f"/{rel} mode {stat.S_IMODE(st.st_mode):04o} != 0644")
    for rel in ("etc/apk/keys/public-key.pem", "etc/apk/keys/openwrt-25.12.pem"):
        st = entries.get(rel)
        if st and stat.S_IMODE(st.st_mode) != 0o644:
            bad(f"/{rel} mode {stat.S_IMODE(st.st_mode):04o} != 0644")
    hostap_uc = [r for r in entries if r.startswith("usr/share/hostap/") and r.endswith(".uc")]
    for rel in hostap_uc:
        st = entries[rel]
        if not stat.S_ISREG(st.st_mode) or stat.S_IMODE(st.st_mode) != 0o755:
            bad(f"/{rel} mode {stat.S_IMODE(st.st_mode):04o} != 0755 (hostap uc)")

    if problems:
        print(f"rootfs-perm-gate: FAIL {label}: {len(problems)} violation(s):", file=sys.stderr)
        for x in problems[:80]:
            print("  -", x, file=sys.stderr)
        return 1
    files = sum(1 for r, s in entries.items() if stat.S_ISREG(s.st_mode))
    dirs = sum(1 for r, s in entries.items() if stat.S_ISDIR(s.st_mode))
    print(f"rootfs-perm-gate: PASS {label}: {dirs} dirs, {files} files; "
          f"/=0755 /bin=0755 /sbin=0755 /lib=0755 ubusd=0755 shadow=0600 config/*=0600 root=0700")
    return 0


def find_unsquashfs(explicit=None):
    cands = []
    if explicit:
        cands.append(explicit)
    if os.environ.get("UNSQUASHFS4"):
        cands.append(os.environ["UNSQUASHFS4"])
    here = os.path.dirname(os.path.abspath(__file__))
    # openwrt/target/linux/msm89xx/image/rootfs-perm-gate.py -> openwrt/staging_dir/host/bin
    p = here
    for _ in range(6):
        p = os.path.dirname(p)
        cands.append(os.path.join(p, "staging_dir", "host", "bin", "unsquashfs4"))
    w = shutil.which("unsquashfs4")
    if w:
        cands.append(w)
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def check_image(image, unsquashfs=None):
    tool = find_unsquashfs(unsquashfs)
    if not tool:
        print("rootfs-perm-gate: FAIL: unsquashfs4 not found", file=sys.stderr)
        return 1
    if not os.path.isfile(image):
        print(f"rootfs-perm-gate: FAIL: image missing: {image}", file=sys.stderr)
        return 1
    # Extract under /tmp (container overlay): extracting onto the /repo
    # bind-mounted btrfs volume made unsquashfs4 leave every regular file at
    # 0755 in this environment, which defeats the post-mksquashfs mode check.
    gate_tmp = os.environ.get("SP970_PERM_GATE_TMPDIR", "/tmp")
    tmp = tempfile.mkdtemp(prefix="sp970-perm-gate-", dir=gate_tmp)
    root = os.path.join(tmp, "root")
    try:
        # Build containers in CI are non-root.  squashfs-tools 4.7 tries to
        # create the /dev/console character node and aborts with "not
        # superuser" before checking the mode metadata.  Device-node creation
        # errors are non-fatal for the permission gate: extract everything
        # else with -ignore-errors and still fail on malformed images.
        r = subprocess.run([tool, "-ignore-errors", "-no-exit-code", "-no-xattrs",
                            "-d", root, image],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                           text=True)
        if r.returncode != 0:
            print(f"rootfs-perm-gate: FAIL: unsquashfs4 rc={r.returncode}: {r.stderr[-500:]}",
                  file=sys.stderr)
            return 1
        return check_tree(root, f"image {image}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["fix", "check", "check-image"])
    ap.add_argument("target")
    ap.add_argument("--unsquashfs", default=None)
    args = ap.parse_args()
    if args.action == "fix":
        return do_fix(args.target)
    if args.action == "check":
        return check_tree(args.target, f"tree {args.target}")
    return check_image(args.target, args.unsquashfs)


if __name__ == "__main__":
    sys.exit(main())
