import config from '../../../tools/browser-tests/playwright.config.mjs';
export default {...config,outputDir:'../../../build/event-oils/playwright-results',reporter:[['list']],
 webServer:{...config.webServer,command:'node tests/browser_static_server.mjs build/event-oils/web'}};
