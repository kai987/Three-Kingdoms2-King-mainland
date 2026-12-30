import config from '../../../tools/browser-tests/playwright.config.mjs';

// A local acceptance run needs the 409th-turn save from replay.py.
export default {...config,testDir:'.',testMatch:'ganlu.spec.mjs',grep:/.*/,reporter:'list',outputDir:'../../../build/ganlu/results'};
