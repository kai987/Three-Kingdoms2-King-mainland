import base from '../court-menu/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'mirror.spec.mjs',
 outputDir:'../../../build/ui32/live/'+(process.env.READ_BASE==='1'?'baseline':'candidate')};
