#!/usr/bin/env bash
# T-5962 fixture: print the crontab the framework wrote into a consumer before the cron
# registry existed. Rendered from the template still in audit.sh (_cron_generate_source),
# so the fixture cannot drift from what consumers really have.
# usage: t5962-old-crontab.sh <project_root>
set -euo pipefail
root="$1"
audit="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/agents/audit/audit.sh"
sed -n '/<< CRONEOF$/,/^CRONEOF$/p' "$audit" | sed '1d;$d' | sed \
    -e "s|\$CRON_SOURCE|$root/.context/cron/agentic-audit.crontab|g" \
    -e "s|\$CRON_INSTALL|/etc/cron.d/agentic-audit-x|g" \
    -e "s|\$PROJECT_ROOT|$root|g" \
    -e "s|\$CONTEXT_DIR|$root/.context|g" \
    -e "s|\$FW_PATH|$root/.agentic-framework/bin/fw|g"
