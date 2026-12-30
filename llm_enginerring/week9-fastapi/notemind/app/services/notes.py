from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Select, and_, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.errors import (
    Conflict,
    NotFound,
    PreconditionFailed,
    TooManyRequests,
    Unprocessable,
)
from app.idempotency import hash_request
from app.models import IdempotencyKey, Note, Tag, User, note_tags
from app.schemas import NoteCreate, TagOut


def now() -> datetime:
    return datetime.now(UTC)   # always timezone-aware UTC; convert to local time only in the UI

class NoteLimitReached(TooManyRequests):
    def __init__(self, detail: str = "note limit reached, delete a note first") -> None:
        super().__init__(detail)


class NoteNotFound(NotFound):
    def __init__(self, detail: str = "note not found") -> None:
        super().__init__(detail)
class NoteChanged(PreconditionFailed):
    def __init__(self) -> None:
        super().__init__("this note was changed by someone else; reload it and try again")
class NoteRepo:
    def __init__(self,db:Session,owner:UUID):
        self.db=db
        self.owner=owner
    def mine(self) -> Select[tuple[Note]]:
        return select(Note).where(Note.owner_id == self.owner)
    def lock_owner(self) -> None:
        """Lock this owner's user row to serialize note creation."""
        self.db.execute(select(User.id).where(User.id == self.owner).with_for_update())
    def add(self,note:Note) -> None:
        note.owner_id = self.owner
        self.db.add(note)
        
    def delete(self,note:Note) -> Note:
        note.archived_at = datetime.now(UTC)
        return note
    def get(self,note_id:UUID)-> Note | None:
        stmt = self.mine().where(Note.id == note_id, Note.archived_at.is_(None)).options(selectinload(Note.tags))
        return self.db.scalar(stmt)
    def count(self) -> int:
        return self.db.scalar(select(func.count(Note.id)).select_from(Note).where(Note.archived_at.is_(None) , Note.owner_id == self.owner)) or 0

    def list_notes(self, limit: int, offset: int, tag: str | None,pinned: bool | None,sort: str | None) -> list[Note]:
        stmt = (
            select(Note)
            .options(selectinload(Note.tags)) 
            .where(Note.archived_at.is_(None) , Note.owner_id == self.owner)  
            .order_by(Note.pinned.desc(), Note.updated_at.desc() if sort in ("updated",None) else Note.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if tag:
            stmt = stmt.join(Note.tags).where(Tag.name == tag)
        if pinned is not None:
            stmt = stmt.where(Note.pinned == pinned)
        return list(self.db.scalars(stmt))

    def get_or_create_tags(self, names: list[str]) -> list[Tag]:
        if not names:
            return []
        # one atomic "insert the missing ones" statement; existing names are skipped, no error
        self.db.execute(
            pg_insert(Tag).values([{"name": n} for n in names]).on_conflict_do_nothing(index_elements=["name"])
        )
        return list(self.db.scalars(select(Tag).where(Tag.name.in_(names)).order_by(Tag.name)))
    def list_tags(self) -> list[tuple[str, int]]:
        stmt = (
            select(
                Tag.name,
                func.count(Note.id).label("count"),
            )
            .outerjoin(note_tags, Tag.id == note_tags.c.tag_id)
            .outerjoin(
                Note,
                and_(Note.id == note_tags.c.note_id, Note.archived_at.is_(None), Note.owner_id == self.owner),
            )
            .group_by(Tag.id, Tag.name)
            .order_by(Tag.name.asc())
        )
        rows = self.db.execute(stmt).all()
        return [(row.name, row.count) for row in rows]      
class NoteService:
    """The core engine rules of NoteMind.

    Enforces business logic validations entirely independent of HTTP.
    """

    def __init__(self, db: Session, max_notes: int, owner: UUID) -> None:
        self.db = db
        self.repo = NoteRepo(db, owner)
        self.max_notes = max_notes

    def create(self, data: NoteCreate, idempotency_key: str | None = None) -> tuple[Note, bool]:
        if idempotency_key:
            request_hash = hash_request("POST", "/api/v1/notes", data.model_dump(mode="json"))
            claimed = self.db.execute(
                pg_insert(IdempotencyKey)
                .values(user_id=self.repo.owner, key=idempotency_key, request_hash=request_hash)
                .on_conflict_do_nothing(index_elements=["user_id", "key"])
                .returning(IdempotencyKey.key)
            ).first()
            if claimed is None:
                existing = self.db.scalar(
                    select(IdempotencyKey).where(
                        IdempotencyKey.user_id == self.repo.owner,
                        IdempotencyKey.key == idempotency_key,
                    )
                )
                if existing.request_hash != request_hash:
                    raise Unprocessable("Idempotency-Key already used with different request")
                if existing.note_id is None:
                    raise Conflict("the note created with this key was deleted")
                note = self.repo.get(existing.note_id)
                if note is None:
                    raise Conflict("the note created with this key was deleted")
                return note, True
        # 2) the limit check, serialized per user (section 4)
        self.repo.lock_owner()
        if self.repo.count() >= self.max_notes:
            raise NoteLimitReached()   # rollback also removes our key claim: a later retry can succeed

        # 3) the actual work
        note = Note(title=data.title, body=data.body, pinned=data.pinned,
                    tags=self.repo.get_or_create_tags(data.tags))
        self.repo.add(note)
        self.db.flush()   # send the INSERT now so the key row can reference the note (foreign key)
        if idempotency_key:
            self.db.execute(
                update(IdempotencyKey)
                .where(IdempotencyKey.user_id == self.repo.owner, IdempotencyKey.key == idempotency_key)
                .values(note_id=note.id)
            )
        self.db.commit()   # key + note + tags: all or nothing
        return note, False
        
                    
        
    def get(self,id:UUID)-> Note|None:
        note = self.repo.get(id)
        if note is None:
            raise NoteNotFound()
        return note

    def count(self)->int:
        return self.repo.count()
    def list_notes(self, limit: int, offset: int, tag: str | None, pinned: bool | None, sort: str | None) -> list[Note]:
        return self.repo.list_notes(limit, offset, tag, pinned, sort)

    def delete(self, note_id: UUID,expected_version : int ) -> Note:
        note = self.get(note_id)
        if note.version != expected_version:
            raise NoteChanged()
        deleted = self.repo.delete(note)
        try:
            self.db.commit()
        except StaleDataError:
            self.db.rollback()
            raise NoteChanged() from None
        return deleted
    def update(self, note_id: UUID, changes: dict, expected_version: int) -> Note:
        note = self.get(note_id)
        if note.version != expected_version:
            raise NoteChanged()
        if "tags" in changes:
            changes["tags"] = self.repo.get_or_create_tags(changes["tags"])
        for key, value in changes.items():
            if hasattr(note, key):
                setattr(note, key, value)
        note.updated_at = now()
        try:
            self.db.commit()
        except StaleDataError:
            self.db.rollback()
            raise NoteChanged() from None
        return note
    def list_tags(self) -> list[TagOut]:
        return [TagOut(name=name, count=count) for name, count in self.repo.list_tags()]