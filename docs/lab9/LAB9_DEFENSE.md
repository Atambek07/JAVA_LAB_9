# ЛР 9 с нуля: Docker, конфигурация и эксплуатация — теория, как сделано и как объяснить

Этот файл нужен, чтобы понять лабу самому и объяснить её преподавателю, не открывая код. По каждому заданию сначала идёт **теория** (что это и зачем), потом **как сделано в проекте** (файлы, код, что происходит по шагам), потом **как показать** и **что спросят**.

Полный код и все ответы — в [LAB9_COMPLETE_GUIDE.md](LAB9_COMPLETE_GUIDE.md) и [API_EXAMPLES.md](API_EXAMPLES.md). Ответы на контрольные вопросы методички — в [LAB9_ANSWERS.md](LAB9_ANSWERS.md).

Все пути указаны относительно папки `library/`. Java-классы лежат в `src/main/java/kg/course/library/`.

## Содержание

1. [Что было до ЛР 9 и о чём эта лаба](#1-что-было-до-лр-9-и-о-чём-эта-лаба)
2. [Главная мысль за 1 минуту](#2-главная-мысль-за-1-минуту)
3. [Общая картина: что где запущено](#3-общая-картина-что-где-запущено)
4. [Задание 1. Dockerfile: образ приложения](#4-задание-1-dockerfile-образ-приложения)
5. [Задание 2. Docker Compose: всё одной командой](#5-задание-2-docker-compose-всё-одной-командой)
6. [Задание 3. Профили dev и prod](#6-задание-3-профили-dev-и-prod)
7. [Задание 4. AppProperties: настройки с проверкой](#7-задание-4-appproperties-настройки-с-проверкой)
8. [Задание 5. Actuator: здоровье и информация](#8-задание-5-actuator-здоровье-и-информация)
9. [Задание 6. Метрики](#9-задание-6-метрики)
10. [Задание 7. Журналирование и requestId](#10-задание-7-журналирование-и-requestid)
11. [Задание 8. Корректная остановка (graceful shutdown)](#11-задание-8-корректная-остановка-graceful-shutdown)
12. [Доп. задание. Prometheus и Grafana](#12-доп-задание-prometheus-и-grafana)
13. [Отклонения от методички](#13-отклонения-от-методички)
14. [Тесты](#14-тесты)
15. [План показа на 7–10 минут](#15-план-показа-на-710-минут)
16. [Вопросы преподавателя и ответы](#16-вопросы-преподавателя-и-ответы)
17. [Словарь терминов](#17-словарь-терминов)

---

## 1. Что было до ЛР 9 и о чём эта лаба

**До ЛР 9** приложение было готово функционально: REST API с JWT (ЛР 3–7), веб-интерфейс на Thymeleaf + HTMX, WebSocket (ЛР 8). Но запускалось оно «по-студенчески»: нужно поставить Java 21 и Maven, отдельно поднять PostgreSQL, вручную задать переменные, запустить из IDEA. Узнать, живо ли приложение и сколько книг выдано за час, было нельзя.

**ЛР 9 — про эксплуатацию**: как приложение запускается, настраивается, наблюдается и останавливается на сервере. Новых функций для пользователя библиотеки здесь нет.

| Вопрос эксплуатации | Ответ в ЛР 9 |
|---|---|
| Как запустить на любой машине? | Docker-образ + Docker Compose (задания 1–2) |
| Как отличить разработку от боевого режима? | профили `dev` и `prod` (задание 3) |
| Как не запустить с неправильными настройками? | `AppProperties` с проверкой при старте (задание 4) |
| Как узнать, что приложение живо и готово? | Actuator: health, liveness, readiness (задание 5) |
| Сколько выдач, отказов, как быстро отвечает Open Library? | метрики Micrometer (задание 6) |
| Как найти в журнале всё по одному запросу? | `X-Request-Id`, MDC, JSON-журнал (задание 7) |
| Как обновить приложение, не оборвав запросы? | graceful shutdown (задание 8) |
| Как видеть всё это на графиках? | Prometheus + Grafana (доп. задание) |

---

## 2. Главная мысль за 1 минуту

Скажи преподавателю так:

> «В ЛР 9 я подготовил библиотеку к работе на сервере. Приложение собирается многоэтапным Dockerfile в образ 289 МБ и запускается от непривилегированного пользователя. Команда `docker compose up --build` поднимает PostgreSQL, приложение, Prometheus и Grafana даже на машине без Java; приложение стартует только после того, как БД готова, данные и файлы хранятся в именованных томах.
> Настройки разделены на профили dev и prod и собраны в один проверяемый record `AppProperties`: без обязательной переменной приложение не стартует и называет её.
> Через Actuator видно здоровье приложения, пробы liveness и readiness, версию сборки и метрики: выдачи по категориям, отказы по причинам, число активных выдач, время ответа Open Library.
> У каждого запроса есть `X-Request-Id`: он в заголовке ответа, в каждой строке журнала и в каждой ошибке ProblemDetail. При остановке приложение дожидается текущих запросов до 20 секунд».

---

## 3. Общая картина: что где запущено

```
Ваш компьютер (хост)
│
│  http://localhost:8080 ─────────────┐
│  127.0.0.1:6767 (БД, для IDEA)  ──┐ │
│  127.0.0.1:9090 (Prometheus)  ──┐ │ │
│  127.0.0.1:3000 (Grafana)  ──┐  │ │ │
│                              │  │ │ │
└─ Docker, сеть проекта library-lab9 ───────────────────────────────────────
   │                           │  │ │ │
   ├── grafana:3000 ◄──────────┘  │ │ │     берёт данные из Prometheus
   ├── prometheus:9090 ◄──────────┘ │ │     каждые 15 с читает app:9091/actuator/prometheus
   ├── db:5432  (postgres:17) ◄─────┘ │     том library-db-data
   └── app                            │
        ├── :8080  API, веб-страницы ◄┘     том library-storage (/app/storage: обложки, отчёты)
        └── :9091  Actuator (наружу не публикуется)
```

Внутри сети Compose контейнеры обращаются друг к другу **по имени сервиса**: приложение подключается к `db:5432`, Prometheus — к `app:9091`.

Новые файлы ЛР 9:

| Файл | Зачем |
|---|---|
| `Dockerfile` | рецепт образа приложения |
| `.dockerignore` | что не отправлять в сборку образа |
| `compose.yaml` | описание всех сервисов, томов, проверок здоровья |
| `.env.example` | шаблон переменных окружения (сам `.env` в git не попадает) |
| `mvnw`, `.mvn/` | Maven Wrapper: сборка без установленного Maven |
| `src/main/resources/application-dev.properties`, `application-prod.properties` | профили |
| `config/AppProperties.java` | все настройки `app.*` в одном проверяемом record |
| `service/OpenLibraryHealthIndicator.java` | проверка доступности Open Library для health |
| `service/LoanMetrics.java` | счётчики выдач и отказов, Gauge активных выдач |
| `web/RequestIdFilter.java` | `X-Request-Id`, MDC и строка журнала на каждый запрос |
| `monitoring/prometheus.yml`, `monitoring/grafana/...` | настройка Prometheus и дашборд Grafana |

---

## 4. Задание 1. Dockerfile: образ приложения

### 4.1. Теория: что такое Docker

**Проблема.** «У меня работает, у тебя нет»: другая версия Java, нет нужной библиотеки, другие настройки ОС.

**Образ (image)** — упакованная файловая система со всем, что нужно программе: минимум ОС, Java, наш jar, команда запуска. Образ неизменяемый, его можно скачать и запустить где угодно, где есть Docker.

**Контейнер** — запущенный экземпляр образа: изолированный процесс со своей файловой системой, сетью и пользователями. В отличие от виртуальной машины, у контейнера нет своего ядра ОС — он использует ядро хоста, поэтому стартует за секунды и весит мегабайты, а не гигабайты.

**Dockerfile** — рецепт сборки образа: инструкции `FROM` (от какого образа строим), `COPY` (скопировать файлы), `RUN` (выполнить команду при сборке), `ENTRYPOINT` (что запускать в контейнере).

**Слои.** Каждая инструкция Dockerfile создаёт **слой**. Docker кэширует слои: если инструкция и её входные файлы не изменились, слой берётся из кэша. Как только один слой изменился, все слои **после** него пересобираются. Поэтому редко меняющееся (зависимости) кладут раньше, а часто меняющееся (наш код) — позже.

### 4.2. Многоэтапная сборка

Для **сборки** нужны JDK и Maven (сотни мегабайт), для **запуска** — только JRE. В многоэтапном Dockerfile первый этап собирает jar, а второй берёт из первого **только готовые файлы**. JDK, Maven, исходники и кэш Maven в итоговый образ не попадают: он меньше, и в нём меньше того, что можно атаковать.

### 4.3. Dockerfile проекта по шагам

**Этап 1 — сборка (`FROM eclipse-temurin:21-jdk AS build`):**

```dockerfile
COPY mvnw pom.xml ./                     # 1. только описание сборки
COPY .mvn .mvn
RUN chmod +x mvnw
RUN --mount=type=cache,target=/root/.m2 ./mvnw -B -q dependency:go-offline   # 2. скачать зависимости
COPY src src                             # 3. только теперь исходники
RUN --mount=type=cache,target=/root/.m2 ./mvnw -B -q package -DskipTests \
    && cp target/library-*.jar app.jar \
    && java -Djarmode=tools -jar app.jar extract --layers --launcher --destination extracted
```

1. Сначала копируется только `pom.xml`, и скачиваются зависимости. Пока `pom.xml` не менялся, этот тяжёлый слой берётся из кэша.
2. `--mount=type=cache,target=/root/.m2` — кэш Maven в BuildKit, переживает пересборки: зависимости не качаются заново даже при изменении `pom.xml`.
3. Только потом копируются исходники и собирается jar. Правка одного класса пересобирает только этот и следующие шаги.
4. `-DskipTests` — тесты не запускаются при сборке образа: они идут отдельно (`./mvnw verify`), а внутри Docker им нужен был бы ещё и Docker для Testcontainers.
5. `java -Djarmode=tools -jar app.jar extract --layers --launcher` — Spring Boot раскладывает jar на **4 папки-слоя**: `dependencies` (библиотеки), `spring-boot-loader` (загрузчик), `snapshot-dependencies` (SNAPSHOT-библиотеки), `application` (наш код и ресурсы).

**Этап 2 — итоговый образ (`FROM eclipse-temurin:21-jre-alpine`):**

```dockerfile
RUN addgroup -S -g 10001 spring \
    && adduser -S -D -H -u 10001 -G spring -s /sbin/nologin spring \
    && mkdir -p /app/storage && chown spring:spring /app/storage
COPY --from=build /workspace/extracted/dependencies/ ./
COPY --from=build /workspace/extracted/spring-boot-loader/ ./
COPY --from=build /workspace/extracted/snapshot-dependencies/ ./
COPY --from=build /workspace/extracted/application/ ./
USER spring:spring
ENV SPRING_PROFILES_ACTIVE=prod APP_STORAGE_DIR=/app/storage
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "org.springframework.boot.loader.launch.JarLauncher"]
```

- **Непривилегированный пользователь** `spring` (UID 10001). По умолчанию процесс в контейнере работает от `root`. Если в приложении найдут уязвимость, взломщик получит права root внутри контейнера и больше шансов выбраться наружу. От обычного пользователя вреда меньше.
- **Слои по порядку**: зависимости копируются раньше кода. Поменяли один класс — меняется только последний слой `application` (сотни килобайт), а 100+ МБ библиотек берутся из кэша, и при обновлении сервер скачивает только маленький слой.
- `ENV SPRING_PROFILES_ACTIVE=prod` — в контейнере всегда боевой профиль.
- **exec-форма** `ENTRYPOINT ["java", ...]` (массив, а не строка): Java становится процессом №1 и сама получает сигнал остановки `SIGTERM`. В строковой форме между ними стоял бы `sh`, и сигнал мог не дойти (задание 8).
- `-XX:MaxRAMPercentage=75` — JVM берёт до 75 % памяти, выделенной **контейнеру**, а не всему серверу.

**`.dockerignore`** исключает из контекста сборки `target/`, `.idea/`, `*.iml`, `.env`, `.git/`, `storage/`, `docs/`, журналы. Сборка быстрее, а секреты из `.env` не попадут в образ.

### 4.4. Результаты

| Что | Результат |
|---|---|
| Размер образа | **289 МБ** (требование ≤ 300 МБ) |
| Первая сборка | 211 с |
| Повторная после правки одного класса | 12,6 с |
| Пользователь в контейнере | `spring`, не root |

Проверка:

```bash
docker images library-app
docker run --rm --entrypoint id library-app
```

---

## 5. Задание 2. Docker Compose: всё одной командой

### 5.1. Теория

Приложению нужна БД, а для доп. задания — ещё Prometheus и Grafana. Запускать каждый контейнер отдельной длинной командой неудобно. **Docker Compose** описывает все контейнеры (**сервисы**) в одном файле `compose.yaml` и поднимает их одной командой `docker compose up`.

| Понятие | Что значит |
|---|---|
| сервис | один контейнер со своими настройками (`db`, `app`, ...) |
| сеть | Compose создаёт общую сеть, сервисы видят друг друга по имени |
| том (volume) | хранилище данных вне контейнера; контейнер удалили — данные остались |
| `healthcheck` | команда, которой Docker проверяет, что сервис **готов**, а не просто запущен |
| `depends_on` + `condition: service_healthy` | не запускать сервис, пока зависимость не станет healthy |
| `env_file` | взять переменные окружения из файла `.env` |

### 5.2. Как сделано (`compose.yaml`)

**БД:**

```yaml
db:
  image: postgres:17
  environment:
    POSTGRES_PASSWORD: ${DB_PASSWORD:?DB_PASSWORD не задан в .env}   # без пароля Compose не стартует
  ports:
    - "127.0.0.1:${DB_PORT:-6767}:5432"     # только localhost; 5432 на этом компьютере занят
  volumes:
    - library-db-data:/var/lib/postgresql/data
  healthcheck:
    test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-library} -d ${POSTGRES_DB:-library}"]
    interval: 5s
    retries: 12
```

`pg_isready` — утилита PostgreSQL, отвечает «принимаю подключения» или нет. Контейнер PostgreSQL **запускается** за секунду, а **готов** принимать запросы через несколько секунд. Без healthcheck приложение подключилось бы раньше и упало.

**Приложение:**

```yaml
app:
  build: .                                   # собрать образ из Dockerfile
  env_file:
    - path: .env
      required: true                         # секреты: DB_PASSWORD, JWT_SECRET, ADMIN_*
  environment:
    SPRING_PROFILES_ACTIVE: prod
    SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/${POSTGRES_DB:-library}   # имя сервиса db
  ports:
    - "${APP_PORT:-8080}:8080"
  volumes:
    - library-storage:/app/storage           # обложки и отчёты ЛР 7
  depends_on:
    db:
      condition: service_healthy             # ждать готовности БД
  stop_grace_period: 30s                     # задание 8
  healthcheck:
    test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://localhost:9091/actuator/health/readiness"]
    start_period: 60s
```

- `SPRING_DATASOURCE_URL` — Spring Boot сам превращает переменную окружения в свойство `spring.datasource.url` (relaxed binding: `_` → `.`, верхний регистр → нижний). Внутри Compose адрес БД — `db:5432`, а не `localhost:6767`.
- `library-storage` — **именованный том** для каталога хранения ЛР 7. Обложки и отчёты переживают `docker compose down` и пересборку образа.
- Healthcheck приложения — проба **readiness** из Actuator (задание 5). Prometheus стартует только после неё.

**`.env.example`** перечисляет все переменные с описанием (`DB_PASSWORD`, `JWT_SECRET`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, порты, cron и т. д.). Его копируют в `.env` и заполняют. **`.env` в git не попадает** (`.gitignore`), поэтому секретов в репозитории нет.

### 5.3. Запуск с нуля

```bash
cp .env.example .env        # заполнить DB_PASSWORD, JWT_SECRET (≥ 32 символа), ADMIN_PASSWORD, GRAFANA_ADMIN_PASSWORD
docker compose up --build
```

Что происходит:
1. Docker собирает образ приложения по Dockerfile (Java на хосте не нужна).
2. Стартует `db`, healthcheck ждёт `pg_isready`.
3. БД healthy → стартует `app`. Flyway применяет миграции к пустой БД, создаётся администратор из `ADMIN_*`.
4. Readiness приложения UP → стартуют Prometheus и Grafana.

**Данные переживают перезапуск:** `docker compose down` и снова `up` — книги, пользователи и обложки на месте, потому что лежат в томах. Удаляет тома только `docker compose down -v`.

---

## 6. Задание 3. Профили dev и prod

### 6.1. Теория

При разработке хочется видеть SQL-запросы, подробный журнал и Swagger. На сервере это лишнее: SQL засоряет журнал, Swagger раскрывает всю структуру API. **Профиль Spring** — именованный набор настроек. Файл `application-<профиль>.properties` загружается **поверх** общего `application.properties`, когда профиль активен. Активный профиль задаётся переменной `SPRING_PROFILES_ACTIVE`.

### 6.2. Как сделано

| Настройка | `dev` (`application-dev.properties`) | `prod` (`application-prod.properties`) |
|---|---|---|
| SQL в журнале | `spring.jpa.show-sql=true`, `format_sql=true`, `org.hibernate.SQL=debug` | выключено |
| Уровень `kg.course.library` | `debug` | `info` |
| Swagger и `/v3/api-docs` | включены | `springdoc.api-docs.enabled=false`, `springdoc.swagger-ui.enabled=false` |
| Кэш шаблонов Thymeleaf | выключен (правишь HTML — видно сразу) | включён |
| Формат журнала | обычный текст | JSON ECS (`logging.structured.format.console=ecs`) |
| Actuator | на порту приложения 8080 | на отдельном порту 9091 (`management.server.port=9091`) |
| `prometheus` endpoint | нет | открыт (доп. задание) |

- В `application.properties` стоит `spring.profiles.default=dev`: на машине разработчика без переменной включается dev.
- В контейнере `SPRING_PROFILES_ACTIVE=prod` (в Dockerfile и в `compose.yaml`).

---

## 7. Задание 4. AppProperties: настройки с проверкой

### 7.1. Теория: `@Value` против `@ConfigurationProperties`

До ЛР 9 настройки читались через `@Value("${app.openlibrary.base-url}")` в разных классах. Минусы: настройки разбросаны по коду; опечатка в имени или пустое значение обнаружатся только когда код впервые обратится к нему (возможно, ночью на сервере); значения — строки, их надо разбирать.

`@ConfigurationProperties(prefix = "app")` связывает **все** свойства `app.*` с одним Java-объектом: `app.openlibrary.base-url` → `appProperties.openlibrary().baseUrl()`. Строки сами превращаются в типы: `"10m"` → `Duration`, `"./storage"` → `Path`. С `@Validated` объект проверяется аннотациями Bean Validation **при старте**: если что-то не так, приложение не запускается. Это принцип **fail fast** — упасть сразу и громко, а не работать с неправильными настройками.

### 7.2. Как сделано (`config/AppProperties.java`)

```java
@Validated
@ConfigurationProperties(prefix = "app")
public record AppProperties(
        @Valid @NotNull Jwt jwt,
        @Valid @NotNull Admin admin,
        @Valid @NotNull OpenLibrary openlibrary,
        @Valid @NotNull Storage storage,
        @Valid @NotNull Reports reports,
        @Valid @NotNull Notifications notifications) {

    public record Jwt(
            @NotBlank(message = "задайте переменную окружения JWT_SECRET") String secret,
            @NotNull @DurationMin(minutes = 1) @DurationMax(hours = 24) Duration accessTtl,
            @NotNull @DurationMin(minutes = 1) @DurationMax(days = 90) Duration refreshTtl) {

        @AssertTrue(message = "JWT_SECRET должен быть не короче 32 символов")
        public boolean isSecretLongEnough() { ... secret.length() >= 32 ... }

        @Override public String toString() { return "Jwt[secret=***, ...]"; }   // секрет не попадёт в журнал
    }
    public record OpenLibrary(@NotBlank @URL String baseUrl,
                              @NotNull @DurationMin(millis = 100) @DurationMax(seconds = 30) Duration connectTimeout,
                              ...) {}
    public record Storage(@NotNull Path dir) {}
    public record Reports(@NotBlank String overdueCron) {
        @AssertTrue(message = "неверное cron-выражение Spring (сек мин час день месяц день_недели)")
        public boolean isOverdueCronValid() { return ... CronExpression.isValidExpression(overdueCron); }
    }
    ...
}
```

Разбор:
- **record** — неизменяемый объект: настройки нельзя случайно поменять во время работы.
- Вложенные record'ы повторяют структуру свойств: `app.jwt.*`, `app.admin.*`, `app.openlibrary.*`, `app.storage.*`, `app.reports.*`, `app.notifications.*`.
- `@Valid` на поле — проверять и вложенный объект.
- Ограничение на **каждый** параметр: TTL токена от 1 минуты до 24 часов, тайм-ауты в разумных пределах, URL — настоящий URL, cron — корректное выражение.
- **Длина секрета проверяется методом `@AssertTrue`, а не `@Size` на поле.** При ошибке `@Size` Spring печатает в отчёте об ошибке **само значение**, то есть секрет попал бы в журнал. Метод `isSecretLongEnough` возвращает `boolean`, и в отчёт попадает только `false`.
- `toString()` переопределён (`secret=***`, `password=***`) — секреты не попадут в журнал, даже если объект кто-то залогирует.
- Все компоненты (JWT, Open Library, хранилище, расписания) получают настройки через `AppProperties` вместо `@Value`.

### 7.3. Что будет без переменной

```bash
docker compose run --rm --no-deps -e JWT_SECRET= app
```

Приложение не стартует, и Spring Boot печатает отчёт примерно такого вида:

```
***************************
APPLICATION FAILED TO START
***************************
Description:
Binding to target ... AppProperties failed:
    Property: app.jwt.secret
    Value: ""
    Reason: задайте переменную окружения JWT_SECRET
```

Видно и имя параметра (`app.jwt.secret`), и что делать.

---

## 8. Задание 5. Actuator: здоровье и информация

### 8.1. Теория

**Spring Boot Actuator** — встроенный модуль со служебными адресами `/actuator/*` для эксплуатации: здоровье, метрики, информация о сборке и т. д. Их много, и часть раскрывает внутренности, поэтому открывают только нужные.

**Health** — итоговый статус `UP`/`DOWN`, собранный из **индикаторов**: БД отвечает? места на диске хватает? Можно добавить свой индикатор (`HealthIndicator`).

**Liveness и readiness** — два разных вопроса оркестратора (Docker, Kubernetes):

| Проба | Вопрос | Если `DOWN` |
|---|---|---|
| **liveness** («жив?») | приложение не зависло насмерть? | **перезапустить** контейнер |
| **readiness** («готов?») | можно ли слать ему запросы прямо сейчас? | **не слать** запросы, но не перезапускать |

Пример: во время старта или остановки приложение живо, но не готово. Если упала БД — приложение живо (перезапуск не поможет), но не готово.

### 8.2. Как сделано

Настройки в `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,metrics       # открыто только это (в prod ещё prometheus)
management.endpoint.health.probes.enabled=true                      # /actuator/health/liveness и /readiness
management.endpoint.health.show-details=when-authorized             # детали — только авторизованным
management.endpoint.health.show-components=when-authorized
management.endpoint.health.roles=ADMIN                              # «авторизованный» = ADMIN
management.endpoint.health.group.readiness.include=readinessState,db  # готовность = состояние + БД
```

**Права доступа** (`config/SecurityConfig.java`, API-цепочка: `/actuator/**` добавлен в её `securityMatcher`, поэтому ошибки — 401/403 в ProblemDetail, а не редирект на `/login`):

```java
.requestMatchers(HttpMethod.GET, "/actuator/health", "/actuator/health/**").permitAll()   // всем, без деталей
.requestMatchers(prometheusOnManagementServer).permitAll()                                // доп. задание
.requestMatchers("/actuator/**").hasRole(ADMIN)                                            // остальное — ADMIN
```

Что видят разные пользователи:

```json
// аноним: GET /actuator/health
{"status":"UP"}

// ADMIN с токеном: GET /actuator/health (сокращено)
{"status":"UP","components":{"db":{"status":"UP"},"diskSpace":{"status":"UP"},
 "openLibrary":{"status":"UP","details":{"status":200,"responseTimeMs":184}}}}
```

**Свой индикатор** `service/OpenLibraryHealthIndicator.java`:

```java
@Component
public class OpenLibraryHealthIndicator implements HealthIndicator {
    public Health health() {
        // результат кэшируется на 30 с, чтобы частые пробы не нагружали Open Library
        ...
        int status = restClient.head().uri("/").retrieve().toBodilessEntity().getStatusCode().value();
        return Health.up().withDetail("status", status).withDetail("responseTimeMs", elapsedMillis(start)).build();
        // 5xx → DOWN; ошибка сети или тайм-аут → DOWN с именем ошибки и временем
    }
}
```

- Имя компонента в health берётся из имени класса без `HealthIndicator`: `openLibrary`.
- Показывает `UP`/`DOWN` и **время ответа**.
- **Не влияет на readiness**: в группу readiness входят только `readinessState` и `db`. Если Open Library упал, наша библиотека всё равно работает (каталог, выдачи), просто без сведений о книгах. Нельзя из-за чужого сервиса снимать наш с работы.

**info**: в `pom.xml` у `spring-boot-maven-plugin` включена цель `build-info`. При сборке создаётся `META-INF/build-info.properties`, и `/actuator/info` (только ADMIN) показывает артефакт, версию и время сборки.

**Порт управления.** В prod Actuator вынесен на отдельный порт `9091` (`management.server.port=9091`), который не публикуется на хост. Снаружи эти адреса недоступны, а healthcheck Compose и Prometheus обращаются к нему изнутри сети.

---

## 9. Задание 6. Метрики

### 9.1. Теория

**Метрика** — число, которое меняется со временем и описывает работу системы: сколько запросов, сколько ошибок, сколько миллисекунд. **Micrometer** — библиотека метрик в Spring Boot (как SLF4J для журналов): код пишет метрики в `MeterRegistry`, а отдавать их можно в Prometheus, Datadog и т. д.

| Тип | Что это | Пример в проекте |
|---|---|---|
| **Counter** (счётчик) | только растёт | число выдач, число отказов |
| **Gauge** (датчик) | текущее значение, может расти и падать | сколько выдач на руках сейчас |
| **Timer** (таймер) | число событий + суммарное и максимальное время | время запроса к Open Library |

**Теги** — метки внутри одной метрики, по которым можно разбить значение: `library.loans.issued{category=STUDENT}`. Одна метрика, разные срезы.

### 9.2. Как сделано

| Метрика | Тип | Теги | Где |
|---|---|---|---|
| `library.loans.issued` | Counter | `category`: `STUDENT`, `TEACHER`, `GUEST` | `service/LoanMetrics.issued` |
| `library.loans.rejected` | Counter | `reason`: `overdue`, `limit`, `no_copies` | `service/LoanMetrics.rejected` |
| `library.loans.active` | Gauge | — | `LoanRepository.countByReturnedOnIsNull` |
| `library.openlibrary.requests` | Timer | `outcome`: `success`, `not_found`, `timeout`, `error` | `service/OpenLibraryClient.findByIsbn` |

`service/LoanMetrics.java`:

```java
Gauge.builder(ACTIVE, loans, LoanRepository::countByReturnedOnIsNull)   // при чтении метрики — запрос к БД
        .description("Текущее количество активных выдач")
        .register(registry);

public void issued(ReaderCategory category) {
    Counter counter = issuedCounter(category);
    if (TransactionSynchronizationManager.isSynchronizationActive()) {
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            public void afterCommit() { counter.increment(); }            // только после коммита
        });
    } else {
        counter.increment();
    }
}
```

- **Gauge не хранит число сам**: при каждом чтении метрики он вызывает `countByReturnedOnIsNull()` — `SELECT count(*) FROM loans WHERE returned_on IS NULL`. Значение всегда актуальное.
- **Счётчик выдач растёт только после коммита.** Если выдача откатилась (например, в пакетной выдаче одна книга не прошла и откатились все), счётчик не соврёт.
- Отказы считаются в `LibraryService` перед тем, как бросить исключение правила: `metrics.rejected("limit")` и т. д.
- Все счётчики регистрируются при старте со значением 0, чтобы метрика существовала с первой минуты (иначе графики пусты до первой выдачи).

Timer в `OpenLibraryClient`:

```java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "error";
try {
    Optional<BookDetails> result = fetch(isbn);
    outcome = result.isPresent() ? "success" : "not_found";
    return result;
} catch (ExternalServiceTimeoutException e) {
    outcome = "timeout";
    throw e;
} finally {
    sample.stop(Timer.builder("library.openlibrary.requests").tag("outcome", outcome).register(meterRegistry));
}
```

Каждая попытка (включая повторы `@Retryable` из ЛР 7) измеряется отдельно. Ответ из кэша не измеряется — метод не вызывается.

Проверка:

```bash
docker compose exec -T app wget -qO- localhost:9091/actuator/metrics/library.loans.issued
```

Ответ (пример после трёх выдач):

```json
{"name":"library.loans.issued","description":"Количество выданных книг",
 "measurements":[{"statistic":"COUNT","value":3.0}],
 "availableTags":[{"tag":"category","values":["STUDENT","TEACHER","GUEST"]}]}
```

Срез по тегу: `.../library.loans.issued?tag=category:STUDENT`.

---

## 10. Задание 7. Журналирование и requestId

### 10.1. Теория

На сервере одновременно обрабатываются десятки запросов, и строки журнала от них перемешаны. Если пользователь пишет «у меня ошибка», нужно найти **все строки именно его запроса**. Решение — **идентификатор запроса** (correlation id): уникальная строка, которая есть в каждой строке журнала этого запроса, в ответе и в тексте ошибки.

**MDC** (Mapped Diagnostic Context) — «карман» библиотеки журналирования, привязанный к **текущему потоку**. Положили в MDC `requestId=abc`, и все строки журнала, написанные этим потоком, автоматически получают это поле, без изменения каждого `log.info(...)`.

**Структурированный журнал** — каждая строка в JSON с именованными полями вместо свободного текста. Системы сбора журналов (Elasticsearch, Loki) ищут по полям: «все ошибки пользователя librarian за час». **ECS** (Elastic Common Schema) — стандартные имена полей (`@timestamp`, `log.level`, `message` ...). Spring Boot умеет ECS сам: `logging.structured.format.console=ecs`.

### 10.2. Как сделано (`web/RequestIdFilter.java`)

```java
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)                     // самый первый фильтр — раньше Spring Security
public class RequestIdFilter extends OncePerRequestFilter {
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) {
        String requestId = request.getHeader("X-Request-Id");
        if (requestId == null || !SAFE_ID.matcher(requestId).matches()) {   // [A-Za-z0-9._:-]{1,64}
            requestId = UUID.randomUUID().toString();
        }
        MDC.put("requestId", requestId);
        response.setHeader("X-Request-Id", requestId);
        try {
            chain.doFilter(request, response);           // дальше — Security, контроллер, сервис...
        } finally {
            accessLog.atInfo()
                .addKeyValue("http.method", ...).addKeyValue("url.path", ...)
                .addKeyValue("http.status", ...).addKeyValue("duration.ms", ...).addKeyValue("user.name", ...)
                .log("{} {} {} {} ms requestId={} user={}", ...);   // одна строка на запрос
            MDC.remove("requestId");                      // поток вернётся в пул — карман надо очистить
        }
    }
}
```

По шагам:
1. **`OncePerRequestFilter`** — фильтр, который гарантированно выполняется один раз на запрос (даже при внутренних перенаправлениях на страницу ошибки).
2. Берём `X-Request-Id` от клиента (например, его поставил балансировщик) или генерируем UUID.
3. **Проверяем формат** `[A-Za-z0-9._:-]{1,64}`: иначе злоумышленник мог бы прислать заголовок с переводом строки и подделать строки журнала (log injection).
4. Кладём в MDC и в заголовок ответа.
5. В `finally` пишем **одну строку журнала** на запрос: метод, путь, код, длительность, requestId, пользователь. `finally` — строка будет даже при исключении.
6. Пользователь берётся из атрибута запроса, который ставит маленький фильтр `rememberUser()` внутри цепочек Security (сам `RequestIdFilter` работает раньше Security и пользователя ещё не знает).
7. Очищаем MDC: потоки Tomcat переиспользуются, и следующий запрос иначе получил бы чужой id.

**requestId во всех ошибках.** `web/ApiExceptionHandler` добавляет в каждый `ProblemDetail` свойство `requestId` из MDC:

```json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Книга с ISBN 9780000000000 не найдена в каталоге",
  "instance": "/api/books/9780000000000",
  "requestId": "demo-1"
}
```

Пользователь присылает этот id — по нему в журнале находятся все строки запроса.

**Виртуальные потоки.** Пакетный запрос ЛР 7 выполняется в других потоках, а MDC привязан к потоку. `BookDetailsService` копирует MDC в задачи виртуальных потоков, чтобы строки журнала о запросах к Open Library тоже имели requestId.

**Чего не пишем в журнал:** пароли, токены, заголовок `Authorization`. Строка доступа содержит только метод, путь, код, время, id и имя пользователя. Тест проверяет, что пароль и токен не появляются в журнале.

Пример строки журнала в prod (ECS, сокращено):

```json
{"@timestamp":"2026-12-07T09:15:02.481Z","log.level":"INFO","log.logger":"kg.course.library.access",
 "message":"GET /api/books 200 14 ms requestId=demo-1 user=-","requestId":"demo-1",
 "http.method":"GET","url.path":"/api/books","http.status":200,"duration.ms":14,"user.name":"-"}
```

---

## 11. Задание 8. Корректная остановка (graceful shutdown)

### 11.1. Теория

При обновлении приложения старый контейнер останавливают. `docker compose stop` посылает процессу сигнал **`SIGTERM`** («пожалуйста, завершись»), ждёт заданное время и, если процесс ещё жив, посылает **`SIGKILL`** (убить немедленно). Если приложение по `SIGTERM` сразу умрёт, запросы, которые выполнялись в этот момент, оборвутся: пользователь получит ошибку соединения, а операция может выполниться наполовину.

**Graceful shutdown**: получив `SIGTERM`, приложение **перестаёт принимать новые запросы**, **дожидается текущих** (но не дольше предела) и только потом закрывает пулы соединений и завершается.

### 11.2. Как сделано

```properties
server.shutdown=graceful                          # Tomcat перестаёт принимать новые, ждёт текущие
spring.lifecycle.timeout-per-shutdown-phase=20s   # но не дольше 20 с
```

```yaml
# compose.yaml
stop_grace_period: 30s     # Docker ждёт 30 с до SIGKILL (по умолчанию 10 с — меньше наших 20)
```

```dockerfile
ENTRYPOINT ["java", ...]   # exec-форма: java — процесс №1 и сам получает SIGTERM
```

Все три части нужны вместе: Spring ждёт до 20 с; Docker даёт 30 с; сигнал доходит до Java напрямую.

При остановке readiness становится `DOWN` — балансировщик перестаёт слать новые запросы. Пул потоков миниатюр ЛР 7 тоже дожидается своих задач (`setWaitForTasksToCompleteOnShutdown(true)`).

### 11.3. Проверка

Долгий пакетный запрос ЛР 7 (запросы к Open Library) и сразу остановка:

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:8080/api/books/details/batch \
  -H "Content-Type: application/json" \
  -d '{"isbns":["9785446109149","9785170906302","9785446109606","9785446111012"]}' &
sleep 1
docker compose stop app
wait
```

Запрос возвращает `200`, а в журнале видно `Commencing graceful shutdown. Waiting for active requests to complete` и затем `Graceful shutdown complete`.

---

## 12. Доп. задание. Prometheus и Grafana

### 12.1. Теория

`/actuator/metrics` показывает только **текущее** значение. Чтобы видеть **историю** («сколько запросов в секунду было вчера в 15:00») и графики, нужны:

- **Prometheus** — база временных рядов. Работает по модели **pull**: сам каждые N секунд ходит к приложению за метриками (scrape) и сохраняет их с отметкой времени. Язык запросов — **PromQL**.
- **Grafana** — рисует дашборды (панели с графиками) по данным из Prometheus.

### 12.2. Как сделано

- Зависимость `micrometer-registry-prometheus` открывает `/actuator/prometheus` — все метрики в текстовом формате Prometheus:

```
# HELP library_loans_issued_total Количество выданных книг
# TYPE library_loans_issued_total counter
library_loans_issued_total{category="STUDENT"} 3.0
```

  Точки в имени стали `_`, к счётчику добавился суффикс `_total`.

- `monitoring/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s                    # раз в 15 с
scrape_configs:
  - job_name: library
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["app:9091"]             # порт управления, внутри сети Compose
```

- Prometheus читает метрики **без токена**. Это разрешено только для `GET /actuator/prometheus` на **порту управления** 9091 (правило `prometheusOnManagementServer` в `SecurityConfig` сравнивает `ServletContext`: у порта управления свой Tomcat). Порт 9091 на хост не публикуется. На основном порту 8080 то же самое требует ADMIN.
- `management.metrics.distribution.percentiles-histogram.http.server.requests=true` — для времени HTTP-запросов отдаётся гистограмма, по ней Prometheus считает перцентили.
- Grafana настраивается автоматически (**provisioning**): источник данных Prometheus и дашборд `monitoring/grafana/dashboards/library.json` подключаются при старте контейнера.

### 12.3. Дашборд «Библиотека — ЛР 9»

| Панель | PromQL | Что значит |
|---|---|---|
| RPS | `sum(rate(http_server_requests_seconds_count{job="library"}[1m]))` | запросов в секунду за последнюю минуту |
| p95 времени ответа | `histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket{job="library"}[5m])))` | 95 % запросов быстрее этого времени |
| Доля 5xx | `sum(rate(...{status=~"5.."}[5m])) / sum(rate(...[5m]))` | какая часть ответов — ошибки сервера |
| Выдачи по категориям | `sum by (category) (library_loans_issued_total{job="library"})` | сколько книг выдано студентам, преподавателям, гостям |

- `rate(...[1m])` — скорость роста счётчика за минуту (в секунду).
- **p95** (95-й перцентиль) честнее среднего: среднее скрывает редкие медленные запросы, а p95 показывает, сколько ждут почти все пользователи.

Адреса: Prometheus `http://localhost:9090` (Status → Targets: `library` UP), Grafana `http://localhost:3000` (вход из `GRAFANA_ADMIN_*` в `.env`).

---

## 13. Отклонения от методички

| Методичка | В проекте | Почему |
|---|---|---|
| итоговый образ `eclipse-temurin:21-jre` | `eclipse-temurin:21-jre-alpine` | образ на Ubuntu сам весит 320 МБ, а предел — 300 МБ; Alpine — та же Temurin 21 JRE. Согласовано |
| Actuator на порту приложения | в prod — отдельный порт 9091 | снаружи не виден; Prometheus читает без токена только внутри сети Compose |
| healthcheck приложения по `/actuator/health/readiness` | то же, но на порту 9091 | следствие предыдущего пункта |

---

## 14. Тесты

`./mvnw clean verify` → **335 тестов, 0 ошибок** (в ЛР 8 было 283, добавлено 52). Покрытие строк **86,7 %** (порог 60 %).

| Класс | Что проверяет |
|---|---|
| `config.AppPropertiesTest` | связывание и проверка `AppProperties`: пустые и неверные значения не проходят |
| `config.ProfilesIntegrationTest` | по умолчанию dev; профиль prod, graceful shutdown, ECS-журнал |
| `web.OperationsIntegrationTest` | Actuator (health, пробы, info, права), метрики через REST, `X-Request-Id` в ответе и ProblemDetail, строка журнала, секреты не попадают в журнал |
| `web.ManagementPortIntegrationTest` | Actuator на отдельном порту; безопасность там; prometheus без токена только на порту управления |
| `service.OpenLibraryHealthIndicatorTest` | UP/DOWN, время ответа, кэш |
| `service.LoanMetricsTest` | счётчики по тегам, Gauge, счётчик выдач только после коммита |
| `service.OpenLibraryClientTest` | + Timer с тегом outcome |
| `service.BookDetailsServiceTest` | + перенос MDC в виртуальные потоки |
| `security.SecurityMatrixTest` | + строки Actuator в матрице «роль — адрес — код» |

---

## 15. План показа на 7–10 минут

1. Показать `Dockerfile` (два этапа, порядок слоёв, `USER spring`) и `compose.yaml` (healthcheck, `depends_on`, тома).
2. Запуск с нуля:

   ```bash
   cp .env.example .env    # заполнить секреты
   docker compose up --build -d
   docker compose ps       # db и app — healthy
   ```

3. Образ и пользователь:

   ```bash
   docker images library-app                    # 289 МБ
   docker run --rm --entrypoint id library-app  # uid=10001(spring)
   ```

4. Пробы здоровья (порт управления 9091 доступен только внутри контейнера):

   ```bash
   docker compose exec -T app wget -qO- localhost:9091/actuator/health
   docker compose exec -T app wget -qO- localhost:9091/actuator/health/liveness
   docker compose exec -T app wget -qO- localhost:9091/actuator/health/readiness
   ```

5. Сделать 2–3 выдачи в веб-интерфейсе (`http://localhost:8080/loans`), потом метрику:

   ```bash
   docker compose exec -T app wget -qO- localhost:9091/actuator/metrics/library.loans.issued
   ```

6. requestId:

   ```bash
   curl -i localhost:8080/api/books/9780000000000 -H "X-Request-Id: demo-1"
   docker compose logs app | grep demo-1
   ```

   В ответе заголовок `X-Request-Id: demo-1` и `"requestId":"demo-1"` в ProblemDetail, в журнале — JSON-строка с тем же id.

7. Без секрета не стартует:

   ```bash
   docker compose run --rm --no-deps -e JWT_SECRET= app
   ```

8. Graceful shutdown — команды из раздела 11.3.
9. Данные переживают перезапуск: `docker compose down`, `docker compose up -d`, книги и обложки на месте.
10. Grafana `http://localhost:3000` → дашборд «Библиотека — ЛР 9».

---

## 16. Вопросы преподавателя и ответы

**Чем контейнер отличается от виртуальной машины?**
У виртуальной машины своё ядро ОС и эмулированное железо — гигабайты и минуты на запуск. Контейнер — изолированный процесс на ядре хоста: мегабайты и секунды.

**Чем образ отличается от контейнера?**
Образ — неизменяемый шаблон (как класс), контейнер — запущенный экземпляр образа (как объект).

**Зачем многоэтапная сборка?**
Для сборки нужны JDK и Maven, для запуска — только JRE. Второй этап берёт из первого только готовые файлы, поэтому образ меньше (289 МБ) и в нём нет лишних инструментов.

**Зачем раскладывать jar на слои?**
Docker кэширует слои. Библиотеки меняются редко и лежат в нижних слоях, наш код — в верхнем. Правка одного класса пересобирает только верхний слой: 12,6 с вместо 211 с, и на сервер скачивается только он.

**Почему не root?**
Если в приложении найдут уязвимость, взломщик получит права пользователя процесса. От root внутри контейнера проще выбраться на хост и навредить.

**Зачем healthcheck и `condition: service_healthy`?**
Контейнер БД запускается за секунду, а принимает подключения позже. Без проверки приложение стартовало бы раньше БД и упало. `pg_isready` подтверждает готовность.

**Почему данные не пропадают после `docker compose down`?**
Они лежат в именованных томах (`library-db-data`, `library-storage`), а не в файловой системе контейнера. Удаляет тома только `down -v`.

**Как контейнер приложения находит БД?**
Compose создаёт общую сеть, в ней сервис доступен по имени: `jdbc:postgresql://db:5432/library`.

**Где секреты и почему не в git?**
В файле `.env`, который читает Compose (`env_file`). Он в `.gitignore`. В репозитории только `.env.example` с пустыми значениями и описанием.

**Что такое профиль Spring?**
Именованный набор настроек `application-<профиль>.properties`, который загружается поверх общих при `SPRING_PROFILES_ACTIVE=<профиль>`. У нас dev (SQL, debug, Swagger) и prod (INFO, JSON-журнал, без Swagger).

**Зачем `AppProperties` вместо `@Value`?**
Все настройки в одном месте и с типами (`Duration`, `Path`), а не строки. Они проверяются при старте: с ошибкой приложение не запустится и назовёт параметр. Так проще тестировать.

**Почему длина секрета проверяется методом, а не `@Size`?**
При нарушении `@Size` Spring печатает значение поля в отчёте об ошибке — секрет попал бы в журнал. Метод `@AssertTrue` возвращает `boolean`, в отчёт попадает только `false`.

**Чем liveness отличается от readiness?**
Liveness — «не завис ли насмерть»: если `DOWN`, контейнер перезапускают. Readiness — «можно ли слать запросы сейчас»: если `DOWN`, запросы не шлют, но не перезапускают (например, во время старта или когда недоступна БД).

**Почему Open Library не влияет на readiness?**
Это чужой сервис. Если он упал, каталог и выдачи у нас работают. Снимать нашу библиотеку с работы из-за чужого сбоя нельзя.

**Кто видит детали health?**
Все видят только `{"status":"UP"}`. Компоненты (БД, диск, Open Library) — только ADMIN. Остальные адреса Actuator — только ADMIN.

**Чем Counter отличается от Gauge?**
Counter только растёт (число выдач за всё время). Gauge показывает текущее значение и может уменьшаться (книг на руках сейчас).

**Почему счётчик выдач увеличивается после коммита?**
Чтобы откатившаяся выдача не была посчитана. Увеличение регистрируется как `TransactionSynchronization.afterCommit`.

**Что такое MDC?**
Контекст журнала, привязанный к потоку. Положили `requestId` в MDC — он попадает во все строки журнала этого потока без изменения кода логирования. В конце запроса MDC очищается, потому что поток переиспользуется.

**Зачем проверять формат `X-Request-Id` от клиента?**
Иначе можно прислать заголовок с переводом строки или очень длинный и подделать или засорить журнал. Неподходящий id заменяется на новый UUID.

**Что такое graceful shutdown?**
По `SIGTERM` приложение перестаёт принимать новые запросы и дожидается текущих (до 20 с), потом завершается. Docker ждёт 30 с до `SIGKILL`. Exec-форма `ENTRYPOINT` нужна, чтобы сигнал дошёл до Java.

**Почему Prometheus сам ходит за метриками (pull), а не приложение отправляет?**
Prometheus сам решает, кого и как часто опрашивать, и сразу видит, что цель недоступна. Приложению не нужно знать адрес Prometheus.

**Что такое p95?**
95-й перцентиль: 95 % запросов выполнились быстрее этого времени. Честнее среднего, которое прячет редкие медленные запросы.

---

## 17. Словарь терминов

| Термин | Простыми словами |
|---|---|
| Образ (image) | неизменяемая упаковка программы со всем окружением |
| Контейнер | запущенный образ, изолированный процесс |
| Слой | результат одной инструкции Dockerfile, кэшируется |
| Многоэтапная сборка | один этап собирает, другой берёт только результат |
| Compose | описание нескольких контейнеров в одном файле |
| Том (volume) | хранилище данных вне контейнера |
| Healthcheck | команда проверки готовности сервиса |
| Профиль | набор настроек для режима (dev, prod) |
| Fail fast | упасть при старте, а не работать с неправильными настройками |
| Actuator | служебные адреса Spring Boot для эксплуатации |
| Liveness / readiness | «жив ли» / «готов ли принимать запросы» |
| Micrometer | библиотека метрик Spring Boot |
| Counter / Gauge / Timer | растущий счётчик / текущее значение / время событий |
| Тег метрики | метка для разбиения метрики на срезы |
| MDC | контекст журнала, привязанный к потоку |
| Correlation id (`X-Request-Id`) | общий идентификатор всех записей одного запроса |
| ECS | стандартный JSON-формат журнала от Elastic |
| SIGTERM / SIGKILL | вежливая просьба завершиться / немедленное убийство процесса |
| Graceful shutdown | завершение с ожиданием текущих запросов |
| Prometheus | база временных рядов, сама собирает метрики (pull) |
| PromQL | язык запросов Prometheus |
| Grafana | дашборды с графиками |
| p95 | время, быстрее которого выполнились 95 % запросов |
