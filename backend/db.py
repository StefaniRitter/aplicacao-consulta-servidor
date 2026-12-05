import psycopg
import os
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(env_path)

def get_connection():
    return psycopg.connect(
        os.environ["DATABASE_URL"], connect_timeout=10
    )
