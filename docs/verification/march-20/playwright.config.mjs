import base from '../../../tools/browser-tests/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'pass.spec.mjs',grep:/.*/,reporter:'list',
 projects:[base.projects[0]],outputDir:'../../../build/march20/browser'};
