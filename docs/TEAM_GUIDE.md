# Ekip Rehberi – Food Label QA

**SWE015 Final Projesi · Grup 12 · Konu T4 – Multimodal LLM Application**
**Proje başlığı:** Reading Food Labels with AI: OCR + LLM vs. Vision-Language Models for Nutrition and Allergen Question Answering

> Bu rehber, projeye katılan her üyenin depoyu kendi bilgisayarına kurması, kendi görev alanını tanıması ve ekipteki diğer üyelerle çakışmadan çalışabilmesi için hazırlanmıştır. Lütfen kod yazmaya başlamadan önce baştan sona okuyunuz.
>
> *Bu rehber Claude (Anthropic) yardımıyla hazırlanmış ve takım lideri tarafından gözden geçirilmiştir; kullanım `docs/AI_USAGE.md` dosyasında kayıtlıdır.*

---

## 1. Projenin amacı

Kullanıcı, bir gıda ambalajının arka yüzündeki besin değerleri ve alerjen etiketinin fotoğrafını yükler ve bu etiketle ilgili bir soru sorar; örneğin *"100 gramda kaç kalori var?"* veya *"Gluten içeriyor mu?"*. Sistem bu soruya yapılandırılmış bir cevap (JSON) döndürür.

Projenin araştırma sorusu, aynı görevi yerine getiren iki yöntemin karşılaştırılmasıdır:

| Yöntem | Çalışma biçimi |
|---|---|
| **OCR + LLM** | Etiketteki yazı önce bir OCR (optik karakter tanıma) motoruyla metne çevrilir; ardından bu metin yalnızca metin okuyabilen bir dil modeline verilir. |
| **VLM** (Vision-Language Model) | Fotoğraf, görüntüyü doğrudan anlayabilen bir modele verilir; ara bir metin adımı yoktur. |

İki yöntem aynı test seti üzerinde **doğruluk**, **hız** ve **maliyet** açısından ölçülecektir.

### Notlandırma hakkında önemli hatırlatma

Bu projede yalnızca **0, 50 veya 100** not verilmektedir; ara not yoktur. Tek bir zorunlu maddenin eksik kalması notu 50'ye, bazı maddeler ise doğrudan 0'a düşürmektedir. Bu nedenle 100 için gereken tüm maddeler `docs/CHECKLIST.md` dosyasında sorumlularıyla birlikte listelenmiştir. Her üyenin bu listeyi okuması ve kendi maddelerini takip etmesi beklenmektedir.

---

## 2. Deponun yapısı

Depo, uygulamanın iskeletini içermektedir. Bir binaya benzetilirse: kolonlar ve tesisat hazırdır, odalar boştur. Her üyenin çalışacağı "oda" önceden belirlenmiştir; böylece kimse sıfırdan başlamaz ve kimse başkasının alanına müdahale etmek zorunda kalmaz.

| Klasör / dosya | İçerik | Sorumlu |
|---|---|---|
| `src/schemas.py` | Ortak veri sözleşmesi (bkz. Bölüm 3) | Backend |
| `src/api/main.py` | FastAPI sunucusu ve uç noktaları | Backend |
| `src/service.py` | Hem API'nin hem de değerlendirme betiklerinin kullandığı ortak giriş fonksiyonu | Backend |
| `src/pipelines/base.py` | Tüm yöntemlerin türediği temel sınıf; süre, token, maliyet ölçümü ve JSON doğrulaması burada yapılır | Backend |
| `src/pipelines/mock.py` | Sahte cevap üreten geçici yöntem (yalnızca geliştirme amaçlı) | Backend |
| `src/pipelines/ocr_llm.py` | **Yöntem 1: OCR + LLM** | OCR + LLM Engineer |
| `src/pipelines/vlm.py` | **Yöntem 2: VLM** | VLM Engineer |
| `app/` *(oluşturulacak)* | Kullanıcı arayüzü (Streamlit) | Frontend |
| `src/eval/` *(oluşturulacak)* | Değerlendirme betikleri ve metrikler | Evaluation |
| `data/` | Test seti: görseller, doğru cevaplar, sorular | Data Engineer |
| `config/pricing.json` | Model fiyatları (resmi sayfadan, tarihiyle) | Model mühendisleri |
| `docs/CHECKLIST.md` | 100 için kontrol listesi | Herkes |
| `docs/AI_USAGE.md` | Yapay zekâ kullanım kaydı | Herkes |
| `tests/` | Otomatik testler | İlgili bileşenin sahibi |

---

## 3. Ortak veri sözleşmesi (JSON formatı)

