# Task to PR

Python 3.10+ ve Git 2.28+ ile çalışan tek repo. Harici Python paketi gerekmez.

    python demo.py

DEMO-42 için iki geçici repo kurar. Sabit bir örnek değişikliği test eder, commit oluşturur, yerel Git hedeflerine gönderir ve PR JSON'unu kontrol eder. Kalıcı dosya veya dış ağ kullanmaz. Gerçek model çalıştırmaz.

    python flow.py plan DEMO-42 --fixture issue.json --config repos.example.json

Şirket kurulumu için KIMI_SETUP.md dosyasını OpenCode'a ver. Bu prototip Jira ve Bitbucket Data Center REST API kullanır. Jenkins ve otomatik merge yoktur.

## Kullanım

1. [Kimi kurulum rehberini](KIMI_SETUP.md) incele ve repos.example.json dosyasını repos.local.json olarak kopyala. Yerel yolları ve Jira bileşenlerini tanımla.
2. OpenCode içinde `/task-plan DEMO-42` ile bağlı Jira kaydından bir plan iste. Örnek anahtarı kendi test görevinle değiştir.
3. Planı onayladıktan sonra seçilen her repo için branch oluştur ve `/task-implement DEMO-42 service` çalıştır.
4. Değişiklikleri incele. Commit, gerçek push ve PR için rehberdeki insan onaylı adımları izle.

Eşleştirme bileşen ve anahtar kelimelere dayanır. Demo sabit veriler kullanır. Canlı Jira, Bitbucket ve Kimi uyumu kurum ortamında doğrulanmalıdır. Bu depo herkese açıktır. Kurum ayarlarını, görev içeriğini ve erişim bilgilerini buraya yükleme.
