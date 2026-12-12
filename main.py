from datetime import datetime
import time
import os

while True:
    now = datetime.now()

    date = now.strftime("%A, %B %d, %Y")
    current_time = now.strftime("%H:%M:%S")

    print("Moore Family Dashboard")
    print("----------------------")
    print(date)
    print(current_time)

    time.sleep(1)
    os.system("clear")


