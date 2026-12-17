"""Only fictional local sessions. Never read a runner's normal user profile."""
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
from uuid import uuid4


def seed(home: Path):
    now = datetime.now(timezone.utc)-timedelta(seconds=20)
    session = str(uuid4())
    directory = home/'.codex'/'sessions'/now.strftime('%Y/%m/%d')
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/('rollout-'+now.strftime('%Y-%m-%dT%H-%M-%S-')+session+'.jsonl')
    rows = []
    def event(kind,**data):
        at=(now+timedelta(seconds=len(rows))).isoformat().replace('+00:00','Z')
        rows.append(json.dumps({'timestamp':at,'type':kind,'payload':data}))
    event('session_meta', id=session,timestamp=now.isoformat().replace('+00:00','Z'),
          cwd=str(home/'sample'),originator='codex_cli_rs',cli_version='0.101.0',source='cli',
          model_provider='openai')
    event('event_msg',type='task_started', turn_id=str(uuid4()))
    event('event_msg',type='user_message',message='Make a tiny garden',images=[])
    event('response_item',type='message',role='user',content=[{'type':'input_text','text':'Make a tiny garden'}])
    event('response_item',type='message',role='assistant',phase='final_answer',
          content=[{'type':'output_text','text':'The little garden is ready.'}])
    event('event_msg',type='task_complete',last_agent_message='The little garden is ready.')
    path.write_text('\n'.join(rows)+'\n',encoding='utf-8')
    return 'codex:'+session
