import config from '../map-26/local.config.mjs';
import {fileURLToPath} from 'node:url';
export default {...config,testDir:fileURLToPath(new URL('.',import.meta.url)),testMatch:['chart.spec.mjs']};
