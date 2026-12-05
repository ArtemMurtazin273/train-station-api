# Train Station API

REST API for a railway ticket service, built with **Django REST Framework**.
Passengers can search journeys between stations, see free seats and buy
tickets; administrators manage stations, routes, trains, crews and the
timetable.

## Features

- **JWT authentication** - register with an email, get an access/refresh token
  pair, refresh and verify tokens.
- **Stations, routes, train types, trains, crew** - full CRUD for admins,
  read-only for authenticated users.
- **Journeys (trips)** - a train riding along a route at a given time, with a
  crew assigned to it. The list shows readable names (`Kyiv`, `Lviv`,
  `Intercity+`) and the number of **free tickets** for every journey.
- **Search and filters** - journeys by departure/arrival station, date and
  train type; routes, trains, crew and stations by name.
- **Orders with tickets** - a user buys one or several tickets in one request.
  Everything is saved in a single transaction: if one ticket is invalid, the
  whole order is rejected.
- **Pagination** for journeys and orders (`?page=2&page_size=20`).
- **Interactive documentation** - Swagger UI and ReDoc, generated with
  `drf-spectacular`.
- **Admin panel** with inline tickets inside orders.
- **Docker + docker-compose** with PostgreSQL, a `wait_for_db` command, and a
  GitHub Actions pipeline (flake8, migrations check, tests on PostgreSQL).
- **Demo data command** - `seed_demo_data` fills the database with stations,
  trains, journeys and ready-to-use accounts.

### Business rules (additional custom logic)

| Rule | Where it is enforced |
| --- | --- |
| A route cannot start and end at the same station; one route per direction | DB constraints + API validation |
| `arrival_time` must be later than `departure_time` | DB constraint + API/admin validation |
| A **train** cannot be assigned to two journeys that overlap in time | API + admin validation |
| A **crew member** cannot be assigned to two journeys that overlap in time | API validation |
| A ticket's `cargo` (carriage) must be in `1..train.cargo_num` and `seat` in `1..train.places_in_cargo` | Model + API validation |
| A seat can be sold only once per journey (also safe against two people buying at the same moment) | DB unique constraint + API validation |
| The same seat cannot appear twice in one order | API validation |
| Tickets cannot be bought for a journey that has already departed | API validation |
| Users see only **their own** orders | Queryset filtering |
| Stations/trains/etc. that are in use cannot be deleted (`409 Conflict` instead of a server error) | API |

> `cargo` is the name used in the project scheme for a railway **carriage
> (wagon)**. A train with `cargo_num=9` and `places_in_cargo=48` has 432 seats.

## Database structure

![Database structure](docs/db_structure.png)

