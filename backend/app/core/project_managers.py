from typing import Iterable, List, Optional

from sqlalchemy.orm import Session

from app.models.models import Project, ProjectManager


def dedupe_manager_ids(manager_ids: Iterable[Optional[int]]) -> List[int]:
    seen = set()
    unique_ids: List[int] = []
    for manager_id in manager_ids:
        if manager_id is None:
            continue
        manager_id = int(manager_id)
        if manager_id in seen:
            continue
        seen.add(manager_id)
        unique_ids.append(manager_id)
    return unique_ids


def get_project_manager_ids(project: Project) -> List[int]:
    return dedupe_manager_ids(getattr(manager, "id", None) for manager in (project.managers or []))


def get_primary_project_manager_id(project: Project) -> Optional[int]:
    manager_ids = get_project_manager_ids(project)
    return manager_ids[0] if manager_ids else None


def is_project_manager(project: Project, user_id: Optional[int]) -> bool:
    if user_id is None:
        return False
    return user_id in set(get_project_manager_ids(project))


def get_managed_project_ids(db: Session, user_id: int) -> List[int]:
    rows = db.query(ProjectManager.project_id).filter(ProjectManager.user_id == user_id).all()
    return [row[0] for row in rows]
