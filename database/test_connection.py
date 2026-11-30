from sqlalchemy import text
from database.connection import engine

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT version()"))
        print("\n================================")
        print(" SENTINELOPS DATABASE CONNECTION")
        print("================================")
        print("STATUS: CONNECTED")
        print("DATABASE:", connection.execute(
            text("SELECT current_database()")
        ).scalar())
        print("POSTGRESQL:", result.scalar())

except Exception as error:
    print("STATUS: CONNECTION FAILED")
    print("ERROR:", error)