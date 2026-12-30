import base from '../../../tools/browser-tests/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'entry.spec.mjs',grep:/.*/,reporter:'list',
 outputDir:'../../../build/cover-entry/results'};
