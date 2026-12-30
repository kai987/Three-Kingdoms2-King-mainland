# Disaster 1.9 事件圖製作紀錄

13 張圖皆由內建 imagegen 生成，未使用 CLI 備援。原始輸出為不透明 PNG，2172 × 724 像素。用 `cwebp -quiet -q 87 -m 5 input.png -o output.webp` 編碼，沒有裁切、放大或加字。遊戲只使用下列 WebP。生成結果具有隨機性，交付檔案以 SHA-256 核對。

## 提示詞

每張圖的完整輸入由下列共同段落、一個半形空格及各自的場景段落依次組成。

Create ONE original photorealistic historical film still in an EXTRA WIDE 3:1 cinematic panorama composition, ideally 2172 x 724 pixels. Absolutely edge-to-edge image, no letterboxing, no text, no graphic elements, no captions, no modern features. Late Eastern Han China, circa 200 CE, lived-in earthen walls, thatch, unpainted timber and modest tile roofs, rough plain hemp cross-collar tunics and tied topknots, historically grounded everyday life. Epic landscape photography, emotionally authentic documentary realism, textured tactile surfaces, layered atmospheric depth, subtle analogue grain, restrained beautiful film colors, extraordinary environmental storytelling. Preserve the essential visual action in the middle horizontal third of the height so it survives panoramic crop, in the middle 60% horizontally for a mobile viewport. Wide natural landscape, dramatic weather clearly legible even small. Lower quarter unimportant ground for a later game UI overlay. No fantasy, no paintings, no modern objects, no lettering, no injury closeups.

### [weather-dust](../game/assets/event-scenes/weather-dust.webp)

Hexi Corridor, a vast ochre wall of airborne sand rolling across low mud walls and rows of bending young millet, dark copper sunlight disappearing behind a towering dust front. At center-left a field worker braces against the wind, left sleeve protecting his eyes, a laden donkey struggling beside him, loose straw blows horizontally in streaks. Distant dry mountains disappearing. Crucial dramatic sweeping scale, strong amber on brown.

### [weather-typhoon](../game/assets/event-scenes/weather-typhoon.webp)

Southeastern China, a ferocious typhoon making landfall in a Han coastal rice-farming village, dark teal sea, enormous white breaking waves crashing over a stone embankment into emerald paddies, gale-driven rain and two coastal trees bending almost horizontal, a small splintered wooden fishing craft tangled on the shore. A slate sky with turbulent clouds and a shaft of silver rim light, cold sea green palette.

### [weather-locust](../game/assets/event-scenes/weather-locust.webp)

In warm golden afternoon sunlight, a dense coherent cloud of many thousands of flying locusts sweeps across the sky and strips a wheat field down to bare stalks. In sharp focus on wheat spikes at the left and just left of center are a few anatomically realistic, clearly recognizable golden brown locusts, true scale relative to seed heads. Beyond, two tiny adult Han farmers waving a cloth in the field. Sun glints on translucent wings. Beautiful and unsettling. No gigantic monsters.

### [weather-cold](../game/assets/event-scenes/weather-cold.webp)

An abrupt polar cold front over early spring farmland in the Yellow River basin, on the edge of a village. A strong freezing gale whips through drooping green winter wheat and bends leafless willows sideways. In the middle distance, a lone adult field worker clutches a heavy quilted brown cloak close, visible plume of breath as another man tries to secure a straw mat over seedlings. Thin ice at the canal edges, dark blue-grey storm shelf front advancing with a blade of pale yellow afternoon light. No deep snow, no hail.

### [weather-hail](../game/assets/event-scenes/weather-hail.webp)

A violent summer hailstorm in a lush green field. White, opaque, irregularly round hailstones bouncing very visibly off torn broad green leaves and flattening the standing grain. Foreground leaves pierced and shredded by ice, ice pellets captured in midair and bouncing on a muddy path, splashes and a small accumulation of white balls, no snow. A farmer at center left taking cover beneath a broad tightly woven bamboo basket, green hills in the distance under a bruise-colored thundercloud. Strong directional light.

### [weather-snow](../game/assets/event-scenes/weather-snow.webp)

A heavy blizzard, northern China, tilted view across a valley buried in deep white snowdrifts. Two oxen and a wooden cart nearly buried, a couple of adults in dark heavy padded winter robes struggling through knee-deep drifts along a road between fields, collapsed straw shelter, bent snow-laden branches, distant Han hamlet barely visible through swirling flakes. High key snowy whites, soft slate-blue atmosphere with a single warm window. Clearly a paralyzing snowfall.

### [weather-frost](../game/assets/event-scenes/weather-frost.webp)

A breathlessly still cold clear sunrise over cropland. Low camera at stem height, crystalline needle hoarfrost sharply visible on delicate green grain heads and curled darkening leaves at center. Glittering ice filaments rim every green blade. A single dew drop frozen on a bent stalk, field fading to a softly focused agricultural hamlet and faint blue hills with wisps of low mist. Pale ice-blue shadows, warm delicate peach sunlight backlighting the white crystals. No snow cover, no storm, no people.

### [chronicle-sanfu](../game/assets/event-scenes/chronicle-sanfu.webp)

Guanzhong, China, summer 194. An utterly parched irrigation channel leads through the cracked loess plain towards the ancient rammed-earth walls of Chang'an on the horizon. In the middle left a weary Chinese peasant in a broad straw hat crouches to lift hard, crumbling earth, another in the distance beside a dry wooden water lift. Rows of shriveled wheat, a few skeletal willow trees and an empty wooden bucket. A white sun bleaches the hazy Qinling mountains, oppressive straw-yellow heat, earthy realism. No corn or modern crops.

