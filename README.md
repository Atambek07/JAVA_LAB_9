# ЛР 9 — Контейнеризация и эксплуатация: Docker, Compose, профили, Actuator, метрики, логи

**Курс Java** · Кыргызский государственный технический университет им. И. Раззакова

![Java 21](https://img.shields.io/badge/Java-21-orange?logo=openjdk)
![Spring Boot 4.1.2](https://img.shields.io/badge/Spring%20Boot-4.1.2-6DB33F?logo=springboot)
![Spring Security 7.1.2](https://img.shields.io/badge/Spring%20Security-7.1.2-6DB33F?logo=springsecurity)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql)
![Docker Compose](https://img.shields.io/badge/Docker%20Compose-ready-2496ED?logo=docker)
![Prometheus](https://img.shields.io/badge/Prometheus-v3.5-E6522C?logo=prometheus)
![Grafana](https://img.shields.io/badge/Grafana-12.1-F46800?logo=grafana)
![Tests 335](https://img.shields.io/badge/tests-335%20passed-brightgreen)
![Coverage 86.7%](https://img.shields.io/badge/coverage-86.7%25-brightgreen)

## Содержание

1. [О проекте](#о-проекте)
2. [Что нового в ЛР 9](#что-нового-в-лр-9)
3. [Все возможности системы](#все-возможности-системы)
4. [Технологии и версии](#технологии-и-версии)
5. [Архитектура](#архитектура)
6. [Структура проекта](#структура-проекта)
7. [База данных и файлы](#база-данных-и-файлы)
8. [Требования к окружению](#требования-к-окружению)
9. [Запуск с нуля — пошагово](#запуск-с-нуля--пошагово)
10. [Переменные окружения и конфигурация](#переменные-окружения-и-конфигурация)
11. [Адреса](#адреса)
12. [Роли и права доступа](#роли-и-права-доступа)
13. [API](#api)
14. [Формат ошибок](#формат-ошибок)
15. [Тесты](#тесты)
16. [Сценарий проверки лабы](#сценарий-проверки-лабы)
17. [Решение проблем](#решение-проблем)
18. [Документация](#документация)
19. [История лаб](#история-лаб)
20. [Автор](#автор)

---

## О проекте

**«Библиотека»** — система учёта каталога книг, читателей и выдач: выдача и возврат с проверкой
бизнес-правил (лимит по категории читателя, просрочки, свободные экземпляры), поиск, отчёты, обложки,
сведения из Open Library, учётные записи с ролями. Работа — через **REST API** с JWT и через
**веб-интерфейс** (Thymeleaf + HTMX, обновления по WebSocket). С ЛР 9 вся система запускается одной
командой `docker compose up --build` вместе с PostgreSQL, Prometheus и Grafana.

**Цель ЛР 9** (из методички): научиться собирать образ Docker для Java-приложения; освоить запуск
многокомпонентного приложения с помощью Docker Compose; научиться разделять конфигурацию по профилям и
передавать секреты через переменные окружения; освоить средства мониторинга Spring Boot Actuator и
Micrometer; научиться настраивать журналирование для эксплуатации.

**Место в цепочке:** основано на ЛР 8 ([`JAVA_LAB_8`](https://github.com/Atambek07/JAVA_LAB_8)),
следующая — ЛР 10 (итоговый проект: бронирование, штрафы, журнал действий, демонстрация).

## Что нового в ЛР 9

| Задание | Что сделано | Где в коде | Как проверить |
|---|---|---|---|
| 1. Образ Docker | Maven Wrapper; многоэтапный образ: сборка `./mvnw package` на `eclipse-temurin:21-jdk`, итог на `21-jre-alpine`; слои Spring Boot (зависимости раньше кода); пользователь `spring` (uid 10001); `.dockerignore`. Образ **289 МБ**; сборка 211 с, после правки одного класса **12,6 с** | `Dockerfile`, `.dockerignore`, `mvnw`, `.mvn/` | `docker compose build app`, `docker images library-app`, `docker run --rm --entrypoint id library-app` |
| 2. Compose | сервис `app` из Dockerfile, `depends_on: db: service_healthy`, healthcheck `pg_isready`, env из `.env`, том `library-storage` для обложек и отчётов; `.env.example` | `compose.yaml`, `.env.example` | `docker compose up --build`; данные остаются после `down`/`up` |
| 3. Профили | dev (SQL, DEBUG, Swagger), prod (без SQL, INFO, без Swagger и `/v3/api-docs`), выбор `SPRING_PROFILES_ACTIVE`, в контейнере prod | `application-dev.properties`, `application-prod.properties` | `ProfilesIntegrationTest` |
| 4. AppProperties | `@ConfigurationProperties(prefix="app") @Validated` record со всеми параметрами ЛР 6–8 и ограничениями; `@Value` больше нет; без `JWT_SECRET` — «задайте переменную окружения JWT_SECRET» | `config/AppProperties.java` | `AppPropertiesTest`; `docker compose run --rm --no-deps -e JWT_SECRET= app` |
| 5. Actuator | health/info/metrics; liveness/readiness (readiness = приложение + БД); `OpenLibraryHealthIndicator` (UP/DOWN + время ответа); health — всем без деталей, остальное — ADMIN; build-info; healthcheck `app` по readiness | `service/OpenLibraryHealthIndicator.java`, `config/SecurityConfig.java`, `compose.yaml` | `OperationsIntegrationTest`, `ManagementPortIntegrationTest`, `SecurityMatrixTest` |
| 6. Метрики | `library.loans.issued{category}`, `library.loans.rejected{reason}`, `library.loans.active`, `library.openlibrary.requests{outcome}` | `service/LoanMetrics.java`, `service/OpenLibraryClient.java`, `LibraryService.java` | `/actuator/metrics/{name}`, `LoanMetricsTest` |
| 7. Журналирование | `X-Request-Id` (или UUID) → MDC, заголовок ответа, `requestId` в каждом ProblemDetail; одна строка на запрос (метод, путь, код, мс, requestId, пользователь); prod — JSON ECS; пароли, токены, `Authorization` не пишутся | `web/RequestIdFilter.java`, `web/ApiExceptionHandler.java` | `OperationsIntegrationTest` (6 тестов), `docker compose logs app` |
| 8. Остановка | `server.shutdown=graceful`, 20 с; `stop_grace_period: 30s` | `application.properties`, `compose.yaml` | долгий batch-запрос + `docker compose stop app` → `HTTP 200` |
| **Доп. задание** | `micrometer-registry-prometheus`; Prometheus (раз в 15 с) и Grafana с панелью: RPS, p95, доля 5xx, выдачи по категориям | `monitoring/`, `compose.yaml` | `http://localhost:9090/targets`, Grafana → «Библиотека — ЛР 9» |

Решения пользователя: образ на `21-jre-alpine` (Ubuntu-вариант `21-jre` сам весит 320 МБ — предел 300 МБ
недостижим); `/actuator/**` — в API-цепочке JWT «как в методичке»; в prod Actuator на отдельном порту
управления 9091, который не публикуется на хост (Prometheus опрашивает его без токена). Контракты REST
API ЛР 3–8 не менялись; добавились заголовок `X-Request-Id` и свойство `requestId` в ошибках.

## Все возможности системы

**ЛР 1–2 — основы Java, коллекции, файлы:** доменные классы (книга, журнал, читатель,
выдача), `Isbn` с проверкой формата (ISBN-10/13, дефисы и пробелы убираются), категории
читателей с лимитами и сроками, импорт каталога из CSV, отчёты (`Library`, `LibraryReports`,
`BookCsvImporter`, `ReportWriter`).

**ЛР 3 — REST API:** CRUD книг, регистрация читателей, выдача и возврат книг, DTO и
валидация, ошибки в формате ProblemDetail (RFC 9457), Swagger UI.

**ЛР 4 — PostgreSQL и JPA:** схема и начальные данные через Flyway, сущности JPA, Spring
Data репозитории, отчёты через `JdbcClient`, транзакции, пакетная выдача с полным откатом.

**ЛР 5 — поиск, пагинация, тесты:** пагинация и сортировка (`PageResponse`), динамический
поиск книг и выдач (`Specification`), оптимистическая блокировка (`@Version`), тесты
Mockito / `@WebMvcTest` / `@DataJpaTest` / Testcontainers, JaCoCo ≥ 60 %; доп. фича — персоны с ИНН.

**ЛР 6 — безопасность:** учётные записи и роли, BCrypt, JWT, refresh-токены, правила
доступа по URL и методам, читатель видит только свои данные, 401/403 в ProblemDetail.

**ЛР 7 — интеграция и многопоточность:** сведения о книгах из Open Library с тайм-аутами,
кэшем и повторными попытками; параллельный пакетный запрос на виртуальных потоках; счётчик
просмотров без гонок; пессимистическая блокировка выдачи; обложки PNG/JPEG с миниатюрами в
фоне; импорт каталога из CSV; ежедневный отчёт о просрочках и его безопасное скачивание.

**ЛР 8 — веб-интерфейс:** страницы каталога, карточки, форм книги, выдач, «Мои книги» и
отчётов; вход через форму; поиск и операции без перезагрузки (HTMX); обновление таблицы
выдач и напоминания читателям в реальном времени (WebSocket/STOMP).

**ЛР 9 — эксплуатация:** образ Docker и запуск всей системы через Compose (PostgreSQL, приложение,
Prometheus, Grafana) с healthcheck и томами; профили dev/prod; типизированная проверяемая конфигурация
`AppProperties`; Actuator (health с пробами, info, metrics); бизнес-метрики выдач и Open Library;
идентификатор запроса во всех ответах и строках журнала, JSON-журнал в prod; корректная остановка;
панель мониторинга в Grafana.

## Технологии и версии


Версии — из `mvn dependency:list` собранного проекта.

| Компонент | Версия | Зачем |
|---|---|---|
| Java | 21 | язык, records, виртуальные потоки |
| Spring Boot (`spring-boot-starter-web`) | 4.1.2 | REST API, встроенный Tomcat 11.0.27, `RestClient` (Spring Framework 7.0.10) |
| `spring-boot-starter-validation` | 4.1.2 | Jakarta Bean Validation для DTO |
| `spring-boot-starter-data-jpa` | 4.1.2 | Spring Data JPA + Hibernate 7.4.13.Final |
| `spring-boot-starter-flyway` + `flyway-database-postgresql` | Flyway 11.10.1 | миграции схемы |
| `postgresql` (JDBC) | 42.7.14 | драйвер PostgreSQL 17 |
| `springdoc-openapi-starter-webmvc-ui` | 3.1.1 | OpenAPI и Swagger UI |
| `spring-boot-starter-security` | Spring Security 7.1.2 | фильтры безопасности, BCrypt, `@PreAuthorize` |
| `spring-boot-starter-oauth2-resource-server` | 7.1.2, Nimbus JOSE+JWT 10.9.1 | выпуск и проверка JWT |
| **`spring-boot-starter-cache`** (ЛР 7) | 4.1.2 | `@EnableCaching`, `@Cacheable` |
| **`com.github.ben-manes.caffeine:caffeine`** (ЛР 7) | 3.2.4 | кэш в памяти с TTL 10 мин |
| `spring-context` (в составе Boot) | 7.0.10 | `@Scheduled`, `@Async`, `@Retryable`, `@EnableResilientMethods` |
| `spring-boot-starter-webmvc-test` (test) | 4.1.2 | MockMvc, JUnit 6.0.3, AssertJ, Mockito, `MockRestServiceServer` |
| `spring-boot-starter-data-jpa-test` (test) | 4.1.2 | `@DataJpaTest` |
| `spring-boot-starter-security-test` (test) | 7.1.2 | `jwt()`, `@WithMockUser` |
| `spring-boot-testcontainers`, `testcontainers-postgresql`, `testcontainers-junit-jupiter` (test) | Testcontainers 2.0.5 | PostgreSQL 17 в контейнере для тестов |
| `jacoco-maven-plugin` | 0.8.12 | покрытие, порог 60 % |
| PostgreSQL (Docker) | 17 | база данных |
| Open Library API | — | внешний сервис `https://openlibrary.org/isbn/{isbn}.json` |
| `spring-boot-starter-thymeleaf` | Thymeleaf 3.1 | серверные HTML-шаблоны (ЛР 8) |
| `thymeleaf-extras-springsecurity6` | 3.1.5.RELEASE | `sec:authorize`, `sec:authentication` в шаблонах |
| `htmx.org` (WebJar) | 2.0.11 | частичное обновление страниц |
| `spring-boot-starter-websocket` | 4.1.2 | WebSocket + STOMP, простой брокер |
| `spring-security-messaging` | 7.1.2 | права на STOMP-сообщения (`@EnableWebSocketSecurity`) |
| `@stomp/stompjs` (WebJar `stomp__stompjs`) | 7.3.0 | STOMP-клиент в браузере |
| `webjars-locator-lite` | 1.1.5 | пути `/webjars/...` без номера версии |
| `spring-boot-starter-actuator` (ЛР 9) | 4.1.2 | health, info, metrics, probes |
| `micrometer-registry-prometheus` (ЛР 9) | Micrometer 1.17.2 | `/actuator/prometheus` |
| Hibernate Validator | 9.1.5.Final | ограничения `AppProperties` (`@DurationMin`, `@URL`) |
| Maven Wrapper → Maven (ЛР 9) | 3.3.4 → 3.9.11 | сборка без установленного Maven (`./mvnw`) |
| `eclipse-temurin:21-jdk` / `eclipse-temurin:21-jre-alpine` (ЛР 9) | 21 | этап сборки / итоговый образ |
| `prom/prometheus` (ЛР 9) | v3.5.0 | сбор метрик |
| `grafana/grafana` (ЛР 9) | 12.1.1 | панель мониторинга |
| Docker Compose | v2+ (проверено v5.6.1) | запуск всей системы |

## Архитектура

```mermaid
flowchart LR
    user[Браузер / curl] -->|:8080| RID
    subgraph app["контейнер app (prod, uid 10001)"]
        RID[RequestIdFilter<br/>X-Request-Id → MDC,<br/>строка журнала] --> SEC
        subgraph SEC[Spring Security]
            API["API-цепочка @Order(1)<br/>/api/**, /actuator/**: JWT"]
            WEB["веб-цепочка @Order(2)<br/>formLogin, сессия, CSRF"]
        end
        SEC --> CTRL[web: REST- и Page-контроллеры, @Valid]
        CTRL --> SVC[service: LibraryService, LoanMetrics,<br/>BookDetailsService, CoverService …]
        SVC --> REPO[repository: Spring Data JPA, JdbcClient]
        SVC --> OLC[OpenLibraryClient<br/>кэш, повторы, Timer]
        CTRL -.ошибки.-> EH[ApiExceptionHandler<br/>ProblemDetail + requestId]
        MGMT["Actuator :9091<br/>health, info, metrics, prometheus"]
    end
    REPO --> DB[(db: PostgreSQL 17<br/>том library-db-data)]
    SVC --> FS[(том library-storage<br/>covers/, reports/)]
    OLC --> OL[(openlibrary.org)]
    PROM[prometheus :9090] -->|15 с| MGMT
    GRAF[grafana :3000] --> PROM
    HC[healthcheck Compose] -->|readiness| MGMT
```

**Путь запроса:** `RequestIdFilter` (идентификатор, таймер) → Spring Security (API-цепочка с JWT для
`/api/**` и `/actuator/**`, веб-цепочка с формой входа и CSRF для страниц; фильтр `rememberUser()`
запоминает имя для журнала) → контроллер → валидация `@Valid` → сервис (`@PreAuthorize`, транзакция,
блокировка строки книги при выдаче, метрики после фиксации) → репозиторий → PostgreSQL / Open Library
через кэш и повторы / файлы → ответ; ошибка → `ApiExceptionHandler` → ProblemDetail с `requestId` (API)
или HTML-страница (веб) → строка журнала «метод путь код мс requestId user».

| Пакет | Назначение |
|---|---|
| `kg.course.library` | `LibraryApplication`, `LibraryService`, `PersonService`, исключения, классы ЛР 1–2 |
| `kg.course.library.config` | `AppProperties` (ЛР 9), `SecurityConfig`, `OpenApiConfig`, `LibraryConfig` (`Clock`), `OpenLibraryConfig`, `BackgroundConfig`, `WebSocketConfig`, `WebSocketSecurityConfig` |
| `kg.course.library.entity` | JPA-сущности: `Book`, `Author`, `Reader`, `Loan`, `Person`, `User`, `Role`, `RefreshToken` |
| `kg.course.library.repository` | Spring Data репозитории, `Specification`, `ReportRepository` (`JdbcClient`) |
| `kg.course.library.service` | JWT и вход (ЛР 6), Open Library, файлы, отчёты (ЛР 7), события и напоминания (ЛР 8), `LoanMetrics`, `OpenLibraryHealthIndicator` (ЛР 9) |
| `kg.course.library.web` | REST- и Page-контроллеры, DTO, `ApiExceptionHandler`, `RequestIdFilter` (ЛР 9) |

## Структура проекта

```
library/
├── Dockerfile                      # ЛР 9: многоэтапная сборка (21-jdk → 21-jre-alpine), слои, uid 10001
├── .dockerignore                   # ЛР 9: target, IDE, .env, .git, docs, storage
├── compose.yaml                    # ЛР 9: db + app + prometheus + grafana, healthcheck, тома, name: library-lab9
├── .env.example                    # ЛР 9: все переменные окружения с описанием (.env — не в git)
├── mvnw, mvnw.cmd, .mvn/wrapper/   # ЛР 9: Maven Wrapper (Maven 3.9.11)
├── pom.xml                         # зависимости, build-info, JaCoCo, тестовые env для surefire
├── monitoring/
│   ├── prometheus.yml              # опрос app:9091/actuator/prometheus каждые 15 с
│   └── grafana/
│       ├── provisioning/           # источник данных Prometheus и загрузка панелей
│       └── dashboards/library.json # панель «Библиотека — ЛР 9»
├── books.csv                       # каталог для импорта (ЛР 2, POST /api/books/import)
├── README.md
├── docs/lab3 … lab9/               # документация по лабам
└── src/
    ├── main/java/kg/course/library/
    │   ├── LibraryService.java     # книги, читатели, выдачи; блокировка строки; метрики выдач
    │   ├── config/                 # AppProperties, Security, OpenLibrary, Background, WebSocket …
    │   ├── entity/                 # JPA-сущности
    │   ├── repository/             # репозитории и спецификации
    │   ├── service/                # JWT, Open Library, файлы, отчёты, события, LoanMetrics, HealthIndicator
    │   └── web/                    # REST и страницы, DTO, ApiExceptionHandler, RequestIdFilter
    ├── main/resources/
    │   ├── application.properties       # общее: БД, JWT, Open Library, Actuator, graceful (секреты — из env)
    │   ├── application-dev.properties   # ЛР 9: SQL, DEBUG, Swagger
    │   ├── application-prod.properties  # ЛР 9: INFO, без Swagger, порт 9091, JSON-журнал, prometheus
    │   ├── db/migration/V1…V7           # миграции Flyway
    │   └── templates/, static/          # страницы ЛР 8
    └── test/java/kg/course/library/
        ├── config/                 # ЛР 9: AppPropertiesTest, ProfilesIntegrationTest, TestAppProperties
        ├── web/                    # OperationsIntegrationTest, ManagementPortIntegrationTest (ЛР 9), страницы, WebSocket
        ├── service/                # LoanMetricsTest, OpenLibraryHealthIndicatorTest (ЛР 9), Open Library, файлы
        ├── security/               # SecurityMatrixTest, AuthIntegrationTest, …
        ├── repository/, entity/    # @DataJpaTest, инварианты
        └── *.java                  # LastCopyRaceTest, BookFilesIntegrationTest, LibraryServiceTest, …
```

## База данных и файлы

```mermaid
erDiagram
    authors ||--o{ book_authors : ""
    books ||--o{ book_authors : ""
    books ||--o{ loans : ""
    readers ||--o{ loans : ""
    readers |o--o| users : "card_number"
    users ||--o{ refresh_tokens : ""
    authors { bigint id PK "identity"
              varchar name UK }
    books { varchar isbn PK "13 цифр"
            varchar title
            int year "CHECK >= 1450"
            int copies "CHECK >= 1"
            int version "@Version" }
    book_authors { varchar book_isbn PK,FK "ON DELETE CASCADE"
                   bigint author_id PK,FK }
    readers { varchar card_number PK "R-00000"
              varchar full_name
              varchar category "STUDENT|TEACHER|GUEST" }
    loans { bigint id PK
            varchar book_isbn FK
            varchar card_number FK
            date issued_on
            date due_on "CHECK >= issued_on"
            date returned_on "NULL = на руках" }
    users { bigint id PK
            varchar username UK "≤ 50"
            varchar password_hash "BCrypt"
            varchar role "READER|LIBRARIAN|ADMIN"
            varchar card_number UK,FK "только у READER"
            boolean enabled }
    refresh_tokens { bigint id PK
                     bigint user_id FK "ON DELETE CASCADE"
                     varchar token_hash UK "SHA-256 hex"
                     timestamptz expires_at }
    persons { bigint id PK
              varchar name
              int age
              bigint inn UK "14 цифр" }
```

Ограничение `users`: `CHECK ((role = 'READER') = (card_number IS NOT NULL))`. Последовательность
`reader_card_seq` выдаёт номера билетов. При выдаче строка `books` блокируется
(`SELECT … FOR NO KEY UPDATE`) до конца транзакции.

| Миграция | Лаба | Что делает |
|---|---|---|
| `V1__init.sql` | 4 | `authors`, `books`, `book_authors`, `readers`, `loans`, индексы выдач |
| `V2__seed.sql` | 4 | 4 книги, 5 авторов, читатели R-00001…R-00003 |
| `V3__add.sql` | 5 | доп. фича: таблица `users` с ИНН + 2 записи |
| `V4__book_version.sql` | 5 | `books.version` для оптимистической блокировки |
| `V5__rename_users_to_persons.sql` | 6 | `users` → `persons` |
| `V6__auth_users.sql` | 6 | учётные записи `users`, `reader_card_seq` |
| `V7__refresh_tokens.sql` | 6 | `refresh_tokens` |

В ЛР 7–9 миграций нет. Следующий свободный номер — **V8**.

**Файлы (ЛР 7)** — в каталоге `app.storage.dir` (по умолчанию `./storage`):

```
storage/
├── covers/<ISBN>.png | <ISBN>.jpg          исходная обложка
├── covers/<ISBN>-small.png | .jpg          миниатюра шириной 200 px
└── reports/overdue-ГГГГ-ММ-ДД.csv          cardNumber;fullName;title;dueOn;daysOverdue
```

**Тома Docker (ЛР 9)** — проект Compose `library-lab9`:

| Том | Где монтируется | Что хранит |
|---|---|---|
| `library-lab9_library-db-data` | `db:/var/lib/postgresql/data` | данные PostgreSQL |
| `library-lab9_library-storage` | `app:/app/storage` | обложки и отчёты |
| `library-lab9_prometheus-data` | `prometheus:/prometheus` | временные ряды метрик |
| `library-lab9_grafana-data` | `grafana:/var/lib/grafana` | состояние Grafana |

`docker compose down` тома сохраняет; `docker compose down -v` их **удаляет** (все данные).

## Требования к окружению

| Что | Проверка |
|---|---|
| Docker + Docker Compose v2 (для запуска — больше ничего не нужно) | `docker --version`, `docker compose version` |
| Docker без sudo | `docker ps` выполняется без ошибки прав |
| Для разработки и тестов: JDK 21 | `java -version` → `21…` |
| Maven — не нужен (в проекте `./mvnw`) | `./mvnw -v` → `Apache Maven 3.9.11` |
| `openssl` (сгенерировать секрет), `curl`, `jq` (примеры) | `openssl version`, `curl --version`, `jq --version` |

## Запуск с нуля — пошагово

**1. Клонировать**

```bash
git clone git@github.com:Atambek07/JAVA_LAB_9.git
cd JAVA_LAB_9
```

**2. Файл `.env`** (в git не попадает)

```bash
cp .env.example .env
sed -i "s|^JWT_SECRET=.*|JWT_SECRET=$(openssl rand -base64 48 | tr -d '\n')|" .env
# вручную вписать в .env: DB_PASSWORD, ADMIN_PASSWORD (≥ 8 символов, буквы и цифры), GRAFANA_ADMIN_PASSWORD
chmod 600 .env
```

**3. Собрать и запустить всё**

```bash
docker compose up --build -d
```

Ожидается (первая сборка ≈ 3–4 минуты, дальше — секунды):

```
 Container library-lab9-db-1 Healthy
 Container library-lab9-app-1 Started
 Container library-lab9-prometheus-1 Started
 Container library-lab9-grafana-1 Started
```

**4. Проверить, что всё поднялось**

```bash
docker compose ps                     # app и db — (healthy)
curl -s 'localhost:8080/api/books?size=1' | jq .totalElements          # 4
curl -s -o /dev/null -w '%{http_code}\n' localhost:8080/api/readers     # 401 (без токена)
curl -sI localhost:8080/api/books | grep X-Request-Id                   # X-Request-Id: <uuid>
docker compose exec -T app wget -qO- localhost:9091/actuator/health     # {"groups":["liveness","readiness"],"status":"UP"}
docker compose logs app | grep 'profile is active'                      # … "prod" (строка JSON)
```

**5. Разработка без Docker для приложения** (профиль dev, Swagger, Actuator на 8080)

```bash
docker compose up -d db                       # только PostgreSQL на 127.0.0.1:${DB_PORT}
export JAVA_HOME=/path/to/jdk-21
./mvnw spring-boot:run                        # .env подхватывается (spring.config.import)
```

В IntelliJ IDEA: открыть `library/`, Run → `LibraryApplication`; переменные берутся из `.env`
(или Run Configuration → Environment variables).

**6. Тесты**

```bash
./mvnw clean verify     # 335 тестов, JaCoCo; нужен запущенный Docker (Testcontainers)
```

**7. Остановка**

```bash
docker compose stop     # корректная остановка (graceful, до 20 с на текущие запросы)
docker compose down     # удалить контейнеры, тома остаются
```

## Переменные окружения и конфигурация

| Переменная / параметр | Обязательна | Умолчание | Смысл |
|---|:-:|---|---|
| `DB_PASSWORD` → `spring.datasource.password` | **да** | — | пароль PostgreSQL (задаётся при первом создании тома) |
| `DB_PORT` | нет | `6767` | хост-порт БД (только 127.0.0.1) для запуска вне Docker |
| `POSTGRES_DB`, `POSTGRES_USER` | нет | `library` | имя БД и пользователь |
| `JWT_SECRET` → `app.jwt.secret` | **да** | — | ключ HMAC SHA-256, ≥ 32 символов |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` → `app.admin.*` | **да** | — | администратор, создаётся при старте |
| `APP_PORT` | нет | `8080` | хост-порт приложения |
| `SPRING_PROFILES_ACTIVE` | нет | `dev` (локально), `prod` (контейнер) | профиль; задаётся настоящей переменной окружения, не через `.env` |
| `APP_STORAGE_DIR` → `app.storage.dir` | нет | `./storage`, в контейнере `/app/storage` | обложки и отчёты |
| `APP_OVERDUE_CRON` → `app.reports.overdue-cron` | нет | `0 0 8 * * *` | отчёт о просрочках (cron Spring) |
| `APP_DUE_SOON_CRON` → `app.notifications.due-soon-cron` | нет | `0 0 9 * * *` | напоминания читателям |
| `APP_OPENLIBRARY_BASE_URL` → `app.openlibrary.base-url` | нет | `https://openlibrary.org` | адрес Open Library |
| `APP_OPENLIBRARY_RETRY_DELAY` → `app.openlibrary.retry-delay` | нет | `500ms` | первая задержка повтора |
| `PROMETHEUS_PORT`, `GRAFANA_PORT` | нет | `9090`, `3000` | хост-порты (только 127.0.0.1) |
| `GRAFANA_ADMIN_USER` | нет | `admin` | вход в Grafana |
| `GRAFANA_ADMIN_PASSWORD` | **да** (Compose) | — | пароль Grafana |
| `app.jwt.access-ttl` / `refresh-ttl` | — | `15m` / `7d` | время жизни токенов |
| `app.openlibrary.connect-timeout` / `read-timeout` / `cache-ttl` / `batch-timeout` | — | `2s` / `3s` / `10m` / `5s` | Open Library |
| `management.server.port` (prod) | — | `9091` | порт Actuator, на хост не публикуется |
| `server.shutdown` / `spring.lifecycle.timeout-per-shutdown-phase` | — | `graceful` / `20s` | корректная остановка |
| `logging.structured.format.console` (prod) | — | `ecs` | JSON-журнал |
| `spring.servlet.multipart.max-file-size` / `max-request-size` | — | `2MB` / `3MB` | предел загрузки (больше — 413) |

Все параметры `app.*` проверяются при старте (`AppProperties`): неверное значение — приложение не
стартует и пишет имя параметра и причину. Значения секретов в документации не приводятся.

**Профили.** `dev` (по умолчанию): SQL в журнал, DEBUG для `kg.course.library`, Swagger, шаблоны без
кэша, Actuator на 8080. `prod` (контейнер): без SQL, INFO, без Swagger и `/v3/api-docs`, JSON-журнал,
Actuator на 9091 с `prometheus`. Профиль prod предназначен только для контейнера: вне Docker порт 9091
слушал бы все интерфейсы.

## Адреса

| Что | Адрес |
|---|---|
| Веб-интерфейс | <http://localhost:8080/books> (вход — <http://localhost:8080/login>) |
| REST API | `http://localhost:8080/api/...` |
| Swagger UI / OpenAPI (только dev) | <http://localhost:8080/swagger-ui.html>, <http://localhost:8080/v3/api-docs> |
| Actuator (prod, внутри сети Compose) | `docker compose exec -T app wget -qO- localhost:9091/actuator/health` (`/health/liveness`, `/health/readiness`, `/info`, `/metrics`, `/prometheus`) |
| Actuator (dev) | <http://localhost:8080/actuator/health> |
| Prometheus | <http://localhost:9090> (цели — `/targets`) |
| Grafana | <http://localhost:3000> → Dashboards → Библиотека → «Библиотека — ЛР 9» |
| WebSocket (STOMP) | `ws://localhost:8080/ws`: `/topic/loans`, `/user/queue/notifications` |
| Обложка книги | `http://localhost:8080/api/books/{isbn}/cover` (`?size=small`) |
| Внешний сервис | `https://openlibrary.org/isbn/{isbn}.json` |

## Роли и права доступа

| Запрос | Аноним | READER | LIBRARIAN | ADMIN |
|---|:-:|:-:|:-:|:-:|
| `POST /api/auth/register`, `/login`, `/refresh` | ✅ | ✅ | ✅ | ✅ |
| `POST /api/auth/logout` | 401 | ✅ | ✅ | ✅ |
| Swagger UI, `/v3/api-docs/**` (dev) | ✅ | ✅ | ✅ | ✅ |
| `GET /api/books/**` (в т. ч. `…/details`, `…/cover`) | ✅ | ✅ | ✅ | ✅ |
| `POST /api/books/details/batch` | ✅ | ✅ | ✅ | ✅ |
| `POST/PUT/DELETE /api/books/**` (в т. ч. обложки, импорт) | 401 | 403 | ✅ | ✅ |
| `/api/readers/**` | 401 | 403 | ✅ | ✅ |
| `GET /api/loans/{id}` | 401 | только своя | ✅ | ✅ |
| остальные `/api/loans/**`, `/api/reports/**` | 401 | 403 | ✅ | ✅ |
| `/api/admin/**`, `/api/persons/**` | 401 | 403 | 403 | ✅ |
| `/api/me/**` | 401 | ✅ | 403 | 403 |
| **ЛР 9:** `/actuator/health`, `/actuator/health/**` | ✅ статус | ✅ статус | ✅ статус | ✅ + детали |
| **ЛР 9:** `/actuator/info`, `/actuator/metrics/**` | 401 | 403 | 403 | ✅ |
| **ЛР 9:** `/actuator/prometheus` на порту управления 9091 | ✅ | ✅ | ✅ | ✅ |
| остальные пути | 401 | ✅ (404, если пути нет) | ✅ | ✅ |

**Учётные записи.** Готовых демо-учёток нет: администратор создаётся при старте из
`ADMIN_USERNAME`/`ADMIN_PASSWORD`; читатель регистрируется сам (`POST /api/auth/register`);
библиотекаря создаёт администратор (`POST /api/admin/librarians`). Пароль администратора в документации
не приводится.

**Как получить токен:**

```bash
TOKEN=$(curl -s -X POST localhost:8080/api/auth/login -H 'Content-Type: application/json' \
  -d "{\"username\":\"$ADMIN_USERNAME\",\"password\":\"$ADMIN_PASSWORD\"}" | jq -r .accessToken)
curl localhost:8080/api/readers -H "Authorization: Bearer $TOKEN"
docker compose exec -T app wget -qO- --header "Authorization: Bearer $TOKEN" localhost:9091/actuator/info
```

**Веб-страницы.** Без входа защищённая страница перенаправляет на `/login`, без прав — страница 403.

| Страница | Аноним | READER | LIBRARIAN | ADMIN |
|---|:-:|:-:|:-:|:-:|
| `/login`, `/books`, `/books/{isbn}` | ✅ | ✅ | ✅ | ✅ |
| `/books/new`, `/books/{isbn}/edit`, удаление | → вход | 403 | ✅ | ✅ |
| `/loans`, `/reports` | → вход | 403 | ✅ | ✅ |
| `/me/loans` | → вход | ✅ | 403 | 403 |
| `/ws`: `/topic/loans` / `/user/queue/notifications` | → вход | — / ✅ | ✅ / — | ✅ / — |

## API


| Метод | Путь | Роль | Тело | Успех | Ошибки |
|---|---|---|---|---|---|
| POST | `/api/auth/register` | все | `username, password, fullName, category` | 201 | 400, 409 |
| POST | `/api/auth/login` | все | `username, password` | 200 | 400, 401 |
| POST | `/api/auth/refresh` | все | `refreshToken` | 200 | 400, 401 |
| POST | `/api/auth/logout` | вошедший | — | 204 | 401 |
| POST | `/api/admin/librarians` | ADMIN | `username, password` | 201 | 400, 401, 403, 409 |
| GET | `/api/me` | READER | — | 200 | 401, 403 |
| GET | `/api/me/loans` | READER | — | 200 | 401, 403 |
| GET | `/api/books?q&page&size&sort` | все | — | 200 | 400 |
| GET | `/api/books/search?title&author&yearFrom&yearTo&available` | все | — | 200 | 400 |
| GET | `/api/books/{isbn}` | все | — | 200 | 400, 404 |
| POST | `/api/books` | LIBRARIAN, ADMIN | `isbn, title, authors[], year, copies` | 201 | 400, 401, 403, 409 |
| PUT | `/api/books/{isbn}` | LIBRARIAN, ADMIN | `title, year, copies, version` | 200 | 400, 401, 403, 404, 409 |
| DELETE | `/api/books/{isbn}` | LIBRARIAN, ADMIN | — | 204 | 401, 403, 404, 409 |
| **GET** | **`/api/books/{isbn}/details`** | все | — | 200 | 400, 404, 502, 504 |
| **POST** | **`/api/books/details/batch`** | все | `isbns[]` (1–20) | 200 | 400 |
| **PUT** | **`/api/books/{isbn}/cover`** | LIBRARIAN, ADMIN | multipart, поле `file` | 204 | 400, 401, 403, 404, 413, 415 |
| **GET** | **`/api/books/{isbn}/cover?size=small`** | все | — | 200 | 400, 404 |
| **DELETE** | **`/api/books/{isbn}/cover`** | LIBRARIAN, ADMIN | — | 204 | 401, 403, 404 |
| **POST** | **`/api/books/import`** | LIBRARIAN, ADMIN | multipart, поле `file` (CSV) | 200 | 401, 403, 415 |
| GET | `/api/readers` | LIBRARIAN, ADMIN | — | 200 | 401, 403 |
| GET | `/api/readers/{cardNumber}` | LIBRARIAN, ADMIN | — | 200 | 401, 403, 404 |
| POST | `/api/readers` | LIBRARIAN, ADMIN | `cardNumber, fullName, category` | 201 | 400, 401, 403, 409 |
| GET | `/api/readers/{cardNumber}/loans` | LIBRARIAN, ADMIN | — | 200 | 401, 403, 404 |
| GET | `/api/loans?cardNumber&status&from&to&page&size` | LIBRARIAN, ADMIN | — | 200 | 400, 401, 403 |
| GET | `/api/loans/{id}` | LIBRARIAN, ADMIN, владелец | — | 200 | 401, 403, 404 |
| POST | `/api/loans` | LIBRARIAN, ADMIN | `cardNumber, isbn` | 201 | 400, 401, 403, 404, 409 |
| POST | `/api/loans/batch` | LIBRARIAN, ADMIN | `cardNumber, isbns[]` | 201 | 400, 401, 403, 404, 409 |
| POST | `/api/loans/{id}/return` | LIBRARIAN, ADMIN | — | 200 | 401, 403, 404, 409 |
| GET | `/api/reports/top?n=5` | LIBRARIAN, ADMIN | — | 200 | 400, 401, 403 |
| GET | `/api/reports/by-category` | LIBRARIAN, ADMIN | — | 200 | 401, 403 |
| GET | `/api/reports/authors` | LIBRARIAN, ADMIN | — | 200 | 401, 403 |
| **GET** | **`/api/reports/views`** | LIBRARIAN, ADMIN | — | 200 | 401, 403 |
| **GET** | **`/api/reports/files`** | LIBRARIAN, ADMIN | — | 200 | 401, 403 |
| **GET** | **`/api/reports/files/{name}`** | LIBRARIAN, ADMIN | — | 200 (attachment) | 400, 401, 403, 404 |
| GET | `/api/persons?page&size` | ADMIN | — | 200 | 401, 403 |
| GET | `/api/persons/{id}` | ADMIN | — | 200 | 401, 403, 404 |
| POST | `/api/persons` | ADMIN | `name, age, inn` | 201 | 400, 401, 403, 409 |
| PUT | `/api/persons/{id}` | ADMIN | `name, age` | 200 | 400, 401, 403, 404 |
| DELETE | `/api/persons/{id}` | ADMIN | — | 204 | 401, 403, 404 |
| **GET** | **`/actuator/health`**, `/health/liveness`, `/health/readiness` (ЛР 9) | все (детали — ADMIN) | — | 200 | 503 (DOWN) |
| **GET** | **`/actuator/info`** (ЛР 9) | ADMIN | — | 200 | 401, 403 |
| **GET** | **`/actuator/metrics`, `/actuator/metrics/{name}?tag=k:v`** (ЛР 9) | ADMIN | — | 200 | 401, 403, 404 |
| **GET** | **`/actuator/prometheus`** (ЛР 9, порт 9091) | все на порту управления | — | 200 | 401 на основном порту |

Каждый ответ содержит заголовок `X-Request-Id`. Основные сценарии (ответы сняты с контейнера 2026-12-07):

```bash
B=http://localhost:8080
# 1. Вход администратора → 200
curl -s -X POST $B/api/auth/login -H 'Content-Type: application/json' -d '{"username":"admin","password":"***"}'
# {"accessToken":"eyJhbGciOiJIUzI1NiJ9…","tokenType":"Bearer","expiresIn":900,"refreshToken":"…","refreshExpiresIn":604800}

# 2. Свой X-Request-Id возвращается и попадает в ошибку → 404
curl -si $B/api/books/9780000000002 -H 'X-Request-Id: demo-lab9-001'
# X-Request-Id: demo-lab9-001
# {"detail":"Книга с ISBN 9780000000002 не найдена в каталоге","instance":"/api/books/9780000000002","status":404,"title":"Not Found","requestId":"demo-lab9-001"}

# 3. Некорректный ISBN → 400, строка журнала с тем же requestId
curl -s $B/api/books/0 -H 'X-Request-Id: check-7'
# {"detail":"Некорректный ISBN: 0","instance":"/api/books/0","status":400,"title":"Bad Request","requestId":"check-7"}
docker compose logs app | grep check-7
# … "message":"GET /api/books/0 400 2 ms requestId=check-7 user=-" …

# 4. Сведения Open Library (из контейнера сервис доступен) → 200
curl -s $B/api/books/9780134685991/details
# {"publisher":"Addison-Wesley Professional","pages":416,"publishDate":"December 27, 2017","coverUrl":"https://covers.openlibrary.org/b/id/12420356-L.jpg"}

# 5. Health без токена и readiness с токеном ADMIN (порт управления)
docker compose exec -T app wget -qO- localhost:9091/actuator/health
# {"groups":["liveness","readiness"],"status":"UP"}
docker compose exec -T app wget -qO- --header "Authorization: Bearer $TOKEN" localhost:9091/actuator/health/readiness
# {"components":{"db":{"details":{"database":"PostgreSQL","validationQuery":"isValid()"},"status":"UP"},"readinessState":{"status":"UP"}},"status":"UP"}

# 6. Метрика выдач
docker compose exec -T app wget -qO- --header "Authorization: Bearer $TOKEN" localhost:9091/actuator/metrics/library.loans.issued
# {"availableTags":[{"tag":"category","values":["GUEST","STUDENT","TEACHER"]}],"description":"Количество выданных книг","measurements":[{"statistic":"COUNT","value":6.0}],"name":"library.loans.issued"}

# 7. Prometheus без токена (только порт управления)
docker compose exec -T app wget -qO- localhost:9091/actuator/prometheus | grep '^library_loans_issued'
# library_loans_issued_total{category="GUEST"} 1.0
# library_loans_issued_total{category="STUDENT"} 1.0
# library_loans_issued_total{category="TEACHER"} 4.0

# 8. Info (ADMIN)
# {"build":{"artifact":"library","name":"library","time":"2026-12-07T10:26:03.654Z","version":"1.0-SNAPSHOT","group":"kg.course"}}
```

Все эндпоинты с полными ответами (заголовки и тела, включая ошибки), Actuator и строки журнала —
[`docs/lab9/API_EXAMPLES.md`](docs/lab9/API_EXAMPLES.md).

## Формат ошибок

Ошибки — `application/problem+json` (RFC 9457); с ЛР 9 у каждой есть `requestId` (совпадает с
заголовком `X-Request-Id` и полем `requestId` в журнале):

```json
{"detail":"Книга с ISBN 9780000000002 не найдена в каталоге","instance":"/api/books/9780000000002","status":404,"title":"Not Found","requestId":"demo-lab9-001"}
```

| Исключение | Код |
|---|---|
| `MethodArgumentNotValidException` (`@Valid`), `IllegalArgumentException` (неверный ISBN, номер билета, **имя файла отчёта вне каталога**), `InvalidSortException`, нечитаемый JSON | 400 |
| `AuthenticationException`: нет токена, истёк, чужая подпись, неверный вход, недействительный refresh (+ `WWW-Authenticate: Bearer`) | 401 |
| `AccessDeniedException`: не та роль, `@PreAuthorize` отказал | 403 |
| `NotFoundException` (в т. ч. нет обложки, нет файла отчёта, Open Library не знает книгу) | 404 |
| `BookUnavailableException`, `LimitExceededException`, `OverdueException`, `IllegalStateException`, `ObjectOptimisticLockingFailureException`, `DataIntegrityViolationException` | 409 |
| `MaxUploadSizeExceededException` — файл больше 2 МБ (ЛР 7) | 413 |
| `UnsupportedFileTypeException` — не PNG/JPEG по содержимому (ЛР 7); запрос не `multipart/form-data` | 415 |
| `ExternalServiceException` — Open Library ответил 5xx/неожиданно или недоступен (ЛР 7) | 502 |
| `ExternalServiceTimeoutException` — Open Library не ответил вовремя (ЛР 7) | 504 |
| любое другое (текст не раскрывается) | 500 |

Исключение из правила: запросы с `..` или закодированными `/` и `.` в пути отклоняются до
контроллера firewall'ом Spring Security и Tomcat — тоже 400, но тело не ProblemDetail
(подробности — `docs/lab7/LAB7_COMPLETE_GUIDE.md`, глава 7.5).

## Тесты

```bash
./mvnw clean verify     # тесты + отчёт JaCoCo + проверка порога; нужен Docker (Testcontainers)
```

| Класс | Вид | Тестов | Что проверяет |
|---|---|---:|---|
| **`AppPropertiesTest`** (ЛР 9) | `ApplicationContextRunner` | 6 | связывание всех `app.*`, отказ при пустом/коротком секрете, пустом пароле, неверном cron, URL, тайм-ауте; секреты не в `toString` и не в сообщении |
| **`ProfilesIntegrationTest`** (ЛР 9) | 2 контекста + Testcontainers | 2 | dev: SQL, DEBUG, Swagger 200, graceful 20 с; prod: без SQL, INFO, ECS, Swagger 404 |
| **`OperationsIntegrationTest`** (ЛР 9) | `@SpringBootTest` + MockMvc + Testcontainers | 15 | health с деталями и без, readiness без Open Library, info, отказы в ProblemDetail, метрики через REST, `X-Request-Id`, requestId в 400/401/403/404, строка журнала, секреты не пишутся |
| **`ManagementPortIntegrationTest`** (ЛР 9) | `RANDOM_PORT`, `management.server.port=0` | 5 | Actuator только на порту управления, правила безопасности там же, prometheus без токена только там |
| **`OpenLibraryHealthIndicatorTest`** (ЛР 9) | unit + `MockRestServiceServer` | 5 | UP/DOWN, время ответа, кэш 30 с |
| **`LoanMetricsTest`** (ЛР 9) | unit + `SimpleMeterRegistry` | 6 | счётчики с нулём, после commit, откат не считается, отказы, Gauge |
| `OpenLibraryClientTest` | unit + `MockRestServiceServer` | 8 | разбор ответа, 404, 503, тайм-аут, отказ соединения; Timer с `outcome` (ЛР 9) |
| `OpenLibraryCacheTest` | `@SpringJUnitConfig` + Caffeine | 1 | повтор и повторный 404 — из кэша |
| `OpenLibraryRetryTest` | `@SpringJUnitConfig` + `@EnableResilientMethods` | 6 | число попыток: успех, 404, 503×3, 503-502-200, тайм-аут, 400 |
| `BookDetailsServiceTest` | unit + Mockito | 4 | параллельно vs последовательно, отказ и тайм-аут одного ISBN; перенос MDC (ЛР 9) |
| `BookDetailsControllerTest` | `@WebMvcTest` | 7 | 200/404/502/504, пакет без токена, валидация |
| `ViewCounterRaceTest` | unit, 50 потоков | 3 | гонка `HashMap` (< 1000), `ConcurrentHashMap` (= 1000) |
| `LastCopyRaceTest` | `@SpringBootTest` + Testcontainers | 1 | ≤ 1 выдачи последнего экземпляра, 10 раундов |
| `CoverServiceTest` | unit | 3 | сигнатуры PNG/JPEG |
| `CoverThumbnailerTest` | unit | 4 | масштабирование 200 px, испорченный файл |
| `BookFilesIntegrationTest` | `@SpringBootTest(RANDOM_PORT)` + Testcontainers | 8 | обложки, 415, 404, 413 на Tomcat, импорт, миниатюра в фоне |
| `OverdueReportServiceTest` | unit + `@TempDir` | 9 | формат отчёта, список, 6 вариантов обхода каталогов |
| `ReportFilesControllerTest` | `@WebMvcTest` | 4 | список и скачивание, обход, 404 |
| `SecurityMatrixTest` | `@ParameterizedTest` + `@CsvSource` | 73 | матрица «роль — эндпоинт — код» (+12 строк Actuator, ЛР 9) |
| `AuthIntegrationTest` | `@SpringBootTest` + настоящие JWT | 22 | вход, токены, 401/403, владелец выдачи, refresh/logout |
| `LibraryServiceTest` | unit + Mockito | 14 | бизнес-правила выдачи и возврата; вызовы метрик (ЛР 9) |
| `BookControllerTest` | `@WebMvcTest` | 10 | контроллер книг, ProblemDetail |
| `RepositoryTest` | `@DataJpaTest` + Testcontainers | 20 | репозитории, миграции V1–V7 |
| `LibraryApiIntegrationTest` | `@SpringBootTest` + Testcontainers | 24 | сценарии REST ЛР 3–5 |
| `EntitiesValidationTest` | unit | 20 | инварианты сущностей |
| `LibraryLab2Test`, `LibraryTest` | unit | 13 | классы ЛР 1–2 |
| `WebPagesIntegrationTest` | `@SpringBootTest` + MockMvc + Testcontainers | 24 | каталог, HTMX-фрагменты, формы, PRG, конфликт версий, выдачи, «Мои книги», отчёты, напоминание при загрузке |
| `WebSecurityIntegrationTest` | `@SpringBootTest(RANDOM_PORT)` | 9 | вход через форму, сессия, CSRF, меню по ролям, страницы 403/404, API без сессии |
| `WebSocketIntegrationTest` | `@SpringBootTest(RANDOM_PORT)` + STOMP-клиент | 4 | `/topic/loans` после фиксации, читателю тема закрыта, личная очередь только владельцу, `/ws` без входа |
| `DueSoonNotifierTest` | unit + Mockito | 1 | напоминание только читателю с учётной записью |
| `JwtRolesConverterTest`, `AdminInitializerTest` | unit | 1 + 3 | роли в JWT, администратор при старте |
| **Итого** | | **335** | |

Покрытие (JaCoCo): строки **86,7 %**, инструкции 86,5 %, ветви 73,9 %; порог — 60 % по инструкциям и
ветвям. Отчёт: `target/site/jacoco/index.html`. Open Library в тестах не вызывается
(`MockRestServiceServer`, `@MockitoBean`); в surefire заданы тестовые `JWT_SECRET`, `ADMIN_*`, `DB_PASSWORD`.

## Сценарий проверки лабы

> Как объяснить преподавателю, что сделано и как это работает, — в [`docs/lab9/LAB9_DEFENSE.md`](docs/lab9/LAB9_DEFENSE.md).

Нужен только Docker. 5–10 минут, команды выполняются в папке проекта.

1. **Задание 2 — запуск с нуля.** `cp .env.example .env`, заполнить секреты, `docker compose up --build -d`.
   `docker compose ps` → `app` и `db` — `(healthy)`, `prometheus` и `grafana` — `Up`.
2. **Задание 1 — образ.** `docker images library-app` → ≈ 289 МБ. `docker run --rm --entrypoint id
   library-app` → `uid=10001(spring)`. Изменить любой класс (например, комментарий) и
   `time docker compose build app` → ≈ 13 с против ≈ 3,5 мин первой сборки; в выводе слои зависимостей —
   `CACHED`.
3. **Задание 3 — профиль.** `docker compose logs app | grep 'profile is active'` → `"prod"`;
   `curl -s -o /dev/null -w '%{http_code}\n' localhost:8080/v3/api-docs` → `404`.
4. **Задание 4 — конфигурация.** `docker compose run --rm --no-deps -e JWT_SECRET= app` →
   `APPLICATION FAILED TO START … Property: app.jwt.secret … задайте переменную окружения JWT_SECRET`.
5. **Задание 5 — Actuator.** `docker compose exec -T app wget -qO- localhost:9091/actuator/health/liveness`
   → `{"status":"UP"}`; `…/readiness` → `UP`; `…/metrics` без токена → `401`; с токеном ADMIN
   `…/health` → составляющие `db`, `openLibrary` (`responseTimeMs`), `…/info` → `build.version`.
6. **Задание 6 — метрики.** Выдать книгу (`POST /api/loans`) и превысить лимит GUEST →
   `…/metrics/library.loans.issued?tag=category:TEACHER` и `…/library.loans.rejected?tag=reason:limit`
   выросли; `…/library.loans.active` = число книг на руках.
7. **Задание 7 — журнал.** `curl -si localhost:8080/api/books/0 -H 'X-Request-Id: check-7'` → заголовок
   и `requestId` в теле; `docker compose logs app | grep check-7` → JSON-строка
   `"message":"GET /api/books/0 400 … requestId=check-7 user=-"`.
8. **Задание 8 — остановка.** В `.env` временно `APP_OPENLIBRARY_BASE_URL=http://10.255.255.1`,
   `docker compose up -d`; запустить
   `curl -X POST localhost:8080/api/books/details/batch -H 'Content-Type: application/json' -d '{"isbns":["9785446109149","9785446109606"]}' &`,
   через секунду `docker compose stop app` → curl получает `200` примерно через 5 с; в журнале
   `Commencing graceful shutdown` раньше строки запроса, `Graceful shutdown complete` — после. Вернуть
   `.env`.
9. **Доп. задание.** <http://localhost:9090/targets> → `library … UP`; Grafana <http://localhost:3000> →
   «Библиотека — ЛР 9»: 4 графика (RPS, p95, 5xx, выдачи по категориям).
10. **Итог:** `./mvnw clean verify` → 335 тестов, BUILD SUCCESS.

## Решение проблем

| Симптом | Причина и решение |
|---|---|
| `DB_PASSWORD не задан в .env` / `GRAFANA_ADMIN_PASSWORD не задан в .env` при `docker compose up` | заполните переменную в `.env` |
| `env file …/.env not found` | `cp .env.example .env` и заполнить |
| `APPLICATION FAILED TO START … Property: app.jwt.secret …` | `JWT_SECRET` пустой или короче 32 символов: `openssl rand -base64 48` |
| `Could not resolve placeholder 'DB_PASSWORD'` при `./mvnw spring-boot:run` | нет `.env` в рабочем каталоге или в нём нет `DB_PASSWORD` |
| `password authentication failed for user "library"` | том БД создан с другим паролем (пароль задаётся при первом создании тома): верните прежний `DB_PASSWORD` или (**удалит данные**) `docker compose down -v` |
| `Bind for 127.0.0.1:6767 failed: port is already allocated` | порт занят (например, контейнером ЛР 4–8): другой `DB_PORT` в `.env` |
| `app` долго `(health: starting)` / `unhealthy` | `docker compose logs app` — ошибка старта; healthcheck ждёт до 60 с + 5 × 10 с |
| `prometheus` не стартует: `dependency failed to start … is unhealthy` | сначала починить `app` (см. выше) |
| `/actuator/...` на 8080 → 404 | в prod Actuator на порту 9091 внутри сети: `docker compose exec -T app wget -qO- localhost:9091/actuator/health` |
| `/actuator/health` → 503 `DOWN` | Open Library недоступна (составляющая `openLibrary`), приложение исправно: смотрите `/actuator/health/readiness` |
| `/swagger-ui.html` → 404 в Docker | в prod Swagger выключен; запустите локально (dev) |
| В `.env` `SPRING_PROFILES_ACTIVE=prod`, а локально всё равно dev | Spring не берёт профиль из `.env`: `export SPRING_PROFILES_ACTIVE=prod` |
| `permission denied … /var/run/docker.sock` | `sudo usermod -aG docker $USER`, перелогиниться |
| Тесты: `Could not find a valid Docker environment` | Testcontainers не видит Docker: запустить Docker, проверить `docker ps` |
| `GET …/details` → 502 `Open Library недоступен` при локальном запуске | DNS хоста не разрешает `openlibrary.org` (в контейнере работает): `-Djdk.net.hosts.file` (см. `docs/lab7`) |
| 401 на всех запросах с токеном | токен истёк (15 мин) — новый `POST /api/auth/login` или `/api/auth/refresh` |

## Документация

| Файл | О чём |
|---|---|
| [`docs/lab9/LAB9_DEFENSE.md`](docs/lab9/LAB9_DEFENSE.md) | **как защитить ЛР 9**: теория с нуля, как работает каждое задание по шагам, план показа, вопросы преподавателя с ответами |
| [`docs/lab9/LAB9_COMPLETE_GUIDE.md`](docs/lab9/LAB9_COMPLETE_GUIDE.md) | полное руководство ЛР 9: по главе на задание, решения, замеры, тесты |
| [`docs/lab9/API_EXAMPLES.md`](docs/lab9/API_EXAMPLES.md) | все эндпоинты, Actuator, журнал и веб-страницы с реальными ответами |
| [`docs/lab9/LAB9_ANSWERS.md`](docs/lab9/LAB9_ANSWERS.md) | ответы на контрольные вопросы ЛР 9 |
| [`docs/lab9/LAB10_AGENT_HANDOFF.md`](docs/lab9/LAB10_AGENT_HANDOFF.md) | передача проекта в ЛР 10 |
| [`docs/lab8/LAB8_COMPLETE_GUIDE.md`](docs/lab8/LAB8_COMPLETE_GUIDE.md) | полное руководство ЛР 8: по главе на задание, решения, тесты |
| [`docs/lab8/API_EXAMPLES.md`](docs/lab8/API_EXAMPLES.md) | все эндпоинты и веб-страницы с реальными ответами |
| [`docs/lab8/LAB8_ANSWERS.md`](docs/lab8/LAB8_ANSWERS.md) | ответы на контрольные вопросы ЛР 8 |
| [`docs/lab8/LAB9_AGENT_HANDOFF.md`](docs/lab8/LAB9_AGENT_HANDOFF.md) | передача проекта в ЛР 9 |
| [`docs/lab7/LAB7_COMPLETE_GUIDE.md`](docs/lab7/LAB7_COMPLETE_GUIDE.md) | полное руководство ЛР 7: по главе на задание, построчный разбор, SQL, потоки, тесты, ограничения |
| [`docs/lab7/API_EXAMPLES.md`](docs/lab7/API_EXAMPLES.md) | все эндпоинты проекта с реальными ответами и права доступа |
| [`docs/lab7/LAB7_ANSWERS.md`](docs/lab7/LAB7_ANSWERS.md) | ответы на контрольные вопросы ЛР 7 |
| [`docs/lab7/LAB8_AGENT_HANDOFF.md`](docs/lab7/LAB8_AGENT_HANDOFF.md) | передача проекта в ЛР 8 |
| [`docs/lab6/LAB6_COMPLETE_GUIDE.md`](docs/lab6/LAB6_COMPLETE_GUIDE.md) | полное руководство ЛР 6 |
| [`docs/lab6/API_EXAMPLES.md`](docs/lab6/API_EXAMPLES.md) | примеры API ЛР 6 |
| [`docs/lab6/LAB6_ANSWERS.md`](docs/lab6/LAB6_ANSWERS.md) | ответы на контрольные вопросы ЛР 6 |
| [`docs/lab6/LAB7_AGENT_HANDOFF.md`](docs/lab6/LAB7_AGENT_HANDOFF.md) | передача проекта в ЛР 7 |
| [`docs/lab5/LAB5_COMPLETE_GUIDE.md`](docs/lab5/LAB5_COMPLETE_GUIDE.md) | полное руководство ЛР 5 |
| [`docs/lab5/10_ЗАДАНИЙ_ЛАБА5_С_КОДОМ_И_ОБЪЯСНЕНИЕМ.md`](docs/lab5/10_ЗАДАНИЙ_ЛАБА5_С_КОДОМ_И_ОБЪЯСНЕНИЕМ.md) | задания ЛР 5 с кодом |
| [`docs/lab5/ВСЕ_ЗАДАНИЯ_ЛАБА5_КУДА_ПИСАТЬ_КОД.md`](docs/lab5/ВСЕ_ЗАДАНИЯ_ЛАБА5_КУДА_ПИСАТЬ_КОД.md) | где в коде каждое задание ЛР 5 |
| [`docs/lab5/КАК_ПИСАТЬ_КОД_ЛАБА5_SPRING_BOOT.md`](docs/lab5/КАК_ПИСАТЬ_КОД_ЛАБА5_SPRING_BOOT.md) | как писать код ЛР 5 |
| [`docs/lab5/ГАЙД_КУДА_ПИСАТЬ_КОД.md`](docs/lab5/ГАЙД_КУДА_ПИСАТЬ_КОД.md) | общий гайд по слоям проекта |
| [`docs/lab4/LAB4_COMPLETE_GUIDE.md`](docs/lab4/LAB4_COMPLETE_GUIDE.md) (+ PDF) | полное руководство ЛР 4 |
| [`docs/lab4/LAB5_AGENT_HANDOFF.md`](docs/lab4/LAB5_AGENT_HANDOFF.md) | передача проекта в ЛР 5 |
| [`docs/lab3/LAB3_COMPLETE_GUIDE.md`](docs/lab3/LAB3_COMPLETE_GUIDE.md) (+ PDF) | полное руководство ЛР 3 |
| [`docs/lab3/API_EXAMPLES.md`](docs/lab3/API_EXAMPLES.md) | примеры API ЛР 3 |
| [`docs/lab3/LAB4_AGENT_HANDOFF.md`](docs/lab3/LAB4_AGENT_HANDOFF.md) | передача проекта в ЛР 4 |

## История лаб

| ЛР | Тема | Репозиторий |
|---|---|---|
| 1–2 | Основы Java, классы и объекты; коллекции, исключения, Stream API, файлы | [`JAVA_LAB_2`](https://github.com/Atambek07/JAVA_LAB_2) |
| 3 | REST API на Spring Boot | [`JAVA_LAB_3`](https://github.com/Atambek07/JAVA_LAB_3) |
| 4 | PostgreSQL: SQL, JDBC и Spring Data JPA | [`JAVA_LAB_4`](https://github.com/Atambek07/JAVA_LAB_4) |
| 5 | Поиск, пагинация и тестирование | [`JAVA_LAB_5`](https://github.com/Atambek07/JAVA_LAB_5) |
| 6 | Spring Security и JWT | [`JAVA_LAB_6`](https://github.com/Atambek07/JAVA_LAB_6) |
| 7 | Внешние сервисы, многопоточность, файлы, фоновые задачи | [`JAVA_LAB_7`](https://github.com/Atambek07/JAVA_LAB_7) |
| 8 | Веб-интерфейс Thymeleaf + HTMX, WebSocket | [`JAVA_LAB_8`](https://github.com/Atambek07/JAVA_LAB_8) |
| **9** | **Docker, Compose, профили, Actuator, метрики, журналирование** | [`JAVA_LAB_9`](https://github.com/Atambek07/JAVA_LAB_9) |

## Автор

Абдисаламов Атамбек
