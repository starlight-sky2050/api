from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.permissions import TEAM_SUB_ADMIN, check_team_permission
from app.core.security import get_current_user
from app.models.team import Team
from app.models.user_team import UserTeam
from app.repositories.member import UserProfile
from app.repositories.team import TeamRepository
from app.repositories.team_member import TeamMemberRepository
from app.schemas.team import TeamCreate, TeamResponse, TeamUpdate
from app.schemas.team_member import JoinTeamRequest, TeamPermissions

router = APIRouter(prefix="/api/teams", tags=["teams"])


@router.post("", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(
    team: TeamCreate,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TeamResponse:
    return TeamRepository(session).create(team.model_dump(), current_user["id"])


@router.get("", response_model=list[TeamResponse])
def get_teams(
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamResponse]:
    return [
        visible_team(session, team, current_user["id"], member_count)
        for team, member_count in TeamRepository(session).get_my_teams(current_user["id"])
    ]


def visible_team(session: Session, team: Team, uid: int, member_count: int | None = None) -> TeamResponse:
    result = TeamResponse.model_validate(team)
    result.member_count = member_count
    if not check_team_permission(session, uid, team.tid, TEAM_SUB_ADMIN):
        result.invite_code = None
    return result


@router.get("/{tid}/members/{target_uid}/permissions", response_model=TeamPermissions)
def get_member_permissions(
    tid: int,
    target_uid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> UserTeam:
    if not check_team_permission(session, current_user["id"], tid):
        raise HTTPException(status_code=403, detail="Permission denied")
    target = session.get(UserTeam, (target_uid, tid))
    if target is None:
        raise HTTPException(status_code=404, detail="Team member not found")
    return target


@router.put("/{tid}/members/{target_uid}/permissions", response_model=TeamPermissions)
def set_member_permissions(
    tid: int,
    target_uid: int,
    request: TeamPermissions,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> UserTeam:
    actor_uid = current_user["id"]
    locked = session.scalars(
        select(UserTeam).where(UserTeam.tid == tid, UserTeam.uid.in_({actor_uid, target_uid}))
        .order_by(UserTeam.uid).with_for_update()
    ).all()
    members = {member.uid: member for member in locked}
    actor = members.get(actor_uid)
    target = members.get(target_uid)
    if actor is None or not (actor.is_owner or actor.is_sub_admin):
        raise HTTPException(status_code=403, detail="Permission denied")
    if target is None:
        raise HTTPException(status_code=404, detail="Team member not found")
    if target.is_owner:
        raise HTTPException(status_code=403, detail="Team owner permissions cannot be changed")
    if not actor.is_owner and (target.is_sub_admin or request.is_sub_admin != target.is_sub_admin):
        raise HTTPException(status_code=403, detail="Only the team owner can manage sub-admins")
    target.is_sub_admin = request.is_sub_admin
    target.can_download = request.can_download or request.is_sub_admin
    target.can_upload = request.can_upload or request.is_sub_admin
    target.can_delete = request.can_delete or request.is_sub_admin
    session.commit()
    return target


@router.post("/join", status_code=status.HTTP_201_CREATED)
def join_team(
    request: JoinTeamRequest,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> dict[str, int | str]:
    repository = TeamRepository(session)
    team = repository.get_by_invite_code(request.invite_code)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="無效的邀請碼",
        )
    if repository.is_member(team.tid, current_user["id"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="您已經是該團隊的成員",
        )

    try:
        repository.add_member(team.tid, current_user["id"])
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="您已經是該團隊的成員",
        ) from exc
    return {"detail": "成功加入團隊", "tid": team.tid}


@router.get("/{tid}", response_model=TeamResponse)
def get_team(
    tid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TeamResponse:
    repository = TeamRepository(session)
    team = repository.get_by_id(tid)
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    if not repository.is_member(tid, current_user["id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
    return visible_team(session, team, current_user["id"])


@router.patch("/{tid}", response_model=TeamResponse)
def update_team(
    tid: int,
    team: TeamUpdate,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TeamResponse:
    if TeamRepository(session).get_by_id(tid) is None:
        raise HTTPException(status_code=404, detail="Team not found")
    if not check_team_permission(session, current_user["id"], tid, TEAM_SUB_ADMIN):
        raise HTTPException(status_code=403, detail="Permission denied")
    updated_team = TeamRepository(session).update(
        tid, team.model_dump(exclude_unset=True)
    )
    if updated_team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    return updated_team


@router.delete("/{tid}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_team(
    tid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> Response:
    repository = TeamRepository(session)
    if repository.get_by_id(tid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found",
        )

    is_owner = TeamMemberRepository(session).get_member_is_owner(
        tid, current_user["id"]
    )
    if is_owner is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team owner can delete the team",
        )

    deleted_team = repository.delete(tid)
    if deleted_team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)