### [chronicle-swarm](../game/assets/event-scenes/chronicle-swarm.webp)

Near Puyang in AD 194. Sweeping wide view of two distant camps with tents and small plain oxblood banners withdrawing on opposite sides of a ravaged plain as a gigantic cloud of locusts darkens the late afternoon sun. In middle left, a tired army quartermaster with tied topknot wearing faded indigo and leather leads an empty ox-cart away, looking back at the field of stripped grain stalks. Clear silhouettes of locusts in the middle distance. Amber and charcoal, late drought in the Central Plains. Show how a swarm can put an end to a campaign.

### [chronicle-famine](../game/assets/event-scenes/chronicle-famine.webp)

The great famine of Guanzhong in 194 AD. Humanely depict the moment of public grain relief outside a weathered city granary. Center-left, a tired Han clerk pours a very small scoop of millet into a rough ceramic bowl held by a weary middle-aged Chinese woman. Behind them, visibly empty wicker baskets and a long quiet line of adult villagers in frayed but decent robes holding bowls. Bare-bones, humane, unposed, finely detailed faces in warm ochre morning backlight through fine dust. No extreme emaciation, no gore.

### [chronicle-chibi](../game/assets/event-scenes/chronicle-chibi.webp)

Winter of 208, the military epidemic on the northern bank of the Yangtze near Red Cliffs. The left half opens under a plain tent flap on a riverbank: an adult Chinese medic in dark layered linen bends to offer a cup of water to a seated feverish adult soldier wrapped in a wool blanket, head bowed. In the background an orderly encampment of exhausted men, and a large fleet of characteristic tall wooden Han river ships moored side by side amid grey dawn mist on the broad river, red ochre wooded cliffs beyond. Warm amber brazier light indoors against cool blue jade water. No battle, no weapons, no flames on ships, no injuries.

### [chronicle-jianan](../game/assets/event-scenes/chronicle-jianan.webp)

China, winter AD 217, a literary scholar's house during the great epidemic. In a shadowed timber study opening onto a wintry courtyard, an anonymous middle-aged Chinese scholar wearing a deep blue Han robe and a period black cloth cap sits alone at a low table. His head lowered in grief, he looks at a rolled letter and several empty sitting mats with displaced cups where his friends used to sit. Beyond the doorway a healer attends a bedridden adult in the distant side chamber, warm candlelight. Pensive, elegant, subtle copper lamplight on faces, cold dawn shadows. No readable writing on anything.

### [chronicle-luoyang](../game/assets/event-scenes/chronicle-luoyang.webp)

Western Jin capital Luoyang in December AD 275. A vast deserted snow-dusted imperial avenue through the ancient capital, two tall monumental Han-Jin timber gate towers and a shut city gate beyond. A pair of adult attendants in drab grey Jin winter robes solemnly carry a fully blanketed patient on a simple bamboo litter through the empty street, a lone worried adult watches through a half-open door. Shuttered shops, small patches of snow, heavy cold winter mist, pale grey-blue dusk, three pinpoints of warm light under the eaves. A city silenced by an epidemic; dignified and understated. No visible injuries, no gore, no corpses.

## WebP SHA-256

```text
6af923dd8fcbe3a57dfcbd04b7914a7506b485d7e8bdcb72bfa7ba7cc3c750ca  game/assets/event-scenes/weather-cold.webp
9163763c636d384264848bc52ef8f4f6762202695c34d4a703d962338dfaa173  game/assets/event-scenes/weather-dust.webp
3cd9ab8946323ae2ef61c8caf1335497ce90021dad67952accbf467da3b87e51  game/assets/event-scenes/weather-frost.webp
831d2deec48fc2db77bb73a21cb7d1b549942bc683d046d790e9cee0f31d0095  game/assets/event-scenes/weather-hail.webp
7f6ec324ec7e7044fad5c026f2208195da2624edf8a832f9626a98f97901c183  game/assets/event-scenes/weather-locust.webp
26bb8382bd8ebca1e9d59a4bd29ce7bb30d04809204e69c9a850fc1cbffe1578  game/assets/event-scenes/weather-snow.webp
3db48546ba0866f55a5eb040b01f90eb8dd94a57a3da62584c2dfda39b450e65  game/assets/event-scenes/weather-typhoon.webp
e778ddee33754b6d6d4d6e5ab500b2a43f1de616f5ce0f61fe3aa214394eb36a  game/assets/event-scenes/chronicle-chibi.webp
bc6ff4fce33e4852a1dba94992adef77c671cc732f09312b3e733690b0e6e967  game/assets/event-scenes/chronicle-famine.webp
5aeb593b30a56f46babc710653a67b8f607c576a9a5e0771e910cc15533fe8d7  game/assets/event-scenes/chronicle-jianan.webp
c199fe03d4138914c48e7bb18cd7a37ed01f1a33bdbc37a0a482b5537ce3041a  game/assets/event-scenes/chronicle-luoyang.webp
0661366887b394022a85d84f6ef22f667be7a8937989c9961d9f99be51077b3c  game/assets/event-scenes/chronicle-sanfu.webp
3864811c2c4a534b917e4d4c89351a0d88a7a222a43183863c025268e512e4cc  game/assets/event-scenes/chronicle-swarm.webp
```
