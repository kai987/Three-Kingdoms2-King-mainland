import base from '../court-menu/playwright.config.mjs';
export default {...base, testDir:'.', testMatch:'font.spec.mjs',
  outputDir:'../../../build/court-calibration/browser'};
