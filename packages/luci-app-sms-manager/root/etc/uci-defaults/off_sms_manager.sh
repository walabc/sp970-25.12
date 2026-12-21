#!/bin/sh
# Keep the SMS Manager service enabled on SP970.  The original vendor script
# stopped and disabled it on first boot, which left readport empty and made
# LuCI show "please configure SMS reading modem first".  The LED daemon is
# also the readport keeper; the UI needs it to follow ModemManager indices.
exit 0
