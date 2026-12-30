import defaults from '../browser-tests/playwright.config.mjs';
// Preserve the official subpath and web-server controls, isolate the candidate and evidence.
export default {...defaults,reporter:'list',outputDir:'../../build/kin38/playwright',
 webServer:{...defaults.webServer,command:'node tests/browser_static_server.mjs build/kin38/site'}};
