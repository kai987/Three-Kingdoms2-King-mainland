import base from '../court-menu/playwright.config.mjs';
export default {...base,testDir:'.',testMatch:'refine.spec.mjs',outputDir:'../../../build/court-v2/browser',
 projects:base.projects.filter(project=>project.name==='desktop-chromium')};
