import base from '../../../tools/browser-tests/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'court.spec.mjs',grep:/.*/,reporter:'list',
 outputDir:'../../../build/court/browser',use:{...base.use,reducedMotion:'reduce',actionTimeout:14000}};
