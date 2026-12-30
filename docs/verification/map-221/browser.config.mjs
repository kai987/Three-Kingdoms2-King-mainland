import local from '../map-26/local.config.mjs';
import web from '../map-26/browser.config.mjs';
import {fileURLToPath} from 'node:url';
const config=process.env.MAP221_STATIC==='1'?web:local;
export default {...config,timeout:180000,expect:{timeout:12000},testDir:fileURLToPath(new URL('.',import.meta.url)),testMatch:['chart.spec.mjs']};
