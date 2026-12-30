import config from '../map-22/browser.config.mjs';
import {fileURLToPath} from 'node:url';
export default {...config,testDir:fileURLToPath(new URL('.',import.meta.url)),testMatch:['seasons.spec.mjs'],grep:/.*/};
