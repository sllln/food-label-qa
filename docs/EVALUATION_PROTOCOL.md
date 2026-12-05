# Değerlendirme Protokolü   (Sorumlu: Evaluation – Kemal)

**Durum:** ONAYLANDI (01.12) – Selin, PR #4.
**Kural:** Bu dosyadaki kurallar test sonuçları görülmeden önce sabitlenir. Sonradan bir
kural değişirse tüm yöntemlere aynı anda uygulanır, tüm sonuçlar yeniden puanlanır ve
değişiklik raporda belirtilir.

Bölüm 7'deki kararlar 01.12'de onaylandı; yalnızca 7.8 (üçüncü yöntem) Begüm'e bağlı.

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
| `boolean` | Tam eşleşme (`true` / `false`). "X içeriyor mu?" türündeki alerjen sorularında, X etikette yalnızca "eser miktarda içerebilir" uyarısında geçiyorsa beklenen cevap **`true`** olur (alerjisi olan kullanıcı için güvenli cevap; Zülal ve Selin'in 30.11 önerisi, bkz. 7.1). Bu sorular ayrı bir alt grup olarak da raporlanır. Betik bu soruları, soru metnindeki alerjen adını ve görselin `allergens` / `may_contain` listelerini kullanarak kendisi bulur. |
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
- **"<0,5 g" gibi değerler:** Zülal bu değerleri `0.5` olarak giriyor ve `notes` alanına not
  düşüyor. Bu alanlar alan bazında puanlamaya **katılmaz**: modelin `0.5`, `0` ya da `0.4`
  demesi aynı ölçüde makul. Betiğin bu alanları bulabilmesi için not her zaman aynı biçimde
  yazılmalı, ör. `lt: salt_g, sugars_g` (bkz. 7.2).
- Görünmeyen değer (ör. kavisli şişe) `null` yazılır. Puanlamada etikette olmayan değerle
  aynı muamele görür.
- `reference_unit` (`100g` / `100ml`) için tam eşleşme ayrı raporlanır.
- `ingredients_text` ve `label_language` puanlanmaz.

### 3.2 Alerjenler

`allergens` ve `may_contain` için ayrı ayrı **micro** precision, recall ve F1 hesaplanır
(tüm cevaplardaki TP, FP ve FN toplanır):

- `precision = TP / (TP + FP)`, `recall = TP / (TP + FN)`, `F1 = 2PR / (P + R)`

**Alerjen bilgisi bilinmeyen görseller:** Fotoğrafta içindekiler listesi görünmüyorsa boş
alerjen listesi "alerjen yok" değil, "bilmiyoruz" anlamına gelir. Bu görseller alerjen
puanlamasına **katılmaz**. Bunun işareti `label.ingredients_text = null` değeridir: Zülal,
içindekiler listesi görünmeyen her fotoğrafta bu alanı `null` bırakmalı, görünenlerde ise
doldurmalı (bkz. 7.3).

**Hem "içerir" hem "içerebilir" listesinde olan alerjen:** Zülal böyle bir alerjeni yalnızca
`allergens` listesine yazıyor. Tahmin de aynı kurala çekilir: modelin `may_contain`
listesinde olup aynı zamanda kendi `allergens` listesinde de bulunan alerjenler puanlamadan
önce `may_contain` listesinden çıkarılır. Böylece model aynı alerjeni iki yere yazdı diye
cezalandırılmaz.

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
   - Geçici hatalar (rate limit, 5xx, zaman aşımı) en fazla 3 kez denenir. Her tekrarın hata
     mesajı ham kayda yazılır (`retry_errors`). Rapor her yöntem için kaç çağrının tekrar
     denendiğini, toplam tekrar sayısını, sebeplerini ve tüm denemelere rağmen başarısız kalan
     çağrıları gösterir (`summary.md` §3). Tekrar edilen çağrının süresi son denemeden alınır.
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
| Süre | Görsel ve soru ekrana geldiğinde başlar, katılımcı cevabını gönderdiğinde biter. Elle kronometreyle değil, cevaplama ekranıyla (`streamlit run src/eval/human_baseline_app.py`) ölçülür. İlk soru deneme sorusudur ve sayılmaz. |
| Cevap | Serbest metin olarak kaydedilir, sonra sistemle aynı biçime çevrilip 2. bölümdeki kurallarla puanlanır. `?` her zaman "etikette yok" demektir. Çevirici (parser) serbest metni yanlış okuyabilir. Bu yüzden her yanlış insan cevabı elle kontrol edilir. Metin beklenen cevabı açıkça söylüyorsa (ör. "etikette görünmüyor") `results/human_baseline_overrides.csv` dosyasına düzeltme yazılır. Bu düzeltme yalnızca okuma hatasını giderir, cevabın içeriğini değiştirmez. |
| Kayıt | `results/human_baseline/answers_<kod>.csv` (her katılımcı ayrı dosya; farklı bilgisayarlarda toplanan cevaplar çakışmadan repoya eklenir): katılımcı kodu (isim yazılmaz), soru, cevap, süre (ms). Kodlar: Selin'in katılımcıları S1, S2…, Kemal'inkiler K1, K2…. |

**Hesaplanacak kazançlar:**
- `soru başına kazanılan süre = ortalama insan süresi − ortalama sistem süresi (total_ms)`.
  Sistem süresi yalnızca model süresidir; kullanıcının fotoğraf çekip soruyu yazma süresi
  dahil değildir. Bu fark raporda açıkça yazılır.
- `doğruluk farkı = sistem doğruluğu − insan doğruluğu`, aynı 30 soruda.
- `sorgu başına maliyet` (4.3) ve `kaçırılan alerjen sayısı` (3.2), yöntem başına.

Raporda her sayının yanında hangi formülle ve hangi dosyadan hesaplandığı yazılır.

---

## 7. Kararlar ve açık sorular

Zülal 30.11 akşamı etiketleme kurallarını grupta paylaştı. Aşağıdaki maddeler onun
kurallarına göre yazıldı.

1. **"Eser miktarda içerebilir" + evet/hayır sorusu.** *Ön karar (Zülal + Selin, 30.11):*
   Etikette yalnızca "eser miktarda X içerebilir" yazıyorsa "X içeriyor mu?" sorusunun cevabı
   **evet** (2.2). **Onaylandı (Selin, 01.12).** Kural iki yöntemin ortak talimatında
   (`src/pipelines/prompts.py`). Bu sorular raporda ayrı alt grup olarak verilir
   (`may_contain_only`).
2. **`<0,5 g` değerleri.** *Karar:* `0.5` girilir, not düşülür, soru sorulmaz. **İstek
   (Zülal'a):** Not her zaman aynı biçimde yazılsın: `lt: salt_g` (birden fazla alan varsa
   virgülle). Betik bu alanları puanlamadan çıkarır.
3. **Alerjen bilgisi bilinmeyen fotoğraflar.** **İstek (Zülal'a):** İçindekiler listesi
   görünmüyorsa `ingredients_text: null`, görünüyorsa metin. Betik "bilinmiyor" durumunu
   bundan anlar. Şema değişmez.
4. **Hem "içerir" hem "içerebilir".** *Karar:* Yalnızca `allergens` listesine yazılır.
   Puanlamada tahmin de aynı kurala çekilir (3.2).
5. **Ondalık ayırıcı.** JSON dosyalarında sayılar her zaman **nokta** ile yazılır (`2.5`).
   Arayüzde virgülle göstermek yalnızca görünümle ilgilidir, puanlamayı etkilemez.
6. **Tolerans** (göreli %1 veya 0,005). **Onaylandı (Selin, 01.12).**
7. **Alan bazında puanlama.** Her cevaptaki çıkarım ayrı puanlanır; aynı görselin
   cevapları arasındaki tutarsızlık ayrıca not edilir (`summary.md` §2, "Images whose answers
   disagree"). **Onaylandı (Selin, 01.12).**
8. **Üçüncü yöntem.** `vlm_open` (açık kaynak VLM) eklenecek mi? Betik yöntem sayısından
   bağımsız çalışır. Begüm'ün durumuna göre netleşecek; o zamana kadar 2 yöntem varsayılır.
9. **İnsan ölçümü katılımcıları.** Ekip dışından, etiketleri görmemiş 3–4 kişi. **Onaylandı (Selin, 01.12).**
