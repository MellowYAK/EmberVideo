"""Before a release: write its version and date on every new feature, and add them to release-notes.json.

python scripts/stamp_whats_new.py 0.3.440-rc48 2027-01-01
Run it after the version and the release-notes.json texts are set. Running it again is safe.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ember_video import whats_new

def save(file,data):file.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')

def stamp(version,date,folder=whats_new.FOLDER,notes=ROOT/'release-notes.json'):
    rows=[]
    for file in sorted(folder.glob('*.json')):
        data=json.loads(file.read_text(encoding='utf-8'))
        if data['version']=='next':data.update(version=version,date=date);save(file,data)
        row=whats_new.checked({**data,'picture':file.with_suffix('.webp').is_file()})
        if row['id']!=file.stem:raise ValueError('whats_new '+file.name)
        if row['version']==version:rows.append(row)
    rows.sort(key=lambda r:(not r['picture'],r['order'],r['id']))
    data=json.loads(notes.read_text(encoding='utf-8-sig'))
    if data['version']!=version:raise ValueError('release-notes.json is for '+data['version'])
    data['features']=[{k:r[k] for k in ('id','kind','title','text','picture')} for r in rows]
    save(notes,data);return rows

if __name__=='__main__':
    for row in stamp(*sys.argv[1:3]):print(row['kind'],row['id'],'' if row['picture'] else '(no picture)')
