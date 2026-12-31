"""Build and validate a bounded offline human-review workflow."""
from pathlib import Path
from collections import Counter
import argparse,json,re
from bs4 import BeautifulSoup
from capture import load_pages,one_text,output_dir,dump,read_json,digest,script_json,capture_one
ROOT=Path(__file__).parent
LABELS={'accept','reject','uncertain'}

def extract(pages):
    records={}
    for page in pages:
        nodes=BeautifulSoup(page['html'],'html.parser').select('article[data-record-id]')
        if not nodes or len(records)+len(nodes)>100:raise ValueError('use 1 to 100 marked records')
        for node in nodes:
            key=node.get('data-record-id');stratum=node.get('data-stratum')
            if any(not isinstance(x,str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,39}',x) for x in [key,stratum]) or key in records:raise ValueError('invalid record/stratum or duplicate ID')
            records[key]={'id':key,'stratum':stratum,'text':one_text(node,'[data-text]'),'source_url':page['url'],'source_html_sha256':page['sha256']}
    return [records[k] for k in sorted(records)]

def select(records,quotas):
    if not isinstance(quotas,dict) or not quotas or len(quotas)>10:raise ValueError('explicit quota map required')
    counts=Counter(r['stratum'] for r in records)
    if set(quotas)!=set(counts) or any(type(q) is not int or not 0<=q<=20 or q>counts[k] for k,q in quotas.items()):raise ValueError('quota must cover every stratum and fit its population')
    chosen=[]
    for key in sorted(quotas):chosen.extend([r for r in records if r['stratum']==key][:quotas[key]])
    if not 1<=len(chosen)<=30:raise ValueError('select 1 to 30 records')
    return chosen,[{'stratum':key,'population':counts[key],'selected':quotas[key]} for key in sorted(quotas)]

def validate_decisions(pack,payload):
    if not isinstance(payload,dict) or set(payload)!={'revision','decisions'} or payload['revision']!=pack['revision']:raise ValueError('stale or malformed dataset revision')
    values=payload['decisions'];allowed={r['id'] for r in pack['records']}
    if not isinstance(values,list) or len(values)>len(allowed):raise ValueError('invalid decision count')
    seen=set();result=[]
    for row in values:
        if not isinstance(row,dict) or set(row)!={'id','label','note'} or not isinstance(row['id'],str) or row['id'] not in allowed or row['id'] in seen:raise ValueError('unknown or duplicate decision ID')
        if not isinstance(row['label'],str) or row['label'] not in LABELS or not isinstance(row['note'],str) or len(row['note'])>200:raise ValueError('unsupported label or note')
        seen.add(row['id']);result.append(row)
    return {'revision':pack['revision'],'summary':{'selected':len(allowed),'reviewed':len(result),'unreviewed':len(allowed-seen)},'decisions':sorted(result,key=lambda r:r['id']),'unreviewed_ids':sorted(allowed-seen),'scope':'human labels, not a statistical estimate or automated truth decision'}

def app(pack):
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Offline record review</title>
<style>body{font:17px system-ui;max-width:70rem;margin:2rem auto;padding:1rem;background:#edf5f7;color:#19323c}article{background:white;border-radius:.6rem;padding:1rem;margin:1rem 0}label{display:block;margin:.4rem}select,input,button{font:inherit;padding:.4rem}pre{white-space:pre-wrap}small{overflow-wrap:anywhere}</style>
<h1>Offline record review</h1><p>Explicit selected records only. Labels stay in this page until exported. No network requests or persistent browser storage are used by the application.</p><div id="records"></div><button id="export">Export annotations</button><label>Import annotations <input id="import" type="file" accept="application/json"></label><p id="status" aria-live="polite">No annotations imported.</p><pre id="summary"></pre>
<script type="application/json" id="pack">PACK</script><script>
const pack=JSON.parse(document.querySelector('#pack').textContent),labels=new Set(['accept','reject','uncertain']);const controls=new Map();
for(const record of pack.records){const a=document.createElement('article');a.dataset.id=record.id;const h=document.createElement('h2');h.textContent=record.id+' — '+record.stratum;const text=document.createElement('p');text.textContent=record.text;const source=document.createElement('small');source.textContent=record.source_url;const select=document.createElement('select');select.setAttribute('aria-label','Decision for '+record.id);for(const value of ['',...labels]){const o=document.createElement('option');o.value=value;o.textContent=value||'Unreviewed';select.append(o);}const note=document.createElement('input');note.maxLength=200;note.setAttribute('aria-label','Note for '+record.id);a.append(h,text,source,select,note);document.querySelector('#records').append(a);controls.set(record.id,{select,note});}
function payload(){return {revision:pack.revision,decisions:[...controls].filter(([,c])=>c.select.value).map(([id,c])=>({id,label:c.select.value,note:c.note.value}))};}
function validate(value){if(!value||typeof value!=='object'||Object.keys(value).sort().join()!=['decisions','revision'].join()||value.revision!==pack.revision||!Array.isArray(value.decisions)||value.decisions.length>controls.size)throw Error('Revision or shape rejected.');const seen=new Set();for(const row of value.decisions){if(!row||Object.keys(row).sort().join()!=['id','label','note'].join()||!controls.has(row.id)||seen.has(row.id)||!labels.has(row.label)||typeof row.note!=='string'||row.note.length>200)throw Error('Decision rejected.');seen.add(row.id);}return value;}
document.querySelector('#export').addEventListener('click',()=>{const value=validate(payload());const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='annotations.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);document.querySelector('#summary').textContent=JSON.stringify({selected:controls.size,reviewed:value.decisions.length,unreviewed:controls.size-value.decisions.length});});
document.querySelector('#import').addEventListener('change',async event=>{try{const file=event.target.files[0];if(!file||file.size>1048576)throw Error('File rejected.');const value=validate(JSON.parse(await file.text()));for(const [,c]of controls){c.select.value='';c.note.value='';}for(const row of value.decisions){controls.get(row.id).select.value=row.label;controls.get(row.id).note.value=row.note;}document.querySelector('#status').textContent='Imported '+value.decisions.length+' reviewed records.';}catch{document.querySelector('#status').textContent='Import rejected; existing decisions kept.';}event.target.value='';});
</script></html>'''.replace('PACK',script_json(pack))

def build(manifest,quota_path,out):
    origin,pages,withheld=load_pages(manifest)
    if withheld or not pages:raise ValueError('all supplied observations must be accepted before selection')
    records=extract(pages);quotas=read_json(quota_path);chosen,coverage=select(records,quotas)
    revision=digest(json.dumps({'records':records,'quotas':quotas},sort_keys=True,ensure_ascii=True,separators=(',',':')).encode())
    pack={'revision':revision,'records':chosen,'coverage':coverage};report={'origin':origin,'status':'pass','summary':{'population':len(records),'selected':len(chosen),'strata':len(coverage)},'revision':revision,'scope':'deterministic quota selection; not a representative quality estimate'}
    out=output_dir(out);dump(out/'pack.json',pack);dump(out/'report.json',report);(out/'review.html').write_text(app(pack),encoding='utf-8');dump(out/'annotations-template.json',{'revision':revision,'decisions':[]})
    (out/'report.md').write_text('# Human-review pack\n\n'+json.dumps(report['summary'],sort_keys=True)+'\n\nOpen [review.html](review.html). Export annotations, then validate the exported file with the import command. Unreviewed records remain explicit.\n');return report

def import_decisions(pack_path,decisions_path,out):
    pack=read_json(pack_path)
    if not isinstance(pack,dict) or set(pack)!={'revision','records','coverage'} or not isinstance(pack['records'],list) or not 1<=len(pack['records'])<=30 or not re.fullmatch(r'[0-9a-f]{64}',pack.get('revision','')):raise ValueError('invalid generated pack')
    ids=[r.get('id') for r in pack['records'] if isinstance(r,dict)]
    if len(ids)!=len(pack['records']) or any(not isinstance(x,str) for x in ids) or len(set(ids))!=len(ids):raise ValueError('invalid pack record IDs')
    report=validate_decisions(pack,read_json(decisions_path));out=output_dir(out);dump(out/'decisions.json',report);return report

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    for cmd in ['demo','build']:
        q=s.add_parser(cmd);q.add_argument('--manifest',default=str(ROOT/'fixtures/manifest.json'));q.add_argument('--quotas',default=str(ROOT/'fixtures/quotas.json'));q.add_argument('--out',required=True)
    q=s.add_parser('import');q.add_argument('--pack',required=True);q.add_argument('--decisions',required=True);q.add_argument('--out',required=True)
    q=s.add_parser('collect');q.add_argument('--url',required=True);q.add_argument('--out',required=True);a=p.parse_args()
    if a.command=='collect':r=capture_one(a.url,a.out);print(r['status']);return 0 if r['status']=='accepted-observation' else 2
    try:r=import_decisions(a.pack,a.decisions,a.out) if a.command=='import' else build(a.manifest,a.quotas,a.out)
    except (ValueError,OSError,KeyError,TypeError):p.exit(1,'Review input rejected; inspect the local pack privately.\n')
    print(json.dumps(r['summary'],sort_keys=True));return 0
if __name__=='__main__':raise SystemExit(main())
