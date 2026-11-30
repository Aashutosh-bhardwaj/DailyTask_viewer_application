
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import os

load_dotenv()


def get_db_connection():
    try:
        config = {
            "host": os.environ["DB_HOST"],
            "user": os.environ["DB_USER"],
            "password": os.environ["DB_PASSWORD"],
            "database": os.environ["DB_NAME"],
            "port": int(os.getenv("DB_PORT", "4000"))
        }

        ssl_ca = os.getenv("DB_SSL_CA")

        if ssl_ca:
            config["ssl_ca"] = ssl_ca
            config["ssl_verify_cert"] = True

        connection = mysql.connector.connect(**config)

        if connection.is_connected():
            print("Database Connected Successfully!")

        return connection

    except (Error, KeyError, ValueError) as e:
        print("Database Connection Failed:", e)
        raise
