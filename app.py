"""Local counseling training workbench. Run: uvicorn app:app --reload."""
import json
import os
import re
import sqlite3
import uuid
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal

import PsyCLIENT as engine

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv('PSYCLIENT_DB', str(ROOT / 'out' / 'sessions.sqlite3')))


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, payload TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0)')
    yield


app = FastAPI(title='PsyCLIENT · 虚拟来访者', lifespan=lifespan)
app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')


def now():
    return datetime.now(timezone.utc).isoformat()


def profiles():
    result = []
    for profile_id in engine.list_client_profile_names():
        content = engine._load_client_profile(profile_id)
        def field(name, default='未提供'):
            match = re.search(rf'{name}[：:]\s*([^\n]+)', content)
            return match.group(1).strip() if match else default
        complaint = re.search(r'[一二三四五六七八九十]+、主诉\s*([^\n]+)', content)
        summary = complaint.group(1) if complaint else next((line for line in content.splitlines() if '当前' in line), content[:160])
        tags = [label for word, label in [('亲密', '亲密关系'), ('工作', '工作压力'), ('丧失', '丧失与哀伤'), ('家庭', '家庭关系'), ('社交', '人际关系')] if word in summary][:2] or ['自我探索']
        result.append(dict(id=profile_id, name=field('姓名', f'来访者 {profile_id}'), age=field('年龄'), occupation=field('职业'), summary=summary, tags=tags, content=content))
    return result


def profile_by_id(profile_id):
    profile = next((p for p in profiles() if p['id'] == profile_id), None)
    if not profile:
        raise HTTPException(404, '来访者档案不存在')
    return profile


def load_session(session_id):
    with connect() as db:
        row = db.execute('SELECT payload, version FROM sessions WHERE id=?', (session_id,)).fetchone()
    if row is None:
        raise HTTPException(404, '会话不存在')
    return json.loads(row['payload']), row['version']


def save_session(session, version):
    session['updated_at'] = now()
    with connect() as db:
        changed = db.execute('UPDATE sessions SET payload=?, version=version+1 WHERE id=? AND version=?', (json.dumps(session, ensure_ascii=False), session['id'], version)).rowcount
    if not changed:
        raise HTTPException(409, '会话已在其他操作中更新，请重新打开后重试')


class SessionCreate(BaseModel):
    profile_id: str = Field(max_length=80)
    trajectory_id: str = '1'
    mode: Literal['demo', 'live'] = 'demo'


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class SessionUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=20000)
    status: Literal['active', 'completed'] | None = None


@app.get('/')
def index():
    return FileResponse(ROOT / 'index.htm')


@app.get('/api/config')
def config():
    return {'live_available': bool(os.getenv('DEEPSEEK_API_KEY')), 'model': 'deepseek-flash', 'trajectories': engine.list_conv_trajectories()}


@app.get('/api/profiles')
def list_profiles():
    return [{k: v for k, v in p.items() if k != 'content'} for p in profiles()]


@app.get('/api/profiles/{profile_id}')
def get_profile(profile_id: str):
    return profile_by_id(profile_id)


@app.get('/api/sessions')
def list_sessions():
    with connect() as db:
        sessions = [json.loads(row['payload']) for row in db.execute('SELECT payload FROM sessions')]
    return sorted([{k: v for k, v in s.items() if k not in ('messages', 'notes')} | {'turns': len(s['messages']) // 2} for s in sessions], key=lambda s: s['updated_at'], reverse=True)


@app.post('/api/sessions', status_code=201)
def create_session(body: SessionCreate):
    profile = profile_by_id(body.profile_id)
    if body.trajectory_id not in engine.list_conv_trajectories():
        raise HTTPException(404, '行为轨迹不存在')
    if body.mode == 'live' and not os.getenv('DEEPSEEK_API_KEY'):
        raise HTTPException(503, '请先在服务器设置 DEEPSEEK_API_KEY 并重启服务')
    session = dict(id=uuid.uuid4().hex, profile_id=profile['id'], profile_name=profile['name'], trajectory_id=body.trajectory_id, mode=body.mode, status='active', created_at=now(), updated_at=now(), messages=[], notes='')
    with connect() as db:
        db.execute('INSERT INTO sessions(id,payload) VALUES (?,?)', (session['id'], json.dumps(session, ensure_ascii=False)))
    return session


@app.get('/api/sessions/{session_id}')
def get_session(session_id: str):
    return load_session(session_id)[0]


@app.patch('/api/sessions/{session_id}')
def update_session(session_id: str, body: SessionUpdate):
    session, version = load_session(session_id)
    if body.notes is not None:
        session['notes'] = body.notes
    if body.status is not None:
        session['status'] = body.status
    save_session(session, version)
    return session


def generate_reply(session, content):
    if session['mode'] == 'demo':
        # Deliberately fixed demo, never presented as model-generated output.
        examples = ['嗯……我有些不知道从哪里说起。可以慢慢聊吗？', '这些事情一直困扰着我，但要说出自己的感受，对我来说有点难。', '我想再想一想。你可以把刚才的问题说得更具体一些吗？', '被认真听见的感觉让我放松了一点，我想试着继续说下去。']
        return examples[(len(session['messages']) // 2) % len(examples)]
    import llm_api
    llm_api.deepseek_client = llm_api.deepseek_client.with_options(timeout=45, max_retries=0)
    # Only translate web roles; prompt assembly and trajectory selection belong
    # to PsyCLIENT. Do not append the latest message here (the engine does it).
    history = [{'role': 'assistant' if m['role'] == 'counselor' else 'user', 'content': m['content']} for m in session['messages']]
    return engine.generate_client_reply(
        history=history,
        trajectory_name=session['trajectory_id'],
        profile_name=session['profile_id'],
        latest_counselor_message=content,
        model='deepseek-flash',
    )


@app.post('/api/sessions/{session_id}/messages')
def send_message(session_id: str, body: MessageCreate):
    session, version = load_session(session_id)
    content = body.content.strip()
    if not content:
        raise HTTPException(422, '请输入咨询内容')
    if session['status'] != 'active':
        raise HTTPException(409, '本次练习已结束，可在页面恢复练习')
    try:
        labels = engine.get_behavior_labels(session['trajectory_id'], len(session['messages']) // 2)
        reply = generate_reply(session, content)
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError('Empty model reply')
    except Exception:
        raise HTTPException(502, '模型暂时未能回复，请检查服务端的 API Key、模型权限或网络后重试。本轮对话未保存。') from None
    session['messages'].extend([dict(role='counselor', content=content, created_at=now()), dict(role='client', content=reply, labels=labels, created_at=now())])
    save_session(session, version)
    return session


@app.get('/api/sessions/{session_id}/export')
def export_session(session_id: str):
    session, _ = load_session(session_id)
    return Response(json.dumps(session, ensure_ascii=False, indent=2), media_type='application/json', headers={'Content-Disposition': f'attachment; filename="psyclient-{session_id[:8]}.json"'})
