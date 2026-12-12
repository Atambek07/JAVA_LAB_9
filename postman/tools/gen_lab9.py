"""Postman-коллекция ЛР 9 (Docker, профили, AppProperties, Actuator, метрики, журнал, остановка) по заданиям 1–8 и доп.

Адреса (окружение «Library Lab9»):
  baseUrl    — приложение в профиле dev, запущенное из IDEA/Maven (Actuator на основном порту);
  dockerUrl  — контейнер из docker compose (профиль prod, Actuator на внутреннем порту 9091);
  promUrl, grafanaUrl — Prometheus и Grafana из compose (доп. задание).
Запуск: python3 postman/tools/gen_lab9.py postman/lab9 [--env]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pmlib import codes, collection, container_env, dotenv, env_file, folder, has, png, req, save, write

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
(out / "cover.png").write_bytes(png(400, 300, (40, 90, 160)))

if "--env" in sys.argv:
    e = dotenv(Path(__file__).parents[2] / ".env")
    c = container_env("library-lab9-app-1")  # админ контейнера; локальный dev смотрит в ту же БД (DB_PORT из .env)
    env_file(out.parent, "Library Lab9", "http://localhost:8099", c["ADMIN_USERNAME"], c["ADMIN_PASSWORD"],
             dockerUrl=f"http://localhost:{e.get('APP_PORT', '8080')}",
             promUrl=f"http://localhost:{e.get('PROMETHEUS_PORT', '9090')}",
             grafanaUrl=f"http://localhost:{e.get('GRAFANA_PORT', '3000')}")

PASS = "Lab9pass123"
D = "{{dockerUrl}}"


def isbn_pre(var, prefix):
    return [f"pm.collectionVariables.set('{var}', '{prefix}' + pm.collectionVariables.get('runId') + String(Math.floor(Math.random()*10000)).padStart(4,'0'));"]


def metric(var):
    """Значение счётчика из /actuator/metrics/{name}; 404 — метрики с таким тегом ещё нет, считаем 0."""
    return [codes(200, 404),
            f"pm.collectionVariables.set('{var}', pm.response.code === 200 ? pm.response.json().measurements.find(m => m.statistic === 'COUNT').value : 0);"]


def grew(var, by=1):
    return [codes(200),
            f"const now = pm.response.json().measurements.find(m => ['COUNT','VALUE'].includes(m.statistic)).value;",
            f"const before = Number(pm.collectionVariables.get('{var}'));",
            f"pm.test(`было ${{before}}, стало ${{now}}: +{by}`, () => pm.expect(now - before).to.eql({by}));"]


problem = "pm.test('ProblemDetail', () => pm.expect(pm.response.headers.get('Content-Type')).to.include('problem+json'));"

col = collection(
    "Library — ЛР 9 (задания 1–8 + доп.)",
    "Запросы по заданиям ЛР 9. Нужны два экземпляра: контейнер (docker compose up -d, адрес {{dockerUrl}}, профиль prod) и приложение из IDEA/Maven "
    "в профиле dev на {{baseUrl}} (SPRING_PROFILES_ACTIVE=dev, server.port=8099; оба смотрят в одну БД контейнера). В prod Actuator слушает порт 9091, "
    "который на хост не публикуется (так решено в ЛР 9), поэтому HTTP-проверки Actuator и метрик идут к dev-экземпляру. Задания 1, 2 и 8 в основном "
    "вне HTTP: что запускать в терминале, написано в описании папки. Bearer {{adminToken}} задан на уровне коллекции.",
    ["dockerToken", "readerToken", "readerCard", "libToken", "loanIsbn", "detailsIsbn", "issuedBefore", "rejectedBefore", "timerBefore"],
    items=[
        folder("0. Подготовка", "Токены ADMIN (dev и контейнер), библиотекарь, читатель, книга с одним экземпляром.",
            req("00 Вход админа (dev)", "POST", "/api/auth/login", "Токен ADMIN dev-экземпляра.", anon=True,
                body={"username": "{{adminUsername}}", "password": "{{adminPassword}}"},
                tests=[codes(200), save("adminToken", "pm.response.json().accessToken")]),
            req("01 Вход админа (контейнер)", "POST", D + "/api/auth/login", "Тот же админ, но токен выписан контейнером.", anon=True,
                body={"username": "{{adminUsername}}", "password": "{{adminPassword}}"},
                tests=[codes(200), save("dockerToken", "pm.response.json().accessToken")]),
            req("02 Библиотекарь", "POST", "/api/admin/librarians", "Нужен для проверки «метрики — только ADMIN».",
                body={"username": "lib9_{{runId}}", "password": PASS}, tests=[codes(201)]),
            req("03 Вход библиотекаря", "POST", "/api/auth/login", "Токен LIBRARIAN.", anon=True,
                body={"username": "lib9_{{runId}}", "password": PASS}, tests=[codes(200), save("libToken", "pm.response.json().accessToken")]),
            req("04 Регистрация читателя", "POST", "/api/auth/register", "Читатель категории STUDENT — по ней тег метрики выдач.", anon=True,
                body={"username": "lab9_{{runId}}", "password": PASS, "fullName": "Читатель ЛР9", "category": "STUDENT"},
                tests=[codes(201), save("readerCard", "pm.response.json().cardNumber")]),
            req("05 Книга с одним экземпляром", "POST", "/api/books", "Для метрик выдачи и отказа no_copies.", pre=isbn_pre("loanIsbn", "9789"),
                body={"isbn": "{{loanIsbn}}", "title": "Метрики ЛР9 {{runId}}", "authors": ["Автор ЛР9"], "year": 2024, "copies": 1},
                tests=[codes(201)]),
        ),
        folder("Задание 1. Образ Docker",
               "Dockerfile: сборка на eclipse-temurin:21-jdk (./mvnw package -DskipTests), итоговый образ на JRE 21; слои Spring Boot "
               "(java -Djarmode=tools -jar app.jar extract --layers --launcher), зависимости копируются раньше кода; пользователь не root. "
               "Проверка в терминале: docker images (размер ≤ 300 МБ); docker compose exec app id (uid не 0); "
               "time docker compose build app — первая и повторная сборка после правки одного класса.",
            req("1.1 Приложение из образа отвечает", "GET", D + "/api/books?size=1",
                "Контейнер, собранный из Dockerfile, обслуживает API на {{dockerUrl}}.", token="dockerToken",
                tests=[codes(200), "pm.test('страница книг', () => pm.expect(pm.response.json()).to.include.keys('content', 'totalElements'));"]),
        ),
        folder("Задание 2. Запуск через Docker Compose",
               "compose.yaml: db (healthcheck pg_isready) → app (depends_on: condition: service_healthy, env_file .env, именованный том для storage). "
               "docker compose ps — у db и app статус healthy. Данные переживают перезапуск: docker compose restart, затем 2.2 снова находит книгу. "
               ".env.example перечисляет все переменные с описанием, .env не в git.",
            req("2.1 Книга в БД контейнера", "POST", D + "/api/books", "Создаём книгу через контейнер. 409 тоже нормально: dev-экземпляр работает с той же БД.",
                token="dockerToken",
                body={"isbn": "{{loanIsbn}}", "title": "Метрики ЛР9 {{runId}}", "authors": ["Автор ЛР9"], "year": 2024, "copies": 1},
                tests=[codes(201, 409)]),
            req("2.2 Книга читается из контейнера", "GET", D + "/api/books/{{loanIsbn}}", "После docker compose restart запрос даёт тот же ответ.",
                token="dockerToken", tests=[codes(200), "pm.test('та же книга', () => pm.expect(pm.response.json().isbn).to.eql(pm.collectionVariables.get('loanIsbn')));"]),
            req("2.3 Обложка в именованном томе", "PUT", D + "/api/books/{{loanIsbn}}/cover",
                "Файл ложится в каталог хранения контейнера — это именованный том, он переживает пересоздание контейнера.",
                token="dockerToken", file="cover.png", tests=[codes(204)]),
            req("2.4 Обложка читается", "GET", D + "/api/books/{{loanIsbn}}/cover", "Файл отдаётся из тома.", token="dockerToken",
                tests=[codes(200), "pm.test('image/png', () => pm.expect(pm.response.headers.get('Content-Type')).to.include('image/png'));"]),
        ),
        folder("Задание 3. Профили",
               "application-dev.properties: SQL в журнал, DEBUG для kg.course.library, Swagger включён. application-prod.properties: без SQL, INFO, "
               "springdoc.api-docs.enabled=false, springdoc.swagger-ui.enabled=false, журнал JSON (ECS). Профиль — SPRING_PROFILES_ACTIVE, в контейнере prod.",
            req("3.1 dev: описание API открыто", "GET", "/v3/api-docs", "springdoc включён в dev.", anon=True,
                tests=[codes(200), "pm.test('это OpenAPI', () => pm.expect(pm.response.json()).to.have.property('openapi'));"]),
            req("3.2 dev: Swagger UI открыт", "GET", "/swagger-ui/index.html", "Страница Swagger UI.", anon=True, tests=[codes(200), *has("swagger")]),
            req("3.3 prod: описание API выключено → 404", "GET", D + "/v3/api-docs", "springdoc.api-docs.enabled=false в профиле prod.", anon=True,
                tests=[codes(404)]),
            req("3.4 prod: Swagger UI выключен → 404", "GET", D + "/swagger-ui/index.html", "springdoc.swagger-ui.enabled=false.", anon=True, tests=[codes(404)]),
            req("3.5 prod: Actuator не на основном порту → 404", "GET", D + "/actuator/health",
                "management.server.port=9091 в prod: на порту приложения Actuator нет. Healthcheck compose и Prometheus ходят на app:9091 внутри сети.",
                anon=True, tests=[codes(404)]),
        ),
        folder("Задание 4. Типизированная конфигурация",
               "AppProperties (record, @ConfigurationProperties(prefix=\"app\"), @Validated): секрет JWT (@NotBlank, ≥ 32 символов), TTL токенов, "
               "адрес Open Library, каталог хранения, расписания. Компоненты получают их вместо @Value. Проверка отказа старта: запусти приложение без "
               "JWT_SECRET — в консоли сообщение о привязке с именем параметра app.jwt.secret, приложение не поднимается.",
            req("4.1 TTL токена из AppProperties", "POST", "/api/auth/login",
                "expiresIn = TTL access-токена из AppProperties в секундах (15 мин → 900).", anon=True,
                body={"username": "{{adminUsername}}", "password": "{{adminPassword}}"},
                tests=[codes(200), "pm.test('expiresIn 900 с', () => pm.expect(pm.response.json().expiresIn).to.eql(900));"]),
            req("4.2 Адрес Open Library из AppProperties", "GET", "/api/books/9780134685991/details",
                "RestClient собран с адресом и тайм-аутами из AppProperties: сведения приходят (200) или книги нет в каталоге (404).",
                tests=[codes(200, 404)]),
        ),
        folder("Задание 5. Мониторинг (Actuator)",
               "Открыты только health, info, metrics (в prod ещё prometheus). health — всем без деталей, детали и остальное — ADMIN. "
               "Пробы liveness/readiness; OpenLibraryHealthIndicator (UP/DOWN + responseTimeMs) не входит в readiness. info — версия и время сборки (build-info).",
            req("5.1 health без токена: только статус", "GET", "/actuator/health", "Аноним видит status, но не components.", anon=True,
                tests=[codes(200), "pm.test('UP без деталей', () => { const j = pm.response.json(); pm.expect(j.status).to.eql('UP'); pm.expect(j).to.not.have.property('components'); });"]),
            req("5.2 health с токеном ADMIN: все составляющие", "GET", "/actuator/health",
                "db, diskSpace, livenessState, readinessState и openLibrary с временем ответа.",
                tests=[codes(200), "const c = pm.response.json().components;",
                       "pm.test('есть db и openLibrary', () => pm.expect(c).to.include.keys('db', 'openLibrary'));",
                       "pm.test('openLibrary: статус и время ответа', () => { pm.expect(['UP','DOWN']).to.include(c.openLibrary.status); pm.expect(c.openLibrary.details).to.have.property('responseTimeMs'); });"]),
            req("5.3 liveness", "GET", "/actuator/health/liveness", "Проба работоспособности.", anon=True,
                tests=[codes(200), "pm.test('UP', () => pm.expect(pm.response.json().status).to.eql('UP'));"]),
            req("5.4 readiness: без Open Library", "GET", "/actuator/health/readiness",
                "Группа readiness = readinessState + db: недоступность Open Library не снимает приложение с балансировки.",
                tests=[codes(200), "const c = pm.response.json().components;",
                       "pm.test('db и readinessState', () => pm.expect(c).to.include.keys('db', 'readinessState'));",
                       "pm.test('openLibrary не входит', () => pm.expect(c).to.not.have.property('openLibrary'));"]),
            req("5.5 info: версия и время сборки", "GET", "/actuator/info", "build-info из spring-boot-maven-plugin.",
                tests=[codes(200), "pm.test('build.version и build.time', () => pm.expect(pm.response.json().build).to.include.keys('version', 'time'));"]),
            req("5.6 info без токена → 401", "GET", "/actuator/info", "Детали — только ADMIN; ответ ProblemDetail, без редиректа на /login.", anon=True,
                tests=[codes(401), problem]),
            req("5.7 metrics библиотекарем → 403", "GET", "/actuator/metrics", "LIBRARIAN не ADMIN.", token="libToken", tests=[codes(403), problem]),
            req("5.8 Закрытая конечная точка env → 404", "GET", "/actuator/env",
                "management.endpoints.web.exposure.include=health,info,metrics: env не открыт по HTTP даже админу.", tests=[codes(404)]),
        ),
        folder("Задание 6. Метрики",
               "LoanMetrics через MeterRegistry: library.loans.issued (Counter, тег category), library.loans.rejected (Counter, тег reason: overdue, limit, "
               "no_copies), library.loans.active (Gauge), library.openlibrary.requests (Timer в OpenLibraryClient, тег outcome).",
            req("6.1 issued{category=STUDENT} до выдачи", "GET", "/actuator/metrics/library.loans.issued?tag=category:STUDENT", "Запоминаем счётчик.",
                tests=metric("issuedBefore")),
            req("6.2 Выдача книги читателю STUDENT", "POST", "/api/loans", "Успешная выдача увеличивает issued.",
                body={"cardNumber": "{{readerCard}}", "isbn": "{{loanIsbn}}"}, tests=[codes(201)]),
            req("6.3 issued{category=STUDENT}: +1", "GET", "/actuator/metrics/library.loans.issued?tag=category:STUDENT", "Счётчик вырос на 1.",
                tests=grew("issuedBefore")),
            req("6.4 rejected{reason=no_copies} до отказа", "GET", "/actuator/metrics/library.loans.rejected?tag=reason:no_copies", "Запоминаем.",
                tests=metric("rejectedBefore")),
            req("6.5 Повторная выдача → 409", "POST", "/api/loans", "Экземпляров нет: отказ, бизнес-правило из ЛР 2.",
                body={"cardNumber": "{{readerCard}}", "isbn": "{{loanIsbn}}"}, tests=[codes(409)]),
            req("6.6 rejected{reason=no_copies}: +1", "GET", "/actuator/metrics/library.loans.rejected?tag=reason:no_copies", "Отказ посчитан с причиной.",
                tests=grew("rejectedBefore")),
            req("6.7 active (Gauge)", "GET", "/actuator/metrics/library.loans.active", "Текущее число активных выдач (≥ 1: только что выдали).",
                tests=[codes(200), "pm.test('VALUE ≥ 1', () => pm.expect(pm.response.json().measurements[0].value).to.be.at.least(1));"]),
            req("6.8 Timer Open Library до запроса", "GET", "/actuator/metrics/library.openlibrary.requests", "Сколько раз уже обращались к Open Library.",
                tests=metric("timerBefore")),
            req("6.9 Сведения о новой книге (запрос в Open Library)", "GET", "/api/books/{{loanIsbn}}/details",
                "ISBN выдуман, его нет в кэше: приложение идёт в Open Library и получает 404 (outcome=not_found). Время замеряет Timer.",
                tests=[codes(404, 502, 504)]),
            req("6.10 Timer: COUNT +1", "GET", "/actuator/metrics/library.openlibrary.requests", "COUNT, TOTAL_TIME и MAX; тег outcome.",
                tests=[*grew("timerBefore"), "pm.test('тег outcome', () => pm.expect(pm.response.json().availableTags.map(t => t.tag)).to.include('outcome'));"]),
        ),
        folder("Задание 7. Журналирование",
               "RequestIdFilter (OncePerRequestFilter): X-Request-Id клиента (если безопасный) или новый UUID → MDC requestId, заголовок ответа, "
               "свойство requestId во всех ProblemDetail. Каждый запрос — одна строка журнала: метод, путь, код, длительность, requestId, пользователь. "
               "Пароли, токены и Authorization не пишутся. prod — JSON ECS: docker compose logs app --tail 5.",
            req("7.1 Без заголовка — новый UUID", "GET", "/api/books?size=1", "Фильтр сам выдаёт идентификатор.",
                tests=[codes(200), "pm.test('X-Request-Id — UUID', () => pm.expect(pm.response.headers.get('X-Request-Id')).to.match(/^[0-9a-f-]{36}$/));"]),
            req("7.2 Свой X-Request-Id возвращается и есть в ProblemDetail", "GET", "/api/books/9780000000002",
                "Ошибка 404: requestId в теле совпадает с заголовком. По нему строку легко найти в журнале.",
                headers=[("X-Request-Id", "lab9-{{runId}}")],
                tests=[codes(404), problem,
                       "pm.test('заголовок вернулся', () => pm.expect(pm.response.headers.get('X-Request-Id')).to.eql('lab9-' + pm.collectionVariables.get('runId')));",
                       "pm.test('requestId в теле', () => pm.expect(pm.response.json().requestId).to.eql('lab9-' + pm.collectionVariables.get('runId')));"]),
            req("7.3 Небезопасный идентификатор заменяется", "GET", "/api/books?size=1",
                "Пробелы и длина > 64 — заменяется на UUID (защита журнала от подделки строк).",
                headers=[("X-Request-Id", "bad id " + "x" * 70)],
                tests=[codes(200), "pm.test('заменён на UUID', () => pm.expect(pm.response.headers.get('X-Request-Id')).to.match(/^[0-9a-f-]{36}$/));"]),
            req("7.4 requestId и в отказе Spring Security (401)", "GET", "/api/readers", "Фильтр стоит раньше цепочки безопасности.",
                anon=True, headers=[("X-Request-Id", "lab9-401-{{runId}}")],
                tests=[codes(401), problem, "pm.test('requestId в 401', () => pm.expect(pm.response.json().requestId).to.eql('lab9-401-' + pm.collectionVariables.get('runId')));"]),
            req("7.5 То же в контейнере (prod)", "GET", D + "/api/books/9780000000002", "В prod журнал JSON: найди в docker compose logs app строку с этим requestId.",
                token="dockerToken", headers=[("X-Request-Id", "lab9-docker-{{runId}}")],
                tests=[codes(404), "pm.test('заголовок вернулся', () => pm.expect(pm.response.headers.get('X-Request-Id')).to.eql('lab9-docker-' + pm.collectionVariables.get('runId')));"]),
        ),
        folder("Задание 8. Корректная остановка",
               "server.shutdown=graceful, spring.lifecycle.timeout-per-shutdown-phase=20s. Ручная проверка: запусти 8.1 (пакет из 10 ISBN, несколько секунд) "
               "и сразу в терминале docker compose stop app — запрос завершается 200, в журнале «Commencing graceful shutdown … Graceful shutdown complete». "
               "Затем docker compose start app.",
            req("8.1 Долгий пакетный запрос к контейнеру", "POST", D + "/api/books/details/batch", "10 ISBN параллельно (ЛР 7, задание 2).",
                token="dockerToken",
                body={"isbns": ["9780134685991", "9785446109149", "9785446109606", "9785170906302", "9785446111012",
                                "9781617294545", "9780596009205", "9780132350884", "9780201633610", "9781111111110"]},
                tests=[codes(200), "pm.test('10 результатов', () => pm.expect(pm.response.json()).to.have.length(10));"]),
        ),
        folder("Дополнительное задание. Prometheus и Grafana",
               "micrometer-registry-prometheus, /actuator/prometheus на порту управления; Prometheus (monitoring/prometheus.yml) опрашивает app:9091 каждые 15 с; "
               "Grafana с готовой панелью (monitoring/grafana): RPS, p95, доля 5xx, выдачи по категориям. Открой {{grafanaUrl}} в браузере (логин admin, пароль GRAFANA_ADMIN_PASSWORD из .env).",
            req("Д.1 Prometheus: цель library в состоянии up", "GET", "{{promUrl}}/api/v1/targets", "Prometheus видит приложение и успешно его опрашивает.",
                anon=True, tests=[codes(200), "const t = pm.response.json().data.activeTargets.find(x => x.labels.job === 'library');",
                                  "pm.test('цель library есть', () => pm.expect(t).to.be.an('object'));",
                                  "pm.test('health up', () => pm.expect(t.health).to.eql('up'));",
                                  "pm.test('интервал 15s', () => pm.expect(t.discoveredLabels.__scrape_interval__).to.eql('15s'));"]),
            req("Д.2 Prometheus: метрика выдач по категориям", "GET", "{{promUrl}}/api/v1/query?query=library_loans_issued_total",
                "Те же счётчики, что в задании 6, только из контейнера: сырые данные для панели «выдачи по категориям».",
                anon=True, tests=[codes(200), "pm.test('success', () => pm.expect(pm.response.json().status).to.eql('success'));"]),
            req("Д.3 Prometheus: p95 времени ответа", "GET",
                "{{promUrl}}/api/v1/query?query=histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket[5m])))",
                "Запрос панели «95-й процентиль»: работает, потому что включены гистограммы http.server.requests.",
                anon=True, tests=[codes(200), "pm.test('success', () => pm.expect(pm.response.json().status).to.eql('success'));"]),
            req("Д.4 Grafana жива", "GET", "{{grafanaUrl}}/api/health", "Grafana поднята и видит свою БД.", anon=True,
                tests=[codes(200), "pm.test('database ok', () => pm.expect(pm.response.json().database).to.eql('ok'));"]),
        ),
    ])

write(out, "Library-Lab9.postman_collection.json", col)
