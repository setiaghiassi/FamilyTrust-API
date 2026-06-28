# Family Trust API

A secure management system for family trust funds, loans, installment payments, and membership fees.

## Features

- **JWT authentication** with register/login/refresh endpoints
- **Atomic financial operations** with audit logging
- **Role-based access**: members see their own data; admins approve loans
- **Membership tracking** with duplicate-payment prevention
- **REST API** with pagination and OpenAPI docs at `/api/docs/`
- **Modern dashboard** served at `/`

## Quick Start

### 1. Create virtual environment

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
copy .env.example .env        # Windows
# cp .env.example .env        # macOS/Linux
```

Edit `.env` and set a strong `SECRET_KEY`.

### 4. Run migrations

```bash
python manage.py migrate
```

### 5. Create admin user

```bash
python manage.py createsuperuser
```

### 6. Start server

```bash
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) for the dashboard or [http://127.0.0.1:8000/api/docs/](http://127.0.0.1:8000/api/docs/) for API documentation.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register/` | Register a new user |
| POST | `/api/auth/login/` | Obtain JWT access + refresh tokens |
| POST | `/api/auth/refresh/` | Refresh access token |
| GET | `/api/funds/` | List funds |
| POST | `/api/funds/` | Create a fund |
| POST | `/api/funds/{id}/deposit/` | Deposit to a fund |
| GET/POST | `/api/loans/` | List or request loans |
| POST | `/api/loans/{id}/approve/` | Admin: approve loan |
| GET | `/api/installments/` | List installments |
| POST | `/api/installments/{id}/pay/` | Pay an installment |
| GET | `/api/membership/status/` | Check membership for current month |
| POST | `/api/membership/pay/` | Pay membership fee |
| GET | `/api/transactions/` | Read-only transaction history |

## Production Notes

- Set `DEBUG=False` in `.env`
- Use PostgreSQL via `DATABASE_URL` and DB settings
- Restrict `CORS_ALLOWED_ORIGINS` to your frontend domain
- Financial audit logs are written to `financial_audit.log`

## Tests

```bash
python manage.py test
```
