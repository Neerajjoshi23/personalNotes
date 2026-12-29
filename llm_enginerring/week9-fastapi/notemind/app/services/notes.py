from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Select, and_, func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.errors import NotFound, PreconditionFailed, TooManyRequests
from app.models import Note, Tag, User, note_tags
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
        existing = {t.name: t for t in self.db.scalars(select(Tag).where(Tag.name.in_(names)))}
        new = [Tag(name=n) for n in names if n not in existing]
        self.db.add_all(new)   # inserted at the next flush/commit (race fixed in Session 5)
        return sorted([*existing.values(), *new], key=lambda t: t.name)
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

    def create(self, data: NoteCreate) -> Note:
        self.repo.lock_owner()  # prevent race conditions when creating a new note
        if self.repo.count() >= self.max_notes:
            raise NoteLimitReached()
        note = Note(title=data.title, body=data.body, pinned=data.pinned,
                    tags=self.repo.get_or_create_tags(data.tags))
        self.repo.add(note)
        self.db.commit()   # the moment it is really saved
        return note
        
    def get(self,id:UUID)-> Note|None:
        note = self.repo.get(id)
        if note is None:
            raise NoteNotFound()
        return note

    def count(self)->int:
        return self.repo.count()
    def list_notes(self, limit: int, offset: int, tag: str | None, pinned: bool | None, sort: str | None) -> list[Note]:
        return self.repo.list_notes(limit, offset, tag, pinned, sort)

    def delete(self, note_id: UUID) -> Note:
        note = self.get(note_id)
        deleted = self.repo.delete(note)
        self.db.commit()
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