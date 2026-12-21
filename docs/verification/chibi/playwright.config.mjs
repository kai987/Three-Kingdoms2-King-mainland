import config from '../../../tools/browser-tests/playwright.config.mjs';

const projects=[...config.projects,
 {name:'wide-chromium',use:{viewport:{width:1920,height:820}}}];
export default {...config,projects,testDir:'.',testMatch:'chibi.spec.mjs',grep:/.*/,reporter:'list',outputDir:'../../../build/chibi/results'};
