# Как защитить ЛР 9: объяснение простыми словами

Этот файл — шпаргалка к защите. Он с нуля объясняет, что сделано, как это работает внутри и что сказать преподавателю.
Подробности лежат в [LAB9_COMPLETE_GUIDE.md](LAB9_COMPLETE_GUIDE.md) и [API_EXAMPLES.md](API_EXAMPLES.md). Ответы на контрольные вопросы — в [LAB9_ANSWERS.md](LAB9_ANSWERS.md).

## Содержание
1. [Главная мысль за 30 секунд](#1-главная-мысль-за-30-секунд)
2. [Картина целиком](#2-картина-целиком)
3. [Задание 1. Dockerfile](#3-задание-1-dockerfile)
4. [Задание 2. Docker Compose](#4-задание-2-docker-compose)
5. [Задание 3. Профили](#5-задание-3-профили)
6. [Задание 4. AppProperties](#6-задание-4-appproperties)
7. [Задание 5. Actuator и health](#7-задание-5-actuator-и-health)
8. [Задание 6. Метрики](#8-задание-6-метрики)
9. [Задание 7. Журналирование и requestId](#9-задание-7-журналирование-и-requestid)
10. [Задание 8. Корректная остановка](#10-задание-8-корректная-остановка)
11. [Доп. задание. Prometheus и Grafana](#11-доп-задание-prometheus-и-grafana)
12. [План показа на 5–7 минут](#12-план-показа-на-57-минут)
13. [Вопросы, которые могут задать](#13-вопросы-которые-могут-задать)

---

## 1. Главная мысль за 30 секунд

> «В ЛР 9 я подготовил библиотеку к работе на сервере. Приложение собирается в Docker-образ размером 289 МБ и одной командой `docker compose up --build` поднимается вместе с PostgreSQL — даже на машине без Java.
> Настройки разделены на профили dev и prod и собраны в один проверяемый класс `AppProperties`: без секрета приложение не стартует и называет недостающую переменную.
> Через Actuator видно здоровье приложения, БД и Open Library, есть свои метрики выдач. Каждый запрос получает `requestId`, который виден в журнале и в ошибках.
> При остановке приложение дожидается текущих запросов. В доп. задании метрики собирает Prometheus, а Grafana рисует дашборд».

Главная суть: **бизнес-логика почти не менялась — менялось то, как приложение собирается, запускается, настраивается и наблюдается**.

## 2. Картина целиком

```
docker compose up --build
   │
   ├── db (postgres:17)          healthcheck: pg_isready        том library-db-data
   │        ▲ condition: service_healthy
   ├── app (наш образ, профиль prod)
   │        порт 8080 — API и веб
   │        порт 9091 — Actuator (только внутри сети Compose)      том library-storage
   │        healthcheck: /actuator/health/readiness
   ├── prometheus  ── каждые 15 с забирает app:9091/actuator/prometheus
   └── grafana     ── строит графики по данным Prometheus
```

| Файл | Что в нём |
|---|---|
| `Dockerfile`, `.dockerignore` | как собрать образ |
| `mvnw`, `.mvn/` | Maven Wrapper: сборка без установленного Maven |
| `compose.yaml` | все сервисы, тома, healthcheck |
| `.env.example` | список переменных окружения с описанием (сам `.env` в git не попадает) |
| `application-dev.properties`, `application-prod.properties` | профили |
| `config/AppProperties.java` | все настройки `app.*` с проверками |
| `service/OpenLibraryHealthIndicator.java` | здоровье Open Library |
| `service/LoanMetrics.java` | метрики выдач |
| `web/RequestIdFilter.java` | `requestId` и строка журнала на каждый запрос |
| `monitoring/` | настройки Prometheus и дашборд Grafana |

## 3. Задание 1. Dockerfile

Образ собирается **в два этапа** (multi-stage):

```dockerfile
FROM eclipse-temurin:21-jdk AS build          # этап 1: полный JDK, есть компилятор
COPY mvnw pom.xml ./                           # сначала только pom.xml
RUN ./mvnw dependency:go-offline               # зависимости — отдельный слой, кэшируется
COPY src src                                   # потом исходники
RUN ./mvnw package -DskipTests && \
    java -Djarmode=tools -jar app.jar extract --layers --launcher   # jar → 4 слоя

FROM eclipse-temurin:21-jre-alpine             # этап 2: только JRE, без компилятора и Maven
RUN adduser ... spring                         # обычный пользователь uid 10001
COPY --from=build .../dependencies/ ./         # слои от редко меняющихся
COPY --from=build .../spring-boot-loader/ ./
COPY --from=build .../snapshot-dependencies/ ./
COPY --from=build .../application/ ./          # к часто меняющимся (наш код)
USER spring
ENTRYPOINT ["java", ..., "org.springframework.boot.loader.launch.JarLauncher"]
```

Что сказать:
- **Два этапа**: в итоговый образ не попадают JDK, Maven и исходники. Остаются JRE и приложение, поэтому 289 МБ.
- **Слои.** Docker кэширует каждый слой. Зависимости (библиотеки Spring и др.) меняются редко и лежат в нижних слоях. Поменял один класс — пересобирается только верхний слой `application`. Первая сборка заняла 211 с, после правки одного класса — 12,6 с.
- **Не root.** Если приложение взломают, у атакующего будут права обычного пользователя, а не администратора контейнера.
- **Alpine, а не Ubuntu.** Образ `21-jre` на Ubuntu сам весит 320 МБ, а предел методички — 300 МБ. Отклонение согласовано.
- **exec-форма `ENTRYPOINT`**: java становится процессом номер 1 и сама получает сигнал остановки (нужно для задания 8).

## 4. Задание 2. Docker Compose

- `depends_on: db: condition: service_healthy` — приложение стартует только когда healthcheck БД (`pg_isready`) ответил «готова». Без этого приложение могло бы стартовать раньше БД и упасть.
- Внутри сети Compose БД доступна по имени сервиса: `jdbc:postgresql://db:5432/library`.
- Секреты (`DB_PASSWORD`, `JWT_SECRET`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`) берутся из `.env` через `env_file`. В git лежит только `.env.example` с описанием.
- Именованные тома: `library-db-data` (данные PostgreSQL) и `library-storage` (обложки и отчёты ЛР 7). Они переживают `docker compose down` и пересборку. Удаляет их только `down -v`.

## 5. Задание 3. Профили

Spring Boot сначала читает `application.properties`, потом поверх него — `application-{профиль}.properties`.

| | dev | prod |
|---|---|---|
| SQL в журнале | да (`show-sql`) | нет |
| Уровень журнала `kg.course.library` | DEBUG | INFO |
| Swagger и `/v3/api-docs` | включены | выключены |
| Формат журнала | обычный текст | JSON (ECS) |
| Actuator | на 8080 | на отдельном порту 9091 |

Профиль выбирает переменная `SPRING_PROFILES_ACTIVE`. В контейнере стоит `prod`. Тест `ProfilesIntegrationTest` проверяет настройки профилей.

## 6. Задание 4. AppProperties

Раньше настройки читались по одной через `@Value("${...}")` в разных классах. Теперь все `app.*` собраны в один record:

```java
@ConfigurationProperties(prefix = "app")
@Validated
public record AppProperties(@Valid @NotNull Jwt jwt, @Valid @NotNull Admin admin,
                            @Valid @NotNull OpenLibrary openlibrary, ...) {
    public record Jwt(
        @NotBlank(message = "задайте переменную окружения JWT_SECRET") String secret,
        @NotNull @DurationMin(minutes = 1) @DurationMax(hours = 24) Duration accessTtl, ...) {

        @AssertTrue(message = "JWT_SECRET должен быть не короче 32 символов")
        public boolean isSecretLongEnough() { ... }
    }
}
```

- При старте Spring заполняет record из `application.properties` и переменных окружения и **проверяет** аннотации Bean Validation.
- Нарушение — приложение не стартует и печатает понятное сообщение: «задайте переменную окружения JWT_SECRET».
- Длина секрета проверяется методом, а не `@Size` на поле: иначе Spring напечатал бы сам секрет в отчёте об ошибке старта.
- `toString()` переопределён и прячет секреты (`secret=***`), чтобы они не попали в журнал.
- `@Value` в проекте больше нет: компоненты получают `AppProperties` через конструктор.

## 7. Задание 5. Actuator и health

Actuator — встроенный модуль Spring Boot со служебными адресами. Открыты только `health`, `info`, `metrics` (в prod ещё `prometheus`).

- `/actuator/health/liveness` — «процесс жив». Если нет, контейнер перезапускают.
- `/actuator/health/readiness` — «готов принимать запросы»: приложение + БД. Если нет, запросы на него не направляют.
- `OpenLibraryHealthIndicator` показывает UP/DOWN и время ответа Open Library. В readiness он **не входит**: если упал внешний сервис, библиотека всё равно работает (выдачи, каталог).
- `info` — версия и время сборки (`build-info` в `spring-boot-maven-plugin`).
- Права: статус health видят все, детали (БД, Open Library, диск) и остальные адреса — только ADMIN.
- В prod Actuator вынесен на порт 9091, который не публикуется на хост. Снаружи его не видно, а Prometheus внутри сети Compose читает его без токена.
- Healthcheck контейнера `app` в Compose опрашивает `/actuator/health/readiness`.

## 8. Задание 6. Метрики

Метрики регистрируются через `MeterRegistry` (Micrometer):

| Метрика | Тип | Что значит |
|---|---|---|
| `library.loans.issued{category}` | Counter | сколько выдано, по категориям читателей |
| `library.loans.rejected{reason}` | Counter | сколько отказов: `overdue`, `limit`, `no_copies` |
| `library.loans.active` | Gauge | сколько книг сейчас на руках (считается при чтении метрики) |
| `library.openlibrary.requests{outcome}` | Timer | время обращений к Open Library: `success`, `not_found`, `timeout`, `error` |

**Counter** только растёт. **Gauge** — текущее значение, может расти и падать. **Timer** считает число вызовов и их длительность.

Посмотреть: `/actuator/metrics/library.loans.issued?tag=category:STUDENT`.

## 9. Задание 7. Журналирование и requestId

`RequestIdFilter` (`OncePerRequestFilter`) на каждый запрос:
1. берёт заголовок `X-Request-Id` от клиента (если он безопасный) или создаёт новый UUID;
2. кладёт его в **MDC** (`MDC.put("requestId", ...)`), и все строки журнала этого запроса автоматически получают `requestId`;
3. возвращает его в заголовке ответа `X-Request-Id`;
4. после ответа пишет **одну строку**: метод, путь, код, время в мс, requestId, пользователь;
5. в `finally` убирает значение из MDC: поток вернётся в пул и будет обслуживать другой запрос.

`ApiExceptionHandler` добавляет `requestId` в каждый ProblemDetail. Если пользователь присылает ошибку, по `requestId` находятся все строки журнала этого запроса.

В prod журнал пишется в формате JSON ECS (`logging.structured.format.console=ecs`), его удобно разбирать системами сбора логов. Пароли, токены и заголовок `Authorization` не пишутся.

## 10. Задание 8. Корректная остановка

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
```
При `docker compose stop` Docker шлёт процессу SIGTERM. Spring перестаёт принимать новые запросы, но до 20 с ждёт, пока закончатся текущие. В Compose стоит `stop_grace_period: 30s`: Docker ждёт 30 с и только потом убивает процесс (SIGKILL). 30 > 20, поэтому приложение успевает закончить.

Проверка: запустить долгий batch-запрос ЛР 7 и сразу выполнить `docker compose stop app` — запрос возвращает `HTTP 200`.

## 11. Доп. задание. Prometheus и Grafana

- Зависимость `micrometer-registry-prometheus` открывает `/actuator/prometheus` — все метрики в текстовом формате Prometheus.
- Prometheus каждые 15 с забирает метрики с `app:9091` и хранит историю.
- Grafana берёт данные из Prometheus. Дашборд «Библиотека — ЛР 9»: запросы в секунду (RPS), 95-й перцентиль времени ответа (p95), доля ответов 5xx, выдачи по категориям.
- Адреса: Prometheus `http://localhost:9090/targets` (цель `app` должна быть UP), Grafana `http://localhost:3000`.

## 12. План показа на 5–7 минут

1. Показать `Dockerfile`, рассказать про два этапа и слои.
2. `docker compose up --build -d`, затем `docker compose ps` — у `db` и `app` статус `healthy`.
3. `docker images library-app` — размер 289 МБ. `docker run --rm --entrypoint id library-app` — пользователь `spring`, не root.
4. `docker compose exec -T app wget -qO- localhost:9091/actuator/health/readiness` → `{"status":"UP"}`.
5. Сделать несколько выдач и открыть метрику: `docker compose exec -T app wget -qO- localhost:9091/actuator/metrics/library.loans.issued`.
6. Сделать запрос, который вернёт ошибку (например, несуществующий ISBN), — в ответе есть `requestId`. Затем `docker compose logs app | grep <requestId>` — найти строку журнала.
7. Показать, что без секрета приложение не стартует: `docker compose run --rm --no-deps -e JWT_SECRET= app` → «задайте переменную окружения JWT_SECRET».
8. Открыть Grafana и дашборд.
9. `docker compose down`, затем снова `up -d` — книги и обложки на месте (тома).

## 13. Вопросы, которые могут задать

**Чем образ отличается от контейнера?** Образ — неизменяемый шаблон (как класс). Контейнер — запущенный экземпляр образа (как объект). Из одного образа можно запустить много контейнеров.

**Зачем многоэтапная сборка?** Для сборки нужны JDK и Maven, для запуска — только JRE. Второй этап берёт из первого только готовые файлы, поэтому образ меньше и безопаснее.

**Почему зависимости копируются раньше кода?** Если слой изменился, Docker пересобирает его и все слои выше. Код меняется часто, зависимости — редко. Если зависимости ниже, они берутся из кэша.

**Чем liveness отличается от readiness?** Liveness: «жив ли процесс» — если нет, перезапустить. Readiness: «можно ли слать запросы» — если нет, не слать, но и не перезапускать. Если упала БД, readiness будет DOWN, а liveness — UP.

**Почему Open Library не входит в readiness?** Это внешний необязательный сервис. Если включить его в readiness, падение чужого сайта выключило бы всю нашу библиотеку.

**Что такое MDC?** Mapped Diagnostic Context — набор значений, привязанный к текущему потоку. Журнал сам добавляет эти значения в каждую строку. Поэтому `requestId` есть во всех строках запроса, хотя его не передают в каждый метод.

**Зачем `AppProperties` вместо `@Value`?** Все настройки в одном месте и с типами (`Duration`, а не строка). Ошибка находится при старте, а не когда код впервые прочитает значение. Так проще тестировать.

**Что будет, если `JWT_SECRET` короче 32 символов?** Приложение не стартует: для подписи HMAC SHA-256 нужен ключ не меньше 256 бит (32 байта).

**Counter или Gauge для активных выдач?** Gauge: число активных выдач растёт при выдаче и падает при возврате, а Counter умеет только расти.
