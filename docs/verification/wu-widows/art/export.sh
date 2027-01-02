set -eu
cd "$(dirname "$0")"
cwebp -quiet -crop 106 12 1080 1080 -m 6 -q 92 diaochan.png -o diaochan.webp
cwebp -quiet -crop 108 82 1080 1080 -m 6 -q 92 daqiao.png -o daqiao.webp
cwebp -quiet -crop 84 68 1080 1080 -m 6 -q 92 xiaoqiao.png -o xiaoqiao.webp
