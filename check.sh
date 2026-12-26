#!/bin/sh
# Everything, fixed seeds, one command. The last three steps need ROS 2 Jazzy with nav2_route; without it they are skipped.
#   ./check.sh          tests, dev cases, real Route Server checks, thirteen pretend drives (about 25 minutes on 4 cores)
#   ./check.sh quick    only the tests (seconds)
#   ./check.sh final    the unseen set too. Do not tune on it.
cd "$(dirname "$0")" || exit 1
PY=${PYTHON:-python3}
$PY -m pytest -q tests || exit 1
[ "$1" = quick ] && exit 0
bad=0
$PY -m experiments.run dev || bad=1
[ "$1" = final ] && { $PY -m experiments.run final || bad=1; }
if $PY -c "import rclpy, nav2_msgs.action" 2>/dev/null; then
  $PY ros/check_server.py || bad=1
  $PY ros/drives.py || bad=1
  $PY ros/check_launch.py || bad=1
else
  echo "no ROS 2 with Nav2 here: Route Server checks skipped"
fi
[ $bad = 0 ] && echo "EVERYTHING HOLDS" || echo "SOMETHING FAILS, see above. Known failures: docs/results.md"
exit $bad
