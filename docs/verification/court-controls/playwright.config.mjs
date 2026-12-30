import base from '../court-menu/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'controls.spec.mjs',
 outputDir:'../../../build/ui22/'+(process.env.READ_BASE==='1'?'baseline':'candidate')};
