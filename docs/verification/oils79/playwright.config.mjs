import config from '../../../tools/browser-tests/playwright.config.mjs';
export default {...config,outputDir:'../../../build/oils79/playwright-results',reporter:[['list']],
 webServer:{...config.webServer,command:'node tests/browser_static_server.mjs build/oils79/checkfit'}};
