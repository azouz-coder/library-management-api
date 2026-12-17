Library Management API

A backend library management REST API built with FastAPI and PostgreSQL.

This project was developed to demonstrate practical backend engineering skills, including API development, authentication, database management, file storage, testing, containerization, and cloud deployment.

The API is deployed on Railway and provides user authentication, book management, borrowing workflows, image uploads, email verification, and password reset functionality.

Features

Authentication and User Management

- User registration and management
- JWT authentication
- Access and refresh tokens
- Role-based authorization
- Email verification using Resend
- Password reset through email
- User avatar uploads

Books and Borrowings

- Create, read, update, and delete books
- Search and filter books
- Book image uploads
- Borrowing books
- Returning borrowed books
- Borrowing management

Database and Storage

- PostgreSQL database
- SQLAlchemy ORM
- Alembic database migrations
- Persistent file storage for uploaded images
- Environment-based database configuration

Testing and Deployment

- Automated tests with pytest
- Docker and Docker Compose
- Deployment on Railway
- Persistent storage for uploaded files
- Environment variables for sensitive configuration

Tech Stack

- Language: Python
- Framework: FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Migrations: Alembic
- Authentication: JWT
- Email Service: Resend API
- Testing: pytest
- Containerization: Docker and Docker Compose
- Version Control: Git and GitHub

Project Structure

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

Installation

1. Clone the repository

git clone https://github.com/azouz-coder/library-management-api.git
cd library-management-api

2. Create a virtual environment

python -m venv .venv

Activate it on Windows:

.venv\Scripts\Activate.ps1

On Linux or macOS:

source .venv/bin/activate

3. Install dependencies

pip install -r requirements.txt

Environment Variables

Create a ".env" file in the project root and configure the required environment variables.

Example for local development:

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

Environment Variables Description

Variable| Description
SECRET_KEY| Used for authentication and token security
DB_HOST| PostgreSQL host
DB_PORT| PostgreSQL port
DB_NAME| Database name
DB_USER| Database username
DB_PASSWORD| Database password
RESEND_API_KEY| Resend API key for sending emails
EMAIL_FROM| Sender email address
BASE_URL| Base URL used to generate email links
STORAGE_DIR| Directory used to store uploaded files

Important Security Notes

- Never commit your real ".env" file.
- Never expose API keys, database passwords, or secret keys.
- Use secure and unique credentials in production.

Resend Email Configuration

Resend's testing domain ("onboarding@resend.dev") is restricted to sending emails to the email address associated with your Resend account.

Sending emails to other recipients requires a verified domain.

Database Setup

Create a PostgreSQL database using the configuration specified in your ".env" file.

Apply database migrations:

alembic upgrade head

Alembic manages database schema changes and keeps the database structure synchronized with the application models.

Running the API Locally

Start the development server:

uvicorn app.main:app --reload

The API will be available at:

http://127.0.0.1:8000

Interactive API documentation:

http://127.0.0.1:8000/docs

Running with Docker Compose

Make sure Docker Desktop is running and your environment variables are configured.

Build and start the services

docker compose up --build -d

View running containers

docker compose ps

View application logs

docker compose logs -f api

Stop the services

docker compose down

Database Migrations

To apply the latest database migrations:

alembic upgrade head

To check the current migration revision:

alembic current

Run "alembic upgrade head" on the production database before (or together with) deploying a version that adds a migration, because the new code needs the new schema.

The migration "one active borrowing per book" adds a unique index on borrowing.isbn for rows with returned_at empty. If it fails, some book already has two open borrowings. Find them with:

SELECT isbn, count(*) FROM borrowing WHERE returned_at IS NULL GROUP BY isbn HAVING count(*) > 1;

Return or delete the extra rows, then run the migration again.

Security Notes

- A book can have only one borrowing that is not returned. The database enforces this with a unique index, so two requests at the same time cannot both borrow the same book (the second one gets 409).
- Refresh tokens are rotated with one conditional UPDATE. If the same refresh token is sent twice at the same time, only one request succeeds and the other gets 401.
- Login, forgot password, resend verification, and reset password have rate limits. They are kept in memory, per process, so they reset when the server restarts and are not shared between replicas. Set RATE_LIMIT_ENABLED=false to turn them off.
- Access tokens carry users.token_version. A password reset raises it, so access tokens issued before the reset stop working.
- The Dockerfile starts uvicorn with "--proxy-headers --forwarded-allow-ips *" so the rate limits see the real client IP behind the Railway proxy. If the start command is set in the Railway dashboard, use the same options there.

Testing

Run the complete test suite:

python -m pytest -v

The tests use a temporary SQLite database and do not modify the PostgreSQL database used by the application.

Some upload tests require sample image files that are listed in ".gitignore". Add the required test images locally before running those tests.

Deployment

The API is deployed on Railway with PostgreSQL.

The deployment includes:

- PostgreSQL database connected to the API service
- Environment variables configured through Railway
- Persistent volume mounted at "/app/storage"
- Book images and user avatars stored in persistent storage
- Email verification and password reset using the Resend API

The application uses environment-based configuration, allowing local development and production deployment to use different database and storage settings.

API Documentation

FastAPI automatically generates interactive API documentation.

When running locally:

- Swagger UI: http://127.0.0.1:8000/docs

The deployed API can be accessed through its Railway deployment URL.

Project Purpose

This project helped me develop practical backend engineering skills, including:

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
