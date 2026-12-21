#!/bin/sh
# Keep the package/firmware update notifier enabled.  Hotfix listings are
# filtered to installed packages by msm89xx-firmware-upgrade, so the banner
# only appears when a real update for this image exists.
[ -x /etc/init.d/update-notify ] && /etc/init.d/update-notify enable
exit 0
