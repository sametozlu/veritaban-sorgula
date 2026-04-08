import re
import sqlite3
from difflib import get_close_matches

from main import DB_NAME, KATEGORILER, RENKLER, SEHIRLER

# --- Tam SELECT örnekleri (referans) ---
SELECT_TUMU = "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar;"
SELECT_ID = "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE id = ?;"
SELECT_SATIR = "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE satir_no = ?;"
SELECT_KATEGORI = "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE kategori LIKE ?;"
SELECT_SEHIR = "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE sehir LIKE ?;"
SELECT_RENK = "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE renk LIKE ?;"
SELECT_KELIME_ESLESME = """
SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk
FROM kayitlar
WHERE kategori LIKE ?
   OR sehir LIKE ?
   OR renk LIKE ?
   OR CAST(id AS TEXT) LIKE ?
   OR CAST(satir_no AS TEXT) LIKE ?
   OR CAST(adet AS TEXT) LIKE ?
   OR CAST(birim_fiyat AS TEXT) LIKE ?
"""
WHERE_SEHIR_VE_KATEGORI = """
(sehir LIKE ? AND kategori LIKE ?) OR (sehir LIKE ? AND kategori LIKE ?)
"""
SELECT_COMBO_DETAY = (
    "SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE " + WHERE_SEHIR_VE_KATEGORI
)
SELECT_COMBO_OZET = f"""
SELECT COUNT(*), COALESCE(SUM(adet), 0), COALESCE(SUM(adet * birim_fiyat), 0)
FROM kayitlar
WHERE {WHERE_SEHIR_VE_KATEGORI}
"""
SELECT_COMBO_RENK = f"""
SELECT renk, COUNT(*) AS kayit_sayisi, SUM(adet) AS adet_toplami
FROM kayitlar
WHERE {WHERE_SEHIR_VE_KATEGORI}
GROUP BY renk
ORDER BY adet_toplami DESC
"""

STOP_KELIMELER = frozenset({
    "ne", "kadara", "kadar", "kaç", "kac", "var", "mi", "mı", "mu", "mü",
    "getir", "bilgi", "söyle", "soyle", "için", "icin", "nedir", "olan",
    "the", "a", "an", "how", "much", "is", "are", "ve", "ile",
    "miktar", "miktari", "miktarı", "miktarda", "adedi", "adet", "aded",
})


