import cfg from '../../tools/browser-tests/playwright.config.mjs';
export default {...cfg,grep:undefined,webServer:undefined,use:{...cfg.use,baseURL:'http://127.0.0.1:19192/new/'},outputDir:'../../build/kin83/pw',reporter:'list'};
