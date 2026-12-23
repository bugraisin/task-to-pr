# Task to PR

Tek bir Jira kaydını, birden çok Git reposunda incelenebilir değişikliklere ve Bitbucket PR'larına dönüştüren **deneysel CLI**. Python yürütücü Git, test ve onay adımlarını yönetir. Kimi'yi kurum içi bir API üzerinden veya OpenCode CLI ile kullanabilirsin.

**[Şirket bilgisayarında Kimi'ye verilecek kurulum rehberi](KIMI_SETUP.md)** · [Örnek proje envanteri](repos.example.json) · [Testler](tests/)

## Piksel Ofis

![Piksel Ofis, DEMO-42 görevi ve iki repo](docs/office.png)

**Hemen dene** · Klondaki [taskpr/web/index.html](taskpr/web/index.html) dosyasını tarayıcıda aç. Demo sekmesinde üç örnek görev var. Çalışan adlarına tıklayabilir, olay seçebilir, hızı değiştirebilir ve tam ekrana geçebilirsin. GitHub dosya sayfası HTML kaynak kodunu gösterir.

**Canlı takip** · Proje kökünde ayrı bir terminal aç.

```bash
python -m taskpr.office
```

[127.0.0.1:8765](http://127.0.0.1:8765) adresinde Canlı sekmesini aç. İkinci terminalde akışı başlat. Özel envanter kullandıysan iki komuta da aynı `--config` yolunu ver. Birden fazla görevin varsa üstteki listeden seçim yap. Yeşil repo etiketi o an tek bir repoda yapılan işlemi gösterir. Planlama gibi toplu işlerde aday repolar birlikte görünür.

- Görev değiştikçe masalar aydınlanır. Test hatası, insan onayı ve çalışan ajan ayrı gösterilir. Kurye rol değişimini temsil eder.
- Bir olaya tıklamak oynatmayı o noktaya alır. **Şimdi** ile canlı görüntüye dön. Oynatmayı durdurmak terminaldeki görevi etkilemez.
- Canlı görünüm son 100 yerel görevin her biri için en fazla 300 olay okur. Yenileme aralığı yaklaşık 1,3 saniyedir. Kısa adımlar geçmişte görülebilir. Eski kayıtlar yalnızca ana aşamaları gösterebilir.
- Sunucu yalnız 127.0.0.1 üzerinde dinler. Ekran görev anahtarlarını ve repo adlarını içerir. Kimlik doğrulaması yoktur. Portu dışarı açma. API üzerinden onay, kod değişikliği veya push yapılamaz.

## İlk deneme • ağ ve API anahtarı olmadan

Python 3.10+, Git 2.28+ ve Pydantic 2 gerekir. Hazır bir sanal ortamda bağımlılığı bir defa kur.

```bash
python -m pip install -r requirements.txt
python demo.py --keep
```

DEMO-42, cihazın DEGRADED durumunu “Kısıtlı” olarak gösterir. Demo üç geçici Git reposu kurar. Jira bileşeni model reposunu, Maven bağımlılığı viewer reposunu seçtirir. billing kapsam dışı kalır. İlk viewer değişikliği özellikle hatalıdır. Test kırılır, düzeltme uygulanır ve yeniden denenir.

Git worktree, branch, test, commit ve yerel bare repolara push gerçektir. Jira, model ve Bitbucket API yanıtları kontrollü örneklerdir. Demo kendi onaylarını üretir. **Demo başarısı gerçek bir modelin doğruluk ölçüsü değildir.**

## Günlük kullanım

[Kurulumdan](KIMI_SETUP.md) sonra operatör terminalinde:

```bash
python flow.py run DEMO-42
```

Enter ile duraklat. Aynı komutu tekrarlayarak devam et. Aşağıdaki akışta her büyük harfli onayı insan verir.

```mermaid
flowchart TD
    J["Jira ve kod kanıtı"] --> P["Amaç ve teknik plan"]
    P -->|IMPLEMENT| W["Repo başına worktree ve yama"]
    W -->|VERIFY| T["Yerel testler ve AC eşlemesi"]
    T -->|Başarılı| R["Test kanıtı ve bağımsız diff incelemesi"]
    T -->|Hata| F["Operatör geri bildirimi"]
    R -->|Engel| F
    F --> W
    R -->|COMMIT| C["Yerel commit ve PR metni"]
    C -->|PUBLISH| B["Push ve Bitbucket PR"]
    B --> H["İnsan incelemesi"]
```

## Sistemin kararları

| Adım | Sorumlu | Çıktı |
|---|---|---|
| Görev ve kapsam | Jira Data Center adaptörü + analyst | intent.md, açık sorular |
| Etki analizi | Git envanteri + planner | plan.md, kod alıntısı, onaylı dosyalar |
| Uygulama | engineer | Kısıtlı metin değişiklikleri, changes.diff |
| Doğrulama | Yerel test komutları + verifier | Çıkış kodları, traceability.json |
| İnceleme | reviewer | reviews.json, engelleyici bulgular |
| Teslim | author + Git + Bitbucket Data Center | pull-requests.json, commit ve PR bağlantıları |

Roller ayrı bağlamlarda aynı modeli kullanabilir. [Agent profilleri](.opencode/agents/) ile [skills](.opencode/skills/) hem doğrudan API hem OpenCode yolunda okunur. [Şema doğrulaması](taskpr/schema.py), dosya sınırları ve [durum geçişleri](taskpr/engine.py) Python'da uygulanır. Model shell komutu seçemez.

## Test ve değerlendirme

```bash
python -m pip install -r requirements-mcp.txt
python -m unittest discover -v
python -m tests.opencode_smoke
```

OpenSSL varsa test paketi geçici bir sertifikayla yerel HTTPS sunucusu başlatır. Gerçek HTTP adaptörleri sentetik Jira, Kimi ve Bitbucket yanıtlarına karşı sınanır.

Son komut PATH üzerinde OpenCode gerektirir. Yerel SSE sunucusuyla sentetik model yanıtlarını gerçek CLI'dan geçirir. Kurumsal ayarların olmadığı temiz bir test klonunda çalıştır. MCP testi SDK yoksa atlanır.

Gerçek modelle güvenli ilk deneme için `python demo.py --pilot opencode` çalıştır. Yazdırılan komut DEMO-42'yi yerel repolarda yürütür. Pilot modunda publish kapalıdır. Run dizinini vererek sonuçları karşılaştır:

```bash
python -m taskpr.evaluate "<run-dizini>"
```

Bu dokuz kontrol yalnızca DEMO-42 için rota, işlem sırası, durum eşlemesi, test değişiklikleri ve test sonuçlarını ölçer. Alternatif ama geçerli kod biçimlerini kaçırabilir. Her çalışmada metrics.json model çağrılarını, süreleri, hataları ve sağlayıcı bildirdiyse token sayılarını kaydeder.

## Sınırlar

- Doğrudan REST entegrasyonları Jira ve Bitbucket **Data Center** içindir. Cloud sürümlerine ayrı adaptör gerekir.
- Sadece envantere kayıtlı yerel klonlar taranır. Maven / npm çıkarımı statiktir. Dinamik bağımlılıkları ve çalışma zamanı sözleşmelerini insan doğrular.
- AC eşlemesi test paketi düzeyindedir. Satır kapsamı veya her kabul kriterinin doğruluğu ispatlanmaz. Repolar arasında yeni artifact otomatik yayımlanmaz.
- Birden fazla repo üzerinde atomik işlem yoktur. Bir PR açıldıktan sonra diğer işlem durabilir. Devam adımları rehberdedir.
- Yerel çalıştırma güvenlik sandbox'ı sağlamaz. Yalıtılmış test hesabı ve temiz klon kullan. Gerçek kimlik bilgilerini, görevleri ve raporları bu public repoya ekleme.
- Akış insan incelemesinde durur. Jira'ya yazmaz. Jenkins, merge, release ve production izleme yoktur.

Yaklaşım [AI-native SDLC Playbook](https://academy.claude.com/courses/ai-native-sdlc-playbook/introduction) içindeki amaç kaydı, planlama, beceriler, geri bildirim ve PR inceleme pratiklerini görevden PR'a kadar uygular.
