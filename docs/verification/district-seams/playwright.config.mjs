import base from '../../../tools/browser-tests/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'districts.spec.mjs',grep:/.*/,reporter:'list',
 projects:[base.projects[0]],outputDir:'../../../build/atlas-fix/'+(process.env.SAMPLE||'after')};
