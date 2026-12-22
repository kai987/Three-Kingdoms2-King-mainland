import base from '../court-menu/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'type.spec.mjs',outputDir:'../../../build/court-d/browser'};
