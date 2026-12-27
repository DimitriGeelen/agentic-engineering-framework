#!/usr/bin/env bash
# T-5962 fixture: print the crontab the framework wrote into a consumer before the cron
# registry existed. Rendered from the template still in audit.sh (_cron_generate_source),
# so the fixture cannot drift from what consumers really have. T-5985 took the docs job
# out of that template; consumers scheduled before still have it, so it is put back here.
# usage: t5962-old-crontab.sh <project_root> [current]   (current: today's template as is)
set -euo pipefail
root="$1"
docs_job='# Regenerate component reference docs (daily at 8:15am — T-387)\
15 8 * * * root PROJECT_ROOT="$PROJECT_ROOT" "$FW_PATH" docs --all 2>/dev/null\
'
insert_docs="/^# Retention: /i\\
$docs_job"
[ "${2:-}" != current ] || insert_docs=""
audit="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/agents/audit/audit.sh"
sed -n '/<< CRONEOF$/,/^CRONEOF$/p' "$audit" | sed '1d;$d' | sed "$insert_docs" | sed \
    -e "s|\$CRON_SOURCE|$root/.context/cron/agentic-audit.crontab|g" \
    -e "s|\$CRON_INSTALL|/etc/cron.d/agentic-audit-x|g" \
    -e "s|\$PROJECT_ROOT|$root|g" \
    -e "s|\$CONTEXT_DIR|$root/.context|g" \
    -e "s|\$FW_PATH|$root/.agentic-framework/bin/fw|g"
