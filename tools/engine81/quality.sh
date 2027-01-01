set -eu
B=build/engine81
python3 -m http.server 19180 --bind 127.0.0.1 -d "$B/pair/control" >$B/control.log 2>&1 & base=$!
python3 -m http.server 19181 --bind 127.0.0.1 -d "$B/pair/$1" >$B/map.log 2>&1 & new=$!
trap 'kill "$base" "$new"' EXIT
node tools/engine80/quality.cjs "$2" 19180 19181
