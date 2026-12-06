
from attr import dataclass
from typing import Optional

from bot.core.exception import MemberExists
from bot.core.service.database import Database

RANK_COLUMNS = (
    "r.id, r.code, r.title, r.abbreviation, r.points, r.required_events, "
    "r.held_events, r.auto_barr, r.thumbnail_path, r.role_name, r.role_id, r.sort_order"
)

@dataclass(frozen=True)
class Rank:
    id: int
    code: str
    title: str
    abbreviation: str
    points: int
    required_events: int
    held_events: int
    auto_barr: bool
    thumbnail_path: Optional[str]
    role_name: str
    role_id: int
    sort_order: int
    
    @classmethod
    def from_row(cls, row) -> "Rank":
        return cls(
            id=row[0], code=row[1], title=row[2], abbreviation=row[3],
            points=row[4], required_events=row[5], held_events=row[6],
            auto_barr=bool(row[7]), thumbnail_path=row[8],
            role_name=row[9], role_id=row[10], sort_order=row[11],
        )

class Server:
    def __init__(self):
            self.database = Database()
            
    def get_default_rank(self) -> Optional[Rank]:
        with Database.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    f"SELECT {RANK_COLUMNS} FROM ranks r ORDER BY r.sort_order ASC LIMIT 1"
                )
                row = cursor.fetchone()
                return Rank.from_row(row) if row else None
            finally:
                cursor.close()
                
    def get_member_rank(self, user_id: int) -> Optional[Rank]:
        with Database.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    f"SELECT {RANK_COLUMNS} FROM registry g "
                    "JOIN ranks r ON r.id = g.rank_id WHERE g.id = %s",
                    (user_id,),
                )
                row = cursor.fetchone()
                return Rank.from_row(row) if row else None
            finally:
                cursor.close()
        
    
            