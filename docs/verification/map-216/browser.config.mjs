import local from '../map-26/local.config.mjs';
import web from '../map-26/browser.config.mjs';
import {fileURLToPath} from 'node:url';
const config=process.env.MAP216_STATIC==='1'?web:local;
export default {...config,expect:{timeout:6000},testDir:fileURLToPath(new URL('.',import.meta.url)),testMatch:['chart.spec.mjs','districts.spec.mjs']};
