Library Management API

A backend library management API built with FastAPI and PostgreSQL. This project was developed as part of my journey toward becoming an AI Automation and AI Agent Engineer.

The API is deployed on Railway and includes authentication, book management, borrowing workflows, image storage, and email verification.

Features

Authentication and Users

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
- Borrowing and returning books

Database and Storage

- PostgreSQL database
- SQLAlchemy ORM
- Alembic database migrations
- Persistent file storage for uploaded images

Testing and Deployment

- Automated tests with pytest
- Docker and Docker Compose
- Deployment on Railway
- Environment variables for sensitive configuration

Tech Stack

- Python
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic
- JWT
- pytest
- Docker
- Docker Compose
- Resend API
- Git and GitHub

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
├── migrations/
├── tests/
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
└── README.md

Installation

Clone the repository:

git clone https://github.com/azouz-coder/library-management-api.git
cd library-management-api

Create and activate a virtual environment:

Windows:

python -m venv .venv
.venv\Scripts\activate

Linux / macOS:

python -m venv .venv
source .venv/bin/activate

Install dependencies:

pip install -r requirements.txt

Environment Variables

Create a ".env" file in the project root.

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

- "SECRET_KEY" is required for authentication and token security.
- "RESEND_API_KEY" is used to send verification and password reset emails.
- "EMAIL_FROM" specifies the sender address.
- "BASE_URL" is used to generate links in emails.
- "STORAGE_DIR" specifies where uploaded files are stored.

Never commit your real ".env" file or expose API keys and secrets.

Note: Resend's testing domain ("onboarding@resend.dev") is restricted to sending emails to the email address associated with your Resend account. Sending to other recipients requires a verified domain.

Database Setup

Create a PostgreSQL database using the settings in your ".env" file.

Run database migrations:

alembic upgrade head

Run the API Locally

uvicorn app.main:app --reload

Open the interactive API documentation:

http://127.0.0.1:8000/docs

Run with Docker Compose

Make sure Docker Desktop is running and your environment variables are configured.

Build and start the services:

docker compose up --build -d

View running containers:

docker compose ps

View application logs:

docker compose logs -f api

Stop the services:

docker compose down

Database Migrations

To apply the latest migrations:

alembic upgrade head

Run Tests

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

The application uses environment-based configuration so local development and deployment can use different database and storage settings.

Purpose

This project helped me develop practical backend engineering skills, including API development, authentication, database management, testing, containerization, deployment, and external API integration.

My next learning stages focus on automation tools, webhooks, AI APIs, and building AI agents.
