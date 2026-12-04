# Klinik Randevu Sistemi — Tasarım Dokümanı

**Ders:** SE307 Programming with Python · **Konu kodu:** SE307-15 · **Grup:** 3 kişi
**Repo:** https://github.com/AhmetOz0/clinic-booking

---

## 1. Proje nedir? (tek cümlede)

Hastaların internet tarayıcısından bir doktordan **randevu alabildiği, randevusunu değiştirip iptal edebildiği**, doktorların da **kendi randevu listesini görebildiği** küçük bir web sitesi yapıyoruz.

## 2. Hangi sorunu çözüyor?

Küçük bir klinik düşünelim. Randevular telefonla alınıp bir deftere yazılıyor. Bu yöntemin sorunları:

| Sorun | Gerçek hayattaki sonucu |
|---|---|
| İki sekreter aynı anda aynı saate randevu yazabilir | Aynı saatte iki hasta gelir, biri bekler ya da geri döner (**çift randevu**) |
| Hasta iptal etmek için aramak zorunda | İptal edilmeyen randevular boş geçer |
| Boşalan saatten kimsenin haberi olmaz | Randevu bekleyen hastalar o saati kaçırır |
| Hasta randevusunu unutur | Doktorun saati boşa gider |
| Hangi doktor ne kadar yoğun bilinmez | Klinik planlama yapamaz |

Bizim sistemimiz bunların her birine bir cevap veriyor (bkz. Bölüm 4).

## 3. Kim kullanacak?

- **Hasta:** Doktor seçer, boş saatleri görür, randevu alır / değiştirir / iptal eder, hatırlatma mesajlarını görür.
- **Doktor:** Günlük ve haftalık randevu listesini görür, çalışma saatlerini ayarlar.
- **Klinik yönetimi (herkes görebilir):** İstatistik sayfasında hangi doktorun ne kadar dolu olduğunu, iptal oranlarını görür.

> **Önemli:** Hoca **sentetik (uydurma) veri** istiyor. Sistemdeki hastalar ve doktorlar gerçek değil, programın ürettiği sahte isimler olacak. Gerçek kişi bilgisi ve şifre **saklanmayacak**.

## 4. Sistem ne yapacak? (gereksinimler)

Hocanın istekleri ve bizim nasıl karşıladığımız:

| # | Hocanın isteği | Basitçe anlamı | Bizim çözümümüz |
|---|---|---|---|
| R1 | Randevu al, değiştir, iptal et | Temel işlemler | Hasta ekranındaki butonlar |
| R2 | **No double booking** | Aynı doktora aynı saate iki randevu olamaz | Veritabanı kuralı (Bölüm 7) |
| R3 | Doctor and patient views | Doktorun ve hastanın ayrı ekranı | `/doctor/...` ve `/patient/...` sayfaları |
| R4 | Input validation everywhere | Kullanıcı ne yazarsa yazsın program bozulmamalı | Her girdi kontrol edilir (Bölüm 8) |
| R5 | E-mail style reminders (simulated) | Randevu hatırlatması | Gerçek mail atılmaz; mesaj sistemin içindeki "gelen kutusu"na düşer |
| R6 | Waiting list | Dolu güne sıraya girme | İptal olunca boşalan saat sıradaki hastaya otomatik verilir |
| R7 | Simple usage statistics | Basit istatistik | pandas ile hesaplanıp Matplotlib ile çizilen grafikler |

R1–R4 her grup için zorunlu. R5–R7 grubumuz 3 kişi olduğu için zorunlu.

## 5. Kullanacağımız araçlar — ne işe yarıyorlar?

| Araç | Ne işe yarar | Benzetme |
|---|---|---|
| **Python** | Bütün mantığı yazdığımız dil | Projenin beyni |
| **Flask** | Python ile web sitesi yapmamızı sağlayan kütüphane. Tarayıcıdan gelen isteği (ör. "randevularımı göster") alır, ilgili Python fonksiyonunu çalıştırır, cevabı HTML sayfası olarak geri yollar | Restorandaki garson: siparişi alır, mutfağa iletir, yemeği getirir |
| **SQLite** | Verileri (doktorlar, hastalar, randevular) kalıcı olarak saklayan veritabanı. Tek bir dosyadır (`clinic.db`), ayrı kurulum gerektirmez, Python'un içinde gelir | Düzenli bir dosya dolabı |
| **SQL** | Veritabanıyla konuştuğumuz dil (`SELECT`, `INSERT` ...) | Dolaba "şu klasörü getir" demek |
| **HTML + Jinja2** | Sayfaların görüntüsü. Jinja2, HTML'in içine Python verisi yerleştirmemizi sağlar | Boş form şablonu + doldurulmuş hali |
| **pandas / Matplotlib** | İstatistik hesaplamak ve grafik çizmek | Excel'in Python hali |
| **pytest** | Kodumuzun doğru çalıştığını otomatik test etmek | Kontrol listesi |
| **Git / GitHub** | Kodu paylaşmak, kimin ne yaptığını kaydetmek | Ortak ve geçmişi tutan bir klasör |

