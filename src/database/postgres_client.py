
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()


DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "database": os.getenv("POSTGRES_ANALYTICS_DB", "demandpulse"),
    "user": os.getenv("POSTGRES_USER"),
    "password": os.getenv("POSTGRES_PASSWORD"),
}


def get_postgres_connection():
    """Create and return a PostgreSQL connection."""

    if not DB_CONFIG["user"] or not DB_CONFIG["password"]:
        raise ValueError(
            "POSTGRES_USER and POSTGRES_PASSWORD must be set."
        )

    return psycopg2.connect(**DB_CONFIG)


if __name__ == "__main__":
    conn = get_postgres_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), version();"
            )
            result = cursor.fetchone()

            print("Connected successfully!")
            print("Database:", result[0])
            print("PostgreSQL version:", result[1])
    finally:
        conn.close()
