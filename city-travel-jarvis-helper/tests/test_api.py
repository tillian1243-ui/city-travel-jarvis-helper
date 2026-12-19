from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.settings import settings
object.__setattr__(settings,'action_api_key','test-key');object.__setattr__(settings,'writes_enabled',True)
client=TestClient(app);H={'Authorization':'Bearer test-key'}
def test_health():assert client.get('/health').json()['version']=='1.0.5'
def test_auth():assert client.get('/api/jarvis/manifest').status_code==401
def test_manifest():assert client.get('/api/jarvis/manifest',headers=H).json()['plugin_id']=='city-travel-jarvis'
def test_read():assert client.post('/api/jarvis/read',headers=H,json={'contract_version':'0.1.0','request_id':'REQ-API','capability':'city.cockpit','payload':{}}).json()['status']=='ok'


@pytest.mark.parametrize(
    'map_data, expected',
    [
        ({'distance_source': 'map', 'distance_km': 3.2, 'map_duration_min': 49},
         (3.2, 49, 'по карте', 'по карте')),
        ({'distance_source': 'map', 'distance_km': 3.2},
         (3.2, 48, 'по карте', 'оценка по темпу и расстоянию по карте')),
        ({'distance_km': 0.26, 'map_duration_min': 4},
         (2.22, 33, 'оценка по координатам', 'оценка по координатам')),
        ({}, (2.22, 33, 'оценка по координатам', 'оценка по координатам')),
    ],
)
def test_literary_walk_labels_and_disputed_addresses(map_data, expected):
    points = [
        {'name': 'Площадь из главы', 'latitude': 0, 'longitude': 0, 'place_type': 'book_place'},
        {'name': 'Дом у моста', 'latitude': 0, 'longitude': 0.01, 'confidence': 'hypothesis'},
        {'name': 'Похожий двор', 'latitude': 0, 'longitude': 0.02, 'place_type': 'atmosphere'},
    ]
    response = client.post('/api/jarvis/read', headers=H, json={
        'request_id': 'REQ-LITERARY',
        'capability': 'city.route.literary',
        'payload': {'points': points, **map_data},
    })
    assert response.status_code == 200
    result = response.json()
    assert result['status'] == 'partial'
    data = result['data']
    distance, duration, distance_label, duration_label = expected
    assert data['distance_km'] == distance
    assert data['expected_duration_min'] == [duration, duration]
    assert data['distance_label'] == distance_label
    assert data['duration_label'] == duration_label
    assert [point['name'] for point in data['points']] == [point['name'] for point in points]
    assert [point['place_label'] for point in data['points']] == [
        'место из книги', 'вероятный адрес', 'для атмосферы',
    ]
    assert data['disputed_points'] == result['warnings'][0]['points'] == ['Дом у моста']
    assert result['warnings'][0]['message'] == 'Спорные точки: Дом у моста'


def test_literary_walk_keeps_unattributed_distance_as_an_estimate():
    response = client.post('/api/jarvis/read', headers=H, json={
        'request_id': 'REQ-LITERARY-UNSOURCED',
        'capability': 'city.route.literary',
        'payload': {'distance_km': 0.26, 'map_duration_min': 9},
    })
    assert response.status_code == 200
    data = response.json()['data']
    assert data['distance_km'] == 0.26
    assert data['expected_duration_min'] == [4, 4]
    assert data['distance_label'] == 'источник расстояния не указан'
    assert data['duration_label'] == 'оценка по темпу и указанному расстоянию'


def test_openapi():
 schema=client.get('/openapi.json').json();ops=[]
 for item in schema['paths'].values():
  for method,op in item.items():
   if method.lower() in {'get','post','put','patch','delete'}:
    ops.append(op.get('operationId'));assert all(not(p.get('in')=='header' and p.get('name','').lower()=='authorization') for p in op.get('parameters',[]))
 assert len(ops)==6 and len(set(ops))==6


def test_api_commit_by_preview_id():
 preview=client.post('/api/jarvis/write/preview',headers=H,json={
  'contract_version':'0.1.0','request_id':'REQ-PREVIEW-PID','capability':'city.rule.save',
  'payload':{'rule':'api preview id test'},'context':{'dry_run':False}
 }).json()
 assert preview['status']=='preview_ready'
 committed=client.post('/api/jarvis/write/commit',headers=H,json={
  'contract_version':'0.1.0','request_id':'REQ-COMMIT-PID','capability':'city.rule.save',
  'preview_id':preview['preview_id'],'confirmed':True
 }).json()
 assert committed['status']=='committed'