**Proje ağırlıklı Python olmalı:** HTML'i sade tutacağız, işin asıl kısmı (kurallar, kontroller, istatistik) Python'da olacak. Hocanın kuralı bu.

## 6. Sistem nasıl çalışır? (büyük resim)

```
  Tarayıcı (hasta/doktor)
        │  1. "Dr. Yılmaz'dan 25 Kasım 10:00'a randevu istiyorum"
        ▼
  Flask (app.py)            ← isteği karşılar
        │  2. girdiyi kontrol et (validation.py)
        │  3. randevu kurallarını uygula (booking.py)
        ▼
  SQLite (clinic.db)        ← veriyi kaydeder / okur
        │  4. "kaydedildi" ya da "o saat dolu"
        ▼
  Flask → HTML sayfası → Tarayıcı   5. kullanıcı sonucu görür
```

### Örnek senaryo: Ayşe randevu alıyor

1. Ayşe ana sayfada kendini hasta olarak seçer.
2. Doktor listesinden "Dr. Kaya — Kardiyoloji"yi seçer, tarih olarak 25 Kasım'ı seçer.
3. Program Dr. Kaya'nın o günkü çalışma saatlerine bakar (ör. 09:00–12:00, 30'ar dakika) → 6 saat dilimi (**slot**) çıkar. Dolu olanları çıkarıp Ayşe'ye boş olanları gösterir.
4. Ayşe 10:00'ı seçer. Program tarihi/saati kontrol eder (geçmiş mi? doktorun çalışma saatinde mi?), sonra veritabanına kaydeder.
5. Aynı anda Mehmet de 10:00'ı seçmişse, **ikinci kayıt veritabanı tarafından reddedilir** ve Mehmet'e "Bu saat az önce doldu" mesajı gösterilir. Gün tamamen doluysa Mehmet **bekleme listesine** yazılabilir.
6. Randevudan 24 saat önce Ayşe'nin gelen kutusuna "Yarın 10:00'da Dr. Kaya ile randevunuz var" mesajı düşer.
7. Ayşe iptal ederse, 10:00 boşalır ve bekleme listesindeki ilk kişi (Mehmet) otomatik olarak o saate yerleşir, ona da bildirim gider.

## 7. Veritabanı tasarımı

Veritabanı, Excel sayfalarına benzeyen **tablolardan** oluşur. Her satır bir kayıt, her sütun bir bilgidir. Her kaydın benzersiz bir numarası (**id**) vardır. Bir tablo başka bir tablodaki kaydı bu numarayla gösterir (**foreign key / yabancı anahtar**).

| Tablo | Ne tutar | Sütunlar |
|---|---|---|
| `doctors` | Doktorlar | id, ad, uzmanlık |
| `patients` | Hastalar (sahte) | id, ad, e-posta, telefon |
| `schedules` | Doktorların haftalık çalışma saatleri | id, doktor_id, gün (0=Pzt), başlangıç, bitiş, slot süresi (dk) |
| `appointments` | Randevular | id, doktor_id, hasta_id, tarih, saat, durum (`booked`/`cancelled`), oluşturulma zamanı |
| `waiting_list` | Bekleme listesi | id, doktor_id, hasta_id, tarih, oluşturulma zamanı |
| `reminders` | Hatırlatma mesajları | id, randevu_id, gönderilecek zaman, mesaj, gönderildi mi |

Tablolar arası ilişki:

```
doctors ──< schedules
doctors ──< appointments >── patients
doctors ──< waiting_list >── patients
appointments ──< reminders
( ──<  = "bir ... birden çok ..."  ör. bir doktorun birden çok randevusu olur )
```

### Çift randevu nasıl engelleniyor? (projenin en önemli kuralı)

İki katmanlı koruma:

