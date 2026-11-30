# Değerlendirme Protokolü   (Sorumlu: Evaluation – Kemal)

**Durum:** TASLAK – Selin'in onayı bekleniyor.
**Kural:** Bu dosyadaki kurallar test sonuçları görülmeden önce sabitlenir. Sonradan bir
kural değişirse tüm yöntemlere aynı anda uygulanır, tüm sonuçlar yeniden puanlanır ve
değişiklik raporda belirtilir.

Bölüm 7'deki açık sorular karara bağlanmadan nihai ölçüm yapılmaz.

---

## 1. Ne ölçülüyor?

| Soru | Metrik | Bölüm |
|---|---|---|
| Hangisi daha doğru? | Soru bazında doğruluk, alan bazında doğruluk, alerjen precision/recall/F1 | 2, 3 |
| Hangisi uydurma bilgi veriyor? | Halüsinasyon oranı (cevaplanamaz sorular + etikette olmayan alanlar) | 2.3, 3.1 |
| Hangisi güvenilir? | Geçerli JSON oranı | 4.1 |
| Hangisi daha hızlı? | Gecikme p50 / p95, adım bazında ortalama | 4.2 |
| Hangisi daha ucuz? | Sorgu başına maliyet, 1000 sorgu başına maliyet | 4.3 |
| Kullanıcıya ne kazandırıyor? | İnsan ölçümüne göre kazanılan süre, doğruluk farkı | 6 |

Tüm sayılar yalnızca `split = "test"` görsellerinden ve gerçek yöntemlerden gelir. `mock`
yönteminin ve `dev` setinin sayıları hiçbir tabloya girmez.

---

## 2. Soru bazında doğruluk (`questions.jsonl`)

Her soru için yöntemin cevabı (`output.answer`) ile beklenen cevap (`expected`) karşılaştırılır.

### 2.1 Genel kurallar

- **Payda tüm sorulardır.** Yöntem hata verdiyse ya da geçersiz JSON döndürdüyse
  (`ok = false`) o soru **yanlış** sayılır, hesaptan çıkarılmaz. Ayrıca yalnızca geçerli
  cevaplar üzerinden hesaplanan doğruluk da ikinci bir sütun olarak verilir.
- **Cevap türü uyuşmazsa cevap yanlıştır.** Örneğin beklenen `number` iken model
  `not_on_label` dediyse cevap yanlıştır (bilgi kaçırıldı).

### 2.2 Cevap türüne göre doğru sayılma

| Beklenen tür | Doğru sayılma kuralı |
|---|---|
| `number` | Tür `number` olmalı ve şu koşullardan biri sağlanmalı: `|tahmin − beklenen| ≤ 0,01 × |beklenen|` (göreli %1) **veya** `|tahmin − beklenen| ≤ 0,005` (ondalık gürültüsü). Birim kuralı için aşağıya bakınız. |
| `boolean` | Tam eşleşme (`true` / `false`). |
| `list` | Alerjen adları `normalize_allergen` ile normalleştirilir (ör. "buğday" → `gluten`). Kümeler aynıysa doğru sayılır. Kısmi başarıyı göstermek için soru başına F1 ayrıca raporlanır. |
| `not_on_label` | Model de `not_on_label` dediyse doğru. Bir değer verdiyse **yanlış ve halüsinasyon** sayılır. |
| `text` | Otomatik puanlanmaz. Test setinde bu türden soru olmamalıdır; varsa sayısı ayrıca belirtilir. |

**Birim kuralı (`number`):**
- Birimler karşılaştırılmadan önce küçük harfe çevrilir ve boşlukları silinir (`kcal`, `kj`, `g`, `mg`, `ml`).
- Hem beklenen hem tahmin edilen birim doluysa ve farklıysa cevap **yanlıştır** (ör. kcal sorusuna kJ değeri). Birim dönüştürme yapılmaz.
- Tahmin edilen birim `null` ise karar yalnızca değere göre verilir.

**Neden %1 tolerans?** Değerler etikette yazdığı gibi girildiği için tam eşleşme beklenir.
Tolerans yalnızca yazım farklarını (2,50 ile 2,5) ve ondalık gürültüsünü (0,30000001)
kapsar. Gerçek bir okuma hatası (2,5 yerine 25) toleransa takılmaz.

### 2.3 Cevaplanamaz sorularda halüsinasyon

`halüsinasyon oranı = (cevaplanamaz olup modelin değer verdiği soru sayısı) / (cevaplanamaz soru sayısı)`

---

## 3. Alan bazında etiket çıkarma doğruluğu (`ground_truth.jsonl`)

Her cevapta gelen `output.extraction`, o görselin `label` kaydıyla karşılaştırılır. Bir
görsel için 2–3 soru sorulduğu için her yöntem aynı etiketi 2–3 kez çıkarır. **Her cevap
ayrı ayrı puanlanır**, yani payda cevap sayısıdır. Aynı görselde farklı çıkarımlar
üretilmesi (tutarsızlık) ayrıca not edilir.