def fold(s: str) -> str:
    s = s.lower()
    for a, b in (
        ("ı", "i"), ("i̇", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"),
        ("ö", "o"), ("ç", "c"), ("â", "a"),
    ):
        s = s.replace(a, b)
    return s


def temizle_metin(raw: str) -> str:
    s = re.sub(r"[\s'\".,!?;:]+", " ", raw.strip())
    return " ".join(s.split())


def _yakın_esles(liste: list[str], aday: str, cutoff: float = 0.55) -> str | None:
    if len(aday) < 2:
        return None
    anahtarlar = [fold(x) for x in liste]
    ad = fold(aday)
    m = get_close_matches(ad, anahtarlar, n=1, cutoff=cutoff)
    if not m:
        return None
    i = anahtarlar.index(m[0])
    return liste[i]


def _kelime_listesi(ct: str) -> list[str]:
    parcalar = [p for p in re.split(r"\s+", ct) if p]
    ek = []
    for p in parcalar:
        for suf in ("daki", "deki", "lık", "lik", "de", "da", "ki"):
            if len(p) > len(suf) + 2 and fold(p).endswith(suf):
                ek.append(p[: -len(suf)])
    return list({*parcalar, *ek})


def dogal_sorgu_coz(ct: str) -> tuple[str | None, str | None, str | None]:
    """Cümleden şehir, kategori, renk tahmin et (sıra önemli değil).

    Önce şehir, sonra renk (yesil → Tekstil yanlışını önlemek için), en son daha
    sıkı eşikle kategori (gifa → Gıda gibi yazım toleransı).
    """
    hf = fold(ct)
    kelimeler = _kelime_listesi(ct)
    sehir, kategori, renk = None, None, None

    for s in SEHIRLER:
        fs = fold(s)
        if fs in hf:
            sehir = s
            break
        for k in kelimeler:
            if len(k) >= 3 and fs in fold(k):
                sehir = s
                break
        if sehir:
            break
    if sehir is None:
        for w in kelimeler:
            if w.lower() in STOP_KELIMELER or len(w) < 3:
                continue
            m = _yakın_esles(SEHIRLER, w, 0.62)
            if m:
                sehir = m
                break

    for r in RENKLER:
        fr = fold(r)
        if fr in hf:
            renk = r
            break
    if renk is None:
        for w in kelimeler:
            if w.lower() in STOP_KELIMELER or len(w) < 3:
                continue
            m = _yakın_esles(RENKLER, w, 0.58)
            if m:
                renk = m
                break

    for k in KATEGORILER:
        fk = fold(k)
        if fk in hf:
            kategori = k
            break
    if kategori is None:
        for w in kelimeler:
            wl = w.lower()
            if wl in STOP_KELIMELER or len(w) < 3:
                continue
            if renk and fold(w) == fold(renk):
                continue
            m = _yakın_esles(KATEGORILER, w, 0.68)
            if m:
                kategori = m
                break

    return sehir, kategori, renk


def _combo_params(a: str, b: str):
    p1, p2 = f"%{a}%", f"%{b}%"
    return (p1, p2, p2, p1)


def ozet_coklu_filtre_yaz(cur, sehir: str | None, kategori: str | None, renk: str | None):
    parca = []
    params: list = []
    if sehir:
        parca.append("sehir LIKE ?")
        params.append(f"%{sehir}%")
    if kategori:
        parca.append("kategori LIKE ?")
        params.append(f"%{kategori}%")
    if renk:
        parca.append("renk LIKE ?")
        params.append(f"%{renk}%")
    where = " AND ".join(parca)

    ozet_sql = f"""
    SELECT COUNT(*), COALESCE(SUM(adet), 0), COALESCE(SUM(adet * birim_fiyat), 0)
    FROM kayitlar
    WHERE {where}
    """
    renk_sql = f"""
    SELECT renk, COUNT(*) AS kayit_sayisi, SUM(adet) AS adet_toplami
    FROM kayitlar
    WHERE {where}
    GROUP BY renk
    ORDER BY adet_toplami DESC
    """
    detay_sql = f"SELECT id, satir_no, kategori, adet, birim_fiyat, sehir, renk FROM kayitlar WHERE {where}"

    etiket = []
    if sehir:
        etiket.append(f"şehir={sehir}")
    if kategori:
        etiket.append(f"kategori={kategori}")
    if renk:
        etiket.append(f"renk={renk}")

    print(f"\n  --- Özet (anladım: {', '.join(etiket)}) ---")
    cur.execute(ozet_sql, params)
    kayit_sayisi, toplam_adet, toplam_tutar = cur.fetchone()

    if kayit_sayisi == 0:
        print("  Bu filtrelere uyan kayıt yok.")
        return

    print(f"  Kayıt satırı: {kayit_sayisi}")
    print(f"  Toplam ürün adedi (adet toplamı): {int(toplam_adet)}")
    print(f"  Tahmini tutar (adet × birim fiyat): {float(toplam_tutar):,.2f} TL")

    cur.execute(renk_sql, params)
    renkler = cur.fetchall()
    if len(renkler) > 1 or (renkler and renk is None):
        print("  Renklere göre:")
        for r, ks, ad in renkler:
            print(f"    • {r}: {int(ad)} adet ({ks} satır)")
    elif renkler:
        r, ks, ad = renkler[0]
        print(f"  Renk ({r}): {int(ad)} adet ({ks} satır)")

    cur.execute(detay_sql, params)
    print("\n  Detay listesi:")
    satirlari_yaz(cur.fetchall())


def sehir_kategori_ozet_yaz(cur, a: str, b: str):
    par = _combo_params(a, b)
    cur.execute(SELECT_COMBO_OZET, par)
    kayit_sayisi, toplam_adet, toplam_tutar = cur.fetchone()

    print("\n  --- Özet (şehir + kategori, virgül) ---")
    if kayit_sayisi == 0:
        print("  Bu şehir ve kategori birlikte eşleşen kayıt yok.")
        return

    print(f"  Kayıt satırı: {kayit_sayisi}")
    print(f"  Toplam ürün adedi (adet sütunu toplamı): {int(toplam_adet)}")
    print(f"  Tahmini tutar (adet × birim fiyat toplamı): {float(toplam_tutar):,.2f} TL")

    cur.execute(SELECT_COMBO_RENK, par)
    renkler = cur.fetchall()
    print("  Renklere göre:")
    for renk, ks, ad in renkler:
        print(f"    • {renk}: {int(ad)} adet ({ks} satır)")

    cur.execute(SELECT_COMBO_DETAY, par)
    detay = cur.fetchall()
    print("\n  Detay listesi:")
    satirlari_yaz(detay)


def satirlari_yaz(rows):
    if not rows:
        print("  (sonuç yok)")
        return
    baslik = ("id", "satir_no", "kategori", "adet", "birim_fiyat", "sehir", "renk")
    print("  " + " | ".join(baslik))
    print("  " + "-" * 72)
    for r in rows:
        print("  " + " | ".join(str(x) for x in r))


def main():
    print("Veritabanı sorgu (çıkmak için: çık, quit, exit)")
    print("Doğal cümle: örn. «Ankara'daki yeşil gıda miktarı ne kadar» — şehir, kategori, renk karışık yazılabilir.")
    print("Virgül: Ankara, Kırtasiye (yalnız şehir+kategori).")
    print("Tüm kayıtlar: boş Enter veya tum / hepsi / *")
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    while True:
        try:
            kelime = input("\nNe arayalım? > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGüle güle.")
            break

        alt = kelime.lower()
        if alt in ("çık", "cik", "quit", "exit", "q"):
            print("Güle güle.")
            break

        if kelime == "" or alt in ("tum", "tümü", "tumu", "hepsi", "*", "all"):
            cur.execute(SELECT_TUMU)
            rows = cur.fetchall()
            print(f"\n[{len(rows)} kayıt — tümü]")
            satirlari_yaz(rows)
            continue

        if "," in kelime:
            parca = [x.strip() for x in kelime.split(",", 1)]
            if len(parca) == 2 and parca[0] and parca[1]:
                sehir_kategori_ozet_yaz(cur, parca[0], parca[1])
                continue

        ct = temizle_metin(kelime)
        sh, kt, rk = dogal_sorgu_coz(ct)
        if sh or kt or rk:
            ozet_coklu_filtre_yaz(cur, sh, kt, rk)
            continue

        p = f"%{kelime}%"
        cur.execute(SELECT_KELIME_ESLESME, (p, p, p, p, p, p, p))
        rows = cur.fetchall()
        print(f"\n[{len(rows)} kayıt — '{kelime}' için]")
        satirlari_yaz(rows)

    conn.close()


if __name__ == "__main__":
    main()