1. **Kodda:** Randevu kaydetmeden önce "bu saat dolu mu?" diye bakılır.
2. **Veritabanında:** Şu kural tanımlanır:
   ```sql
   CREATE UNIQUE INDEX one_booking_per_slot
     ON appointments(doctor_id, date, time) WHERE status = 'booked';
   ```
   Anlamı: "Aynı doktor + aynı tarih + aynı saat için **aktif** (`booked`) yalnızca bir satır olabilir." İptal edilmiş randevular bu kurala takılmaz, o yüzden iptal edilen saat tekrar alınabilir.

**Neden ikisi birden?** İki kişi aynı saniyede butona basarsa, ikisi de 1. adımda "boş" cevabını alabilir. 2. adım bunu kesin olarak engeller, çünkü veritabanı aynı anda iki yazmaya izin vermez. Aynı mantıkla bir hastanın da aynı saatte iki farklı doktordan randevusu olamaz.

## 8. Girdi doğrulama (validation) — neleri kontrol ediyoruz?

Kullanıcıdan gelen her şeye "güvenilmez" gözüyle bakılır. Kontroller:

| Girdi | Kural | Hatalı örnek |
|---|---|---|
| Tarih | Geçerli tarih, geçmişte değil, en fazla 60 gün ileride | `2026-02-30`, dün |
| Saat | Doktorun çalışma saati içinde ve bir slot başlangıcı | `03:00`, `10:17` |
| Doktor / hasta id | Sayı olmalı ve veritabanında bulunmalı | `abc`, `9999` |
| E-posta | `ad@alan.uzantı` biçiminde | `ayse@` |
| Telefon | Sadece rakam, 10–11 hane | `05x1` |
| Çalışma saati | Başlangıç < bitiş, slot süresi 10–120 dk | 12:00–09:00 |

Hatalı girdide program **çökmez**; kullanıcıya anlaşılır bir hata mesajı gösterilir.

**SQL injection'a karşı:** Veritabanı sorgularında kullanıcı girdisini asla metne yapıştırmayacağız, her zaman `?` yer tutucusu kullanacağız:
```python
db.execute("SELECT * FROM patients WHERE id = ?", (patient_id,))   # doğru
db.execute(f"SELECT * FROM patients WHERE id = {patient_id}")        # YANLIŞ, tehlikeli
```

## 9. Giriş (login) neden yok?

Hoca şifre saklamayı yasaklıyor. Bu yüzden ana sayfada "Ben şu hastayım / şu doktorum" diye listeden seçim yapılır, seçim tarayıcı oturumunda (**session**) tutulur. Raporda bunu bir **tasarım kararı** olarak açıklayacağız: gerçek bir sistemde burada güvenli bir giriş sistemi olurdu.

## 10. Sayfalar

| Adres | Kim | Ne yapar |
|---|---|---|
| `/` | herkes | Hasta mı doktor mu, kim olduğunu seç |
| `/patient/doctors` | hasta | Doktor listesi, uzmanlığa göre filtre |
| `/patient/book/<doktor>` | hasta | Tarih seç → boş saatler → randevu al (dolu ise bekleme listesi) |
| `/patient/appointments` | hasta | Randevularım: değiştir / iptal |
| `/patient/inbox` | hasta | Hatırlatma ve bildirim mesajları |
| `/doctor/schedule` | doktor | Günlük / haftalık randevu listesi |
| `/doctor/hours` | doktor | Çalışma saatlerini düzenle |
| `/stats` | herkes | İstatistikler ve grafikler |

## 11. İstatistikler (R7)

- Doktor başına randevu sayısı (çubuk grafik)
- Haftanın günlerine göre yoğunluk (çubuk grafik)
- İptal oranı (yüzde)
- Doluluk oranı: dolu slot / toplam slot (doktor bazında)

## 12. Dosya ve klasör yapısı

```
clinic-booking/
├── README.md              # projeyi tanıtan ana dosya (hoca şablonu)
├── requirements.txt       # kurulacak kütüphaneler listesi
├── app.py                 # Flask uygulaması: sayfa adresleri (route) burada
├── src/
│   ├── db.py              # veritabanı bağlantısı, tabloların oluşturulması
│   ├── seed.py            # sahte doktor/hasta/randevu verisi üretir
│   ├── booking.py         # randevu kuralları: boş slot, al, değiştir, iptal, bekleme listesi
│   ├── validation.py      # girdi kontrolleri
│   ├── reminders.py       # simüle hatırlatma mesajları
│   └── stats.py           # istatistik hesaplama ve grafikler
├── templates/             # HTML sayfa şablonları
├── tests/                 # otomatik testler
├── notebooks/project.ipynb  # hocanın notebook şablonu
└── reports/               # ara rapor ve final rapor (PDF)
```

