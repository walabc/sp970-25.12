# SP970 25.12 integrated firmware

This branch adds the SP970 board (HandsomeMod 25.12.6 base) and the following
applications to the image:

Hardware and field-validation notes: [SP970 board notes](Boards/SP970.md).

| Application | Package(s) | Upstream source |
| --- | --- | --- |
| Lucky | `lucky`, `luci-app-lucky`, `luci-i18n-lucky-zh-cn` | https://github.com/gdy666/luci-app-lucky (6a45642) |
| EasyTier | `easytier`, `luci-app-easytier`, `luci-i18n-easytier-zh-cn` | https://github.com/EasyTier/luci-app-easytier (9c51d3f) |
| homeproxy-w | `luci-app-homeproxy`, `luci-i18n-homeproxy-zh-cn`, local `sing-box114` 1.14.3 | https://github.com/walabc/homeproxy-w (aaf5be3) |
| FullCone NAT | `fullcone`, `luci-app-fullcone` (0ekk), translated Chinese UI | https://github.com/0ekk/openwrt-packages (ad6a5d0) |
| BBR | `kmod-sched-bbr` + `luci-app-bbr` (Chinese UI, default enabled) | local package, existing kernel module |
| SMS forwarding | `luci-app-smsforward` (ModemManager by default), `mailsend` for SMS Manager's email action | https://github.com/xiaoguiday/luci-app-smsforward (3d02137) |

System and LuCI default to Simplified Chinese. Chinese catalogs are included
for custom LuCI apps (`clients`, `firmware-upgrade`, `led-setup`,
`modem-watchdog`, `update-notify`, `usb-gadget`, `wifi-sta`) and for the new
applications; SMS Manager already ships `zh_Hans`.

SP970 production fixes retained from the production6/7 line: A2-pin DTB
(`msm89xx/patches/891-...`), `use_at_cfun=0`, `auto_mobile=0`, 02 preinit boot
guard, permission gate, wpad without ujail, 2.5G/2.4G defaults, early firmware
dump, embedded recovery key, SMS Manager port healing, update-notify
re-enabled with installed-package-only hotfix filtering (disabled by default again in R5).

## CI

Run the **OpenWrt Builder** workflow with `device=sp970`. It uses the repo's
`build.sh`, checks out the `luci-app-cpu-perf` submodule and uploads the
firmware artifacts. Without the `APK_SIGNING_KEY` repository secret the build
generates an ephemeral CI signing key (fine for test artifacts, not for a
published APK feed).

SMS forwarding (`luci-app-smsforward`) is installed with `device=mm` and is disabled by default until SMTP credentials are entered in LuCI; enabling without credentials would spawn failing msmtp attempts. The handler itself is installed as `/usr/bin/sms_handler.sh`.

FullCone NAT defaults to UDP-only with `wan_device=wwan0` (SP970 LTE modem); TCP and NAT66 remain disabled. Change WAN device in the Full Cone NAT page for other uplinks.

## Self-contained package updates

`msm89xx/image/sp970-updates-payload.tar.gz` is a sanitized package-update payload derived from the verified production7 + 81-update state: the changed package files for the 81 production7 updates plus libopenssl3 3.5.10, luci-compat 26.354 and msmtp 1.8.34, obsolete-file removals and merged APK metadata (365 packages after removing Tailscale/WireGuard/WOL/BBR-LuCI/standalone-fullcone, world and scripts archive; the R5 payload carries 366 packages after adding kmod-veth). The FullCone NAT controls are embedded into the LuCI firewall zones page by the payload's patched zones.js and ACL. No device configs, root hashes, wireless keys or host keys are included. On every squashfs image build for msm89xx, `Image/mkfs/squashfs-common` invokes `sp970-bake-updates.sh` (openwrt patch 815), which overlays this payload into the fresh rootfs before the permission gate and mksquashfs. The resulting clean image therefore carries the updated package versions without requiring a p15 overlay.

Tailscale guard scripts, WireGuard protocol/legacy assets, WOL and the BBR LuCI page were removed from the R4 build; only the kernel BBR baseline remains.

R5: self-contained payload carries the dbus 1.16.2-r5 family update; update-notify is disabled by default and removed its auto-enable uci-defaults action; kmod-veth is included for the post-flash LAN-side network-namespace migration.

R6: rebased to OpenWrt 25.12.7 (`version 25.12.7-r1`), kernel 6.12.122,
dropbear 2026.95-r2, and refreshed the baked payload for the new base.
`time-sync` now passes `--device-open-proxy` to qmicli, preventing the
boot-time QMI port-steal / ModemManager re-enumeration loop. The image
contains 366 packages and only the 6.12.122 kernel module tree.

Known field issues found on the R5 deployment:

- [time-sync direct QMI open causes ModemManager re-enumeration](https://github.com/walabc/sp970-25.12/issues/1)
- [LTE carrier NAT remains symmetric with FullCone rules active](https://github.com/walabc/sp970-25.12/issues/2)
