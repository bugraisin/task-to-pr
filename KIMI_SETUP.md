# Kimi için kurulum görevi • Task to PR

**Kimi, bu dosyayı projenin kökünde oku.** İlk hedefin gerçek modelle sentetik DEMO-42 planı üretmek. Önce yerel kurulumu doğrula. Sonuçları “geçti / başarısız / denenmedi” olarak raporla. Operatör onayı gerektiren adımlarda dur. Kullanıcı adına onay yazma.

## 1. Çalışma sınırı

- Gizli değer isteme, yazdırma, dosyaya koyma veya model bağlamına ekleme. Yalnız eksik ortam değişkenlerinin isimlerini bildir.
- Kurumun onayladığı ortamı, paket kaynağını ve model sunucusunu kullan. Bu GitHub deposu public. Buraya şirket kaynak kodunu, ticket içeriğini veya yapılandırma değişikliklerini gönderme.
- Kurum yalnız sentetik veri kullanımına izin veriyorsa 3. adımdan öteye geçme. Gerçek görevde seçili kod, görev metni, diff ve test bilgileri modele gidebilir. OpenCode yerel oturum kayıtlarını da kurum politikasına göre yönet.
- Onayları kullanıcı Piksel Ofis'ten veya terminalden verir. Testler yerel komutlar çalıştırır. Worktree kaynak dizini ayırır ama aynı kullanıcıya ait dosyalara erişimi engellemez. Yalıtılmış, en az yetkili test ortamı kullan.

## 2. Kurulum ve çevrimdışı kontrol

