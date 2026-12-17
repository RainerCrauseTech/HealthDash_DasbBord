from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum



# статусы, которые показываем в UI
class Status(str, Enum):
    UP = "UP"
    SLOW = "SLOW"
    DOWN = "DOWN"



def now():
    return datetime.now(timezone.utc)



def time_str(dt):
    if dt.tzinfo is None: 
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc).isoformat()



@dataclass
class Site:
    name: str
    url: str
    id: int = None


@dataclass
class Check:
    site_id: int
    status: Status
    checked_at: datetime
    http_code: int
    latency_ms: int
    detail: str


@dataclass
class Event:
    # смена статуса (например UP -> DOWN)
    site_id: int
    ts: datetime
    old_status: Status
    new_status: Status
    http_code: int
    latency_ms: int
    detail: str
