'''
Это блок с запросами SQL (в рамках проекта используем SQLite)
Постарался расписать максмаильно подробно все запросы,
что в целом было понятно. Возможно местами команды корявые,
но вроде в целом за время работы сайта ничего не падало.
'''

# ================================================
# Схема базы данных
# ================================================


# создаёт таблицы при первом запуске
SCHEMA = """
CREATE TABLE IF NOT EXISTS sites (
  id INTEGER PRIMARY KEY,               -- id сайта
  name TEXT NOT NULL,                   -- название
  url TEXT NOT NULL UNIQUE,             -- адрес (уникальный)
  created_at TEXT NOT NULL              -- когда добавили
);

CREATE TABLE IF NOT EXISTS checks (
  id INTEGER PRIMARY KEY,
  site_id INTEGER NOT NULL,             -- какой сайт проверяли
  checked_at TEXT NOT NULL,             -- время проверки
  status TEXT NOT NULL,                 -- UP / SLOW / DOWN
  http_code INTEGER,                    -- код ответа (200, 404...)
  latency_ms INTEGER,                   -- задержка в мс
  detail TEXT,                          -- короткое описание
  FOREIGN KEY(site_id) REFERENCES sites(id)
);

CREATE TABLE IF NOT EXISTS site_state (
  site_id INTEGER PRIMARY KEY,        -- уникальный идентификатор сайта
  status TEXT NOT NULL,
  http_code INTEGER,
  latency_ms INTEGER,
  checked_at TEXT NOT NULL,
  detail TEXT,
  FOREIGN KEY(site_id) REFERENCES sites(id)
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  site_id INTEGER NOT NULL,
  ts TEXT NOT NULL,                       -- когда сменился статус
  old_status TEXT,                        -- был
  new_status TEXT NOT NULL,               -- стал
  http_code INTEGER,
  latency_ms INTEGER,
  detail TEXT,
  FOREIGN KEY(site_id) REFERENCES sites(id)
);
"""



# ================================================
# SQL-запросы для сайтов
# ================================================

SITE_BY_URL = "SELECT id, name, url FROM sites WHERE url=?"                 # найти сайт по url
SITE_BY_ID = "SELECT id, name, url FROM sites WHERE id=?"                   # найти сайт по id
SITE_EXISTS = "SELECT 1 FROM sites WHERE id=?"                              # есть ли сайт
SITES_ALL = "SELECT id, name, url FROM sites ORDER BY id"                   # все сайты

SITE_INSERT = "INSERT INTO sites(name, url, created_at) VALUES (?,?,?)"     # добавить сайт


# ================================================
# SQL-запросы для проверок и статусов
# ================================================

LAST_STATUS = "SELECT status FROM site_state WHERE site_id=?"  # последний статус

# записать одну проверку
CHECK_INSERT = (
    "INSERT INTO checks(site_id, checked_at, status, http_code, latency_ms, detail) "
    "VALUES (?,?,?,?,?,?)"
)


# обновить текущий статус (или вставить, если ещё нет)
STATE_UPSERT = """
INSERT INTO site_state(site_id, status, http_code, latency_ms, checked_at, detail)
VALUES (?,?,?,?,?,?)
ON CONFLICT(site_id) DO UPDATE SET
  status=excluded.status, http_code=excluded.http_code,
  latency_ms=excluded.latency_ms, checked_at=excluded.checked_at,
  detail=excluded.detail
"""



# событие смены статуса (UP -> DOWN или любая другая смена статуса)
EVENT_INSERT = (
    "INSERT INTO events(site_id, ts, old_status, new_status, http_code, latency_ms, detail) "
    "VALUES (?,?,?,?,?,?,?)"
)


# сайты + их текущий статус (для дашборда)
ALL_STATES = """
SELECT s.id, s.name, s.url, st.status, st.http_code, st.latency_ms, st.checked_at, st.detail
FROM sites s LEFT JOIN site_state st ON st.site_id=s.id
ORDER BY s.id
"""

COUNT_CHECKS = "SELECT COUNT(*) AS n FROM checks"  # сколько всего проверок



# сколько % времени сайт был не DOWN за сутки
UPTIME_24H = """
SELECT COUNT(*) AS total,
       SUM(CASE WHEN status!='DOWN' THEN 1 ELSE 0 END) AS ok
FROM checks
WHERE site_id=? AND checked_at >= datetime('now','-1 day')
"""


# последние проверки для маленького графика на карточке
LAST_CHECKS = (
    "SELECT status, latency_ms, checked_at FROM checks "
    "WHERE site_id=? ORDER BY id DESC LIMIT ?"
)

# история смен статуса
EVENTS_FOR = (
    "SELECT ts, old_status, new_status, http_code, latency_ms, detail "
    "FROM events WHERE site_id=? ORDER BY ts DESC, id DESC LIMIT ?"
)


# проверки для вкладки Graphs
CHECKS_FOR = (
    "SELECT checked_at, status, http_code, latency_ms, detail "
    "FROM checks WHERE site_id=? ORDER BY id DESC LIMIT ?"
)

# ================================================
# SQL-запросы для удаления данных
# ================================================

DELETE_CHECKS = "DELETE FROM checks WHERE site_id=?"       # удалить проверки сайта
DELETE_EVENTS = "DELETE FROM events WHERE site_id=?"       # удалить события
DELETE_STATE = "DELETE FROM site_state WHERE site_id=?"    # удалить текущий статус
DELETE_SITE = "DELETE FROM sites WHERE id=?"               # удалить сам сайт
