#!/bin/sh
# Native screens from the Debug build in the iPhone 17 simulator (1206 x 2622, 3x). Run from pitch/film/.
D=33DCDA4C-35D0-4783-A925-ECF9E46D9FBD
B=app.summit.alpine
OUT=footage/app
shot() { # shot <walk screen> <wait s> [more waits]
  s=$1; shift; n=0
  if [ "$s" = home ]; then xcrun simctl launch --terminate-running-process $D $B; else xcrun simctl launch --terminate-running-process $D $B -walk "$s"; fi
  for w in "$@"; do sleep "$w"; n=$((n+1)); xcrun simctl io $D screenshot "$OUT/$s-$n.png" >/dev/null 2>&1; echo "$s-$n $(date +%T)"; done
}
for job in "$@"; do eval "shot $job"; done
