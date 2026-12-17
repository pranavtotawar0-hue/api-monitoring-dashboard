"""Creates the app database and the test database if they do not exist yet.

Run once, after putting your PostgreSQL password in .env:  python setup_db.py
"""

import os

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

import config
from database import db


def create_database(url):
    name = conninfo_to_dict(url)["dbname"]
    # CREATE DATABASE needs a connection to a database that already exists
    # ("postgres" always does) and cannot run inside a transaction (autocommit).
    with psycopg.connect(make_conninfo(url, dbname="postgres"), autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
        ).fetchone()
        if exists:
            print(f"{name}: already exists")
        else:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            print(f"{name}: created")


if __name__ == "__main__":
    create_database(config.DATABASE_URL)
    if os.getenv("TEST_DATABASE_URL"):
        create_database(os.environ["TEST_DATABASE_URL"])
    db.create_tables()
    print("Tables are ready.")