Python 3.10+ ve Git 2.28+ doğrula. Windows PowerShell örneği:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-mcp.txt
python demo.py --keep
python -m unittest discover -v
```

Aktivasyon yasaksa politikayı değiştirme. Doğrudan .venv içindeki python.exe kullan. MCP gerekmiyorsa requirements.txt yeterli. Kapalı ağ için kurumun hazırladığı wheel klasöründe `python -m pip install --no-index --find-links WHEEL_KLASORU -r requirements-mcp.txt` kullan.

Beklenen sıra PLANNED → PATCHED → FAILED → PATCHED → REVIEWED → COMMITTED → AWAITING_HUMAN_REVIEW. İlk hata kasıtlıdır. İkinci denemede geçmeli. Demo Python dosyalarını değiştirir. Maven pom.xml yalnız bağımlılık keşfini sınar.

## Arayüzden kurulum

Kurulumdan sonra **Piksel-Ofis.cmd** veya `python -m taskpr.office` ile tek operatörlü paneli aç. **Ayarlar** ekranı günlük kullanım için yeterlidir. Aşağıdaki terminal komutları ayrı çalıştırma ve teşhis seçenekleridir.

1. **Bağlantılar** bölümünde kurumun onayladığı HTTPS köklerini ve model kimliklerini tanımla. Anahtarları yalnızca operatör yerel panelde girer. Değerler API yanıtına, yapılandırma dosyasına veya demo sayfasına yazılmaz. Bir sunucu adresi değiştiğinde eski anahtar otomatik kaldırılır. Ortam değişkenleri ile de başlatabilirsin. **Kayıtlı bağlantıyı dene** sırasıyla Jira kullanıcı bilgisi, Bitbucket proje listesi veya Kimi model listesi için okuma isteği yapar. Kimi sunucusu model listelemeyi desteklemeyebilir. Bu kontrol model çıktısını veya yazma yetkisini doğrulamaz.
2. **OpenCode** seçeneği önceden kurulu CLI kullanır. Kendi sağlayıcın için sağlayıcı/model kimliğini yaz. Dahili sağlayıcı şablonunu seçersen uygulama örnekteki internal/kimi ayarını kullanır.
3. **Akış** sekmesinde yeni bir profil adı girip **Pilotu oluştur** ile sentetik repoları hazırla. DEMO-42 üzerinden gerçek modeli dene. Pilot modunda uzak yayın kapalıdır.
4. Yetki verildikten sonra default profiline dön. **Repolar** bölümünde **Repo ekle**, yerel Git kökünü gir ve **Git’ten bilgileri al** ile origin bilgisini doldur. Proje, slug, hedef dal, bağımlılıklar, dosya desenleri, kurallar ve test komutlarını doğrula. **Kaydet ve uygula** ile çalıştırıcı envanteri doğrular. Git ve SSH erişimi işletim sisteminin kimlik bilgisi yöneticisine bağlıdır.
5. Bir görev başladıktan sonra envanteri veya çalışma sınırlarını değiştirmek için **Akış** sekmesinde yeni profil adı ver. Profillerin görevleri ayrıdır. Servis adresleri ve oturum anahtarları ortaktır. Profil seçimi ve bağlantı ayarları yerel .local dizininde kalır.

Analist bir yanıttan sonra yeni bir konu sorabilir. Herhangi bir turda **Kalanını sen tamamla** veya **takıl kafana göre** ifadesi yalnızca o görevdeki yeni soruları kapatır. Onaylar ve kapsam kontrolleri geçerliliğini korur.

## 3. Terminalden Kimi bağlantısı ve gerçek model pilotu

Aşağıdaki iki yoldan birini seç. Her ikisi aynı ajan sözleşmelerini kullanır. Fine-tuning gerekmez.

### A. OpenCode kurumda yapılandırılmışsa

1. `opencode --version`, `opencode agent list` ve `opencode models` ile sürümü, altı profili ve onaylı model kimliğini kontrol et. Model adı tahmin etme.
2. `OPENCODE_MODEL` değerini tam sağlayıcı/model kimliği yap. CLI otomasyonu `opencode run --agent ... --model ... --format json` kullanır. JSON giriş standart girdiden verilir.
3. Çalıştırıcı Git ve Jira sırlarını modele aktarmamak için alt süreç ortamını sınırlar. Gerekliyse KIMI_URL, KIMI_TOKEN, KIMI_MODEL, OPENCODE_CONFIG, NODE_EXTRA_CA_CERTS ve OPENCODE_DISABLE_MODELS_FETCH aktarılır. Kurum farklı isimler kullanıyorsa taskpr/agents.py içindeki izin listesini incele.
4. OpenCode 1.19.6 için [örnek ayar](examples/opencode.v1.json) var. Yalnız ihtiyaç varsa ilgili alanları yerel opencode.jsonc dosyasına uyarla. Mevcut konfigürasyonu ezme. Başka bir ana sürümde sağlayıcı ve izin şemasını doğrula. Altı rolün araç çağrılarını reddettiğini kontrol et.

```bash
python demo.py --pilot opencode
```

### B. Doğrudan kurum içi API

KIMI_URL, HTTPS ile başlayan OpenAI uyumlu API kökü olmalı. Örneğin https://model.example.invalid/v1. Sonuna /chat/completions eklenir. KIMI_TOKEN ve KIMI_MODEL ortamdan alınır. Bearer kimlik doğrulaması ve metin biçiminde JSON döndüren bir model gerekir. Ayrı tool calling gerekmez.

```bash
python demo.py --pilot kimi
```

Her iki pilot da üç yerel repo kurar ve bir **run komutu yazdırır**. Komutu operatöre ver. Jira olmadan yalnızca plan aşamasını sınamak için o komutta run yerine plan yaz. Pilotun ürettiği --config yolunu bütün komutlarda koru. DEMO-42'nin model ve viewer repolarını seçtiğini ve billing'i dışarıda bıraktığını doğrula. Pilot commit aşamasında durur. Kimi yanıtını ve rol başarısını sonuçları görmeden başarılı sayma.

### Piksel Ofis'ten yönet

Pilot için `python -m taskpr.office --config "PİLOT_ENVANTER_YOLU"` kullan. Pilotun yazdırdığı komuttaki --config yolunu ver. Aynı görevi terminalden ayrıca başlatma. Standart repos.local.json ile Windows'ta `Piksel-Ofis.cmd` yeterli. Ortam değişkenlerini bir terminal oturumunda tanımladıysan uygulamayı aynı oturumdan çalıştır.

- Tarayıcıda otomatik açılan **Canlı** sekmesinde **Ekle** ile DEMO-42'yi seç. Bağımsız **Demo** sekmesi örnek ekran akışıdır ve modele bağlanmaz.
- Önerilen model ve viewer repolarını kontrol et. Operatör isterse tek cümle ekleyip **Planı oluştur** düğmesine basar. Varsayımlar görünür ve sorular isteğe bağlıdır. Daha önce QUESTIONS aşamasında kalan görevi yanıt vermeden tekrar planlayabilirsin.
- Plan, kod farkları, testler ve inceleme sonuçlarını aynı ekrandan kontrol et. Onayların her biri o anki sürüm için geçerlidir. Sentetik pilotta yayın düğmesi yoktur.
- Panel yalnızca 127.0.0.1 üzerinde çalışır. Açılış bağlantısı bu sunucuya özel oturum anahtarı içerir. Bağlantıyı, görev kayıtlarını, ekran görüntülerini ve .local dizinini paylaşma. Yerel oturum çok kullanıcılı yetkilendirme sağlamaz. Eski izleyici `--watch` ile ayrı çalışır.

## 4. Jira ve yerel proje envanteri

Operatörün yetkilendirdiği temiz test klonlarını kullan. Her birinde origin URL'lerini ve hedef dalı kontrol et. Operatör güncel veriyi `git fetch origin` ile alsın. Ana çalışma dizinindeki commit edilmemiş değişiklikler analize girmez.

[repos.example.json](repos.example.json) dosyasını repos.local.json olarak kopyala. Proje adlarını ve yolları yalnız yerel kopyada düzenle. Eski prototipin düz JSON sözlüğü artık geçerli değil.

| Alan | Beklenen değer |
|---|---|
| driver | opencode veya kimi |
| repos içindeki anahtar | CLI'da kullanılacak kısa ad |
| path | Config dosyasına göre Git kökü veya C:/work/app gibi mutlak yol |
| remote | Origin fetch ve push için aynı, kimlik bilgisi içermeyen Git adresi |
| project / slug | Bitbucket proje anahtarı ve repo slug'ı |
| base | Varsayılan develop. Basit bir dal adı kullan |
| components / keywords | Jira bileşenleri ve görev metninde aranacak ifadeler |
| conventions | Yalnız ilgili ajanlara iletilecek, ekipçe incelenmiş kısa mimari kurallar. Komut veya kimlik bilgisi koyma. |
| depends_on | Ek bağımlılıkların envanter anahtarları |
| include | İzin verilen göreli kaynak ve test kalıpları. Yıldız alt dizinleri de eşler |
| tests | Sabit argüman dizileri. Windows'ta mvn.cmd veya npm.cmd gerekebilir |
| acceptance_field | İsteğe bağlı kök alan, örneğin customfield_12345 |

Python çalıştırıcısı için {python} desteklenir. Model test komutu üretemez. Gerekli bağımlılıkları ve iç paket önbelleğini temiz worktree için hazırla. Repo testlerinin diğer repodaki yerel değişikliği kullandığı kendiliğinden varsayılamaz. Uygun bir bağımsız entegrasyon testi veya izole artifact düzeni tanımla.

JIRA_URL değerini context path dahil HTTPS kökü olarak tanımla. /rest ekleme. JIRA_TOKEN Jira Data Center salt okunur kullanıcı PAT değeridir. GET /rest/api/2/issue/{key} üzerinden özet, açıklama, bileşenler, bağlı kayıt ve alt görev anahtarları okunur. Panel /rest/api/2/search üzerinden giriş yapan kullanıcıya atanmış çözümlenmemiş görevleri sayfalar. Liste erişilemezse doğrudan anahtar girilebilir. Ekler otomatik indirilmez. SSO, Cloud veya zorunlu kurum MCP geçidi varsa önce taskpr/services.py için adaptör planı sun. TLS kontrolünü kapatma.

```bash
python flow.py scan
python flow.py plan DEMO-42
python flow.py status DEMO-42
```

DEMO-42 yerine operatörün izin verdiği test anahtarını kullan. Rota Jira bileşenlerinden ve ifadelerden başlar. Maven artifact ve npm paket adlarından elde edilen bağımlılıkları, doğrudan tüketicileri ve elle eklenen ilişkileri kullanır. Planner yalnız sınırlı sayıda kaynak kesiti görür. Eksik bağlamda daha dar bir pilot seç. Otomatik seçimi insan doğrular.

## 5. Operatörün çalıştıracağı akış

Canlı bağlantıda [Piksel Ofis adımlarını](README.md#piksel-ofis) izle. Jira kaydı planlama sırasında değişirse **Jira kaydı → Jira’dan yenile** ile yeniden oku. Kod aşamasından önce seçili repolar ve plan değiştirilebilir. PR aşamasında hedef repo, branch ve commit bilgilerini kontrol et. Yayın onayı için örnek metin `PUBLISH DEMO-42`.

### İsteğe bağlı terminal kullanımı

```bash
python flow.py run DEMO-42
```

| Onay | Sonuç |
|---|---|
| IMPLEMENT | Onaylanan her repo için origin/base commit'inden feature/DEMO-42 ve ayrı worktree oluşturur. Model onaylı dosyalara yama önerir. |
| VERIFY | Diff'i ve tüm test komutlarını okuduktan sonra yerel testleri çalıştırır. Başarılıysa verifier ve reviewer ayrı çağrılar yapar. |
| COMMIT | Diff, test matrisi, bulgular ve PR metinleri incelendikten sonra yerel commit üretir. |
| CONTINUE, ardından PUBLISH DEMO-42 | Doğrulanmış SHA'ları gönderir ve Bitbucket PR'larını açar. |

Onay isteminde boş Enter ile duraklat. QUESTIONS ekranında boş Enter yeniden dener, /pause duraklatır. Operatör aynı run komutuyla devam edebilir. Her geçişi ayrı çalıştırmak için status çıktısındaki --approve komutlarını kullan. Onay hash'i revizyonu bağlar, kimlik doğrulama sağlamaz. Git ve Bitbucket yetkilerini ayrıca uygula.

### Bitbucket Data Center

Yazma yetkilerini yalnız son adımda operatöre aç. Git push için onaylı SSH agent veya sistem credential helper kullan. BITBUCKET_URL HTTPS köküdür. BITBUCKET_TOKEN API kullanıcısının PAT değeridir. Yayın adımında Jira kaydı yeniden okunacağı için JIRA_URL ve JIRA_TOKEN da gerekir. Bitbucket projesini, git origin adresini ve hedef dalı insan karşılaştırsın.

Önce repo okunabilirliği ve uzak hedef kontrol edilir. Uygun commit gönderilir. /rest/api/1.0/projects/{project}/repos/{slug}/pull-requests üzerinde mevcut kaynak dal aranır. Eşleşen açık PR yoksa POST yapılır. Daha önce açılan ilişkili PR'lar sonraki açıklamaya eklenir. Otomatik merge yoktur.

## 6. Opsiyonel MCP

CLI ana akışı REST adaptörlerini doğrudan kullanır. Aynı modülleri etkileşimli OpenCode oturumuna sunmak için Python MCP SDK kur, örnekteki mcp.taskpr.enabled alanını true yap ve command dizisinde ilk elemanı sanal ortamın Python yoluna çevir. Proje kökünden başlat. TASKPR_CONFIG ile alternatif envanter yolu verilebilir. Sunucu stdio üzerinden çalışır, port açmaz.

```bash
python -m unittest tests.test_mcp -v
opencode mcp list
```

MCP araçları repositories, intake, task_status ve pull_request. Yalnızca okuma amaçlı ayrı hesap kullan. OpenCode'da araç kullanımına izin verilen normal oturumdan /task-plan DEMO-42 ve /task-status DEMO-42 ile incele. Otomasyonun altı model rolü araç çağırmaz. MCP üzerinden implement veya publish yapılamaz.

## 7. Hata ve devam

- .local/tasks/ANAHTAR/ altında intent.md, plan.md, changes.diff, logs/, traceability.json, reviews.json, pull-requests.json, metrics.json ve state.json var. Her aşamada yalnız o ana kadar üretilen dosyalar bulunur. Geçerli aşamayı status ile kontrol et.
- QUESTIONS durumunda seçili repoları ve izinli dosya kapsamını kontrol et. Not vermeden tekrar planlayabilirsin. FAILED veya BLOCKED durumunda logu yerelde incele. Gizli bilgi içermeyen kısa teşhis gir. Varsayılan üç model turundan sonra elle düzelt. `python flow.py refresh DEMO-42` ile aynı dosya kapsamındaki düzeltmeyi yeniden doğrulat.
- Plan değişmişse PLANNED aşamasında `python flow.py plan DEMO-42 --feedback "açıklama"` kullan. Daha ileri aşamada değiştirilmiş Jira kaydı, base, state veya envanter sessizce kabul edilmez. Operatör mevcut işi koruyarak yeni klon ve ayrı çalışma alanında yeniden başlasın.
- PUBLISHING yarıda kaldığında önce uzak dal SHA ve açık PR'ları incele. Aynı run komutu kayıtlı PR'ları yeniden doğrular. Başka SHA, yanlış hedef veya kapanmış PR'da otomasyon durur. Otomatik rollback yoktur.
- Çökme sonrası run.lock kalırsa ilgili işlem çalışmıyorsa operatör kilidi kaldırabilir. Worktree veya branch silme. Elle müdahale gerekiyorsa git worktree list ve git status ile durum raporu ver.

[OpenCode](https://opencode.ai/docs/agents/) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Jira DC](https://developer.atlassian.com/server/jira/platform/rest/v10002/api-group-issue/) · [Bitbucket DC](https://developer.atlassian.com/server/bitbucket/rest/v900/api-group-pull-requests/)
