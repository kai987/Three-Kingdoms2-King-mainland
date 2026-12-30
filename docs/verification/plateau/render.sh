#!/bin/bash
# Reproduce into an isolated scratch directory from retained local PNGs.
set -euo pipefail
manifest=docs/verification/plateau/source-art.sha256
shasum -a 256 -c "$manifest"
out=$(mktemp -d)
echo "Comparison output: $out"
mkdir -p "$out"/{loading/{4k,refined},frontier,event-scenes}
encode() {
    local src=$1 file=$2
    shift 2
    cwebp -quiet "$@" "$src" -o "$out/$file"
    cmp "$out/$file" "game/assets/$file"
}
index=0
while read -r hash src; do
    index=$((index+1))
    case "$index" in
        1) name=river-dusk ;;
        2) name=red-fleet ;;
        3) name=spring-town ;;
        4) name=winter-beacon ;;
        5) name=huangzhong ;;
        6) name=liangshao ;;
        7) name=zhangzhung ;;
        8) encode "$src" event-scenes/historical-xiping-revolt.webp -m 5 -q 90 -resize 2172 724
           continue ;;
        *) exit 1 ;;
    esac
    if ((index <= 4)); then
        encode "$src" "loading/4k/$name.webp" -m 5 -q 90 -resize 3840 2160
        encode "$src" "loading/refined/$name.webp" -m 5 -q 86
        continue
    fi
    left=(3 447 890 1334 3 447 890)
    w=437
    if ((index == 5)); then
        left=(3 277 550 824 1097 1371 1645)
        w=267
    fi
    for i in {0..6}; do
        y=3
        if ((index != 5 && i >= 4)); then y=447; fi
        case "$i" in
            0) id=world-$name-chief ;;
            1) id=world-$name-guard ;;
            *) id=local-$name-$((i-1)) ;;
        esac
        encode "$src" "frontier/$id.webp" -q 92 -crop "${left[$i]}" "$y" "$w" "$w" -resize 224 224
    done
done < "$manifest"
test "$index" = 8
echo '30 WebP files matched.'
