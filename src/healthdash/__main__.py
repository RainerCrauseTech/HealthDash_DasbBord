import argparse
import sys
import time
from pathlib import Path
from .config import Config
from .service import Monitor


def paths():
    # корень проекта: .../healthdash (на 2 уровня выше этого файла)
    root = Path(__file__).resolve().parents[2]
    return root / "configs" / "sites.json", root / "data" / "healthdash.db"  # конфиг и бд по умолчанию


def build_parser():
    # разбираем аргументы командной строки
    cfg, db = paths()
    p = argparse.ArgumentParser(prog="healthdash", description="HealthDash - мониторинг сайтов")
    p.add_argument("--config", type=Path, default=cfg)  # путь к json
    p.add_argument("--db", type=Path, default=None)  # если None - возьмем из конфига

    sub = p.add_subparsers(dest="command", required=True)  # обязательная команда
    sub.add_parser("check-once", help="одна проверка")
    sub.add_parser("status", help="статусы из БД")

    collect = sub.add_parser("collect", help="цикл проверок")
    collect.add_argument("--interval", type=int, default=None)  # сек между раундами

    serve = sub.add_parser("serve", help="веб-интерфейс")
    serve.add_argument("--host", default="127.0.0.1")  # локально
    serve.add_argument("--port", type=int, default=8080)
    return p



def show(monitor, results):
    # печать результата проверки в консоль
    print("БД:", monitor.db.db_path)
    print("-" * 70)
    
    for site, result, event in results:
        mark = ""  # пометка если статус сменился
        
        if event is not None:
            old = event.old_status.value if event.old_status else "-"  # первая проверка -> было "-"
            mark = f"  [{old} -> {event.new_status.value}]"
            
        code = result.http_code if result.http_code is not None else "-"  # иногда кода нет
        lat = f"{result.latency_ms} ms" if result.latency_ms is not None else "-"
        print(f"{site.name:<16} {result.status.value:<5}  HTTP {code:<4}  {lat:<10}  {result.detail}{mark}")
        
    print("-" * 70)
    print("проверок в БД:", monitor.db.count_checks())




def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)  # argv=None -> берем из sys.argv

    if not args.config.exists():
        print("нет конфига:", args.config, file=sys.stderr)
        return 1  # ошибка

    config = Config.load(args.config, db_path=args.db)  # читаем json
    monitor = Monitor(config)  # склеиваем конфиг + бд + чекер

    if args.command == "check-once":
        monitor.sync_from_config()  # сайты из конфига в бд
        show(monitor, monitor.check_all())  # одна волна проверок
        return 0

    
    if args.command == "status":
        monitor.sync_from_config()
        rows = monitor.db.all_states()  # что лежит в site_state
        print("БД:", monitor.db.db_path)
        print("-" * 70)
        
        if not rows:
            print("пока пусто, сделай check-once")
            return 0
        
        for row in rows:
            st = row["status"] or "-"  # еще не проверяли
            code = row["http_code"] if row["http_code"] is not None else "-"
            lat = f"{row['latency_ms']} ms" if row["latency_ms"] is not None else "-"
            print(f"{row['name']:<16} {st:<5}  HTTP {code:<4}  {lat:<10}  {row['checked_at'] or 'never'}")
            
        print("-" * 70)
        print("проверок в БД:", monitor.db.count_checks())
        
        return 0


    if args.command == "collect":
        interval = args.interval if args.interval is not None else config.interval  # из cli или json
        
        if interval < 10:
            print("интервал минимум 10 сек", file=sys.stderr)
            return 1
        
        
        monitor.sync_from_config()
        print("сбор каждые", interval, "сек, Ctrl+C чтобы остановить")
        n = 1  # номер раунда
        
        try:
            while True:  # крутимся пока не остановят
                print("\n=== раунд", n, "===")
                show(monitor, monitor.check_all())
                n += 1
                time.sleep(interval)  # ждем до следующей волны
        except KeyboardInterrupt:
            print("\nстоп")
            return 0

    if args.command == "serve":
        monitor.sync_from_config()
        from .web import run_server  # fastapi/uvicorn подтягиваем только тут

        print("UI: http://" + args.host + ":" + str(args.port))
        run_server(host=args.host, port=args.port, config=config)  # блокирующий запуск
        return 0

    parser.error("неизвестная команда")
    return 2



if __name__ == "__main__":
    raise SystemExit(main())  # код возврата в шелл
