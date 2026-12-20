import config from '../map-22/browser.config.mjs';
import {fileURLToPath} from 'node:url';
const baseURL='http://127.0.0.1:18976/';
export default {...config,timeout:120000,expect:{timeout:10000},
 testDir:fileURLToPath(new URL('.',import.meta.url)),testMatch:['lab.spec.mjs'],grep:/.*/,
 use:{...config.use,baseURL},
 webServer:{command:'python3 -I -S -B game/serve.py --test-lab --port 18976',
 cwd:fileURLToPath(new URL('../../../',import.meta.url)),url:baseURL,reuseExistingServer:false}};
