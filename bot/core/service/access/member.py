
from bot.core.exception import MemberExists
from bot.core.service.database import Database

from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class MemberProfile:
    id: int
    username: str
    platform: str
    joined: datetime
    char_name: str | None = None
    rank_id: int | None = None
    rank_title: str | None = None
    rank_code: str | None = None
    rank_abbreviation: str | None = None
    rank_thumbnail: str | None = None
    next_rank_points: int | None = None
    hierarchy: int | None = None
    current_point: int = 0
    current_events: int = 0
    held_events: int = 0
    barred: bool = False

class Member:
    def __init__(self):
        self.database = Database()

    def does_exist(self, conn, user_id: str) -> bool:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT 1 FROM members WHERE id = %s", (user_id, ))
            return cursor.fetchone() is not None
        finally:
            cursor.close()

    def add_member(self, user_id: int, username: str, platform: str, registry: str) -> bool:
        with Database.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT 1 FROM members WHERE id = %s", (user_id,))
                if cursor.fetchone() is not None:
                    raise MemberExists("Member already exists", username)

                cursor.execute(
                    "INSERT INTO members (id, username, platform, joined, registry) "
                    "VALUES (%s, %s, %s, NOW(), %s)",
                    (user_id, username, platform, registry),
                )
            finally:
                cursor.close()
                return True
            return False
        
    def enlist_member(self, user_id: int, username: str, rank) -> bool:
        with Database.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT registry FROM members WHERE id = %s", (user_id,))
                row = cursor.fetchone()

                if row is None:
                    # Member was never screened
                    return False
                if row[0] == "REGISTERED":
                    raise MemberExists("Member is already enlisted", username)

                # Update the existing member instead of inserting
                cursor.execute(
                    "UPDATE members SET username = %s, registry = 'REGISTERED' WHERE id = %s",
                    (username, user_id),
                )

                # Create or update the rank row
                cursor.execute(
                    "INSERT INTO registry (id, char_name, rank_id) VALUES (%s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE rank_id = VALUES(rank_id)",
                    (user_id, username, rank.id),
                )

                # Create or update progression
                cursor.execute(
                    "INSERT INTO progression (id, hierarchy) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE hierarchy = VALUES(hierarchy)",
                    (user_id, rank.sort_order),
                )

                conn.commit()
                return True
            except Exception:
                conn.rollback()
                raise
            finally:
                cursor.close()

    def update_name(self, user_id: int, new_name: str):
        with Database.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "UPDATE members SET username = %s WHERE id = %s",
                    (new_name, user_id),
                )
                return cursor.rowcount > 0
            finally:
                cursor.close()
                return True
            return False

    def get_members(self) -> list:
        with Database.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT id FROM members")
                return cursor.fetchall()
            finally:
                cursor.close()

    def get_single_member(self, id: int) -> MemberProfile | None:
        with Database.get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            try:
                query = """
                    SELECT
                        m.id,
                        m.username,
                        m.platform,
                        m.joined,
                        r.char_name,
                        r.rank_id,
                        rk.title AS rank_title,
                        rk.code AS rank_code,
                        rk.abbreviation AS rank_abbreviation,
                        rk.thumbnail_path AS rank_thumbnail,
                        (
                            SELECT nxt.points
                            FROM ranks nxt
                            WHERE rk.sort_order IS NOT NULL
                              AND nxt.sort_order > rk.sort_order
                            ORDER BY nxt.sort_order ASC
                            LIMIT 1
                        ) AS next_rank_points,
                        p.hierarchy,
                        p.current_point,
                        p.current_events,
                        p.held_events,
                        a.barred
                    FROM members m
                    LEFT JOIN registry r ON m.id = r.id
                    LEFT JOIN ranks rk ON r.rank_id = rk.id
                    LEFT JOIN progression p ON m.id = p.id
                    LEFT JOIN activity a ON m.id = a.id
                    WHERE m.id = %s
                """
                cursor.execute(query, (id,))
                row = cursor.fetchone()
    
                if not row:
                    return None
    
                return MemberProfile(
                    id=row["id"],
                    username=row["username"],
                    platform=row["platform"],
                    joined=row["joined"],
                    char_name=row["char_name"],
                    rank_id=row["rank_id"],
                    rank_title=row["rank_title"],
                    rank_code=row["rank_code"],
                    rank_abbreviation=row["rank_abbreviation"],
                    rank_thumbnail=row["rank_thumbnail"],
                    next_rank_points=row["next_rank_points"],
                    hierarchy=row["hierarchy"],
                    current_point=row["current_point"] if row["current_point"] is not None else 0,
                    current_events=row["current_events"] if row["current_events"] is not None else 0,
                    held_events=row["held_events"] if row["held_events"] is not None else 0,
                    barred=bool(row["barred"]) if row["barred"] is not None else False,
                )
            finally:
                cursor.close()
                
    