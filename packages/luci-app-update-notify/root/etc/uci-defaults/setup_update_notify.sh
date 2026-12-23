#!/bin/sh
# R5: package/firmware/hotfix update detection is disabled by default.
# The package stays installed for manual use; the daemon is not enabled.
[ -x /etc/init.d/update-notify ] && /etc/init.d/update-notify disable >/dev/null 2>&1 || true
rm -f /tmp/update-notify.json /tmp/hotfix-notify.json \
	/tmp/firmware-upgrade-notify.json /tmp/firmware-upgrade-just-upgraded.json
exit 0