**Neden böyle bölündü?** Her dosyanın tek bir işi var. Böylece:
- 3 kişi aynı anda farklı dosyalarda çalışır, birbirinin kodunu bozmaz (Git'te çakışma azalır).
- `booking.py` web'den bağımsızdır → tarayıcı açmadan test edilebilir.
- Hoca "çift randevu nerede engelleniyor?" diye sorarsa tek bir yer gösterilir.

## 13. Görev dağılımı

Herkes kendi branch'inde çalışır, kendi GitHub hesabından commit atar, Pull Request açar ve başka bir üye inceler (hocanın GitHub rehberindeki akış).

| Üye | Sorumluluk | Dosyalar |
|---|---|---|
| Üye 1 — Ahmed Emin Özaslan (@AhmetOz0) | Veritabanı, randevu kuralları, çift randevu engeli, bekleme listesi + testleri | `src/db.py`, `src/booking.py`, `src/seed.py`, `tests/test_booking.py` |
| Üye 2 — Osman Salih Akbulut (@Osman581) | Hasta tarafı: sayfalar, şablonlar, girdi doğrulama + testleri | `app.py` (hasta), `templates/patient_*`, `src/validation.py`, `tests/test_validation.py` |
| Üye 3 — İbrahim Çakır (@FrenzySx) | Doktor tarafı, hatırlatmalar, istatistikler | `app.py` (doktor + stats), `templates/doctor_*`, `src/reminders.py`, `src/stats.py` |

Ortak işler: README, notebook, raporlar (herkes kendi bölümünü yazar), video (herkes kendi kısmını anlatır).

> Hoca **herkesin projenin her kısmını açıklayabilmesini** istiyor. Bu yüzden her PR'ı başka bir üye inceleyecek; böylece herkes diğerlerinin kodunu da okumuş olacak.

## 14. Yol haritası

| Aşama | Ne yapılacak | Sonunda ne çalışıyor |
|---|---|---|
| 0. Anlama | Bu dokümanı okumak, soruları netleştirmek | Herkes projeyi anlatabiliyor |
| 1. İskelet | Repo yapısı, ilk README (başlık, konu kodu, üyeler), tablolar, sahte veri (Üye 1) | `clinic.db` oluşuyor, içinde veri var |
| 2. Çekirdek | Randevu kuralları + hasta ve doktor sayfaları (paralel) | Tarayıcıdan randevu alınıp iptal edilebiliyor |
| 3. Uzantılar | Hatırlatma, bekleme listesi, istatistik | R5–R7 çalışıyor |
| 4. Bitiriş | Testler, notebook, final rapor (8–12 sayfa), video (~10 dk) | Teslime hazır (STIX + GitHub) |

> **Ara rapor yok** (hoca iptal etti). Proje sadece finalde tek seferde teslim edilir.
> Hocanın tavsiyesi: önce basit bir sürüm çalışsın, sonra **her seferinde tek özellik** ekleyip test edelim. Önemli tasarım ve kod kararlarını çalışırken aşağıdaki "Karar günlüğü"ne yazalım; final raporu buradan kolayca çıkar.

## 16. Karar günlüğü

Final raporun "main code decisions" bölümü için. Her önemli kararı tarih ve gerekçesiyle buraya ekleyin.

| Tarih | Karar | Neden |
|---|---|---|
| 2026-11 | Çift randevu kodda + veritabanında (UNIQUE INDEX) engelleniyor | Aynı anda gelen iki istekte kod kontrolü yetmez |
| 2026-11 | Giriş/şifre yok, listeden kullanıcı seçimi | Hoca şifre saklamayı yasaklıyor |
| 2026-11 | İptal edilen randevu silinmez, `status = 'cancelled'` olur | Geçmiş korunur, iptal oranı hesaplanabilir |
| 2026-11 | Hatırlatmalar gerçek e-posta değil, uygulama içi gelen kutusu | Hoca "simulated" istiyor; gerçek e-posta adresi yok |

## 15. Bu projeden ne öğreneceğiz?

- Bir web uygulamasının uçtan uca nasıl çalıştığı (tarayıcı → sunucu → veritabanı)
- Veritabanı tasarımı ve SQL
- Aynı anda gelen isteklerde veri tutarlılığı (çift randevu problemi, gerçek sistemlerin de klasik sorunu)
- Güvenli kod: girdi doğrulama, SQL injection'dan korunma
- Kodu modüllere bölmek ve test yazmak
- Takım olarak Git/GitHub ile çalışmak
- pandas ile veri analizi ve grafik
