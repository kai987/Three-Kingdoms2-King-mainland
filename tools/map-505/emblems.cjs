// The five title actions share geometry between light and dark plates.
// Each frame is 132 x 108, with clear edges and transparent counterforms.
'use strict';
const fs=require('node:fs');
const repeat=(n,draw)=>Array.from({length:n},(_,i)=>draw(i)).join('');
const shapes=[
 // Bound bamboo book.
 `<g transform="translate(68 54) rotate(24) skewX(-6) translate(-38 -34)">
  ${repeat(6,i=>`<rect x="${i*13}" y="0" width="12" height="66" rx="4"/>
    <path class="cut" d="M${i*13+4} 7v43"/><ellipse cx="${i*13+6}" cy="64" rx="5.5" ry="4"/>`)}
  <path d="M-2 11h80v6H-2zM-2 46h80v6H-2z"/></g>`,
 // A half unrolled archival scroll.
 `<g transform="rotate(-14 66 54)">
  <path d="M28 26Q52 34 75 24Q92 18 105 23V80Q88 77 72 83Q48 91 28 82Z"/>
  <path class="cut" d="M42 43Q56 45 89 35M42 53Q54 55 89 45M42 63Q53 65 76 58"/>
  ${[20,94].map(x=>`<rect x="${x+5}" y="11" width="8" height="85" rx="4"/>
   <rect x="${x}" y="18" width="18" height="71" rx="7"/><path class="cut" d="M${x+6} 25v56"/>`).join('')}</g>`,
 // Bronze tripod.
 `<path d="M23 38L19 13H40V21H29L33 38M109 38L113 13H92V21H103L99 38"/>
  <path d="M35 66L30 94H43L50 68M97 66L102 94H89L82 68M60 69H72V88H60Z"/>
  <path d="M22 37L28 63Q32 77 66 77T104 63L110 37Z"/>
  <path d="M15 30H117L113 40H19Z"/>
  <path class="cut" d="M33 49H50V61H43V55H38M99 49H82V61H89V55H94M66 45L76 55L66 65L56 55Z"/>`,
 // Spoked bronze wheel.
 `<g transform="translate(66 54)">
  ${repeat(8,i=>`<path transform="rotate(${45*i})" d="M-4 -46H4L3 -10H-3Z"/>`)}
  <path fill-rule="evenodd" d="M42 0A42 42 0 1 1-42 0A42 42 0 1 1 42 0M32 0A32 32 0 1 0-32 0A32 32 0 1 0 32 0"/>
  <circle r="14"/><circle r="5" class="cut"/></g>`,
 // Matched name tablets on a knotted cord.
 `<path d="M40 41Q26 5 61 23C81 3 101 18 88 40L81 39Q94 14 70 27L82 34L75 39L63 31L51 39L45 34L56 28Q32 15 47 40Z"/>
  ${[24,71].map(x=>`<path d="M${x} 40l6-6h24l6 6v45l-18 9-18-9z"/>
    <circle class="cut" cx="${x+18}" cy="43" r="3"/>
    <path class="cut" d="M${x+10} 56h16v15h-8v-7m-8 0v13h13"/>`).join('')}`
];
for(const [state,light,mid,base,edge,incision] of [
 ['normal','#fff0b9','#e5bc68','#a06a2a','#372311','#684214'],
 ['selected','#785125','#402709','#211303','#251602','#edca80']
]){
 const source=`<svg xmlns="http://www.w3.org/2000/svg" width="660" height="108" viewBox="0 0 660 108">
 <defs><linearGradient id="bronze" x2="0" y2="1"><stop stop-color="${light}"/><stop offset=".48" stop-color="${mid}"/><stop offset="1" stop-color="${base}"/></linearGradient></defs>
 <style>.cut{fill:none;stroke:${incision};stroke-width:3.2}</style>
 <g fill="url(#bronze)" stroke="${edge}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
 ${shapes.map((d,i)=>`<g transform="translate(${i*132} 0)">${d}</g>`).join('\n')}
 </g></svg>\n`;
 fs.writeFileSync('game/assets/controls/emblems-'+state+'.svg',source);
}
