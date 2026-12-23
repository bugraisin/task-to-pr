# Kimi / OpenCode için kurulum görevi

Bu dosyayı proje kökünde oku. İlk hedefin bir test Jira kaydından salt okunur teknik plan çıkarmak. Kullanıcıya eksik ayar adlarını bildir. Token değerlerini isteme, yazdırma veya dosyaya ekleme. Şirket kodunu dış servislere gönderme.

## 1. Ortamı doğrula

- Python 3.10+, Git 2.28+ ve OpenCode sürümünü kontrol et. Windows'ta gerekirse python yerine py -3 kullan. Terminalde UTF-8 kullan.
- python demo.py çalıştır. service ve ui için OK bekle. Demo geçici Git repolarında sabit düzenleme yapar. Canlı Kimi veya Atlassian testi sayılmaz.
- Kurumun onaylı Kimi modeli OpenCode içinde zaten seçiliyse koru. Aksi halde kurumdan API türünü, model ID ve base URL bilgisini al. OpenAI uyumlu ve araç çağrısı destekleyen uç için aşağıdaki örneği kurulu sürüm şemasıyla karşılaştır. Gerekirse mevcut ayarları bozmadan yerel opencode.jsonc içine uyarla. KIMI_API_KEY yalnızca süreç ortamından sağlansın.

```json
{
  "model":"internal/kimi",
  "providers":{"internal":{
    "env":["KIMI_API_KEY"],
    "package":"@opencode/ai/providers/openai-compatible",
    "settings":{"baseURL":"https://model.example.invalid/v1"},
    "models":{"kimi":{"modelID":"REPLACE_WITH_APPROVED_ID"}}
  }}
}
```

Önce yalnızca README.md okuma denemesi yap. Model araç çağıramıyorsa dur. Gerçek proje açmadan önce veri politikasını doğrula. Yalnızca sentetik veri izni varsa canlı görev veya kod kullanma.

## 2. Yerel çalışma alanı

repos.example.json dosyasını repos.local.json olarak kopyala. Her kayıt için path yerel Git kökü, project Bitbucket proje anahtarı, slug repo adı, base hedef branch, remote ise git remote get-url --push origin çıktısıyla birebir eşleşen gizli bilgi içermeyen Git adresidir. Windows yollarında C:/work/app kullan. components ve keywords alanlarını Jira'ya göre düzenle. Örnek kayıtları çıkar. Yalnızca izinli test klonlarını ekle.

OpenCode'u task-to-pr kökünde başlat. .opencode/commands altındaki iki komutu kontrol et. Dış dizin izni gerekiyorsa sadece seçilen test klonlarına izin ver. Geniş dosya erişimi verme. Envanter eşleşmesi güvenlik sınırı oluşturmaz.

## 3. Jira bağlantısı ve plan

Jira Data Center için JIRA_URL (HTTPS kökü, varsa context path dahil, /rest hariç) ve JIRA_TOKEN (salt okunur Bearer PAT) değişkenlerini kurumun güvenli ortam mekanizmasıyla sağla. Yerel sertifika zinciri güvenilir olmalı. Sertifika kontrolünü kapatma.

    python flow.py plan DEMO-42

DEMO-42 yerine gerçek test anahtarını kullan. GET /rest/api/2/issue/{key} ile summary, description ve components okunur. Bileşen tam eşleşmesi veya anahtar kelime alt dizisi aday üretir. Bağımlılıklar otomatik keşfedilmez. OpenCode'da /task-plan DEMO-42 ile adaylardaki gerçek kodu doğrula. Planı sun ve dur.

## 4. İnsan onayından sonra

Örnekteki service yerine seçilen kayıt adını kullan. İnsan operatör ilgili klonda git fetch origin çalıştırsın. Ardından araç kökünden şu komutla güncel origin/develop üzerinden dal açsın.

    python flow.py branch DEMO-42 --repo service

Aynı oturumda /task-implement DEMO-42 service çalıştır. Yerel test ve diff raporuyla dur. Kullanıcı değişiklikleri inceleyip ilgili klonda seçili dosyaları commit etsin. Her repo için ayrı ilerle.

## 5. Bitbucket Data Center — yalnızca insan operatör

Kökte .local/report.md oluşturup doğrulanmış test sonuçlarını ve riskleri ekle. Gerçek rapora gizli veri koyma. Önce taslak al.

    python flow.py draft DEMO-42 --repo service --report .local/report.md

Hedefi, kaynak dalı, tam SHA ve raporu incele. Git push kimliği Git'in kendi SSH veya credential manager ayarından gelir. PR için BITBUCKET_URL ve BITBUCKET_TOKEN değişkenlerini yalnızca operatörün ayrı terminalinde sağla. Bu terminalde JIRA_URL ve JIRA_TOKEN da gerekli. Yazma yetkisini model oturumuna verme. Modelin Git hesabına push yetkisi verme.

    python flow.py publish DEMO-42 --repo service --report .local/report.md --approve TAM_SHA

Bu komut gerçek push yapar ve /rest/api/1.0/projects/{project}/repos/{slug}/pull-requests adresine POST gönderir. Son onayda PUBLISH service yazılır. Merge yapmaz. Push başarılı olup POST başarısız kalabilir. Tekrar denemeden önce uzak dalı ve açık PR listesini kontrol et. Otomatik geri alma yoktur.

## Uyum sınırları

Cloud, SSO proxy, özel alan veya zorunlu MCP varsa doğrudan REST çağrılarını çalıştırma. Önce flow.py içindeki api ve draft işlevlerinin kurum adaptörüne taşınması için plan sun. 401/403 durumunda dur.

[OpenCode providers](https://opencode.ai/docs/providers/) · [Commands](https://opencode.ai/docs/commands/) · [Jira DC](https://developer.atlassian.com/server/jira/platform/rest/v10002/api-group-issue/) · [Bitbucket DC](https://developer.atlassian.com/server/bitbucket/rest/v900/api-group-pull-requests/)
