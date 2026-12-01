#!/usr/bin/env bash
# v4 live check without a model (WSL, run detached in tmux): starts simulation + MoveIt, runs m_v4_scripted.py, stops everything.
# usage: run_v4_scripted.sh <name> [case,case,...]       LABEL: demonstration only, not evaluated, not for the paper.
NAME=${1:?name}; CASES=$2
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=231 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST PYTHONDONTWRITEBYTECODE=1
./stop_sim.sh > /dev/null
trap './stop_sim.sh > /dev/null' EXIT
./tmux_sim.sh "$NAME"; ./tmux_moveit.sh "$NAME"
for i in $(seq 1 90); do
  if grep -q "Configured and activated gripper_controller" "runs/$NAME/gripper_spawner.log" 2>/dev/null && grep -q "You can start planning now" "runs/${NAME}_moveit.log" 2>/dev/null; then break; fi
  sleep 2
done
sleep 5
mkdir -p rehearsals
./run_py.sh ${SCRIPT:-m_v4_scripted.py} "runs/$NAME/gz_partition.txt" "rehearsals/${NAME}.json" $CASES 2>&1 | tee "rehearsals/${NAME}.log"
echo SCRIPTED_DONE >> "rehearsals/${NAME}.log"
