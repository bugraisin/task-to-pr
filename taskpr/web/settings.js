// Standalone previews never contact the local controller.
let demoLimit = 3,
  previewConfig = null;
const servicesList = ["JIRA", "BITBUCKET", "KIMI"];
const field = (id, label, value = "", hint = "", type = "text") =>
  '<label class="field">' +
  esc(label) +
  '<input id="' +
  id +
  '" type="' +
  type +
  '" autocomplete="off" value="' +
  esc(value) +
  '" placeholder="' +
  esc(hint) +
  '"></label>';
const pair = (a, b) => '<div class="setgrid">' + a + b + "</div>";
const getValue = (id) => $(id).value.trim();
const splitLines = (v) =>
  v
    .split(/\n/)
    .map((v) => v.trim())
    .filter(Boolean);
function addSuite(where, key = "unit", args = ["mvn", "test"]) {
  const line = document.createElement("div");
  line.className = "suite";
  line.innerHTML =
    '<label class="field">Test adı<input value="' +
    esc(key) +
    '"></label><label class="field">Komut ve argümanlar<input value="' +
    esc(args.map((x) => (/\s/.test(x) ? JSON.stringify(x) : x)).join(" ")) +
    '"></label><button aria-label="Testi kaldır">✕</button>';
  line.querySelector("button").onclick = () => line.remove();
  where.append(line);
}
function addRepo(name = "", r = {}) {
  const el = document.createElement("details");
  el.open = !name;
  const id =
    "r" +
    document.querySelectorAll("#registered details").length +
    "_" +
    Date.now() +
    "_";
  const input = (k, title, hint = "", v = r[k] || "") =>
    field(id + k, title, v, hint);
  const multi = (k, title, hint) =>
    '<label class="field">' +
    title +
    '<textarea id="' +
    id +
    k +
    '" placeholder="' +
    esc(hint) +
    '">' +
    esc((r[k] || []).join("\n")) +
    "</textarea></label>";
  el.innerHTML =
    "<summary>" +
    esc(name || "Yeni repo") +
    "</summary>" +
    input("path", "Yerel Git klasörü", "C:/work/viewer") +
    (access
      ? '<button id="' + id + 'read">Git’ten bilgileri al</button>'
      : "") +
    pair(
      input("name", "Kısa ad", "viewer", name),
      input("base", "Hedef dal", "develop", r.base || "develop"),
    ) +
    pair(
      input("project", "Bitbucket proje anahtarı", "PROJ"),
      input("slug", "Repo adı", "viewer"),
    ) +
    input(
      "remote",
      "Origin adresi",
      "ssh://git@bitbucket.example.invalid/PROJ/viewer.git",
    ) +
    pair(
      input(
        "components",
        "Jira bileşenleri",
        "Ekran, Harita",
        (r.components || []).join(", "),
      ),
      input(
        "keywords",
        "Anahtar kelimeler",
        "etiket, cihaz",
        (r.keywords || []).join(", "),
      ),
    ) +
    input(
      "depends_on",
      "Bağımlılıklar · virgülle ayrılmış kısa adlar",
      "model, api",
      (r.depends_on || []).join(", "),
    ) +
    pair(
      multi(
        "include",
        "İzinli dosyalar · satır başına bir desen",
        "src/*.java\ntest/*.java",
      ),
      multi(
        "conventions",
        "Kod kuralları · satır başına bir kural",
        "Mevcut durum kodlarını koru.",
      ),
    ) +
    '<h3>Testler</h3><small>Boşluk içeren argümanlar için çift tırnak kullan. Komutlar test onayında yerel bilgisayarda çalışır.</small><div id="' +
    id +
    'suites"></div><div class="spread"><button id="' +
    id +
    'suite">＋ Test ekle</button><button class="error quiet" id="' +
    id +
    'delete">Tanımı kaldır</button></div>';
  $("registered").append(el);
  const element = (k) => $(id + k),
    v = (k) => getValue(id + k);
  element("name").oninput = () =>
    (el.querySelector("summary").textContent = v("name") || "Yeni repo");
  element("delete").onclick = () => el.remove();
  element("suite").onclick = () => addSuite(element("suites"), "", [""]);
  for (const [k, args] of entries(r.tests || { unit: ["mvn", "test"] }))
    addSuite(element("suites"), k, args);
  if (access)
    element("read").onclick = async () => {
      try {
        const data = await api("inspect", { path: v("path") });
        for (const key of ["slug", "base", "remote", "project"])
          element(key).value = data[key];
        if (!v("name")) element("name").value = data.slug;
        element("name").oninput();
        notice("Yerel origin okundu. Proje ve dalı kontrol et.");
      } catch (e) {
        notice(e.message, true);
      }
    };
  el.read = () => {
    const name = v("name"),
      tests = Object.create(null);
    if (
      !name ||
      !v("path") ||
      !v("remote") ||
      !v("slug") ||
      !v("project") ||
      !v("base") ||
      !v("include")
    )
      throw Error(
        (name || "Yeni repo") +
          " · Klasör, adlar, origin, dal ve dosya deseni gerekli.",
      );
    for (const line of el.querySelectorAll(".suite")) {
      const [key, command] = Array.from(line.querySelectorAll("input"), (x) =>
        x.value.trim(),
      );
      if (!key || !command || tests[key])
        throw Error(name + " · Test adı ve komutunu kontrol et.");
      const args = command.match(/"(?:\\.|[^"\\])*"|[^\s"]+/g) || [];
      if (!args.length || args.join(" ") !== command)
        throw Error(name + " · Komut ve argümanların arasına tek boşluk koy.");
      tests[key] = args.map((x) => (x.startsWith('"') ? JSON.parse(x) : x));
    }
    if (!Object.keys(tests).length)
      throw Error(name + " · En az bir test ekle.");
    const tags = (k) =>
      v(k)
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
    return [
      name,
      {
        path: v("path"),
        base: v("base"),
        project: v("project"),
        slug: v("slug"),
        remote: v("remote"),
        components: tags("components"),
        keywords: tags("keywords"),
        depends_on: tags("depends_on"),
        include: splitLines(v("include")),
        conventions: splitLines(v("conventions")),
        tests,
      },
    ];
  };
}
function notice(msg, bad = false) {
  if (!$("savedInfo")) return;
  $("savedInfo").textContent = msg;
  $("savedInfo").className = bad ? "error" : "green";
}
async function openSettings() {
  if (busy) return;
  let current;
  try {
    current = access
      ? await api("settings")
      : previewConfig || {
          profiles: ["default"],
          profile: "default",
          values: { KIMI_MODEL: "örnek-model" },
          config: {
            repos: Object.fromEntries(
              entries(fakeRepos).map(([n, r]) => [
                n,
                {
                  ...r,
                  path: "C:/demo/" + n,
                  remote: "ssh://git@example.invalid/DEMO/" + n + ".git",
                  include: ["src/*.java", "test/*.java"],
                  depends_on: r.deps,
                },
              ]),
            ),
          },
        };
  } catch (e) {
    toast(e.message);
    return;
  }
  const c = current.config || {},
    values = current.values;
  let sections = ["Bağlantılar", "Repolar", "Akış"];
  const rows = servicesList
    .map((k, i) => {
      const title = ["Jira Data Center", "Bitbucket Data Center", "Kimi API"][
        i
      ];
      return (
        '<div class="cell"><div class="spread"><b>' +
        title +
        "</b>" +
        (access
          ? '<button class="quiet" data-probe="' +
            k +
            '">Kayıtlı bağlantıyı dene</button>'
          : "") +
        "</div>" +
        pair(
          field(
            k + "_URL",
            "HTTPS adresi",
            values[k + "_URL"] || "",
            "https://" +
              k.toLowerCase() +
              ".example.invalid" +
              (i === 2 ? "/v1" : ""),
          ),
          access
            ? field(
                k + "_TOKEN",
                "Erişim anahtarı",
                "",
                current.present[k]
                  ? "Tanımlı · korumak için boş bırak"
                  : "Bu oturum için",
                "password",
              )
            : "<p>Demoda anahtar alınmaz.</p>",
        ) +
        (access && current.present[k]
          ? '<label><input type="checkbox" id="unset' +
            k +
            '"> Bu oturumdan anahtarı kaldır</label>'
          : "") +
        "</div>"
      );
    })
    .join("");
  popup(
    "Ayarlar" + (access ? " · " + current.profile : " · Önizleme"),
    '<div id="prefs"><div class="tabs">' +
      list(
        sections,
        (t, i) => '<button data-section="' + i + '">' + t + "</button>",
      ) +
      "</div>" +
      (!access
        ? '<div class="warn">Örnek ayarları deneyebilirsin. Şirket bilgisi girme. Bu sayfa servislerle bağlantı kurmaz.</div>'
        : "") +
      (current.problem
        ? '<div class="warn">' + esc(current.problem) + "</div>"
        : "") +
      '<div id="part0"><h3>Model bağlantısı</h3>' +
      pair(
        '<label class="field">Çalıştırıcı<select id="driver"><option value="kimi">Kimi API</option><option value="opencode">OpenCode</option></select></label>',
        field(
          "KIMI_MODEL",
          "Kimi model kimliği",
          values.KIMI_MODEL,
          "Kurum içi model adı",
        ),
      ) +
      '<div id="provider">' +
      field(
        "OPENCODE_MODEL",
        "OpenCode sağlayıcı/model",
        values.OPENCODE_MODEL,
        "internal/kimi",
      ) +
      '<label><input type="checkbox" id="builtin" ' +
      (current.builtin ? "checked" : "") +
      "> Dahili Kimi sağlayıcı şablonunu kullan</label>" +
      para(
        current.opencode
          ? "OpenCode kurulu."
          : access
            ? "OpenCode komutu bulunamadı. Kurulumdan sonra uygulamayı yeniden başlat."
            : "Örnek sağlayıcı.",
      ) +
      "</div>" +
      (access
        ? '<p class="help">Adres ve model ayarları yerelde kaydedilir. Anahtarlar yalnızca sunucu kapanana kadar kullanılır. Adresi değiştirirken ilgili anahtarı yeniden gir.</p>'
        : "") +
      rows +
      '</div><div id="part1"><div class="spread"><h3>Repo envanteri</h3><button id="newRepo">＋ Repo ekle</button></div>' +
      para(
        "Yerel klonlarını tanımla. Hangi repoların kullanılacağını her görevde ayrıca seçebilirsin.",
      ) +
      '<div id="registered"></div></div>' +
      '<div id="part2">' +
      (access
        ? '<h3>Çalışma profili</h3><div class="row"><select aria-label="Profil" id="profile">' +
          list(
            current.profiles,
            (n) =>
              "<option " +
              (n === current.profile ? "selected" : "") +
              ">" +
              esc(n) +
              "</option>",
          ) +
          '</select><button id="switchProfile">Profile geç</button></div>' +
          field(
            "profileName",
            "Yeni profil adı · isteğe bağlı",
            "",
            "Örn. ekip-2",
          ) +
          para(
            "Yeni profil kendi görev listesini kullanır. Bağlantı adresleri ve anahtarlar oturum boyunca ortaktır.",
          )
        : "") +
      "<h3>Çalışma sınırları</h3>" +
      pair(
        field(
          "max_rounds",
          "En fazla kod turu · 1–5",
          c.max_rounds || 3,
          "",
          "number",
        ),
        field(
          "test_timeout",
          "Test süresi · 1–1800 saniye",
          c.test_timeout || 300,
          "",
          "number",
        ),
      ) +
      pair(
        field(
          "context_chars",
          "Kod bağlamı · 2000–200000 karakter",
          c.context_chars || 40000,
          "",
          "number",
        ),
        field(
          "acceptance_field",
          "Jira kabul kriteri alanı",
          c.acceptance_field || "",
          "customfield_12345",
        ),
      ) +
      '<div class="infobox">Analiz ilk metinden başlar. Kodlama, test, commit ve PR ayrı ayrı onaylanır. Otomatik merge kapalı.</div>' +
      (access
        ? '<div class="cell"><b>Sentetik pilot</b>' +
          para(
            "Yeni bir profil adı gir. Üç yerel örnek repo kurulur. Gerçek modelle DEMO-42 üzerinde çalışabilirsin. Bitbucket yayını kapalıdır.",
          ) +
          '<button id="pilot">Pilotu oluştur</button></div>'
        : "") +
      "</div></div>",
    '<small id="savedInfo" role="status"></small><button id="closePrefs">Vazgeç</button><button id="savePrefs" class="primary">' +
      (access ? "Kaydet ve uygula" : "Örneği uygula") +
      "</button>",
  );
  $("driver").value = c.driver || "kimi";
  $("driver").onchange = () =>
    ($("provider").hidden = $("driver").value !== "opencode");
  $("driver").onchange();
  function tabTo(i) {
    document.querySelectorAll("[data-section]").forEach((b, j) => {
      b.classList.toggle("active", i === j);
      $("part" + j).hidden = i !== j;
    });
    modal.scrollTop = 0;
  }
  document
    .querySelectorAll("[data-section]")
    .forEach((el, i) => (el.onclick = () => tabTo(i)));
  $("closePrefs").onclick = () => modal.close();
  $("newRepo").onclick = () => {
    addRepo();
    $("registered").lastElementChild.scrollIntoView({ block: "start" });
  };
  for (const [n, r] of entries(c.repos)) addRepo(n, r);
  tabTo(0);
  if (current.locked)
    notice(
      "Repo veya akış değişikliği için Akış sekmesinde yeni profil adı gir.",
    );
  document.querySelectorAll("[data-probe]").forEach(
    (b) =>
      (b.onclick = async () => {
        const service = b.dataset.probe;
        notice("Kayıtlı adres deneniyor…");
        try {
          await api("probe", { service });
          notice(service + " · Yanıt alındı.");
        } catch (e) {
          notice(e.message, true);
        }
      }),
  );
  function config() {
    let repos = Object.create(null);
    for (const repo of document.querySelectorAll("#registered details")) {
      let [n, r] = repo.read();
      if (repos[n]) throw Error("Repo adı tekrar ediyor.");
      repos[n] = r;
    }
    if (!Object.keys(repos).length) {
      if (c.repos) throw Error("En az bir repo bırak.");
      return null;
    }
    return {
      driver: getValue("driver"),
      synthetic: !!c.synthetic,
      repos,
      max_rounds: Number(getValue("max_rounds")),
      test_timeout: Number(getValue("test_timeout")),
      context_chars: Number(getValue("context_chars")),
      acceptance_field: getValue("acceptance_field") || null,
    };
  }
  async function save(pilot = false, switchOnly = false) {
    if (busy) return;
    busy = true;
    ++lastRequest;
    notice("Kontrol ediliyor…");
    try {
      const values = Object.fromEntries(
        [
          "JIRA_URL",
          "BITBUCKET_URL",
          "KIMI_URL",
          "KIMI_MODEL",
          "OPENCODE_MODEL",
        ].map((k) => [k, getValue(k)]),
      );
      const builtin = $("builtin").checked;
      if (!access) {
        let model = config();
        if (!model || model.max_rounds < 1 || model.max_rounds > 5)
          throw Error("Kod turu 1–5 aralığında olmalı.");
        previewConfig = { ...current, config: model, values, builtin };
        demoLimit = model.max_rounds;
        Object.assign(fakeRepos, model.repos);
        toast("Örnek ayarlar bu sayfada uygulandı.");
      } else {
        let tokens = {};
        for (const k of servicesList) {
          if ($("unset" + k)?.checked) tokens[k] = "";
          else if (getValue(k + "_TOKEN")) tokens[k] = getValue(k + "_TOKEN");
        }
        const result = switchOnly
          ? await api("switch", { profile: getValue("profile") })
          : await api("configure", {
              revision: current.revision,
              name: getValue("profileName"),
              driver: getValue("driver"),
              values,
              tokens,
              builtin,
              pilot,
              config: pilot ? null : config(),
            });
        toast(
          result.problem ||
            (switchOnly
              ? "Profil açıldı."
              : result.ready
                ? "Ayarlar uygulandı."
                : "Bağlantılar kaydedildi. Bir repo ekleyebilirsin."),
        );
        online = true;
        selected = "";
        item = null;
        page = "action";
        lastRev = "";
      }
      modal.close();
      await sync(true);
    } catch (e) {
      notice(e.message, true);
    } finally {
      busy = false;
    }
  }
  $("savePrefs").onclick = () => save();
  if (access) {
    $("pilot").onclick = () => save(true);
    $("switchProfile").onclick = () => save(false, true);
  }
}
$("settings").onclick = openSettings;
modal.addEventListener("close", () => {
  if ($("prefs")) modal.replaceChildren();
});
