
import psycopg2


DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "demandpulse",
    "user": "airflow",
    "password": "airflow",
}


def get_postgres_connection():
    """Create and return a PostgreSQL connection."""
    connection = psycopg2.connect(**DB_CONFIG)
    return connection


if __name__ == "__main__":
    conn = get_postgres_connection()

    cursor = conn.cursor()
    cursor.execute("SELECT current_database(), version();")

    result = cursor.fetchone()
    print("Connected successfully!")
    print("Database:", result[0])
    print("PostgreSQL version:", result[1])

    cursor.close()
    conn.close()