The editable draw.io source is in [`docs/db_structure.drawio`](docs/db_structure.drawio)
(open it at [draw.io](https://app.diagrams.net/)).

## Tech stack

Python 3.12, Django 5.2, Django REST Framework, Simple JWT, drf-spectacular,
PostgreSQL 16 (SQLite for quick local runs), Docker, GitHub Actions, flake8.

## Getting started

### Option 1: Docker (recommended, uses PostgreSQL)

Requires [Docker](https://docs.docker.com/get-docker/) with Compose.

```shell
git clone <repository-url>
cd train-station-api
cp .env.sample .env            # Windows (cmd): copy .env.sample .env
docker compose up --build
```

The API is now available at <http://127.0.0.1:8000/>. Migrations are applied
automatically on start. In a second terminal, load demo data:

```shell
docker compose exec app python manage.py seed_demo_data
```

Useful commands:

```shell
docker compose exec app python manage.py createsuperuser   # your own admin
docker compose exec app python manage.py test              # run the tests
docker compose down                                        # stop (keeps data)
docker compose down -v                                     # stop and delete data
```

### Option 2: Run locally without Docker (SQLite, zero setup)

Requires Python 3.12+.

```shell
git clone <repository-url>
cd train-station-api
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data    # optional demo data and accounts
python manage.py runserver
```

If the `POSTGRES_HOST` environment variable is not set, the project stores
data in a local `db.sqlite3` file. To use your own PostgreSQL server, set the
variables from [`.env.sample`](.env.sample) (`POSTGRES_HOST`, `POSTGRES_DB`,
`POSTGRES_USER`, `POSTGRES_PASSWORD`, ...).

### Environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | insecure dev key | Django secret key - **change it in production** |
| `DJANGO_DEBUG` | `1` | `1` enables debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,0.0.0.0,[::1]` | Comma-separated hosts |
| `POSTGRES_HOST` | _(unset -> SQLite)_ | Database host; set it to use PostgreSQL |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_PORT` | see `.env.sample` | Database credentials |
| `THROTTLE_ANON_RATE` / `THROTTLE_USER_RATE` | `200/hour` / `2000/hour` | API rate limits |

## Getting access to the API

Open the interactive docs at **<http://127.0.0.1:8000/api/doc/swagger/>**
(ReDoc: `/api/doc/redoc/`, raw schema: `/api/schema/`).

### 1. Use the demo accounts (after `seed_demo_data`)

| Role | Email | Password | Can do |
| --- | --- | --- | --- |
| Admin | `admin@train-station.com` | `adminpass123` | everything, including the admin panel |
| User | `user@train-station.com` | `userpass123` | read data, buy tickets |

These accounts are for **local demo only**. Skip them with
`python manage.py seed_demo_data --no-users`.

### 2. ...or register your own account

```shell
curl -X POST http://127.0.0.1:8000/api/user/register/ \
  -H "Content-Type: application/json" \
  -d '{"email": "me@example.com", "password": "strongpass123"}'
```

Newly registered users are regular users. To get an admin, run
`createsuperuser`.

### 3. Get a JWT token

```shell
curl -X POST http://127.0.0.1:8000/api/user/token/ \
  -H "Content-Type: application/json" \
  -d '{"email": "me@example.com", "password": "strongpass123"}'
```

The response contains `access` (valid 30 minutes) and `refresh` (valid 1 day)
tokens. Get a new access token with `POST /api/user/token/refresh/`.

### 4. Use the token

- **curl / Postman:** send the header `Authorization: Bearer <access token>`.
- **Swagger UI:** click **Authorize** and paste the access token (without the
  word `Bearer`).
- **Browsable API (in a browser):** open <http://127.0.0.1:8000/api/station/>,
  click **Log in** and enter your email and password (session login).

## API overview

Base URL: `http://127.0.0.1:8000/api/`

| Endpoint | Methods | Access |
| --- | --- | --- |
| `user/register/` | `POST` | anyone |
| `user/token/`, `user/token/refresh/`, `user/token/verify/` | `POST` | anyone |
| `user/me/` | `GET`, `PUT`, `PATCH` | authenticated |
| `station/stations/` | `GET` / `POST` / `PUT` / `PATCH` / `DELETE` | read: authenticated, write: admin |
| `station/routes/` | same | read: authenticated, write: admin |
| `station/train_types/` | same | read: authenticated, write: admin |
| `station/trains/` | same | read: authenticated, write: admin |
| `station/crew/` | same | read: authenticated, write: admin |
| `station/journeys/` | same | read: authenticated, write: admin |
| `station/orders/` | `GET`, `POST` (`GET /{id}/`) | authenticated, own orders only |

### Filters

| Endpoint | Query parameters |
| --- | --- |
| `station/stations/` | `name` |
| `station/routes/` | `source`, `destination` (station names, partial match) |
| `station/trains/` | `name`, `train_type` (ids, comma-separated: `1,2`) |
| `station/crew/` | `name` (first or last name) |
| `station/journeys/` | `source`, `destination`, `date` (`YYYY-MM-DD`), `train_type` (ids), `page`, `page_size` |

Example - journeys from Kyiv to Lviv on a given day:

```
GET /api/station/journeys/?source=kyiv&destination=lviv&date=2026-12-10
```

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "route": "Kyiv - Lviv",
      "source": "Kyiv",
      "destination": "Lviv",
      "train": "IC+ 701",
      "train_type": "Intercity+",
      "departure_time": "2026-12-10T07:00:00Z",
      "arrival_time": "2026-12-10T12:30:00Z",
      "tickets_available": 432
    }
  ]
}
```

`GET /api/station/journeys/{id}/` additionally returns the crew, the train
details and `taken_places` (list of occupied `cargo`/`seat` pairs).

### Buying tickets

```
POST /api/station/orders/
```

```json
{
  "tickets": [
    {"journey": 1, "cargo": 1, "seat": 1},
    {"journey": 1, "cargo": 1, "seat": 2}
  ]
}
```

> In the Browsable API the HTML form cannot render a list of tickets - use the
> **Raw data** tab (JSON) to send the order.

## Tests and code style

```shell
python manage.py test      # uses PostgreSQL if POSTGRES_HOST is set
flake8                     # code style
```

The same checks run in GitHub Actions for every pull request.

## Project structure

```
train_station_service/   project settings and root urls
user/                    custom email-based User model, register / JWT / me
station/                 models, serializers, viewsets, permissions, admin
  management/commands/   wait_for_db, seed_demo_data
  tests/                 model, API and command tests
docs/                    database diagram (draw.io source + png)
Dockerfile, docker-compose.yml, .env.sample
.github/workflows/ci.yml
```
