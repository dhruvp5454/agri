-- Run as postgres superuser on a fresh Linux VPS:
--   sudo -u postgres psql -f deploy/postgres/init.sql
-- Replace 'CHANGE_STRONG_PASSWORD' before running in production.

CREATE USER agrisathi WITH PASSWORD 'CHANGE_STRONG_PASSWORD';
ALTER ROLE agrisathi SET client_encoding TO 'utf8';
ALTER ROLE agrisathi SET default_transaction_isolation TO 'read committed';
ALTER ROLE agrisathi SET timezone TO 'Asia/Kolkata';

CREATE DATABASE agrisathi OWNER agrisathi;
GRANT ALL PRIVILEGES ON DATABASE agrisathi TO agrisathi;
