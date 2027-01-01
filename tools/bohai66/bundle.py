"""Check packed survey code and seasonal assets without rewriting old evidence."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

target = Path(sys.argv[1])
manifest = json.loads((target/'runtime/build.json').read_text())
files = ['app.js','map-navigation.js','map-realms.js','diplomacy.js','diplomatic-exchange.js','lineage.js','civil-staff.js','realm-management.js','strategy.js','court.css','command-menu.css', 'map-gis.js','map-survey-view.js','map-chronology.js','map-coasts.js',
         'map-ice.js','map-ice-surfaces.js','map-gis-data.js','map-survey.js','map-shores.js']
for season in ('spring','summer','autumn','winter'):
    for p in ('eqc-6-2','eqc-7-2','world','expanded'):
        files.append('assets/map-426/'+('' if season=='autumn' else season+'/')+p+'.webp')
for name in files:
    payload = (Path('game')/name).read_bytes()
    assert (target/name).read_bytes()==payload
    assert hashlib.sha256(payload).hexdigest()==manifest['files'][name]['sha256']
with ZipFile(target/'runtime/python.zip') as archive:
    modules = ['campaign','campaign_expansion','civil_staff','battle_command','outlet_survey','outlet_ice','diplomacy','friendly_trade','bohai_channel','bohai_survey','survey_march','session','terrain_march','winter_weather','winter_travel']
    for name in modules:
        path = 'source/remake/'+name+'.py'
        assert archive.read(path)==Path(path).read_bytes()
print('Installed bundle',len(manifest['files']),'files;',len(files),'chart/assets and',len(modules),'Python modules paired.')
