import base from '../court-menu-v2/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'alignment.spec.mjs',outputDir:'../../../build/ui21/'+(process.env.READ_BASE==='1'?'baseline':'candidate')};
