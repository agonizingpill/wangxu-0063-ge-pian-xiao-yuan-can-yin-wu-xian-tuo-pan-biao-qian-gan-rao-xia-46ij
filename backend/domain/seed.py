"""Synthetic kitchen routes, classes and healthy scan distributions."""


def seed(conn):
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO lanes VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",[
            ("LANE-ORDER","Kitchen pickup","regular"),("LANE-READ","Cafeteria desk","regular"),
            ("LANE-SAFE","Sealed counter","separate"),
        ])
        cursor.executemany("INSERT INTO trays VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",[
            ("TRAY-A1","TAG-Q01","regular"),("TRAY-A2","TAG-Q02","regular"),("TRAY-X1","TAG-X01","separate"),
        ])
        cursor.executemany("INSERT INTO healthy_readings VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",[
            (f"REF-{i:02}","LANE-READ",40,36+i%5,20+(i*7)%16,1.8+((i*17)%21)*.07) for i in range(45)
        ])
