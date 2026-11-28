#!/bin/sh
# Launches the real headless Chrome with every non-loopback request blackholed.
#
# The motion renderer runs model-written HTML. Hostnames resolve to nothing, and any
# literal IP is sent to a dead proxy (loopback bypasses the proxy by default), so the page
# can reach the local file server and nothing else. MOTION_REAL_CHROME is set by the
# renderer to the actual browser binary.
exec "$MOTION_REAL_CHROME" \
  "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1" \
  "--proxy-server=http://127.0.0.1:9" \
  "$@"
