from sqlalchemy.orm import Session

from app.models.user_team import UserTeam

ASSET_DOWNLOAD = "can_download"
ASSET_UPLOAD = "can_upload"
ASSET_DELETE = "can_delete"
TEAM_SUB_ADMIN = "is_sub_admin"


def check_team_permission(
    db: Session, uid: int, tid: int, required_pcode: str | None = None
) -> bool:
    member = db.get(UserTeam, (uid, tid))
    if member is None:
        return False
    if required_pcode is None or member.is_owner or member.is_sub_admin:
        return True
    return {
        ASSET_DOWNLOAD: member.can_download,
        ASSET_UPLOAD: member.can_upload,
        ASSET_DELETE: member.can_delete,
        TEAM_SUB_ADMIN: False,
    }.get(required_pcode, False)
