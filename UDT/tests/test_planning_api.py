"""Проверки подключения расширенного планирования к существующему API."""

import json
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'

def test_planning_calculation_history(client, admin):
    body = json.loads((EXAMPLES/'factory_planning_demo.json').read_text(encoding='utf-8'))
    response = client.post('/api/planning/analyze', json=body, headers=admin)
    assert response.status_code == 201, response.text
    run = response.json()
    assert run['result']['orders'][0]['accepted_expected'] == 6
    assert client.get('/api/planning/runs', headers=admin).json()[0]['id'] == run['id']
    detail = client.get('/api/planning/runs/' + run['id'], headers=admin).json()
    assert detail['input_hash'] == run['input_hash']
    assert detail['input_snapshot']['model']['id'] == body['model']['id']

def test_planning_compare_and_auth(client, admin):
    body = json.loads((EXAMPLES/'factory_planning_scenario.json').read_text(encoding='utf-8'))
    assert client.post('/api/planning/compare', json=body).status_code == 401
    response = client.post('/api/planning/compare', json=body, headers=admin)
    assert response.status_code == 201, response.text
    assert response.json()['result']['deltas']['orders']['order'] == 4

def test_bad_planning_request_not_persisted(client, admin):
    body = json.loads((EXAMPLES/'factory_planning_demo.json').read_text(encoding='utf-8'))
    body['model']['inventory_complete'] = False
    before = len(client.get('/api/planning/runs', headers=admin).json())
    assert client.post('/api/planning/analyze', json=body, headers=admin).status_code == 422
    assert len(client.get('/api/planning/runs', headers=admin).json()) == before

def test_planning_project_lifecycle_and_revision(client, admin):
    body = json.loads((EXAMPLES/'workshop_planning_demo.json').read_text(encoding='utf-8'))
    response = client.post('/api/planning/projects', json={'request': body}, headers=admin)
    assert response.status_code == 201, response.text
    project = response.json()
    pid = project['id']
    assert project['revision'] == 1 and project['request']['model']['id'] == pid
    path = '/api/planning/projects/' + pid
    assert client.get(path, headers=admin).json()['request'] == project['request']
    assert client.get('/api/planning/projects', headers=admin).json()[0]['id'] == pid
    original_request = project['request']
    run = client.post('/api/planning/analyze', json=original_request, headers=admin)
    assert run.status_code == 201, run.text
    original_run = run.json()
    assert original_run['model_id'] == pid
    body = project['request']
    body['model']['name'] = 'Изменённая модель'
    updated = client.put(path, json={'request': body, 'expected_revision': 1}, headers=admin)
    assert updated.status_code == 200, updated.text
    assert updated.json()['revision'] == 2
    assert client.put(path, json={'request': body, 'expected_revision': 1}, headers=admin).status_code == 409
    assert client.get(path, headers=admin).json()['name'] == 'Изменённая модель'
    assert client.request('DELETE', path, json={'confirm_name':'неверное название'}, headers=admin).status_code == 422
    assert client.request('DELETE', path, json={'confirm_name':'Изменённая модель'}, headers=admin).status_code == 204
    assert client.get(path, headers=admin).status_code == 404
    # Удаление рабочего черновика не удаляет воспроизводимый расчёт.
    archived = client.get('/api/planning/runs/'+original_run['id'], headers=admin).json()
    assert archived['input_snapshot'] == original_run['input_snapshot']
    assert archived['result'] == original_run['result']

def test_planning_project_roles(client, admin):
    def credentials(client, admin, login, role):
        payload = {"login": login, "password": "LongPassword123!", "role": role}
        assert client.post("/api/users", json=payload, headers=admin).status_code == 201
        response = client.post("/api/auth/login", json={"login": login, "password": payload["password"]})
        assert response.status_code == 200
        return {"Authorization": "Bearer " + response.json()["access_token"]}
    body = json.loads((EXAMPLES/'workshop_planning_demo.json').read_text(encoding='utf-8'))
    payload = {'request': body}
    observer = credentials(client, admin, 'plan-observer', 'observer')
    manager = credentials(client, admin, 'plan-manager', 'manager')
    tech = credentials(client, admin, 'plan-tech', 'technologist')
    assert client.get('/api/planning/projects').status_code == 401
    for headers in (observer, manager):
        assert client.post('/api/planning/projects', json=payload, headers=headers).status_code == 403
    response = client.post('/api/planning/projects', json=payload, headers=tech)
    assert response.status_code == 201, response.text
    pid = response.json()['id']; path = '/api/planning/projects/'+pid
    assert client.get(path, headers=observer).status_code == 200
    assert client.put(path, json={**payload,'expected_revision':1}, headers=observer).status_code == 403
    assert client.put(path, json={**payload,'expected_revision':1}, headers=manager).status_code == 403
    assert client.request('DELETE',path,json={'confirm_name':body['model']['name']},headers=tech).status_code == 403
    assert client.post('/api/planning/analyze',json=response.json()['request'],headers=observer).status_code == 403
    assert client.post('/api/planning/analyze',json=response.json()['request'],headers=manager).status_code == 201

def test_project_rejects_malformed_contract(client, admin):
    body = json.loads((EXAMPLES/'workshop_planning_demo.json').read_text(encoding='utf-8'))
    body['model']['period_seconds'] = 0
    assert client.post('/api/planning/projects',json={'request':body},headers=admin).status_code == 422
    assert client.get('/api/planning/projects',headers=admin).json() == []