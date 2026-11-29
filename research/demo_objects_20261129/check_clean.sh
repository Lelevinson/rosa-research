#!/usr/bin/env bash
pkill -f "gz sim" ; sleep 2; pkill -9 -f "gz sim -s"; sleep 1
echo left: $(ps -eo cmd | grep -E "gz sim|ros2_control_node|move_group|lab_tunnel|parameter_bridge" | grep -v grep | grep -v check_clean | wc -l)
echo sessions: $(tmux ls 2>/dev/null | wc -l)
