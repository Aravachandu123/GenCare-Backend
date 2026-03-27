import threading
from db import get_db_connection

def connect():
    conn = get_db_connection()
    if conn:
        conn.close()

threads = []
for i in range(10):
    t = threading.Thread(target=connect)
    threads.append(t)
    t.start()

for t in threads:
    t.join()

print("Done")
