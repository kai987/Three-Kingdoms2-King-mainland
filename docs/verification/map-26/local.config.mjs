import config from './browser.config.mjs';
const baseURL='http://127.0.0.1:18918/';
export default {...config,
 use:{...config.use,baseURL},
 webServer:{...config.webServer,command:'python3 -I -S -B game/serve.py --port 18918',url:baseURL},
};
