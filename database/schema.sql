-- Legacy schema, kept for reference. The database is now managed by Alembic:
--   cd backend && alembic upgrade head
-- A database built from this file matches migration 0001_initial (see backend/alembic/README).

DROP TABLE IF EXISTS expenses;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id              SERIAL PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE categories (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE expenses (
    id           SERIAL PRIMARY KEY,
    amount       DECIMAL(10,2) NOT NULL CHECK (amount > 0),
    category_id  INTEGER NOT NULL REFERENCES categories(id),
    user_id      INTEGER NOT NULL REFERENCES users(id),
    note         TEXT,
    expense_date DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at   TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_expenses_user_id ON expenses(user_id);