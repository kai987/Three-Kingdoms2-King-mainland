import config from '../../../tools/browser-tests/playwright.config.mjs';

export default {...config,
 projects:[...config.projects,{name:'wide-chromium',use:{viewport:{width:1920,height:820}}}],
 testDir:'.',testMatch:'timeline.spec.mjs',grep:/.*/,reporter:'list',outputDir:'../../../build/cover-chronology/results'
};
