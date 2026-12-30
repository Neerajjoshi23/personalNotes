# file: app/routers/notes.py
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Form, Header, Query, Response, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.deps import NoteServiceDep, SettingsDep
from app.errors import BadRequest, PreconditionRequired
from app.idempotency import validate_idempotency_key
from app.schemas import NoteCreate, NoteOut, NoteUpdate, Page
from app.upload import check_suffix, decode_text, note_from_text, read_limited

router = APIRouter(prefix="/api/v1/notes",tags=["notes"])
def parse_if_match(value: str | None) -> int:
    """'"3"' -> 3. Missing -> 428. Anything else -> 400."""
    if value is None:
        raise PreconditionRequired('send If-Match with the note\'s ETag, e.g. If-Match: "3"')
    try:
        return int(value.strip().strip('"'))
    except ValueError:
        raise BadRequest('If-Match must look like "3"') from None
@router.post("", status_code=status.HTTP_201_CREATED)
def create_note(
    body: NoteCreate,
    response: Response,
    service: NoteServiceDep,
    key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> NoteOut:
    if key is not None:
        key = validate_idempotency_key(key)
    note, replayed = service.create(body, key)
    if replayed:
        response.status_code = status.HTTP_200_OK
        response.headers["Idempotent-Replayed"] = "true"
    response.headers["Location"] = f"/api/v1/notes/{note.id}"
    response.headers["ETag"] = f'"{note.version}"'
    return NoteOut.model_validate(note)
    

@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id:UUID,service:NoteServiceDep,if_match : Annotated[str | None, Header()] = None) -> Response:
    
    service.delete(note_id,parse_if_match(if_match))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.get("/{note_id}")
def get_note(service: NoteServiceDep, response: Response, note_id: UUID) -> NoteOut:
    note = service.get(note_id)
    response.headers["ETag"] = f'"{note.version}"'   # the client needs this for its next save
    return NoteOut.model_validate(note)
@router.get("")
def list_notes(
    service: NoteServiceDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    tag: Annotated[str | None, Query(max_length=30)] = None,
    pinned: Annotated[bool | None, Query()] = None,
    sort: Annotated[Literal["created", "updated"] | None, Query()] = None,
) -> Page[NoteOut]:
    notes = service.list_notes(limit, offset, tag.lower() if tag else None, pinned, sort)
    return Page[NoteOut](items=[NoteOut.model_validate(n) for n in notes], limit=limit, offset=offset)

@router.patch("/{note_id}")
def update_note(note_id: UUID, response: Response, body: NoteUpdate, service: NoteServiceDep, if_match: Annotated[str | None, Header()] = None) -> NoteOut:
    # only fields the client sent, and null means "no change"
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    note = service.update(note_id, changes, parse_if_match(if_match))
    response.headers["ETag"] = f'"{note.version}"'   # the client needs the NEW version for its next save
    return NoteOut.model_validate(note)

@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_note(
    file : UploadFile,
    settings: SettingsDep,
    service: NoteServiceDep,
    res: Response,
    tags: Annotated[str, Form(max_length=400)]=""
) -> NoteOut:
    """Upload a .md or .txt file. The first '# heading' becomes the title; otherwise the file name. The rest is the body."""
    check_suffix(file.filename)
    raw = await read_limited(file, settings.max_upload_size)
    decoded = decode_text(raw)
    note_create = (note_from_text(decoded, file.filename, tags_csv=tags))
    note, _ = await run_in_threadpool(service.create, note_create)
    res.headers["Location"] = f"/api/v1/notes/{note.id}"
    res.headers["ETag"] = f'"{note.version}"'
    return NoteOut.model_validate(note)