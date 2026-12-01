
import mysql.connector

try:
    db = mysql.connector.connect(
        host="***.*.*.*",
        port=****,
        user="root",
        password="****",
        database="YOUR DB NAME"
    )

    if db.is_connected():
        print("MySQL Database Connected Successfully!")

        cursor = db.cursor()
        cursor.execute("SELECT DATABASE()")
        result = cursor.fetchone()

        print("Connected Database:", result[0])

        cursor.close()
        db.close()

except mysql.connector.Error as e:
    print("Database Connection Failed:", e)