Projenin bütün parçaları aynı JSON formatı üzerinden haberleşmektedir. Bu format `src/schemas.py` dosyasında tanımlıdır ve **projenin en önemli kararıdır**:

- Model mühendislerinin modelleri cevabı **bu formatta** üretir.
- Data Engineer doğru cevapları **bu formatta** yazar.
- Frontend bu formattaki cevabı **gösterir**.
- Evaluation bu formattaki tahminleri doğru cevaplarla **karşılaştırır**.

Her yöntemin ürettiği çıktı iki bölümden oluşur:

```json
{
  "extraction": {
    "reference_unit": "100g",
    "nutrition": { "energy_kcal": 500, "fat_g": 25, "sugars_g": 30, "salt_g": 0.5, "...": null },
    "allergens": ["gluten", "milk"],
    "may_contain": ["tree_nuts"],
    "ingredients_text": "Buğday unu, şeker, süt tozu, ...",
    "label_language": "tr"
  },
  "answer": {
    "answer_type": "boolean",
    "value": true,
    "unit": null,
    "text": "Evet, gluten içeriyor.",
    "evidence": "buğday unu"
  }
}
```

**`extraction`**, etiketin tamamından okunan bilgidir. Dikkat edilmesi gereken noktalar:

- Değerler **100 g (veya 100 ml) başınadır** ve etikette **yazdığı gibi** aktarılır; porsiyon değeri kullanılmaz.
- Etikette bulunmayan bir değer `null` olarak yazılır. `null` ile `0` aynı anlama gelmez: `0` "etikette sıfır yazıyor", `null` "bu bilgi etikette yok" demektir.
- `allergens` ürünün **içerdiği** alerjenleri, `may_contain` ise yalnızca **"eser miktarda içerebilir"** uyarısındaki alerjenleri gösterir. Alerjisi olan bir kullanıcı için bu ayrım hayati önemdedir.
- Alerjen adları, etiketlerde beyanı zorunlu olan 14 alerjenden biri olmalıdır (`gluten`, `milk`, `eggs`, `tree_nuts`, `peanuts`, `soybeans`, `sesame`, `mustard`, `celery`, `fish`, `crustaceans`, `molluscs`, `sulphites`, `lupin`). Modeller "buğday" veya "süt" gibi eş anlamlılar üretirse sistem bunları otomatik olarak dönüştürür.

**`answer`**, kullanıcının sorusunun cevabıdır:

- `answer_type`: cevabın türü — `number`, `boolean`, `list`, `text` veya `not_on_label`.
- `value`: değerlendirme kodunun karşılaştıracağı makine-okunur değer.
- `text`: kullanıcıya gösterilecek kısa cümle.
- `evidence`: cevabın etiketteki dayanağı. Modelin bilgiyi uydurup uydurmadığını anlamamıza yardımcı olur.

API ayrıca her cevabın yanında `metrics` alanında süre, token sayısı ve maliyet bilgisini döndürür. Bu ölçümler temel sınıfta, tüm yöntemler için aynı şekilde yapılır; böylece karşılaştırma adil olur.

> **Kural:** `src/schemas.py` dosyasında yapılacak her değişiklik ekibin tamamını etkiler. Bir değişiklik gerekiyorsa, önce takım liderine bildirilmeli ve birlikte karar verilmelidir.

---

## 4. Roller ve ilk görevler

| Rol | Çalışma alanı | İlk görev | Bağımlılık |
|---|---|---|---|
| **Backend Developer / Takım Lideri** | `src/api/`, `src/schemas.py`, repo | İskelet ve sözleşme *(tamamlandı)*; mimari diyagram; tek komutla çalıştırma | — |
| **Data Engineer** | `data/` | `data/README.md`'yi okumak; ilk 20 örneği hazırlayıp diğer üyelere açmak | Sözleşme *(hazır)* |
| **OCR + LLM Engineer** | `src/pipelines/ocr_llm.py` | Dev setindeki görsellerle 2–3 OCR motorunu denemek; model ailesini VLM Engineer ile birlikte seçmek | İlk 20 örnek |
| **VLM Engineer** | `src/pipelines/vlm.py` | API anahtarı almak; ticari bir VLM'e örnek bir etiket göndermek; model ailesini OCR + LLM Engineer ile birlikte seçmek | İlk 20 örnek |
| **Frontend / UI Developer** | `app/` | Streamlit arayüzünü `mock` yöntemiyle çalışan API'ye bağlamak | API *(hazır, mock ile)* |
| **Evaluation & Testing** | `src/eval/` | Metrikleri tanımlamak; mock yöntemiyle çalışan bir değerlendirme betiği yazmak | Sözleşme *(hazır)* |

