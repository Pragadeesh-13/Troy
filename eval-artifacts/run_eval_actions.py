import json,sys,time,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from importlib.machinery import SourceFileLoader
api=SourceFileLoader('api',str(Path(__file__).resolve().parent/'run_live_evals.py')).load_module()
action=sys.argv[1];passno=int(sys.argv[2]);ids=sys.argv[3:]
def work(id):
 p=api.ROOT/f'pass-{passno:02}'/(id+'.json');d=json.loads(p.read_text());thread=d['thread_id'];case=d['case'];token=api.auth('support');current=api.call('/api/threads/'+thread,token=token)
 if action in ('approve','reject'):
  if not current.get('interrupt_payload'):return {'id':id,'skipped':'not pending','closed':current.get('conversation_closed')}
  before=api.call('/api/crm/records',token=token)
  result=api.stream('/api/approvals/'+thread+'/stream',{'approved':action=='approve','note':'Live evaluation: verified seeded scenario.' if action=='approve' else 'Do not refund yet: operator requires additional payment verification.'},token)
  after=api.call('/api/crm/records',token=token)
  d['stages'].append({'stage':action,**result,'before_state':before,'after_state':after})
 else:
  customer=api.auth('customer',case['user_id'])
  text={'confirm':'Yes, I have tested it and my issue is fixed now.','not_fixed':'No, it still does not work. I cannot access my account.','event':None}.get(action)
  if action=='event':result={'done':api.call('/api/threads/'+thread+'/customer-event',{'event_type':'password_reset_completed'},customer)}
  else:result=api.stream('/api/chat/stream',{'thread_id':thread,'user_email':case['email'],'message':text},customer)
  d['stages'].append({'stage':action,**result})
 audit=api.call('/api/audit',token=token);d['audit']=[r for r in audit.get('audit_logs',[]) if r.get('thread_id')==thread] if isinstance(audit,dict) else []
 p.write_text(json.dumps(d,indent=2));r=result.get('done') or {}
 return {'id':id,'error':result.get('error'),'closed':r.get('conversation_closed'),'pending':(r.get('interrupt_payload') or {}).get('tool_name'),'reply':r.get('reply')}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 for r in pool.map(work,ids):print(json.dumps(r),flush=True)
