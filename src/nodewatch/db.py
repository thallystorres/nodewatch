import os

from sqlalchemy import URL


def criar_url_do_banco() -> URL:
    return URL.create(
        drivername="postgresql+psycopg",
        host="127.0.0.1",
        database=os.environ["POSTGRES_DB"],
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        port=int(os.environ["POSTGRES_PORT"]),
    )
