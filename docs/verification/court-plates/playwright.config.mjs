import base from '../court-menu/playwright.config.mjs';
const url=base.use.baseURL.replace(':18917/',':18918/');
export default {...base,testDir:'.',testMatch:'plates.spec.mjs',outputDir:'../../../build/plates/browser',
 use:{...base.use,baseURL:url},webServer:{...base.webServer,url,env:{TK2_STATIC_TEST_PORT:'18918'}}};
