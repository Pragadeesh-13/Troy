import json,sys
from pathlib import Path
p=Path('eval-artifacts')/f'pass-{int(sys.argv[1]):02}'/(sys.argv[2]+'.json');d=json.loads(p.read_text());steps=[];previous=[]
for stage in d['stages']:
 events=stage.get('events',[]);pending=None
 new_customer=stage['stage'] in ('initial','confirm','not_fixed','customer_during_takeover')
 if new_customer:
  turn=sum(m['role']=='human' for m in previous)+1;response=0
  if stage['stage']!='customer_during_takeover':steps.append(dict(turn=turn,afterResponse=0,label='Reviewing your request',status='completed'))
 else:
  turn=max(1,sum(m['role']=='human' for m in previous));last_human=max((i for i,m in enumerate(previous) if m['role']=='human'),default=-1)
  response=sum(m['role']=='ai' and bool(m['content']) for m in previous[last_human+1:])
 for e in events:
  typ=e['event'];v=e['payload']
  if typ=='status':
   label=v['message'].strip().rstrip('.')
   if label in ('Thinking','Investigating','Investigating issue','Classifying request','Preparing suggested replies','Preparing the next step'):continue
   if label=='Reviewing your request' and any(s['label']==label and s['turn']==turn for s in steps):continue
   if steps and steps[-1]['turn']==turn and steps[-1]['label']==label and steps[-1]['afterResponse']==response:continue
   steps.append(dict(turn=turn,afterResponse=response,label=label,status='completed'))
  elif typ=='token':
   if pending!=v.get('message_id'):response+=1;pending=v.get('message_id')
  elif typ=='message':
   if pending is None:response+=1
   pending=None
 result=stage.get('done') or {}
 if 'messages' in result:previous=result['messages']
out={**{k:d['case'][k] for k in ('id','user_id','email','prompt')},'thread':d['thread_id'],'history':steps}
print(json.dumps(out))
