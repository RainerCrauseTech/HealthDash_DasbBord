# HealthDash

Простой сервис мониторинга сайтов.

Проверяет HTTP-ответ и время ответа, пишет статусы UP / SLOW / DOWN в SQLite
и показывает их в веб-интерфейсе.

## Что внутри

- классы: `SiteChecker`, `SiteDB`, `Monitor`
- конфиг: `configs/sites.json`
- веб: FastAPI (`serve`)
- systemd unit и cron-задача

## Установка

```bash
cd /opt/healthdash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Запуск локально

```bash
export PYTHONPATH=src
python -m healthdash check-once
python -m healthdash status
python -m healthdash serve --host 0.0.0.0 --port 8080
```

Открыть в браузере: `http://194.87.226.217:8080`

## systemd

Файл: `systemd/healthdash.service`

```bash
sudo cp systemd/healthdash.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now healthdash
systemctl status healthdash
journalctl -u healthdash -n 50
```

## cron

Файл: `cron/healthdash.cron`

Пример строки:

```
*/5 * * * * cd /opt/healthdash && PYTHONPATH=src /opt/healthdash/.venv/bin/python -m healthdash --config /opt/healthdash/configs/sites.json check-once >> /var/log/healthdash-cron.log 2>&1
```

## Конфиг

В `configs/sites.json`:
- `slow_threshold_ms` - порог для SLOW
- `timeout_sec` - таймаут запроса
- `sites` - список сайтов

База: `data/healthdash.db`
