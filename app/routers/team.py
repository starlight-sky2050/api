from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.permissions import ASSET_UPLOAD, TEAM_SUB_ADMIN, check_team_permission
from app.core.security import get_current_user
from app.models.team import Team
from app.models.user_team import UserTeam
from app.repositories.member import UserProfile
from app.repositories.team import TeamRepository
from app.repositories.team_member import TeamMemberRepository
from app.schemas.team import TeamResponse
from app.schemas.team_member import JoinTeamRequest, TeamPermissions
from app.services.avatar import avatar_url, read_avatar, replace_avatar

router = APIRouter(prefix="/api/teams", tags=["teams"])


@router.post("", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(
    team_name: str = Form(..., max_length=100),
    description: str | None = Form(None, max_length=500),
    avatar: UploadFile | None = File(None),
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TeamResponse:
    if not team_name.strip():
        raise HTTPException(status_code=422, detail="Team name must not be empty")
    avatar_data = read_avatar(avatar) if avatar is not None else None
    created = TeamRepository(session).create(
        {"team_name": team_name, "description": description}, current_user["id"],
        commit=avatar_data is None,
    )
    signed_avatar = None
    if avatar_data is not None:
        signed_avatar = replace_avatar(session, created, f"avatars/teams/{created.tid}", avatar_data)
    return visible_team(session, created, current_user["id"], signed_avatar_url=signed_avatar)


@router.get("", response_model=list[TeamResponse])
def get_teams(
    response: Response,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamResponse]:
    response.headers["Cache-Control"] = "private, no-store"
    results = []
    for row, member in TeamRepository(session).get_my_teams(current_user["id"]):
        result = TeamResponse.model_validate(row)
        result.is_owner = member.is_owner
        result.is_sub_admin = member.is_sub_admin
        result.can_upload = member.is_owner or member.is_sub_admin or member.can_upload
        result.avatar_url = avatar_url(row["avatar_object_key"])
        if not (member.is_owner or member.is_sub_admin):
            result.invite_code = None
        results.append(result)
    return results


def visible_team(
    session: Session, team: Team, uid: int, member_count: int | None = None,
    signed_avatar_url: str | None = None,
) -> TeamResponse:
    result = TeamResponse.model_validate(team)
    result.member_count = member_count
    result.can_upload = check_team_permission(session, uid, team.tid, ASSET_UPLOAD)
    member = session.get(UserTeam, (uid, team.tid))
    result.is_owner = bool(member and member.is_owner)
    result.is_sub_admin = bool(member and member.is_sub_admin)
    result.avatar_url = signed_avatar_url or avatar_url(team.avatar_object_key)
    if not check_team_permission(session, uid, team.tid, TEAM_SUB_ADMIN):
        result.invite_code = None
    return result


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


async def team_update_fields(request: Request) -> set[str]:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type and content_type not in {"multipart/form-data", "application/x-www-form-urlencoded"}:
        raise HTTPException(status_code=415, detail="Expected form data")
    return set((await request.form()).keys())


@router.patch("/{tid}", response_model=TeamResponse)
def update_team(
    tid: int,
    team_name: str | None = Form(None, max_length=100),
    description: str | None = Form(None, max_length=500),
    avatar: UploadFile | None = File(None),
    fields: set[str] = Depends(team_update_fields),
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TeamResponse:
    if TeamRepository(session).get_by_id(tid) is None:
        raise HTTPException(status_code=404, detail="Team not found")
    member = session.scalar(select(UserTeam).where(
        UserTeam.uid == current_user["id"], UserTeam.tid == tid,
    ).with_for_update())
    if member is None or not (member.is_owner or member.is_sub_admin):
        raise HTTPException(status_code=403, detail="Permission denied")
    team = session.scalar(select(Team).where(Team.tid == tid).with_for_update())
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    if "team_name" in fields and (team_name is None or not team_name.strip()):
        raise HTTPException(status_code=422, detail="Team name must not be empty")
    avatar_data = read_avatar(avatar) if avatar is not None else None
    if team_name is not None:
        team.team_name = team_name
    if "description" in fields:
        team.description = description
    signed_avatar = None
    if avatar_data is not None:
        signed_avatar = replace_avatar(session, team, f"avatars/teams/{tid}", avatar_data)
    else:
        session.commit()
    return visible_team(session, team, current_user["id"], signed_avatar_url=signed_avatar)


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