# Seatline

**[Open the interactive demo ↗](https://groot736.github.io/groot736/seatline/)**

Try two-minute seat holds across tabs in one browser. The Python server provides shared SQLite reservations when self-hosted.

A workshop box office for a 60-seat photography workshop. Pick up to four seats, hold them for two minutes, then confirm or release the entire group. Two clients can see the same free seat. Only one can claim it.

![Seatline workshop seat map with two seats selected](preview.jpg)

## Run it

Use Python 3.10+ with SQLite. All dependencies are in the standard library.

```sh
git clone https://github.com/groot736/Seatline.git
cd Seatline
python3 server.py --demo
```

Open [127.0.0.1:8090](http://127.0.0.1:8090) in two independent tabs. Choose D3 in each. Hold it in the first tab and watch it become unavailable in the second. Refresh the first tab to recover the countdown. Release the hold, let it expire or confirm to get a booking reference.

The demo starts with 16 booked seats in a temporary database. Run `python3 server.py` for a clean, persistent ledger in `seatline.sqlite3`. Override the file or port with `--db` and `--port`.

## Shared deployment

Run the Flask service with two Gunicorn workers, PostgreSQL and Redis on Docker Compose. In a fresh clone, generate a local password once. Keep the same .env when reusing the volume.

```sh
test -f .env || (umask 077 && python3 -c 'import secrets; print("DB_PASSWORD=" + secrets.token_hex(24))' > .env)
docker compose up --build
```

Open http://localhost:8090 and check /health. The shared service acquires short Redis leases in sorted seat order to absorb bursts. A transaction-scoped PostgreSQL advisory lock serializes writes for this one workshop even if Redis is unavailable. The claims primary key enforces one owner per seat. Redis never decides whether a ticket is valid. For remote use, terminate HTTPS at a trusted proxy, limit request rates and keep both stores private.

Use **Print ticket** to save a PDF. The ticket list is scoped to one tab. Before closing it, cancel any booking you no longer want. A reference alone cannot cancel a ticket. POST /api/cancel takes the original X-Reservation and an empty JSON object. Retries are safe.

## What prevents double booking?

1. The UI polls every two seconds. Its map can lag behind a concurrent write, so the server decides every claim.
2. [The ledger](booking.py) acquires SQLite’s writer lock with `BEGIN IMMEDIATE`, samples the clock, then reclaims expired holds. Reads also filter out expired rows, so the map stays correct during idle periods.
3. A primary key on the seat ID makes competing claims mutually exclusive. If one seat conflicts, the entire transaction rolls back, including any earlier seats in the request.
4. The browser generates a random token per selection and retains it in session storage. Replaying the same hold keeps the original expiry. Confirming twice returns the same reference. Released and expired tokens cannot claim inventory again.

## HTTP contract

[The HTTP adapter](server.py) serves the UI and five JSON endpoints. Send `X-Reservation` with 32 lowercase hexadecimal characters from a random UUID without hyphens. Treat it as a private bearer token. The public seat map omits tokens and references.

| Request | JSON body | Result |
| --- | --- | --- |
| GET /api/seats | None | Availability, server time and the caller’s reservation if a token is supplied |
| POST /api/hold | `{"seats":["D3","D4"]}` | Original or newly created reservation |
| POST /api/confirm | `{}` | Confirmed reservation with reference |
| POST /api/release | `{}` | Released reservation |

Use `Content-Type: application/json` for writes. Malformed selections return 400, unknown reservations return 404 and competing claims or invalid transitions return 409.

## Verification

```sh
python3 -m unittest -v
```

[The suite](test_booking.py) includes a 24-thread race for one seat, multi-seat rollback, a fake clock at the exact expiry boundary, replayed requests, persistence after reopening the database and tests against a real loopback HTTP server.

## Scope

This is a single-event, local demo. SQLite serializes writers. It works well for showing transaction boundaries on one machine. It does not implement accounts, payment, refunds, distributed locking or public hosting. The browser remembers a single reservation per tab. Save the reference before starting another booking. Historical tokens remain in the database to preserve retry semantics.
