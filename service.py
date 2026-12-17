from datetime import datetime, timezone
from urllib.parse import urlparse  # чтобы вытащить хост из url
from .checker import SiteChecker
from .storage import SiteDB


class Monitor:
    """Склеивает конфиг, проверку и базу."""

    def __init__(self, config, db=None):
        # тут держим конфиг и базу
        self.config = config  # из json
        self.db = db or SiteDB(config.db_path)  # свою бд можно передать, но обычно так
        self.checker = SiteChecker(
            slow_ms=config.slow_ms,      # после этого считаем SLOW
            timeout=config.timeout,      # сколько ждем ответ
            user_agent=config.user_agent,
        )
        self.sites = []  # список сайтов, чтобы каждый раз не ходить в бд
        
        

    def reload_sites(self):
        # просто перечитываем сайты
        self.sites = self.db.list_sites()  # из sqlite
        return self.sites
    

    def sync_from_config(self):
        # берем сайты из конфига и кидаем в бд
        self.db.add_from_config(self.config.sites)  # если url уже есть - не дублируем
        return self.reload_sites()  # обновим список


    def add_site(self, name, url):
        # добавление сайта (с сайта или из консоли)
        url = self.fix_url(url)  # чуть причесываем url
        
        if not name:
            name = self.name_from_url(url)  # имя не дали - берем хост
        
        site = self.db.add_site(name, url)  # пишем в sites
        self.reload_sites()  # чтобы self.sites тоже обновился
        return site
    

    def remove_site(self, site_id):
        # удаление
        if not self.db.delete_site(site_id):  # нет такого id
            raise KeyError("сайт не найден")
        self.reload_sites()  # и из памяти убрать
        


    def check_all(self):
        # прогнать все сайты (cron / check-once)
        if not self.sites:
            self.reload_sites()  # еще не загружали
        
        results = []  # (site, check, event)
        
        for site in self.sites:
            results.append(self._check(site))  # проверка + запись
        
        return results


    def check_one(self, site_id):
        # один сайт по id
        site = self.db.get_site(site_id)  # ищем в бд
        
        if site is None:
            raise KeyError("сайт не найден")
        return self._check(site)  # дальше то же самое
    

    def _check(self, site):
        # одна проверка: http -> бд -> event если статус сменился
        prev = self.db.last_status(site.id)  # прошлый статус
        result = self.checker.check(site)  # сам запрос
        event = self.db.save_check(result, prev)  # event может быть None
        return site, result, event  # так удобнее выводить
    

    def dashboard(self):
        # данные для главной
        sites_out = []  # то что уйдет на фронт
        
        
        for row in self.db.all_states():  # сайт + текущий статус
            sid = int(row["id"])
            sites_out.append(
                {
                    "id": sid,
                    "name": row["name"],
                    "url": row["url"],
                    "status": row["status"],          # UP/SLOW/DOWN
                    "http_code": row["http_code"],    # код ответа
                    "latency_ms": row["latency_ms"],  # мс
                    "checked_at": row["checked_at"],  # время проверки
                    "detail": row["detail"],          # текст ошибки/ок
                    "uptime_24h": self.db.uptime_24h(sid),  # процент за день
                    "spark": self.db.last_checks(sid, limit=12),  # маленький график
                    "events": self.db.events_for(sid, limit=40),  # история смен
                }
            )
            
        return {
            "summary": self.db.summary(),  # счетчики сверху
            "sites": sites_out,
            "slow_threshold_ms": self.config.slow_ms,  # порог из конфига
            "interval_sec": self.config.interval,      # как часто проверяем
            "server_time": datetime.now(timezone.utc).isoformat(),  # сейчас utc
        }
    
    
    

    def graphs(self):
        # для вкладки с графиками
        if not self.sites:
            self.reload_sites()  # вдруг пусто
        
        items = []
        for site in self.sites:
            items.append(
                {
                    "id": site.id,
                    "name": site.name,
                    "url": site.url,
                    "checks": self.db.checks_for(site.id, limit=120),  # точки для графика
                }
            )
        return {"sites": items}


    def fix_url(self, url):
        # если забыли https - дописываем
        url = url.strip()  # пробелы мешают
        if not url:
            raise ValueError("пустой URL")
            
        if "://" not in url:
            url = "https://" + url  # example.com -> https://example.com
        
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.netloc:
            raise ValueError("нужен URL вида https://...")  # иначе непонятно что проверять
        
        return url
    
    
    

    def name_from_url(self, url):
        # имя = хост, www отрезаем
        host = urlparse(url).netloc  # типа www.ya.ru
        
        if host.startswith("www."):
            host = host[4:]  # без www
        return host or url  # на всякий
