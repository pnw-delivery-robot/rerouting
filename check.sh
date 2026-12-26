#!/bin/sh
# Everything, fixed seeds, one command. Needs ROS 2 Jazzy with nav2_route for the last two steps; skips them without it.
#   ./check.sh          tests, dev cases, real Route Server checks, twelve pretend drives (about 15 minutes on 4 cores)
#   ./check.sh final    the last held-out set too. Do not tune on it.
#   CAMPUS_GRAPH=/path/to/new.geojson python -m harness.run dev     the same cases on another map
cd "$(dirname "$0")" || exit 1
bad=0
python -m pytest -q tests || bad=1
python -m harness.run dev || bad=1
[ "$1" = final ] && { python -m harness.run final || bad=1; }
if python -c "import rclpy, nav2_msgs" 2>/dev/null; then
  python ros/check_server.py || bad=1
  for c in quiet learned blocked two_blocks crowd_ahead log_only stop_and_go estop position_lost beside_the_line new_goal server_dies; do python ros/fake_drive.py $c > results/drive_$c.json || bad=1; done
else
  echo "no ROS 2 here: Route Server checks skipped"
fi
[ $bad = 0 ] && echo "ALL PASS LINES HOLD" || echo "SOME PASS LINES FAIL (see above)"
exit $bad