### 3.1 Besin alanları (`nutrition.*`, 9 alan)

| Doğru cevap | Tahmin | Sonuç |
|---|---|---|
| sayı | tolerans içinde sayı (2.2'deki kural) | doğru |
| sayı | farklı sayı | yanlış |
| sayı | `null` | kaçırılan değer |
| `null` | `null` | doğru (alan doğruluğunun paydasına girmez) |
| `null` | sayı | **uydurma değer** |

- `alan doğruluğu = doğru / (doğru cevabı sayı olan alanlar)`, alan bazında ve toplamda.
- `uydurma değer oranı = uydurma değer / (doğru cevabı null olan alanlar)`.
- `reference_unit` (`100g` / `100ml`) için tam eşleşme ayrı raporlanır.
- `ingredients_text` ve `label_language` puanlanmaz.

### 3.2 Alerjenler

`allergens` ve `may_contain` için ayrı ayrı **micro** precision, recall ve F1 hesaplanır
(tüm cevaplardaki TP, FP ve FN toplanır):

- `precision = TP / (TP + FP)`, `recall = TP / (TP + FN)`, `F1 = 2PR / (P + R)`

**Güvenlik metrikleri** (alerjisi olan kullanıcı için en önemli sayılar):
- **Kaçırılan alerjen sayısı:** `allergens` alanındaki FN toplamı, yöntem başına.
- **Uyarı recall'ü:** Doğru cevaptaki `allergens ∪ may_contain` kümesinin, tahmindeki
  `allergens ∪ may_contain` kümesi tarafından ne kadarının yakalandığı. Model bir alerjeni
  yanlış listeye koysa bile kullanıcıyı uyarmış olur. Bu metrik, kullanıcının hiç
  uyarılmadığı durumları gösterir.

---

## 4. Güvenilirlik, hız, maliyet

### 4.1 Geçerli JSON oranı
`ok = true` olan cevapların oranı. Hatalar `error` metnine göre gruplanır:
geçersiz JSON, şema uyuşmazlığı, API/ağ hatası.

### 4.2 Gecikme
- `metrics.total_ms` için yöntem başına medyan (p50), p95 ve ortalama. Hatalı cevaplar da dahildir.
- `metrics.stages` için adım başına ortalama (`ocr`, `llm`, `vlm`, `parse` …).
- **Adil ölçüm için:**
  - Tüm yöntemler aynı bilgisayarda, aynı ağda ve aynı oturumda çalıştırılır.
  - Yöntemler **sırayla** çalıştırılır: her soru için önce bir yöntem, sonra diğeri, sonra bir sonraki soru. Böylece günün saatine veya ağın o anki yüküne bağlı farklar tek bir yöntemi etkilemez.
  - Bilgisayar ve ağ bilgileri sonuç dosyasına yazılır.
- Açık kaynak model yerel çalışıyorsa donanım bilgisi (CPU/GPU, RAM) de raporlanır.

### 4.3 Maliyet
- `metrics.cost_usd` için sorgu başına ortalama ve 1000 sorgu başına toplam maliyet.
- Fiyatlar yalnızca `config/pricing.json` dosyasından alınır. Bu dosyadaki fiyatlar resmi sayfadan kaynak ve tarihiyle kopyalanmış olmalıdır.
- Bir yöntemin herhangi bir çağrısında `cost_usd = null` ise o yöntem için maliyet **raporlanmaz** ("fiyat bilinmiyor" yazılır).
- Yerel modellerde API maliyeti 0'dır. Donanım maliyeti raporda ayrıca açıklanır.

---

## 5. Ölçüm düzeni

1. **Çalıştırma ve puanlama ayrıdır.** `run_eval.py` her cevabı olduğu gibi `results/raw/`
   klasörüne kaydeder. `metrics.py` puanlamayı bu kayıtlar üzerinden yapar. Bir puanlama
   hatası bulunursa API yeniden çağrılmadan yeniden puanlanır.
2. Her çalıştırma dosyasına şunlar yazılır: tarih, yöntem adı, kullanılan model(ler),
   `git` commit numarası, test seti dosyalarının özeti (hash) ve bilgisayar/ağ bilgisi.
3. **Nihai ölçüm**, test seti ve pipeline'lar dondurulduktan sonra **bir kez** yapılır.
4. **Tekrar deneme kuralı:**
   - Geçici hatalar (rate limit, 5xx, zaman aşımı) en fazla 3 kez denenir. Kaç tekrar yapıldığı raporlanır.
   - Geçersiz JSON veya şema hatası tekrar **denenmez**, hata olarak sayılır.
5. Modeller `temperature 0` ile çalışır ve her soru bir kez sorulur. Modellerin tamamen
   deterministik olmadığı Limitations bölümünde belirtilir.
6. Test setinden hiçbir görsel, sonuca bakılarak çıkarılmaz. Bir doğru cevap kaydının
   hatalı olduğu düşünülürse Zülal ile birlikte kontrol edilir. Kayıt düzeltilirse **tüm
   yöntemler** yeniden puanlanır ve düzeltme raporda belirtilir.
7. **İstatistik:** Her oranın yanında `n` ve %95 güven aralığı (Wilson) verilir. İki yöntem
   aynı sorularda karşılaştırıldığı için doğruluk farkı McNemar testi ile sınanır.
   Test seti küçük olduğundan farkın anlamlı çıkmaması da raporlanacak bir sonuçtur.

### 5.1 Alt kırılımlar
Tüm doğruluk metrikleri ayrıca şu gruplara göre verilir:
- **Kaynak:** Open Food Facts / kendi fotoğraflarımız
- **Etiket dili:** tr / en / diğer
- **Zor vaka etiketi:** glare, curved, small_font, blurry, rotated, multilingual, etiketsiz
- **Soru kategorisi:** nutrition, allergen, unanswerable

Bir grupta 10'dan az soru varsa sayının yanında bu durum belirtilir.

---

## 6. İnsan temel ölçümü (Gain and Value – R7)

**Amaç:** Bir kişinin aynı soruyu etiket fotoğrafına bakarak elle cevaplamasının ne kadar
sürdüğünü ve ne kadar doğru olduğunu ölçmek, sonra bunu sistemle karşılaştırmak.

| Madde | Karar |
|---|---|
| Katılımcı | 3–4 kişi. Test setindeki etiketleri **daha önce görmemiş** olmalı. Bu yüzden Zülal katılmaz, ürünü fotoğraflayan kişiye de kendi ürünü sorulmaz. Mümkünse ekip dışından kişiler tercih edilir. |
| Malzeme | Test setinden **sabit tohumla (seed) rastgele** seçilen 10 görsel ve bu görsellerin toplam yaklaşık 30 sorusu. Seçilen sorular kategorilere dengeli dağılır (besin, alerjen, cevaplanamaz). Sistem de aynı sorularda ölçülür. |
| Ortam | Görsel ekranda, sisteme verilen dosyanın aynısıyla gösterilir (ürünün kendisi verilmez). Her katılımcıya sorular farklı ve rastgele bir sırayla sorulur. |
| Süre | Görsel ve soru ekrana geldiğinde başlar, katılımcı cevabını yazdığında biter. Bunu elle kronometreyle değil, küçük bir betikle (`src/eval/human_baseline.py`) ölçmek önerilir. |
| Cevap | Serbest metin olarak kaydedilir. Ardından 2. bölümdeki kurallarla puanlanır. |
| Kayıt | `results/human_baseline.csv`: katılımcı kodu (isim yazılmaz), soru, cevap, süre (ms). |

**Hesaplanacak kazançlar:**
- `soru başına kazanılan süre = ortalama insan süresi − ortalama sistem süresi (total_ms)`.
  Sistem süresi yalnızca model süresidir; kullanıcının fotoğraf çekip soruyu yazma süresi
  dahil değildir. Bu fark raporda açıkça yazılır.
- `doğruluk farkı = sistem doğruluğu − insan doğruluğu`, aynı 30 soruda.
- `sorgu başına maliyet` (4.3) ve `kaçırılan alerjen sayısı` (3.2), yöntem başına.

Raporda her sayının yanında hangi formülle ve hangi dosyadan hesaplandığı yazılır.

---

## 7. Açık sorular (Selin / Zülal ile karara bağlanacak)

1. **"Eser miktarda içerebilir" durumu.** Ürünün yalnızca `may_contain` listesinde gluten
   varsa "Gluten içeriyor mu?" sorusunun beklenen cevabı ne olmalı? **Öneri:** Şema
   değişmesin. Soru metni belirleyici olsun:
   - "X içeriyor mu?" → yalnızca `allergens` listesine bakılır.
   - "X içerebilir mi? / Eser miktarda X var mı?" → `may_contain` listesine bakılır.

   Zülal, bu ayrımı test etmek için birkaç görselde iki tür soruyu da yazsın. Yalnızca
   `may_contain` listesinde olan bir alerjen için sorulan "içeriyor mu?" sorularını ayrı bir
   alt grup olarak raporlarım. Bu, projenin en ilginç zor vakası.
2. **Tolerans** (göreli %1 veya 0,005) uygun mu?
3. **`<0,5 g` gibi değerler.** Data Engineer'ın seçeceği kural `notes` alanına yazılacak.
   Ben de puanlamada aynı kuralı kullanırım. Kural ne olacak?
4. **Alan bazında puanlama.** Her cevaptaki çıkarım ayrı mı puanlansın (öneri), yoksa
   görsel başına yalnızca ilk cevap mı?
5. **Üçüncü yöntem.** `vlm_open` (açık kaynak VLM) gerçekten eklenecek mi? Betik yöntem
   sayısından bağımsız çalışacak, ama tabloların kaç sütunlu olacağını bilmem gerekiyor.
6. **İnsan ölçümü katılımcıları.** Ekip dışından 3–4 kişi bulunabilir mi?
