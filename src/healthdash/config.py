import json
from dataclasses import dataclass
from pathlib import Path

from .models import Site


@dataclass
class Config:
    
    slow_ms: int
    timeout: float
    interval: int
    user_agent: str
    sites: list
    db_path: Path
    path: Path

    @classmethod
    def load(cls, path, db_path=None):

        path = Path(path).resolve()
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        sites = []

        for item in data.get("sites", []):
            name = (item.get("name") or "").strip()
            url = (item.get("url") or "").strip()
            if name and url:
                sites.append(Site(name=name, url=url))

        if not sites:
            raise ValueError("в конфиге нет сайтов")

        root = path.parent.parent


        if db_path is None:
            db_path = root / "data" / "healthdash.db"

        return cls(
            slow_ms=int(data.get("slow_threshold_ms", 800)),
            timeout=float(data.get("timeout_sec", 10)),
            interval=int(data.get("interval_sec", 300)),
            user_agent=str(data.get("user_agent", "HealthDash/0.1")),
            sites=sites,
            db_path=Path(db_path).resolve(),
            path=path,
        )
