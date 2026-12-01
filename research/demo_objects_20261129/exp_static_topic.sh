#!/usr/bin/env bash
# experiment (no model): does `gz topic -e -n 1` on the pose topic return when the scene is idle? how does the stream look?  usage: exp_static_topic.sh   (WSL)
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=231 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
./cleanup_tmux.sh > /dev/null 2>&1
./tmux_sim.sh exp
for i in $(seq 1 60); do [ -s runs/exp/gz_partition.txt ] && break; sleep 1; done
sleep 75
export GZ_PARTITION=$(cat runs/exp/gz_partition.txt)
echo "partition $GZ_PARTITION"
for i in 1 2 3 4 5 6; do
  S=$(date +%s.%N)
  if timeout 10 gz topic -e -t /world/objects_world/pose/info -n 1 > /tmp/one.txt 2>&1; then R=ok; else R=TIMEOUT; fi
  E=$(date +%s.%N)
  echo "single read $i: $R $(echo "$E - $S" | bc) s, lines $(wc -l < /tmp/one.txt)"
  sleep 3
done
timeout 4 gz topic -e -t /world/objects_world/pose/info > /tmp/stream.txt 2>&1
echo "stream 4 s: lines $(wc -l < /tmp/stream.txt), header count $(grep -c '^header' /tmp/stream.txt), pose count $(grep -c '^pose' /tmp/stream.txt)"
head -12 /tmp/stream.txt
echo "..."
grep -n -m3 '^header' /tmp/stream.txt
./stop_sim.sh > /dev/null 2>&1
echo EXP_DONE
