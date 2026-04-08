# veritaban-sorgula

SQLite ile örnek stok kayıtları üreten ve konsoldan **doğal dil**, **virgüllü filtre** veya **tek kelime** ile sorgulamanı sağlayan küçük bir Python projesi.

## Gereksinimler

- Python 3.10+ (stdlib: `sqlite3`, `re`, `difflib` — ek paket gerekmez)

## Kurulum

```bash
git clone https://github.com/sametozlu/veritaban-sorgula.git
cd veritaban-sorgula
```

## Kullanım

### 1. Veritabanını oluştur

`main.py` `veriler.db` dosyasını oluşturur ve `kayitlar` tablosuna 100 satır rastgele örnek veri ekler.

```bash
python main.py
```

Tablo sütunları: `id`, `satir_no`, `kategori`, `adet`, `birim_fiyat`, `sehir`, `renk`.

### 2. Sorgu konsolu

```bash
python sorgu.py
```

| Ne yazarsın | Ne olur |
|-------------|---------|
| Boş Enter veya `hepsi` / `tum` / `*` | Tüm kayıtlar |
| `Ankara, Kırtasiye` | Şehir + kategori (sıra fark etmez) — özet + detay |
| Doğal cümle örn. `Ankara'daki yeşil gıda miktarı ne kadar` | Şehir, kategori ve renk tahmini; toplam adet, tutar, renk kırılımı |
| Tek kelime | Tüm alanlarda genel arama |
| `çık` / `quit` / `exit` | Çıkış |

## Proje yapısı

| Dosya | Açıklama |
|-------|----------|
| `main.py` | Veritabanı oluşturma ve örnek veri |
| `sorgu.py` | Etkileşimli sorgu ve SELECT örnekleri |
| `veriler.db` | Çalıştırınca oluşur (git’e eklenmez) |

## Lisans

İstediğiniz gibi kullanabilirsiniz.

## Repo

https://github.com/sametozlu/veritaban-sorgula
