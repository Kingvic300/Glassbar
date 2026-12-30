#!/bin/sh
# Starts glassbar and brings it back if it ever stops by accident. Gives up only after 5 quick stops in a row.
G=$(dirname "$(realpath "$0")"); n=0
while [ $n -lt 5 ]; do
    t=$(date +%s); python3 "$G/glassbar.py" && break
    [ $(($(date +%s) - t)) -gt 60 ] && n=0; n=$((n + 1)); sleep 1
done
