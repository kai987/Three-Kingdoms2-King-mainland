import config from '../browser-tests/playwright.config.mjs';
export default {
 ...config, workers:1,
 outputDir:config.webServer.cwd+'build/m559/atlas/results',
 reporter:'list',
 webServer:{...config.webServer,command:'node tests/browser_static_server.mjs build/m559/atlas/web'}
};
