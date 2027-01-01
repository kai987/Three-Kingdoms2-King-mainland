// Export the same derived chart used by the runtime and the survey page.
'use strict';
for(const key of ['gis-data','coasts','survey','survey-view'])require('../../game/map-'+key+'.js');
const forks=GameSurveyView.bohai(GameGISData,process.argv.includes('--previous-south'));
const d=process.argv.includes('--outlets')?GameSurveyView.outlets(forks):forks;
const {roads}=GameSurveyView.shareLandings(d.roads);
process.stdout.write(JSON.stringify({...d,roads}));
