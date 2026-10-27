import os
import mariadb
from dotenv import load_dotenv

load_dotenv()


def conectar():
    return mariadb.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3307")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.getenv("DB_NAME", "banco_integrador"),
        connect_timeout=5,
    )
