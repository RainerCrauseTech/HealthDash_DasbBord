import sqlite3
from pathlib import Path
from . import sql_queries as q
from .models import Event, Site, Status, now, time_str


class SiteDB:
    """SQLite: сайты, проверки, текущий статус, история смен."""

    def __init__(self, db_path):
        # путь к файлу БД; папку создаём, если её ещё нет
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # при первом запуске создаём таблицы из SCHEMA
        with self._conn() as conn:
            conn.executescript(q.SCHEMA)
            
            
    def _conn(self):
        # новое соединение; Row — доступ к колонкам по имени
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")  # не даём битые связи
        return conn
    

    def _one(self, sql, args=()):
        # один ряд или None
        with self._conn() as conn:
            return conn.execute(sql, args).fetchone()
        

    def _all(self, sql, args=()):
        # список рядов
        with self._conn() as conn:
            return conn.execute(sql, args).fetchall()


    

    def add_from_config(self, sites):
        # сайты из конфига; если url уже есть — не дублируем
        out = []
        
        with self._conn() as conn:
            for site in sites:
                row = conn.execute(q.SITE_BY_URL, (site.url,)).fetchone()
                
                if row is None:
                    cur = conn.execute(
                        q.SITE_INSERT,
                        (site.name, site.url, time_str(now())),
                    )
                    # lastrowid — id только что вставленной строки
                    out.append(Site(id=int(cur.lastrowid), name=site.name, url=site.url))
                else:
                    out.append(Site(id=int(row["id"]), name=site.name, url=site.url))
                    
        return out
    
    

    def last_status(self, site_id):
        # текущий статус из site_state (или None, если ещё не проверяли)
        row = self._one(q.LAST_STATUS, (site_id,))
        return Status(row["status"]) if row else None
    
    

    def save_check(self, check, prev_status):
        # пишем проверку + обновляем текущий статус;
        # event создаём только если статус реально сменился
        event = None
        vals = (
            check.site_id, time_str(check.checked_at), check.status.value,
            check.http_code, check.latency_ms, check.detail,
        )
        
        with self._conn() as conn:
            conn.execute(q.CHECK_INSERT, vals)  # история проверок
            conn.execute(
                q.STATE_UPSERT,  # insert или update текущего статуса
                (
                    check.site_id, check.status.value, check.http_code,
                    check.latency_ms, time_str(check.checked_at), check.detail,
                ),
            )
            
            # история только при смене статуса
            if prev_status != check.status:
                old = prev_status.value if prev_status else None  # None = первая проверка
                event = Event(
                    check.site_id, check.checked_at, prev_status, check.status,
                    check.http_code, check.latency_ms, check.detail,
                )
                conn.execute(
                    q.EVENT_INSERT,
                    (event.site_id, time_str(event.ts), old, event.new_status.value,
                     event.http_code, event.latency_ms, event.detail),
                )
                
                
        return event  # None, если статус не менялся
    
    

    def all_states(self):
        # сайты + их текущий статус (для дашборда)
        return [dict(r) for r in self._all(q.ALL_STATES)]

    def count_checks(self):
        # сколько всего записей в checks
        return int(self._one(q.COUNT_CHECKS)["n"])



    def add_site(self, name, url):
        # сайт с UI; пустые строки не принимаем
        name, url = name.strip(), url.strip()
        
        if not name or not url:
            raise ValueError("нужны name и url")
        with self._conn() as conn:
            
            row = conn.execute(q.SITE_BY_URL, (url,)).fetchone()
            
            if row is not None:
                # такой url уже есть — возвращаем существующий
                return Site(id=int(row["id"]), name=row["name"], url=row["url"])
            
            cur = conn.execute(q.SITE_INSERT, (name, url, time_str(now())))
            return Site(id=int(cur.lastrowid), name=name, url=url)



    def get_site(self, site_id):
        # один сайт по id или None
        row = self._one(q.SITE_BY_ID, (site_id,))
        if row is None:
           return None
        return Site(id=int(row["id"]), name=row["name"], url=row["url"])
    

    def delete_site(self, site_id):
        # сначала связанные таблицы, потом сам сайт (из‑за FOREIGN KEY)
        with self._conn() as conn:
            if conn.execute(q.SITE_EXISTS, (site_id,)).fetchone() is None:
                return False  # такого сайта нет
            
            conn.execute(q.DELETE_CHECKS, (site_id,))
            conn.execute(q.DELETE_EVENTS, (site_id,))
            conn.execute(q.DELETE_STATE, (site_id,))
            conn.execute(q.DELETE_SITE, (site_id,))
        
        return True
    
    

    def list_sites(self):
        # все сайты списком Site
        rows = self._all(q.SITES_ALL)
        return [Site(id=int(r["id"]), name=r["name"], url=r["url"]) for r in rows]
    

    def uptime_24h(self, site_id):
        # % проверок за сутки без DOWN; None — если проверок ещё не было
        row = self._one(q.UPTIME_24H, (site_id,))
        total = int(row["total"] or 0)
        
        if total == 0:
            return None
        return round(100.0 * int(row["ok"] or 0) / total, 1)
    

    def last_checks(self, site_id, limit=12):
        
        # последние N проверок; reverse — чтобы на графике было слева→направо
        rows = self._all(q.LAST_CHECKS, (site_id, limit))
        return [dict(r) for r in reversed(rows)]
    

    def events_for(self, site_id, limit=40):
        # история смен статуса (новые сверху)
        return [dict(r) for r in self._all(q.EVENTS_FOR, (site_id, limit))]
    

    def checks_for(self, site_id, limit=120):
        # проверки для вкладки Graphs; reverse — хронологический порядок
        rows = self._all(q.CHECKS_FOR, (site_id, limit))
        return [dict(r) for r in reversed(rows)]
    
    

    def summary(self):
        # сводка для шапки дашборда
        up = slow = down = unknown = 0
        rows = self.all_states()
        for row in rows:
            st = row["status"]
            if st == "UP":
                up += 1
            elif st == "SLOW":
                slow += 1
            elif st == "DOWN":
                down += 1
            else:
                unknown += 1  # ещё не проверяли
        return {
            "sites": len(rows),
            "up": up,
            "slow": slow,
            "down": down,
            "unknown": unknown,
            "checks_total": self.count_checks(),
        }
