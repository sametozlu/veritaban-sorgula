import random
import sqlite3

DB_NAME = "veriler.db"
KATEGORILER = ["Elektronik", "Gıda", "Kırtasiye", "Tekstil", "Oyuncak", "Spor"]
SEHIRLER = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Adana", "Trabzon"]
RENKLER = ["kırmızı", "mavi", "yeşil", "siyah", "beyaz", "turuncu"]

def main():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS kayitlar")
    cur.execute(
        "CREATE TABLE kayitlar (id INTEGER PRIMARY KEY AUTOINCREMENT, satir_no INTEGER NOT NULL, "
        "kategori TEXT NOT NULL, adet INTEGER NOT NULL, birim_fiyat REAL NOT NULL, "
        "sehir TEXT NOT NULL, renk TEXT NOT NULL)"
    )
    veriler = [
        (i, random.choice(KATEGORILER), random.randint(1, 500), round(random.uniform(9.99, 999.99), 2),
         random.choice(SEHIRLER), random.choice(RENKLER))
        for i in range(1, 101)
    ]
    cur.executemany(
        "INSERT INTO kayitlar (satir_no, kategori, adet, birim_fiyat, sehir, renk) VALUES (?,?,?,?,?,?)",
        veriler,
    )
    conn.commit()
    conn.close()
    print(f"'{DB_NAME}' oluşturuldu, 100 satır eklendi (6 veri sütunu).")

if __name__ == "__main__":
    main()
