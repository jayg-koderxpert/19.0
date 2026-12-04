#!/bin/bash
# Mandatory upgrade test, kx_dashboard_designer 19.0.1.0.0 -> 19.0.1.1.0
# (spec section 6.5, TEST_PLAN_OUTLINE section 5).
#
#   run_upgrade_test.sh <ce|ee> <work dir> [http port]
#
# 1. installs 1.0.0 from the git copy through a scratch addons folder that
#    holds only the 1.0.0 module (plus the wallboard module and Report Builder),
# 2. builds a fixture through the 1.0.0 API and snapshots ids and figures,
# 3. upgrades to 1.1.0 through a second scratch folder (zero ERROR lines and
#    zero tracebacks allowed in the upgrade log),
# 4. installs 1.1.0 fresh in another database to compare the rule sets,
# 5. asserts ids, owners, menus, audiences, rules and figures,
# 6. runs both test suites on the upgraded database,
# 7. uninstalls on a copy and checks for orphan menus and leftover tables.
# Databases: kx_dashboard_v2_upg_<ed>, kx_dashboard_v2_fresh_<ed>,
# kx_dashboard_v2_upg_<ed>_uninstall. They are dropped first.
set -u
EDITION=$1; WORK=$2; PORT=${3:-8342}
ODOO=${ODOO:-/home/nikunj/Documents/workspace/V19/odoo}
GIT=${GIT:-/home/nikunj/Documents/workspace/kx_custom_v19/git_custom_modules/kx_demo_19_community}
NEW=${NEW:-/home/nikunj/Documents/workspace/kx_custom_v19/v19_tools_migrated/kx_dashboard_designer}
ENTERPRISE=${ENTERPRISE:-/home/nikunj/Cursor/enterprise}
# websocket-client, which the tour runner needs and the odoo19e venv lacks.
PYLIBS=${PYLIBS:-/tmp/claude-1000/-home-nikunj-Documents-workspace/0e0ea7c8-5623-476a-b7fd-b54a3dc9f81e/scratchpad/pylibs}
HERE=$(cd "$(dirname "$0")" && pwd)
DB=kx_dashboard_v2_upg_$EDITION
FRESH=kx_dashboard_v2_fresh_$EDITION
mkdir -p "$WORK/base100" "$WORK/new110"
ln -sfn "$GIT/kx_dashboard_designer" "$WORK/base100/kx_dashboard_designer"
for module in kx_dashboard_query_widgets kx_report_builder; do
  ln -sfn "$GIT/$module" "$WORK/base100/$module"
  ln -sfn "$GIT/$module" "$WORK/new110/$module"
done
ln -sfn "$NEW" "$WORK/new110/kx_dashboard_designer"
BASE=./addons; EXTRA=kx_dashboard_query_widgets
if [ "$EDITION" = ee ]; then BASE=./addons,$ENTERPRISE; EXTRA=$EXTRA,web_enterprise; fi
odoo() {  # odoo <addons dir> <db> <args...>
  local dir=$1 db=$2; shift 2
  (cd "$ODOO" && DASHBOARD_DESIGNER_WORK=$WORK PYTHONPATH=$PYLIBS ./odoo19e/bin/python odoo-bin -d "$db" \
     --addons-path="$BASE,$dir" --http-port=$PORT --gevent-port=$((PORT+1)) "$@")
}
shell() { local dir=$1 db=$2 script=$3; shift 3
  (cd "$ODOO" && DASHBOARD_DESIGNER_WORK=$WORK "$@" ./odoo19e/bin/python odoo-bin shell --no-http \
     -d "$db" --addons-path="$BASE,$dir" < "$script")
}
for db in $DB $FRESH ${DB}_uninstall; do dropdb --if-exists $db; done

echo "== 1. install 1.0.0 ($EDITION)"
odoo "$WORK/base100" $DB -i $EXTRA --stop-after-init > "$WORK/1_install_100.log" 2>&1
echo "== 2. fixture and snapshot"
shell "$WORK/base100" $DB "$HERE/fixture_100.py" > "$WORK/2_fixture.log" 2>&1
grep DASHBOARD_DESIGNER_FIXTURE_OK "$WORK/2_fixture.log" || { echo "fixture failed"; exit 1; }
echo "== 3. upgrade to 1.1.0"
odoo "$WORK/new110" $DB -u kx_dashboard_designer --stop-after-init > "$WORK/3_upgrade.log" 2>&1
UPGRADE_ERRORS=$(grep -cE " ERROR |Traceback" "$WORK/3_upgrade.log")
echo "upgrade log: $UPGRADE_ERRORS ERROR/Traceback lines"
grep -E "kx_dashboard_designer: " "$WORK/3_upgrade.log" | sed 's/^.*odoo.addons/  odoo.addons/'
echo "== 4. fresh 1.1.0 install for the rule comparison"
odoo "$WORK/new110" $FRESH -i kx_dashboard_designer --stop-after-init > "$WORK/4_fresh.log" 2>&1
shell "$WORK/new110" $FRESH "$HERE/rules_dump.py" env DASHBOARD_DESIGNER_RULES_FILE=rules_fresh.json | grep DASHBOARD_DESIGNER_RULES
shell "$WORK/new110" $DB "$HERE/rules_dump.py" env DASHBOARD_DESIGNER_RULES_FILE=rules_upgraded.json | grep DASHBOARD_DESIGNER_RULES
echo "== 5. assertions"
shell "$WORK/new110" $DB "$HERE/assert_110.py" > "$WORK/5_assert.log" 2>&1
grep -E "^FAIL|DASHBOARD_DESIGNER_UPGRADE" "$WORK/5_assert.log"
echo "checks passed: $(grep -c '^PASS' "$WORK/5_assert.log")"
echo "== 6. both suites on the upgraded database"
odoo "$WORK/new110" $DB -u kx_dashboard_designer --test-enable \
  --test-tags /kx_dashboard_designer,/kx_dashboard_query_widgets --stop-after-init \
  > "$WORK/6_suite.log" 2>&1
grep -E "odoo.tests.result" "$WORK/6_suite.log"
echo "tours succeeded: $(grep -c 'tour succeeded' "$WORK/6_suite.log")"
echo "tests skipped: $(grep -c ': skipped ' "$WORK/6_suite.log")"
echo "tracebacks: $(grep -c 'Traceback' "$WORK/6_suite.log")"
echo "== 7. uninstall on a copy"
createdb -T $DB ${DB}_uninstall
shell "$WORK/new110" ${DB}_uninstall "$HERE/uninstall_check.py" > "$WORK/7_uninstall.log" 2>&1
grep DASHBOARD_DESIGNER_UNINSTALL "$WORK/7_uninstall.log"
dropdb --if-exists ${DB}_uninstall
