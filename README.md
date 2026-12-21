# Library Management API

A backend library management REST API built with FastAPI and PostgreSQL.

This project was built to practice backend development: API design, authentication, database management, file storage, testing, containerization, and cloud deployment.

The API is deployed on Railway and provides user authentication, book management, borrowing workflows, image uploads, email verification, and password reset.

## Features

### Authentication and User Management

- User registration and management
- JWT authentication
- Access and refresh tokens (refresh tokens are rotated atomically)
- Role-based authorization
- Email verification using Resend
- Password reset through email
- Rate limiting on login and email-sending endpoints
- User avatar uploads

### Books and Borrowings

- Create, read, update, and delete books
- Search and filter books
- Book image uploads
- Borrowing books (a book cannot be borrowed twice at the same time)
- Returning borrowed books
- Borrowing management

### Database and Storage

- PostgreSQL database
- SQLAlchemy ORM
- Alembic database migrations
- Persistent file storage for uploaded images
- Environment-based database configuration

### Testing and Deployment

- Automated tests with pytest, including concurrency tests
- Docker and Docker Compose
- Deployment on Railway
- Environment variables for sensitive configuration

## Tech Stack

| Area | Technology |
| --- | --- |
| Language | Python |
| Framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Authentication | JWT |
| Email service | Resend API |
| Testing | pytest |
| Containerization | Docker and Docker Compose |
| Version control | Git and GitHub |

## Project Structure

```text
library-management-api/
├── app/
│   ├── book.py
│   ├── borrowing.py
│   ├── crud_book.py
│   ├── crud_borrowing.py
│   ├── crud_user.py
│   ├── database.py
│   ├── email_verification.py
│   ├── loggin_config.py
│   ├── login_user.py
│   ├── main.py
│   ├── models.py
│   ├── rate_limit.py
│   ├── schema.py
│   ├── security.py
│   ├── tokens.py
│   └── users.py
│
├── migrations/
├── tests/
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/azouz-coder/library-management-api.git
cd library-management-api
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## Environment Variables

Create a `.env` file in the project root. Example for local development:

```env
SECRET_KEY=your_secret_key

DB_HOST=localhost
DB_PORT=5432
DB_NAME=library_db
DB_USER=postgres
DB_PASSWORD=your_db_password

RESEND_API_KEY=your_resend_api_key
EMAIL_FROM=onboarding@resend.dev

BASE_URL=http://localhost:8000
STORAGE_DIR=storage
```

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Used for authentication and token security |
| `DB_HOST` | PostgreSQL host |
| `DB_PORT` | PostgreSQL port |
| `DB_NAME` | Database name |
| `DB_USER` | Database username |
| `DB_PASSWORD` | Database password |
| `RESEND_API_KEY` | Resend API key for sending emails |
| `EMAIL_FROM` | Sender email address |
| `BASE_URL` | Base URL used to build email links |
| `STORAGE_DIR` | Directory used to store uploaded files |
| `RATE_LIMIT_ENABLED` | Optional. Set to `false` to turn rate limiting off |

> [!WARNING]
> - Never commit your real `.env` file.
> - Never expose API keys, database passwords, or secret keys.
> - Use secure and unique credentials in production.

## Database Setup

Start PostgreSQL locally or with Docker Compose, then apply the migrations:

```bash
alembic upgrade head
```

## Running the API Locally

Start the development server:

```bash
uvicorn app.main:app --reload
```

The API is available at <http://127.0.0.1:8000>, and the interactive documentation at <http://127.0.0.1:8000/docs>.

## Running with Docker Compose

Make sure Docker Desktop is running and your environment variables are configured.

```bash
# Build and start the services
docker compose up --build -d

# View running containers
docker compose ps

# View application logs
docker compose logs -f api

# Stop the services
docker compose down
```

## Database Migrations

Apply the latest migrations:

```bash
alembic upgrade head
```

Check the current migration revision:

```bash
alembic current
```

Run `alembic upgrade head` on the production database before (or together with) deploying a version that adds a migration, because the new code needs the new schema.

The migration "one active borrowing per book" adds a unique index on `borrowing.isbn` for rows where `returned_at` is empty. If it fails, some book already has two open borrowings. Find them with:

```sql
SELECT isbn, count(*) FROM borrowing
WHERE returned_at IS NULL
GROUP BY isbn
HAVING count(*) > 1;
```

Return or delete the extra rows, then run the migration again.

## Security Notes

- A book can have only one borrowing that is not returned. The database enforces this with a unique index, so two requests at the same time cannot both borrow the same book (the second one gets `409`).
- Refresh tokens are rotated with one conditional `UPDATE`. If the same refresh token is sent twice at the same time, only one request succeeds and the other gets `401`.
- Login, forgot password, resend verification, and reset password have rate limits. They are kept in memory, per process, so they reset when the server restarts and are not shared between replicas.
- Access tokens carry `users.token_version`. A password reset raises it, so access tokens issued before the reset stop working.

## Testing

Run the complete test suite:

```bash
python -m pytest -v
```

The tests use a temporary SQLite database and do not modify the PostgreSQL database used by the application.

Some upload tests require sample image files that are listed in `.gitignore`. Add the required test images locally before running those tests.

## Deployment

The API is deployed on Railway with PostgreSQL.

The deployment includes:

- A PostgreSQL database connected to the API service
- Environment variables configured through Railway
- A persistent volume mounted at `/app/storage`, used for book images and user avatars
- Email verification and password reset using the Resend API
- A **Pre-deploy Command** set to `alembic upgrade head`, so migrations run before each deploy

Start the app with the `PORT` that Railway provides, and make sure the public domain's target port is the same port:

```bash
sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"
```

The `--proxy-headers` options let the rate limiter see the real client IP behind the Railway proxy.

The application uses environment-based configuration, so local development and production can use different database and storage settings.

## API Documentation

FastAPI generates interactive API documentation automatically. When running locally, the Swagger UI is at <http://127.0.0.1:8000/docs>. The deployed API can be reached through its Railway deployment URL.

## Project Purpose

This project helped me practice:

- REST API development
- Authentication and authorization
- PostgreSQL database management
- Database migrations
- File uploads and persistent storage
- Automated testing
- Docker containerization
- Cloud deployment
- External API integration

My next learning stages focus on automation tools, webhooks, AI APIs, and building practical AI agents.
