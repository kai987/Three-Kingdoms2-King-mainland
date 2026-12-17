// Keep the project devices, browser binary, shipped site and test assertions.
// A local smoke run needs no trace archive, video encoder or report server.
import config from '../../../tools/browser-tests/playwright.config.mjs';
export default {...config,workers:1,retries:0,reporter:[['list']],
 use:{...config.use,video:'off',trace:'off',screenshot:'only-on-failure'}};
