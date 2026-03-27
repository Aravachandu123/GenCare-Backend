import threading
import mysql.connector
from db import db_config

def connect():
    config = db_config.copy()
    config['use_pure'] = True
    conn = mysql.connector.connect(**config)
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
