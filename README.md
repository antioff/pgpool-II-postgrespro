# pgpool-II-postgrespro: gear-репозиторий pgpool-II для сборок PostgreSQL под 1С (ALT Linux p11, AltLinux)

pgpool-II (www.pgpool.net): пул соединений, балансировка и отказоустойчивость
для PostgreSQL. Здесь он собирается для серверов под 1С: для обычных
PostgreSQL 14-18 из p11 есть официальные пакеты `postgresqlNN-pgpool-II`,
поэтому наших вариантов под них нет (решение 18.12.2026, как с wal-g), а для
`postgresqlNN-1C` и Postgres Pro 1C официальных нет.

| Вариант (`.gear/variants`) | Пакет | Сервер |
|---|---|---|
| `postgresql17-1C` | `postgresql17-1C-pgpool-II` | PostgreSQL 17 для 1С из p11 |
| `postgresql18-1C` | `postgresql18-1C-pgpool-II` | PostgreSQL 18 для 1С из p11 |
| `postgrespro-1c-18` | `postgrespro-1c-18-pgpool-II` | Postgres Pro 1C 18 (repo.postgrespro.ru) |

Spec умеет и `pgver=postgresqlNN` (если понадобится, строка в `.gear/variants`).

## Описание программы

### Что это и для чего

pgpool-II стоит между приложением и серверами PostgreSQL:

- держит готовые соединения, чтобы не создавать их каждый раз;
- отправляет запросы на чтение репликам, а запись ведущему серверу;
- замечает отказ сервера и запускает скрипт переключения;
- вместе с watchdog и общим адресом сам переживает отказ одного из узлов pgpool.

Для 1С: платформа работает в транзакциях и с временными таблицами, поэтому
чтение почти всё идёт на ведущий сервер. Главная польза здесь отказоустойчивость, а
не ускорение.

### Установка

От root, пакет под свой сервер PostgreSQL:

```bash
apt-get update && apt-get install postgresql18-1C-pgpool-II
```

### Настройка

| Файл | Что в нём |
|---|---|
| `/etc/pgpool/pgpool.conf` | основные настройки |
| `/etc/pgpool/pool_hba.conf` | кто может подключаться к pgpool |
| `/etc/pgpool/pcp.conf` | пользователи команд `pcp_*` |
| `/etc/pgpool/pool_passwd` | пароли пользователей базы, создаёт `pg_md5` или `pg_enc` |
| `/etc/pgpool/failover.sh`, `follow_primary.sh` | скрипты переключения: проверить и поправить под себя |
| `/etc/sysconfig/pgpool` | ключи запуска службы |

Минимум для двух серверов с потоковой репликацией в `pgpool.conf`:

```ini
listen_addresses = '*'
port = 9999
backend_clustering_mode = streaming_replication

backend_hostname0 = 'pg1'
backend_port0 = 5432
backend_weight0 = 1
backend_hostname1 = 'pg2'
backend_port1 = 5432
backend_weight1 = 1

sr_check_user = 'pgpool'
health_check_user = 'pgpool'
health_check_period = 10
enable_pool_hba = on
```

Пользователь `pgpool` создаётся на ведущем сервере, ему нужна роль `pg_monitor`.

Пользователь для команд `pcp_*`: получить хеш и вписать строку `имя:хеш` в
`pcp.conf`:

```bash
pg_md5 -p
```

### Как пользоваться

1. Настроить репликацию PostgreSQL, pgpool её не создаёт.
2. Заполнить настройки, включить службу (от root):

```bash
systemctl enable --now pgpool
```

3. Подключить приложение к порту 9999 вместо 5432.
4. Проверить `SHOW pool_nodes`.

### Примеры

Состояние серверов глазами pgpool:

```bash
psql -h localhost -p 9999 -U postgres -c 'SHOW pool_nodes'
```

Вывести второй сервер на обслуживание и вернуть:

```bash
pcp_detach_node -h localhost -p 9898 -U pcpadmin -n 1
pcp_attach_node -h localhost -p 9898 -U pcpadmin -n 1
```

Записать пароль пользователя базы (вход MD5):

```bash
pg_md5 -m -u ПОЛЬЗОВАТЕЛЬ -p
```

### Быстрые команды

| Задача | Команда |
|---|---|
| состояние службы | `systemctl status pgpool` |
| применить настройки (от root) | `systemctl reload pgpool` |
| журнал | `journalctl -u pgpool -e` |
| сколько узлов | `pcp_node_count -h localhost -U pcpadmin` |
| сведения об узле 0 | `pcp_node_info -h localhost -U pcpadmin -n 0` |
| состояние watchdog | `pcp_watchdog_info -h localhost -U pcpadmin` |
| число процессов | `pcp_proc_count -h localhost -U pcpadmin` |

