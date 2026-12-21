import config from '../../../tools/browser-tests/playwright.config.mjs';

export default {...config,testDir:'.',testMatch:'chibi.spec.mjs',grep:/.*/,reporter:'list',outputDir:'../../../build/chibi/results'};
