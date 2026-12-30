"""Same-origin HTTP service for the container deployment."""
import os
import re
import psycopg
import redis
from flask import Flask, jsonify, request
from booking import Problem
from postgres import SharedLedger

app = Flask(__name__, static_folder='web', static_url_path='/static')
app.config.update(MAX_CONTENT_LENGTH=2048)
ledger = SharedLedger(os.environ['DATABASE_URL'], os.environ['REDIS_URL'])


@app.get('/')
@app.get('/<name>')
def assets(name='index.html'):
    if name not in ('index.html', 'app.js', 'style.css'):
        return jsonify(error='Unknown asset'), 404
    return app.send_static_file(name)


@app.after_request
def headers(response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@app.get('/health')
def health():
    with ledger.connection() as db:
        db.execute('SELECT 1')
    try:
        ledger.cache.ping()
        cache = 'ready'
    except redis.RedisError:
        cache = 'degraded'
    return jsonify(database='ready', redis=cache)


@app.errorhandler(psycopg.Error)
def unavailable(_):
    return jsonify(error='Database unavailable. Retry shortly.'), 503


@app.route('/api/<action>', methods=['GET', 'POST'])
def api(action):
    token = request.headers.get('X-Reservation')
    if token is not None and not re.fullmatch('[a-f0-9]{32}', token):
        return jsonify(error='Invalid reservation token'), 400
    if request.method == 'GET' and action == 'seats':
        return jsonify(ledger.snapshot(token))
    if request.method != 'POST' or action == 'seats':
        return jsonify(error='Unknown route'), 404
    if request.headers.get('Sec-Fetch-Site') not in (None, 'same-origin'):
        return jsonify(error='Use the booking page'), 403
    if not request.is_json:
        return jsonify(error='JSON required'), 415
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error='Expected JSON object'), 400
    try:
        return jsonify(ledger.change(action, token, body.get('seats')))
    except Problem as error:
        return jsonify(error=str(error)), error.status