> **Adil karşılaştırma için önemli karar:** OCR + LLM yöntemindeki dil modeli ile VLM yönteminde kullanılan ticari model **aynı model ailesinden** olmalıdır. Böylece iki yöntem arasındaki farkın OCR adımından kaynaklandığı söylenebilir. Bu karar iki model mühendisi tarafından ortak alınmalı ve takım liderine bildirilmelidir.

---

## 5. Kurulum

Repoyu kendi bilgisayarınıza kurmak yaklaşık 10 dakika sürer. Kod yazacak üyelerin (OCR + LLM, VLM, Frontend, Evaluation) kurulumu **ilk gün**, Data Engineer'ın ise dosyaları depoya eklemesi gerektiğinde yapması önerilir.

**Ön koşullar:** Python 3.11 veya 3.12, Git, bir kod editörü (VS Code önerilir) ve bir GitHub hesabı. GitHub kullanıcı adınızı takım liderine iletiniz; depoya davet edildiğinizde e-postanıza gelen daveti kabul ediniz.

Aşağıdaki komutlar terminalde (VS Code içinde *Terminal → New Terminal*) sırasıyla çalıştırılmalıdır.

**1. Depoyu indirin.**
```
git clone https://github.com/sllln/food-label-qa.git
cd food-label-qa
```
`git clone` deponun tamamını, geçmişiyle birlikte bilgisayarınıza kopyalar. `cd` ise terminalde bu klasörün içine girmenizi sağlar.

**2. Sanal ortam oluşturun ve etkinleştirin.**
```
python -m venv .venv
.venv\Scripts\activate
```
*(macOS / Linux: `source .venv/bin/activate`)*

Sanal ortam, bu projeye ait paketlerin diğer projelerinizden ayrı tutulduğu bir klasördür. Etkinleştirildiğinde terminal satırının başında `(.venv)` görünür. Bu işlem **her yeni terminal penceresinde** tekrarlanmalıdır.

**3. Gerekli paketleri kurun.**
```
pip install -r requirements.txt
```

**4. Testleri çalıştırın.**
```
pytest
```
Çıktının sonunda **`22 passed`** görülmelidir. Farklı bir sonuç alırsanız hata mesajını takım liderine iletiniz.

**5. API'yi deneyin (isteğe bağlı).**
```
uvicorn src.api.main:app --reload
```
Tarayıcıda `http://127.0.0.1:8000/docs` adresini açınız. `POST /query` uç noktasında herhangi bir fotoğraf ve soru ile `method = mock` seçeneğini deneyebilirsiniz. Sunucuyu durdurmak için terminalde **Ctrl + C** tuşlarına basınız.

**6. API anahtarları için `.env` dosyası oluşturun (gerektiğinde).**
`.env.example` dosyasını kopyalayıp adını `.env` yapınız ve anahtarlarınızı bu dosyaya yazınız. `.env` dosyası `.gitignore` tarafından hariç tutulduğu için GitHub'a yüklenmez.

---

## 6. Çalışma düzeni: dallar ve Pull Request

Altı kişinin aynı kod üzerinde eşzamanlı çalışabilmesi için aşağıdaki düzen uygulanacaktır.

### 6.1 Temel kavramlar

- **Commit:** Projenin o anki hâlinin, açıklayıcı bir notla birlikte kaydedilmiş bir "fotoğrafı"dır. İstenildiğinde önceki bir fotoğrafa geri dönülebilir.
- **Dal (branch):** Projenin bağımsız bir çalışma kopyasıdır. Bir dalda yapılan değişiklikler, birleştirilene kadar diğer dalları etkilemez.
- **`main` dalı:** Her zaman **çalışır durumda** olan ana kopyadır. Canlı demo ve teslim bu daldan yapılacaktır.
- **Pull Request (PR):** "Kendi dalımdaki değişikliklerin `main`'e alınmasını talep ediyorum" anlamına gelen GitHub isteğidir. Takım lideri PR'ı inceler ve uygun görürse `main`'e birleştirir (*merge*).

### 6.2 Kural: `main` dalına doğrudan gönderim yapılmaz

Her üye kendi dalında çalışır. Önerilen dal adları:

| Rol | Dal adı |
|---|---|
| Data Engineer | `data` |
| OCR + LLM Engineer | `ocr-llm` |
| VLM Engineer | `vlm` |
| Frontend | `frontend` |
| Evaluation | `eval` |

