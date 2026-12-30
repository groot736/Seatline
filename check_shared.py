"""Integration checks against isolated Postgres and Redis services."""
from concurrent.futures import ThreadPoolExecutor
import uuid
from service import app, ledger
from booking import Problem
import os
from postgres import SharedLedger

clients = [ledger, SharedLedger(os.environ['DATABASE_URL'], os.environ['REDIS_URL'])]
tokens = [uuid.uuid4().hex for _ in range(24)]


def hold(i):
    try:
        clients[i % 2].change("hold", tokens[i], ["D3", "D4"])
        return tokens[i]
    except Problem as e:
        assert e.status == 409
        return None


with ThreadPoolExecutor(12) as pool:
    winners = list(filter(None, pool.map(hold, range(24))))
assert len(winners) == 1
key = winners[0]
with app.test_client() as client:
    assert client.get('/health').json['redis'] == 'ready'
    assert client.get('/').status_code == 200
    headers = {'X-Reservation': key}
    result = client.post('/api/confirm', headers=headers, json={}).json
    assert result['reference'] and result['status'] == 'booked'
    assert client.post('/api/confirm', headers=headers, json={}).json == result
    assert client.post('/api/cancel', headers=headers, json={}).json['status'] == 'released'
    assert clients[1].snapshot()['seats']['D3'] == 'free'
print("One winner from 24 requests across two clients. Confirmation, replay and cancellation passed.")
