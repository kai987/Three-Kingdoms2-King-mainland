import cfg from '../browser-tests/playwright.config.mjs';
const dir='build/cdn72',baseURL=cfg.use.baseURL.replace(':18917/',':18994/');
export default {
 ...cfg,reporter:'list',outputDir:process.cwd()+'/'+dir+'/accepted',
 use:{...cfg.use,baseURL},
 webServer:{...cfg.webServer,url:baseURL,command:'node tests/browser_static_server.mjs '+dir+'/final',
  env:{TK2_STATIC_TEST_PORT:'18994'}}
};