### 6.3 Günlük çalışma akışı

**İlk kez — kendi dalınızı oluşturun:**
```
git checkout -b vlm
```
*(`vlm` yerine kendi dal adınızı yazınız.)*

**Gün başında — `main`'deki güncellemeleri kendi dalınıza alın:**
```
git pull origin main
```
Bu adım, diğer üyelerin `main`'e eklediği değişikliklerin sizin dalınıza da gelmesini sağlar ve ileride çakışma yaşanma ihtimalini azaltır.

**Çalışırken — sık sık kaydedin:**
```
git add .
git commit -m "Yapılan işin kısa açıklaması"
git push
```
İlk gönderimde `git push -u origin vlm` kullanılmalıdır; sonraki gönderimlerde `git push` yeterlidir.

Commit mesajları, ne yapıldığını açıkça anlatmalıdır (örneğin *"Add PaddleOCR text extraction"* veya *"Connect upload form to /query endpoint"*). Depo geçmişi, her üyenin katkısının görülebildiği bir kayıt niteliğindedir.

**Bir parça çalışır hâle geldiğinde — Pull Request açın:**
1. GitHub'da depo sayfasını açınız; sarı bir uyarı şeridinde **Compare & pull request** düğmesi görünecektir.
2. Başlığa yapılan işi, açıklamaya ise neyin nasıl test edildiğini yazınız.
3. **Create pull request** ile gönderiniz. Takım lideri inceleyip birleştirecektir.

PR göndermeden önce `pytest` komutunu çalıştırıp testlerin geçtiğinden emin olunuz.

---

## 7. Uyulması zorunlu kurallar

Aşağıdaki kurallar doğrudan ödev metninden kaynaklanmaktadır ve ihlali notu 50'ye veya 0'a düşürebilir.

1. **API anahtarları asla koda veya depoya yazılmaz.** Yalnızca `.env` dosyasında tutulur.
2. **Yapay zekâ kullanımı beyan edilir.** ChatGPT, Claude, Gemini, Copilot veya benzeri bir araç kod, metin, literatür taraması ya da slayt için kullanıldığında, `docs/AI_USAGE.md` dosyasına **o anda** bir satır eklenir. Beyan edilmemiş kullanım → **en fazla 50**.
3. **Her sayı kendi çalıştırmalarımızdan gelir.** Bir yapay zekâ cevabından, makaleden veya model kartından alınan sayı uydurma sonuç sayılır → **0**.
4. **Her kaynak doğrulanır.** Önerilen her makale Google Scholar veya arXiv üzerinden açılıp okunur. Var olmayan ya da iddia edileni söylemeyen bir kaynak → **0**.
5. **Kopya yapılmaz.** Başka ekiplerden veya kaynaklardan kod, sonuç, metin ya da slayt alınmaz.
6. **Kişisel veya gizli veri kullanılmaz.** Fotoğraflarda yüz veya kişisel bilgi bulunmamalıdır.
7. **Büyük model dosyaları depoya eklenmez;** gerekirse Hugging Face Hub bağlantısı verilir.
8. **Herkes her parçayı açıklayabilmelidir.** Sunumda herhangi bir üyeye herhangi bir bileşen sorulabilir; bu nedenle diğer üyelerin çalışmalarını da takip ediniz.
9. **Her üye teslimi kendi hesabından ayrıca yapar.** Teslim etmeyen üye, ekip teslim etmiş olsa bile 0 alır.

---

## 8. Takvim

| Tarih | Hedef |
|---|---|
| 29 Kasım | Herkes depoya katılır; kod yazacak üyeler kurulumu tamamlar |
| 30 Kasım | İlk 20 test örneği hazır; model ailesi kararı verilir; arayüz mock ile çalışır |
| 1–2 Aralık | İki yöntem uçtan uca çalışır; test seti tamamlanır |
| 3 Aralık | Değerlendirme betiği tüm yöntemleri çalıştırır; ilk sonuçlar |
| 4 Aralık | Sonuç tabloları, kazanç/değer hesabı; rapor bölümleri yazılır |
| 5 Aralık | Rapor birleştirilir; sunum ve video hazırlanır; temiz kurulum testi |
| **6 Aralık 23:59** | **Teslim** — her üye kendi hesabından |

---

## 9. Yardım

Kurulumda veya çalışma sırasında bir sorunla karşılaşıldığında, hata mesajının **tamamı** (ekran görüntüsü yerine metin olarak) takım liderine iletilmelidir. Sözleşmeyi etkileyebilecek her karar için önce takım lideriyle görüşülmelidir.
