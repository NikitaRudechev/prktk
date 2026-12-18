from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import require_staff

# Все пути /api/admin/* доступны только manager и admin
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_staff)])


# Должен оставаться последним: админские эндпоинты добавляются выше
@router.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
def not_found(path: str):
    raise HTTPException(404, "Not Found")
