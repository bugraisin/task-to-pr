# Task to PR

Jira görevlerini seçip birden çok Git reposundaki değişiklikleri ve Bitbucket PR'larını tarayıcıdan yönettiğin yerel bir araç. Python yürütücü Git, test ve onay adımlarını yönetir. Kimi'yi kurum içi bir API üzerinden veya OpenCode CLI ile kullanabilirsin.

**[Şirket bilgisayarında Kimi'ye verilecek kurulum rehberi](KIMI_SETUP.md)** · [Örnek proje envanteri](repos.example.json) · [Testler](tests/)

## Piksel Ofis

Ofis ortada, görevler solda, plan ve onaylar sağda. Telefondan açtığında önce ofis görünür. Karaktere veya ismine tıklayarak ne yaptığını görebilirsin. Ay simgesi gece görünümünü açar. Animasyonu duraklatmak görevleri durdurmaz. Boştaki karakterler mola verir, sorumlusu oldukları işlem başlayınca masalarına dönerler. Ofiste gezen kediye de tıklayabilirsin.

[Önceki yönetim ekranı](docs/panel.png)

İlk kurulumda Python 3.10+, Git 2.28+ ve `python -m pip install -r requirements.txt` gerekir. Windows'ta [Piksel-Ofis.cmd](Piksel-Ofis.cmd) dosyasını aç. Diğer sistemlerde proje kökünden `python -m taskpr.office` çalıştır. Kişisel oturum tarayıcıda açılır. `--no-browser` kullanırsan terminaldeki bağlantıyı aç. Oturum bağlantısını paylaşma ve portu dışarı açma.

**Demo** modunda internet ve model gerekmez. Örnek veriler tarayıcıda saklanır. DEMO-42 hazır bir planla açılır. MAP-108 üzerinde ilk adımı deneyebilirsin. Demo kod yazmaz, test çalıştırmaz ve Git'e erişmez.

**Canlı** modda **Ayarlar** düğmesini aç. Bağlantılar sekmesinde Jira, Bitbucket ve Kimi/OpenCode ayarlarını gir. Repolar sekmesinde yerel Git klasörünü seçip **Git’ten bilgileri al** düğmesini kullan. Proje, hedef dal, dosya desenleri ve test komutlarını kontrol et. **Akış** sekmesinden test süresi, model turu ve profil yönetilir. Erişim anahtarları sunucu kapanana kadar bellekte kalır. [Kurulum ayrıntıları](KIMI_SETUP.md).

1. **Ekle** ile üzerine atanmış açık Jira görevlerini seç veya anahtarları gir. Aynı anda en fazla 15 kayıt eklenir. Listeye eklemek kod değişikliği başlatmaz.
2. Önerilen repoları kontrol et. İstersen tek cümlelik bir not ekle. **Planı oluştur** ile analist görevden kabul kriterlerini çıkarır. Seçili repolardan kaynak örnekleri planlayıcıya gider.
3. Analist seçili kaynak kesitlerini ve önceki yanıtlarını okur. Gerekirse planın yanında bir soru gösterir. **Yanıtı gönder** ile ayrıntı verebilir, sonraki turda yeni bir soruyu yanıtlayabilirsin. Dilediğin anda **Kalanını sen tamamla** düğmesini kullan veya ayrı bir cümle olarak **takıl kafana göre** yazıp gönder. İlk notta da çalışır. Bu görevde soru turu kapanır, önceki yanıtlar korunur. Kalan kararlar varsayım olarak plana girer. Hazır planı doğrudan onaylayabilirsin. Koda dayanan bir plan oluşturulamazsa sistem bir kez daha dener ve ardından kapsam kontrolü ister.
4. **Onayla ve kodla** ile feature branch'leri ve worktree'ler oluşturulur. Diff'i oku, istersen düzeltme iste, ardından **Testleri çalıştır** ile testleri ve incelemeyi başlat. Hata durumunda kısa bir düzeltme notu ver veya yerel düzenlemelerini panelden tekrar al.
5. Test eşlemesini, inceleme bulgularını ve PR metinlerini kontrol edip yerel commit'i onayla. **Push ve PR aç** için hedefleri incele ve ekrandaki görev anahtarına özel metni yaz. PR açılınca akış durur. Otomatik merge yoktur.

Bir işlem sürerken diğer görevlere geçebilirsin. İşlemler tek sıra halinde yürütülür. Gönderilen notlar ve onaylanan aşamalar envanterin yanındaki `.local/tasks/` dizininde kalır. Gönderilmemiş metinler yalnızca açık sayfanın belleğindedir. Sunucu tek operatör içindir. Kayıtlar görev metni, diff ve test bilgileri içerir.

Eski [piksel ofis görünümünü](docs/office.png) yalnızca izlemek için `python -m taskpr.office --watch` kullan. Yönetim ekranıyla aynı anda açacaksan farklı bir `--port` seç.

## İlk deneme • ağ ve API anahtarı olmadan

Python 3.10+, Git 2.28+ ve Pydantic 2 gerekir. Hazır bir sanal ortamda bağımlılığı bir defa kur.

```bash
python -m pip install -r requirements.txt
python demo.py --keep
```

DEMO-42, cihazın DEGRADED durumunu “Kısıtlı” olarak gösterir. Demo üç geçici Git reposu kurar. Jira bileşeni model reposunu, Maven bağımlılığı viewer reposunu seçtirir. billing kapsam dışı kalır. İlk viewer değişikliği özellikle hatalıdır. Test kırılır, düzeltme uygulanır ve yeniden denenir.

Git worktree, branch, test, commit ve yerel bare repolara push gerçektir. Jira, model ve Bitbucket API yanıtları kontrollü örneklerdir. Demo kendi onaylarını üretir. **Demo başarısı gerçek bir modelin doğruluk ölçüsü değildir.**

## İsteğe bağlı terminal akışı

[Kurulumdan](KIMI_SETUP.md) sonra operatör terminalinde:

```bash
python flow.py run DEMO-42
```

Onay ekranında Enter ile duraklat. Aynı komutu tekrarlayarak devam et. Aşağıdaki akışta her büyük harfli onayı insan verir.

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
| Görev ve kapsam | Jira Data Center adaptörü + analyst | intent.md, varsayımlar, kabul kriterleri |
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
