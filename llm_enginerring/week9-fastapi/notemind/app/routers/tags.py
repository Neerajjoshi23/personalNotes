from fastapi import APIRouter

from app.deps import NoteServiceDep
from app.schemas import TagOut

router = APIRouter(prefix="/api/v1/tags",tags=["tags"])

@router.get("")
def list_tags(service: NoteServiceDep, response_model=list[TagOut]) -> list[TagOut]:
    return service.list_tags()