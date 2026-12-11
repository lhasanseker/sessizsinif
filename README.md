# SessizSınıf 🔇

**Gürültü ve arıza duyarlı akıllı ders–sınıf planlama sistemi.**

![Hackathon](https://img.shields.io/badge/Hackathon-Projesi-orange)
![Süre](https://img.shields.io/badge/Geliştirme%20süresi-4%20saat-blue)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![OR-Tools](https://img.shields.io/badge/OR--Tools-CP--SAT-4285F4)
![Lisans](https://img.shields.io/badge/Lisans-MIT-green)

> ⏱️ **Hackathon projesi:** SessizSınıf bir hackathon kapsamında geliştirildi ve fikirden çalışan prototipe **4 saat içinde** tamamlandı.
> Backend (FastAPI + CP-SAT optimizasyonu), frontend (React + Tailwind), yapay zekâ entegrasyonu (Gemini + kural tabanlı yedek), 32 otomatik test ve 5 demo senaryosu bu süre içinde hazırlandı.
> Bir prototip olduğu için kimlik doğrulama, çoklu kullanıcı ve canlı ortam dağıtımı kapsam dışında bırakıldı.

Kampüste dersler sınıflara otomatik atanıyor, ama mevcut sistemler yan sınıftaki duvar kırma işini, yola bakan cephedeki asfalt çalışmasını ya da laboratuvarda bozulan bilgisayarları bilmiyor. SessizSınıf bunları biliyor:

1. Dersleri; kapasite, sınıf türü, çalışan ekipman, hoca çakışması **ve gürültü etkisi** kısıtlarıyla optimize ederek atar (OR-Tools CP-SAT).
2. Tadilat ve arıza kayıtlarını serbest metinden **yapay zekâ ile sınıflandırır** (sessiz / orta / yüksek gürültü, sınıf kullanılamaz mı?).
3. Gürültünün **komşuluk ilişkileri** üzerinden (yan, karşı, üst/alt kat, yola bakan cephe) hangi sınıfları etkilediğini hesaplar.
4. Zamanı esnek tadilatları, derslerin **en az etkileneceği** saate planlar; ders programı ile tadilat programı birlikte optimize edilir.
5. Son dakika bir olay olduğunda programı **en az değişiklikle** yeniden kurar, her değişikliği gerekçesiyle açıklar ve bildirim üretir.
6. Sessiz işlerde (ör. priz arızası) **gereksiz yere ders taşımaz**.

---

## Hızlı başlangıç

Gereksinimler: **Python 3.11 veya 3.12** ve **Node.js 18+**.

| Sistem | Komut |
|---|---|
| Windows | `run.bat` dosyasına çift tıklayın veya terminalde `run.bat` |
| macOS / Linux | `./run.sh` |

Betik; backend sanal ortamını oluşturur, bağımlılıkları kurar, backend'i **8000**, frontend'i **5173** portunda başlatır.
Tarayıcıda **http://localhost:5173** adresini açın. İlk açılışta veritabanı boşsa örnek veri otomatik yüklenir ve ilk program oluşturulur; ekranda hemen dolu bir program görünür.

### Elle çalıştırma

```bash
# Backend
cd backend
python -m venv .venv
.venv/Scripts/activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend (ayrı terminalde)
cd frontend
npm install
npm run dev
```

API dokümantasyonu: http://127.0.0.1:8000/docs

### Gemini (isteğe bağlı)

`.env.example` dosyasını `.env` adıyla kopyalayıp `GEMINI_API_KEY` değerini girin. `GEMINI_MODEL` boşsa `gemini-flash-latest` kullanılır.
Anahtar yoksa ya da Gemini hata verirse/8 saniyede yanıt vermezse uygulama **çökmez**: kural tabanlı sınıflandırıcı ve kural tabanlı asistan devreye girer. Üst çubuktaki rozet hangi modda olduğunuzu gösterir: **“AI: Gemini”** veya **“AI: Kural tabanlı mod”**.

> `.env` dosyası `.gitignore` içindedir; API anahtarınızı depoya göndermeyin.

### Testler

```bash
cd backend
.venv/Scripts/python -m pytest -q      # macOS/Linux: .venv/bin/python -m pytest -q
```

Testler geçici bir SQLite dosyası kullanır; asıl veritabanına (`backend/sessizsinif.db`) dokunmaz. 32 test: gürültü yayılımı, sınıflandırıcı, çözücü, en az değişiklikle yeniden planlama, kilitli atamalar, çözümsüz durum teşhisi ve 5 demo senaryosu.

---

## Demo akışı (jüri sunumu için önerilen sıra)

1. **Gösterge Paneli** — 26 oturum, 18 oda, hiç tadilat yok. “Demo Senaryoları” kartına tıklayın.
2. **Demo Senaryoları** → gerekirse önce **“Tüm senaryoları sıfırla”**. Sonra sırayla:
   1. **Yan sınıfta duvar kırma (B202)** — AI “yüksek gürültü” der; B202, yan (B201, B203), karşı (B205) ve alt kat (B102) etkilenir. Etkilenen dersler **aynı saatte** başka sınıflara taşınır. Sonuç penceresinde **“Kat planında göster”** → dalga animasyonu ve kırmızı nabız efekti.
   2. **Sessiz iş: elektrik prizi (B204)** — büyük yeşil mesaj: *“Sessiz iş tespit edildi — ders taşımaya gerek yok ✅”*. 0 değişiklik.
   3. **Cephede asfalt çalışması** — güney cephedeki 9 oda etkilenir; dersler kuzey cepheye alınır (uygun kuzey odası yoksa, ör. 110 kişilik BIL101, saati kaydırılır). Kat planında Kampüs Caddesi kırmızıya döner.
   4. **Lab'da bilgisayar arızası** — BIL102'nin labında çalışan PC 30 → 22; ders yeterli PC'si olan başka bir laba taşınır, hocaya “Laboratuvarda 22 çalışan bilgisayar var, dersinizde 30 öğrenci kayıtlı…” bildirimi gider.
   5. **Esnek tadilat planla (B205)** — çözücü işi, etkilenen odalarda (B205, B204, B206, B202, B105) ders olmayan bir zamana yerleştirir: *“Tadilat … için planlandı, 0 ders etkilendi.”* Tesis birimine bildirim gider.
3. **Kat Planı** — gün seçici ve saat kaydırıcısıyla oynayın; odaya gelince tooltip, tıklayınca oda detayı (ekipman, komşular, günlük program).
4. **Haftalık Program** — bir derse tıklayın: **“Neden bu sınıf?”** (kapasite, tür, ekipman, gürültü, hoca kontrolleri ve neden diğer odaların seçilmediği). Kilitle / kilidi aç.
5. **Tadilat ve Arıza** — serbest metin yazın (ör. “Koridora dolap montajı, vidalama”), **🤖 AI ile Analiz Et**, etkilenecek odaları mini kat planında görün, değerleri elle değiştirin, **Kaydet ve Programı Güncelle**.
6. **AI Asistan** (sağ alt) — hazır soru çiplerinden birine tıklayın.
7. **Bildirimler** ve **Değişiklik Geçmişi** — gerekçeli bildirimler, plan versiyonlarına göre önce → sonra tabloları.

---

## Mimari

```
┌──────────────────────────── Tarayıcı (React 18 + Vite + TS + Tailwind) ────────────────────────────┐
│  Gösterge │ Kat Planı │ Program │ Tadilat │ Ekipman │ Bildirimler │ Geçmiş │ Senaryolar │ Asistan  │
│                 TanStack Query (cache; her değişiklikten sonra invalidate)                         │
└───────────────────────────────────────────────┬────────────────────────────────────────────────────┘
                                                │  /api  (Vite proxy → 127.0.0.1:8000)
┌───────────────────────────────────────────────▼────────────────────────────────────────────────────┐
│ FastAPI  routers/  rooms · courses · schedule · maintenance · equipment · notifications ·          │
│                    scenarios · assistant · dashboard           (Türkçe hata mesajları: {detail})   │
├────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ services.py ── iş akışları: tadilat ekle/sil → replan, ekipman güncelle → replan, demo sıfırla     │
│                                                                                                    │
│  classifier.py ──► Gemini (JSON şema, 8 sn) ──hata──► kural tabanlı (Türkçe anahtar kelimeler)     │
│        │                                                                                           │
│        ▼                                                                                           │
│  noise.py  ◄── TEK DOĞRULUK KAYNAĞI: affected_rooms(), blocked_matrix()                            │
│     │  ▲                                                                                           │
│     ▼  │                                                                                           │
│  solver.py (CP-SAT)  ── solve_full() / replan() / diagnose()                                       │
│     │      x[s,r,d,t]  ders başlangıcı     y[m,d,t]  esnek tadilat başlangıcı                      │
│     ▼                                                                                              │
│  validator.py  (çözümden bağımsız yeniden kontrol — güvenlik ağı)                                  │
│     ▼                                                                                              │
│  explain.py ──► "Neden bu sınıf?" / "Neden taşındı?"     notifications.py ──► hoca/öğrenci/tesis   │
│  assistant.py ──► araçlar: find_free_rooms · best_slot_for_noisy_work · get_course_changes ·       │
│                    equipment_issues   (Gemini function calling  |  kural tabanlı niyet tespiti)    │
├────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ SQLModel + SQLite (backend/sessizsinif.db): Room, RoomAdjacency, Equipment, Instructor, Course,    │
│ CourseSession, Assignment, MaintenanceTask, Notification, ChangeLog, AppState                      │
└────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Optimizasyon modeli (özet)

- **Değişkenler:** yalnızca uygun (oturum, oda) çiftleri için `x[s,r,d,t]` (tür, kapasite, çalışan ekipman ön filtresi; sabit tadilatın kapattığı hücreler hiç oluşturulmaz). Esnek tadilatlar için `y[m,d,t]`.
- **Sert kısıtlar:** her oturum tam bir kez; oda ve hoca çakışması yok; aynı dersin oturumları farklı günlerde; kapalı odaya atama yok; kilitli atamalar sabit; esnek tadilat ile etkilediği odalardaki dersler aynı dilimi paylaşamaz.
- **Amaç:** boş koltuk (×1) + 15:00 ve sonrası başlangıç (+20) + hocanın günde 2'den fazla oturumu (+15/oturum). Yeniden planlamada ayrıca oda değişikliği (+1000), gün/saat değişikliği (+3000), kat değişikliği (+100). Böylece çözücü önce **“aynı saat, aynı kat, başka oda”** çözümünü arar.
- **Dayanıklılık:** 10 sn / 8 işçi. Çözüm yoksa çökmez; `diagnose()` her oturum için hangi odaların neden uygun olmadığını (kapasite, tür, “22 PC < 30 gerekli”, gürültü, kilitli ders) listeler, en kısıtlı oturumları gösterir ve mevcut plan korunur. Her çözüm kaydedilmeden önce `validator.py` ile bağımsız doğrulanır.

### Gürültü yayılım kuralları

| İş | Etkilenen odalar |
|---|---|
| Oda, SESSİZ | yalnızca `blocks_room=true` ise işin yapıldığı oda (priz, kablo, ampul, yazılım, ağ → hiçbiri) |
| Oda, ORTA | işin yapıldığı oda + yan komşular |
| Oda, YÜKSEK | işin yapıldığı oda + yan + karşı + üst/alt kat komşuları |
| Cephe, ORTA | o cepheye bakan zemin ve 1. kat odaları |
| Cephe, YÜKSEK | o cepheye bakan tüm odalar |

---

## Yapay zekâ nerede kullanılıyor?

| Yer | Gemini modu | Kural tabanlı yedek |
|---|---|---|
| **Tadilat sınıflandırma** (`classifier.py`) | google-genai, `response_schema` ile yapılandırılmış JSON: gürültü seviyesi, sınıf kullanılamaz mı, tahmini süre, Türkçe gerekçe. 8 sn zaman aşımı. | Türkçe karakter normalizasyonlu anahtar kelime eşleşmesi; en yüksek seviye kazanır; eşleşme yoksa temkinli “orta”. Gerekçede eşleşen kelimeler yazılır. |
| **AI asistan** (`assistant.py`) | Function calling: model yalnızca 4 veri aracını çağırarak cevap verir; araç kullanmayan cevap reddedilip kural tabanlı cevaba dönülür. | Niyet tespiti (anahtar kelime + regex ile gün, saat, oda kodu, ders kodu, kapasite) → aynı 4 araç → şablon cevap. |
| **Açıklama güzelleştirme** (`explain.py` + “Daha doğal anlat”) | Kural tabanlı açıklama metni, yeni bilgi eklemeden daha doğal bir dile çevrilir. | Deterministik kural tabanlı açıklama aynen gösterilir. |

Optimizasyon (CP-SAT), gürültü yayılımı, doğrulama ve “neden taşındı?” açıklamalarındaki **bilgiler her zaman deterministiktir**; yapay zekâ veri uydurmaz.

---

## API

Tümü `/api` altında; hatalar `{ "detail": "Türkçe mesaj" }` biçimindedir.

| Uç | Açıklama |
|---|---|
| `GET /health` | `{status, ai_mode, plan_version}` |
| `GET /dashboard` | KPI'lar, son değişiklikler, aktif tadilatlar, ekipman uyarıları |
| `GET /rooms`, `GET /rooms/{id}` | odalar (ekipman, komşular, program ile) |
| `GET /courses`, `GET /instructors` | dersler, hocalar |
| `GET /schedule?room_id=&instructor_id=&course_id=&day=` | atamalar |
| `GET /schedule/grid?day=&slot=` | kat planı için oda durumları: FREE / OCCUPIED / NOISE_BLOCKED / MAINTENANCE / EQUIPMENT_WARNING / CLOSED |
| `POST /schedule/solve`, `POST /schedule/replan` | tam çözüm / en az değişiklikle yeniden planlama |
| `POST /schedule/assignments/{id}/lock` · `/unlock` | kilit |
| `GET /schedule/assignments/{id}/explain?natural=` | “Neden bu sınıf?” |
| `POST /maintenance/classify` | sınıflandırma önizlemesi (kaydetmez) |
| `POST /maintenance/preview-impact` | etkilenecek odalar ve dersler önizlemesi (kaydetmez) |
| `GET /maintenance`, `POST /maintenance`, `DELETE /maintenance/{id}` | listele / kaydet + replan + diff / sil + replan |
| `GET /equipment`, `PATCH /equipment/{id}` | ekipman; `{working_count}` → uyarı + gerekirse replan + diff |
| `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` | bildirimler |
| `GET /changelog` | plan versiyon geçmişi |
| `GET /scenarios`, `POST /scenarios/{key}/run`, `POST /scenarios/reset` | demo senaryoları |
| `POST /assistant/chat` | `{message}` → `{answer, source}` |

---

## Tasarım Kararları

Şartnamede açık bırakılan veya yorum gerektiren noktalarda verilen kararlar:

1. **Oda yerleşimi:** x01–x03 güney (Kampüs Caddesi), x04–x06 kuzey; x01'in karşısı x04. Kat planında kuzey üstte, koridor ortada, güney ve cadde altta çizilir.
2. **“duvar” anahtar kelimesi:** Şartnamede hem “duvar → HIGH” hem “duvar boyanacak → MEDIUM” var. “duvar” zayıf bir yüksek-gürültü işareti olarak ele alınır: tek başına HIGH, ancak metinde daha açıklayıcı bir iş kelimesi (boya, montaj, priz…) varsa o belirleyicidir. “Duvar kırılacak” yine HIGH'tır (kırma eşleşir).
3. **“Elektrik tamamen kesik”:** “elektrik kesik” kalıbı araya en fazla iki kelime girecek şekilde esnek eşlenir.
4. **Sessiz işin bulunduğu oda:** Orta/yüksek gürültülü işlerde işin yapıldığı oda her zaman kullanılamaz; sessiz işte yalnızca `blocks_room=true` ise kapanır. Arayüzdeki rozet bu etkin durumu gösterir.
5. **Geç saat cezası:** 15:00 ve sonrasında (slot ≥ 6) başlayan oturumlara uygulanır.
6. **Tadilat eklenince program kurulamıyorsa** (ör. esnek iş için hiç boş pencere yok): tadilat **kaydedilmez**, teşhis kartı gösterilir, mevcut plan korunur. Kullanıcı başka zaman/gün seçebilir.
7. **Ekipman arızası çözümsüz kalırsa:** ekipman sayısı fiziksel bir gerçek olduğu için yine kaydedilir, mevcut plan korunur, hocaya ve tesis birimine uyarı bildirimi gider, teşhis gösterilir.
8. **Kilitli atama yeni bir kısıtı ihlal ederse:** kilit kaldırılmaz; atama korunur, sonuçta ve tesis biriminde açık bir çakışma uyarısı gösterilir. Doğrulayıcı bu oturumu “bilerek korunan” olarak işaretler.
9. **Tadilat silinince** program en az değişiklikle yeniden planlanır; taşınmış dersler gereksiz hareket olmasın diye eski yerlerine otomatik dönmez (gerekirse “Programı Sıfırdan Oluştur”).
10. **Tam çözüm** (“Programı Sıfırdan Oluştur”) ChangeLog kaydı üretir ama hoca/öğrenci bildirimi üretmez (toplu bildirim yağmurunu önlemek için); bildirimler en az değişiklikli yeniden planlamalarda üretilir.
11. **Senaryo 4 (lab arızası):** çalışan PC sayısı `min(çalışan, öğrenci sayısı) − 8` yapılır; böylece BIL102 hangi labda olursa olsun (30, 32 veya 40 PC) sayı kesin olarak 30'un altına düşer.
12. **Senaryo zaman penceresi:** sabit zamanlı senaryolar, hedef ve komşu odalarda en çok dersin bulunduğu (gün, başlangıç) penceresini seçer; eşitlikte haftanın en erken penceresi. Sessiz iş senaryosunda etkilenen oda olmadığından işin yapıldığı odanın en dolu penceresi seçilir (dersin yerinde kaldığı görünsün diye). Senaryolar üst üste çalıştırılabilir.
13. **Esnek tadilat eşitlik bozucu:** eşdeğer boş pencereler arasında haftanın başındaki tercih edilir (küçük amaç terimi).
14. **Asistan “B blokta matkap için en uygun saat”:** oda kodu verilmezse tüm bina kapsam alınır ve binadaki en az dersin olduğu pencere önerilir; oda kodu verilirse o odanın yüksek gürültü etki alanı kullanılır.
15. **Eşzamanlılık:** programı değiştiren uçlar tek bir kilitle sıralanır; çözüm tek işlemde (transaction) kaydedilir.
16. **Ek uçlar:** `POST /maintenance/preview-impact` (form önizlemesi için) eklendi; gürültü kuralları frontend'de kopyalanmadı, her şey `noise.py`'den gelir.
17. **Saat dilimi:** zaman damgaları UTC saklanır, arayüzde yerel saate çevrilir.

---

## Hackathon notları

- **Süre:** 4 saat — fikir, tasarım, geliştirme, test ve demo hazırlığı dahil.
- **Öncelik:** Jüriye uçtan uca çalışan bir akış göstermek; bu yüzden ilk açılışta örnek veri otomatik yüklenir ve 5 hazır demo senaryosu tek tıkla çalışır.
- **Bilinçli olarak kapsam dışı bırakılanlar:** kullanıcı girişi / yetkilendirme, çoklu kampüs ve bina, gerçek veri kaynaklarıyla (öğrenci bilgi sistemi vb.) entegrasyon, canlı ortam dağıtımı.
- **Sonraki adımlar için fikirler:** gerçek kampüs verisiyle içe aktarma, e-posta / mobil bildirim kanalı, gürültü sensörlerinden canlı veri, rol bazlı arayüzler (hoca, öğrenci, tesis birimi).

---

## Klasör yapısı

```
sessizsinif/
  backend/
    app/  main.py db.py models.py schemas.py seed.py time_grid.py noise.py classifier.py
          solver.py validator.py explain.py notifications.py scenarios.py assistant.py services.py
          routers/ rooms courses schedule maintenance equipment notifications scenarios assistant dashboard
    tests/ test_noise test_classifier test_solver test_replan test_scenarios
    requirements.txt
  frontend/
    src/ api/ components/ pages/ types/ lib/ App.tsx main.tsx
  README.md  LICENSE  .env.example  .gitignore  run.sh  run.bat
```

---

## Geliştiriciler

Bu proje hackathon süresince iki kişilik bir ekip olarak geliştirildi:

| Geliştirici | GitHub |
|---|---|
| Hasan | [@lhasanseker](https://github.com/lhasanseker) |
| Nazire Aygündüz | [@NazireAygunduz](https://github.com/NazireAygunduz) |

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) ile lisanslanmıştır.
