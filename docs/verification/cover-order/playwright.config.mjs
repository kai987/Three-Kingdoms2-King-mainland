import config from '../../../tools/browser-tests/playwright.config.mjs';

export default {...config,testDir:'.',testMatch:'carousel.spec.mjs',grep:/.*/,reporter:'list',outputDir:'../../../build/cover-order/results'};
