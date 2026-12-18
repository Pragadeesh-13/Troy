"""Live evaluation client. Credentials stay in memory; artifacts contain no bearer tokens."""
import argparse,json,time,urllib.request,concurrent.futures
from pathlib import Path
BASE='http://127.0.0.1:8100'
ROOT=Path(__file__).resolve().parent
def call(path,body=None,token=None):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    with urllib.request.urlopen(req,timeout=160) as r:return json.load(r)
def auth(portal,uid=None):return call('/api/auth/demo',{'portal':portal,'customer_id':uid})['token']
def stream(path,body,token):
    t=time.time(); events=[]; result=None; error=None
    req=urllib.request.Request(BASE+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
    try:
        with urllib.request.urlopen(req,timeout=160) as response:
            event=''
            for raw in response:
                line=raw.decode().strip()
                if line.startswith('event:'):event=line[6:].strip()
                elif line.startswith('data:'):
                    payload=json.loads(line[5:].strip());events.append({'event':event,'at':time.time(),'payload':payload})
                    if event=='done':result=payload
                    if event=='error':error=payload.get('detail') or 'Empty error'
    except Exception as exc:error=f'{type(exc).__name__}: {exc}'
    return {'seconds':round(time.time()-t,3),'events':events,'done':result,'error':error}
def run(case,passno):
    folder=ROOT/f'pass-{passno:02}';folder.mkdir(exist_ok=True)
    thread=f'eval-p{passno:02}-{case["id"]}-{int(time.time()*1000)}'
    token=auth('customer',case['user_id'])
    data={'case':case,'thread_id':thread,'stages':[]}
    response=stream('/api/chat/stream',{'thread_id':thread,'user_email':case['email'],'message':case['prompt']},token)
    data['stages'].append({'stage':'initial',**response})
    (folder/(case['id']+'.json')).write_text(json.dumps(data,indent=2))
    done=response['done'] or {}
    return {'id':case['id'],'thread':thread,'seconds':response['seconds'],'error':response['error'],'status':done.get('status'),'tool':(done.get('interrupt_payload') or {}).get('tool_name'),'reply':done.get('reply','')}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('ids',nargs='+');ap.add_argument('--passno',type=int,default=1);a=ap.parse_args()
    cases=[c for c in json.loads((ROOT/'manifest.json').read_text()) if c['id'] in a.ids]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(lambda c:run(c,a.passno),cases):print(json.dumps(r),flush=True)
if __name__=='__main__':main()