Часть параметров (порт, число процессов) применяется только после
`systemctl restart pgpool`.

### Что проверено

Служба, пути, состав команд и порты по умолчанию сверены с пакетом. Настройка
двух серверов и переключение приведены по документации pgpool-II и не
проверялись.

## Что внутри

| Путь | Что это |
|---|---|
| `pgpool-II.spec` | spec (основа: пакет ALT, Alexei Takaseev); `@pgver@` из тега варианта; `PG_NUM`, `PG_1C`, `PG_PRO` выводятся из него |
| `pgpool-II/` | содержимое архива pgpool-II-<версия>.tar.gz (ветка `upstream`, тег `v<версия>`) |
| `pgpool.service`, `pgpool.init`, `pgpool.sysconfig`, `pgpool.tmpfiles` | юнит systemd, init-скрипт, настройки, каталог `/run/pgpool` |
| `.gear/rules` | tar из тега `v@version@`, патч между ним и `main`, копии служебных файлов |
| `.gear/variants` | варианты сборки для `build-gear.sh` |
| `update-sources.sh` | обновление из выпуска pgpool.net (`-c`: ещё коммит, сборка и выкладка) |
| `pgpro_repo.sh` | подключает репозиторий Postgres Pro 1C 18 на целевой системе (запуск от root) |

Документация (html, man) берётся готовой из архива: пересборка через
openjade в p11 падает (предел NAMELEN 44).

## Сборка и выкладка

```bash
~/aflinux/git/RPM/build-gear.sh pgpool-II-postgrespro
```

Для каждого варианта `build-gear.sh` ставит на HEAD тег
`<вариант>-<Version>-<Release>` (`gear-create-tag -s pgver=...`), собирает
его в hasher `~/hasher_p11` (Postgres Pro: с `~/apt/apt.conf.p11-pgpro.x86_64`,
p11 + repo.postgrespro.ru/1c/1c-18) и кладёт rpm в
`~/aflinux/repo/x86_64/RPMS.aflinux`, src.rpm в
`~/aflinux/repo/srpm`. Если тег уже стоит на другом коммите,
поднимите `Release`. Только один вариант:
`VARIANTS="postgresql18-1C" ~/aflinux/git/RPM/build-gear.sh pgpool-II-postgrespro`.

Вручную:

```bash
cd ~/aflinux/git/RPM/pgpool-II-postgrespro
gear-create-tag -n postgrespro-1c-18-4.7.2-alt2 -s pgver=postgrespro-1c-18
gear -t postgrespro-1c-18-4.7.2-alt2 --hasher -- hsh --apt-config=$HOME/apt/apt.conf.p11-pgpro.x86_64 --no-sisyphus-check ~/hasher_p11
```

## Обновление

Версии: `Version` = версия pgpool-II, `Release: alt<N>`; новая версия: N = 1,
правка только spec или служебных файлов: N+1 и запись в `%changelog`.

### Скриптом

```bash
cd ~/aflinux/git/RPM/pgpool-II-postgrespro
./update-sources.sh            # самая новая версия (теги V4_x_y в git.postgresql.org/git/pgpool2.git)
./update-sources.sh -v 4.7.4   # конкретная версия
./update-sources.sh -c         # то же + gear-commit, сборка и выкладка
```

### Вручную

1. Скачать `https://www.pgpool.net/source/pgpool-II-<версия>.tar.gz` (если pgpool.net обрывает загрузку: тот же архив `https://deb.debian.org/debian/pool/main/p/pgpool2/pgpool2_<версия>.orig.tar.gz`, sha256 в `.dsc` там же; скриптом `./update-sources.sh -f АРХИВ`).
2. `git switch upstream`, `gear-update -f -t tar pgpool-II-<версия>.tar.gz pgpool-II`,
   `git commit`, `git tag v<версия>`.
3. `git switch main && git merge upstream && gear-store-tags -ac`.
4. В spec `Version`, `Release: alt1`, `add_changelog -e "- <версия>" pgpool-II.spec`.
5. `gear-commit`, `../build-gear.sh pgpool-II-postgrespro`.

## Что встроено и почему

- `src/parser`: парсер SQL из PostgreSQL, часть pgpool-II, отдельно не
  поставляется; остаётся.
- libmemcached, OpenSSL, PAM: системные; libpq и libecpg: от того же
  сервера (`libpq5-NN-1C-devel`, `libecpg6-NN-1C-devel` или
  `postgrespro-1c-18-devel`).
