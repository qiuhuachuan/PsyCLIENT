import pytest
from fastapi.testclient import TestClient
import app as module


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'DB_PATH', tmp_path / 'test.sqlite3')
    monkeypatch.delenv('DEEPSEEK_API_KEY', raising=False)
    with TestClient(module.app) as client:
        yield client


def create(client):
    response = client.post('/api/sessions', json={'profile_id': '1'})
    assert response.status_code == 201
    return response.json()['id']


def test_full_workflow(client):
    assert client.get('/').status_code == 200
    assert client.get('/static/vue.global.prod.js').status_code == 200
    assert len(client.get('/api/profiles').json()) == 120
    sid = create(client)
    url = '/api/sessions/' + sid
    response = client.post(url + '/messages', json={'content': '你好，你希望从哪里聊起？'})
    assert response.status_code == 200
    assert [m['role'] for m in response.json()['messages']] == ['counselor', 'client']
    assert client.patch(url, json={'notes': '练习倾听', 'status': 'completed'}).status_code == 200
    assert client.post(url + '/messages', json={'content': '再聊聊'}).status_code == 409
    assert client.get(url + '/export').json()['notes'] == '练习倾听'
    assert client.get('/api/sessions').json()[0]['turns'] == 1
    client.patch(url, json={'status': 'active'})
    assert client.post(url + '/messages', json={'content': '继续'}).status_code == 200


def test_validation_and_missing_configuration(client):
    assert client.post('/api/sessions', json={'profile_id': 'missing'}).status_code == 404
    assert client.post('/api/sessions', json={'profile_id': '1', 'mode': 'live'}).status_code == 503
    assert client.post('/api/sessions', json={'profile_id': '1', 'trajectory_id': '../1'}).status_code == 404
    sid = create(client)
    for content in [' ', 'x' * 4001]:
        assert client.post(f'/api/sessions/{sid}/messages', json={'content': content}).status_code == 422
    assert client.get('/api/sessions/missing').status_code == 404


def test_failed_generation_does_not_save_half_turn(client, monkeypatch):
    sid = create(client)
    def fail(*args):
        raise RuntimeError('secret upstream detail')
    monkeypatch.setattr(module, 'generate_reply', fail)
    response = client.post(f'/api/sessions/{sid}/messages', json={'content': '你好'})
    assert response.status_code == 502
    assert 'secret' not in response.text
    assert client.get(f'/api/sessions/{sid}').json()['messages'] == []


def test_trajectory_exhaustion_and_stale_write(client, monkeypatch):
    monkeypatch.setattr(module.engine, '_load_conv_trajectory', lambda _: [{'role': 'user', 'labels': ['认可']}])
    sid = create(client)
    stale, version = module.load_session(sid)
    for _ in range(3):
        response = client.post(f'/api/sessions/{sid}/messages', json={'content': '你好'})
        assert response.status_code == 200
        assert response.json()['messages'][-1]['labels'] == ['认可']
    with pytest.raises(module.HTTPException) as exc:
        module.save_session(stale, version)
    assert exc.value.status_code == 409


def test_real_adapter_role_mapping(client, monkeypatch):
    import sys
    from types import SimpleNamespace
    captured = {}
    def generate(**kwargs):
        captured.update(kwargs)
        return '测试回复'
    monkeypatch.setattr(module.engine, 'generate_client_reply', generate)
    monkeypatch.setitem(sys.modules, 'llm_api', SimpleNamespace(deepseek_client=SimpleNamespace(with_options=lambda **kw: None)))
    session = {'mode': 'live', 'profile_id': '1', 'trajectory_id': '1', 'messages': [{'role': 'counselor', 'content': '你好'}, {'role': 'client', 'content': '您好'}]}
    assert module.generate_reply(session, '今天想谈什么') == '测试回复'
    assert captured == {
        'history': [{'role': 'assistant', 'content': '你好'}, {'role': 'user', 'content': '您好'}],
        'profile_name': '1', 'trajectory_name': '1',
        'latest_counselor_message': '今天想谈什么', 'model': 'deepseek-flash',
    }


@pytest.mark.parametrize('turn,expected', [(0, '认可'), (1, '表达困惑'), (5, '表达困惑')])
def test_core_generation_roles_and_trajectory(monkeypatch, turn, expected):
    engine = module.engine
    monkeypatch.setattr(engine, '_load_conv_trajectory', lambda _: [
        {'role': 'user', 'labels': ['认可']}, {'role': 'assistant'},
        {'role': 'user', 'labels': ['表达困惑']}, {'role': 'assistant'},
    ])
    monkeypatch.setattr(engine, '_load_client_profile', lambda _: '测试档案')
    captured = {}
    def call(prompt, model):
        captured['prompt'] = prompt
        return '来访者回复'
    monkeypatch.setattr(engine, '_call_llm', call)
    history = [{'role': role, 'content': text} for _ in range(turn)
               for role, text in [('assistant', '历史咨询师消息'), ('user', '历史来访者消息')]]
    original = list(history)
    reply = engine.generate_client_reply(history, '1', '1', '最新咨询师消息')
    assert reply == '来访者回复'
    assert history == original
    assert captured['prompt'].endswith('咨询师：最新咨询师消息\n来访者：')
    assert captured['prompt'].count('最新咨询师消息') == 1
    assert engine.get_behaviors_desc([expected]) in captured['prompt']
    assert '测试档案' in captured['prompt']


def test_core_loaders_reject_unknown_names():
    for loader in [module.engine._load_client_profile, module.engine._load_conv_trajectory]:
        with pytest.raises(FileNotFoundError):
            loader('../missing')


def test_import_without_model_credentials():
    import os
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if k != 'DEEPSEEK_API_KEY'}
    result = subprocess.run([sys.executable, '-c',
        "import sys; import PsyCLIENT; assert 'llm_api' not in sys.modules; assert PsyCLIENT.list_client_profile_names()"],
        env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
