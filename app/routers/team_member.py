from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.permissions import TEAM_SUB_ADMIN, check_team_permission
from app.core.security import get_current_user
from app.models.user_team import UserTeam
from app.repositories.member import UserProfile
from app.repositories.team_member import TeamMemberRepository
from app.schemas.team_member import TeamMemberResponse
from app.services.avatar import avatar_url

router = APIRouter(prefix="/api/teams", tags=["team-members"])


@router.get("/{tid}/members", response_model=list[TeamMemberResponse])
def get_team_members(
    tid: int,
    response: Response,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamMemberResponse]:
    if not check_team_permission(session, current_user["id"], tid):
        raise HTTPException(status_code=403, detail="Permission denied")
    response.headers["Cache-Control"] = "private, no-store"
    rows = TeamMemberRepository(session).get_team_members(tid)
    for row in rows:
        row["avatar_url"] = avatar_url(row["avatar_object_key"], row["avatar_url"])
    return [TeamMemberResponse.model_validate(row) for row in rows]


@router.delete(
    "/{tid}/members/{uid}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def remove_team_member(
    tid: int,
    uid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> Response:
    repository = TeamMemberRepository(session)
    current_user_id = current_user["id"]
    if not check_team_permission(session, current_user_id, tid):
        raise HTTPException(status_code=403, detail="Permission denied")
    target_is_owner = repository.get_member_is_owner(tid, uid)
    if target_is_owner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team member not found",
        )

    if target_is_owner:
        raise HTTPException(status_code=403, detail="A team owner cannot be removed")
    if current_user_id != uid:
        if not check_team_permission(session, current_user_id, tid, TEAM_SUB_ADMIN):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission denied. You can only remove yourself or require Admin rights.",
            )
        actor = session.get(UserTeam, (current_user_id, tid))
        target = session.get(UserTeam, (uid, tid))
        if actor is not None and not actor.is_owner and target is not None and target.is_sub_admin:
            raise HTTPException(status_code=403, detail="Only the team owner can remove a sub-admin")
    if not repository.remove_member(tid, uid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team member not found",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
