/** Native pixel comparisons use the game's built-in atlas fallback. All
 * other cases boot with the full relief renderer. Keep the real Worker,
 * battle logic, native manifests, images and click handlers in both modes. */
export async function useNativeAtlas(page){
 await page.route(/\/battle-(land|companies|encounter|castle|flotilla)\.js(?:\?.*)?$/,
  route=>route.fulfill({contentType:'application/javascript',body:''}));
}

export async function selectBattleCell(page,point,touch=false){
 const canvas=page.locator('[data-battle-canvas]');
 await canvas.scrollIntoViewIfNeeded();
 const position=await canvas.evaluate((el,{x,y})=>{
  // At the opening zoom, both maps span 31 tiles. Relief has a shorter HUD.
  const {width,height}=el.getBoundingClientRect();
  const scale=el.width/31;
  return {x:(x+.5)*width/31,y:(y+.5)*scale*height/el.height};
 },point);
 if(touch)await canvas.tap({position});else await canvas.click({position});
}
