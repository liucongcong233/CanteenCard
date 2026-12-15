# CanteenCard

## Team Members

- ZHOU YI
- WU SIYUAN
- LIU CONGWEN

The campus canteen card. Students keep money on their card, send money to a friend with a
short message, and read their receipts. Cashiers add money to a card at the desk. An admin
manages the users and has two small server tools.

This is a practice app for the Computer Security course. Do not deploy it anywhere real.

## Run it

You need Docker with the Compose plugin.

```
git clone git@github.com:<your-group-fork>/CanteenCard.git canteencard
cd canteencard
docker compose up
```

The first start builds the image, starts PostgreSQL and loads the seed data.
Compose also generates separate JWT and Flask session signing keys in the local
`signing_keys` volume. Rebuilding the web container reuses this pair. Replacing
the keys invalidates existing API tokens and browser sessions.
Compose also provisions independent database and administrator passwords. On upgrade, the database role and original administrator account receive the deployment credentials. The existing card balances, receipts and student logins are retained. The administrator password is in the protected file `/run/canteencard-keys/admin-password` inside the web container. Back up the credential volumes together with the database.

When it is ready, open:

```
http://localhost:8081
```

CanteenCard uses ports **8081** and **5433**, so it can run next to NotesApp.

## Test account

| Role    | Username | Password  |
|---------|----------|-----------|
| Student | `alice`  | `alicepw` |

There are 12 students, 2 cashiers and 1 admin. You get one student account.

## Stack

- Python 3.11 + Flask (server-rendered Jinja2 pages and a small JSON API)
- PostgreSQL 15
- Docker Compose (`web` and `db` services)

## Reset

```
docker compose down -v   # wipes the database volume
docker compose up        # reloads the seed data
```

After you change the code, rebuild: `docker compose up --build`.

## Your audit

Write your findings in [`AUDIT.md`](AUDIT.md). The project brief is on the course site.
