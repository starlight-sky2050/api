from typing import Any

from sqlalchemy import Column, MetaData, Table, or_, select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.team import Team
from app.models.team_asset import TeamAsset
from app.models.user import User
from app.repositories.asset_tag import AssetTagRepository
from app.schemas.asset import AssetResponse
from app.schemas.tag import TagResponse
from app.services.avatar import avatar_url
from app.services.storage import generate_presigned_thumbnail_url


team_asset_details = Table(
    "v_team_asset_details",
    MetaData(),
    Column("tid", TeamAsset.tid.type),
    Column("team_name", Team.team_name.type),
    Column("shared_at", TeamAsset.shared_at.type),
    Column("aid", Asset.aid.type),
    Column("owner_id", Asset.owner_id.type),
    Column("owner_name", User.display_name.type),
    Column("owner_avatar_object_key", User.avatar_object_key.type),
    Column("owner_avatar_fallback", User.avatar_url.type),
    Column("asset_name", Asset.asset_name.type),
    Column("description", Asset.description.type),
    Column("thumbnail_object_key", Asset.thumbnail_object_key.type),
    Column("file_name", Asset.file_name.type),
    Column("file_size_bytes", Asset.file_size_bytes.type),
    Column("poly_count", Asset.poly_count.type),
    Column("tri_count", Asset.tri_count.type),
    Column("vert_count", Asset.vert_count.type),
    Column("texture_resolution", Asset.texture_resolution.type),
    Column("is_pot", Asset.is_pot.type),
    Column("asset_created_at", Asset.created_at.type),
    schema="public",
)


def query_team_asset_details(
    session: Session,
    *,
    tid: int | None = None,
    tids: list[int] | None = None,
    exclude_owner_id: int | None = None,
) -> list[dict[str, Any]]:
    if (tid is None) == (tids is None):
        raise ValueError("Provide exactly one of tid or tids")
    if tids is not None and not tids:
        return []

    view = team_asset_details
    statement = select(view).order_by(view.c.aid, view.c.tid)
    if tid is not None:
        statement = statement.where(view.c.tid == tid)
    elif tids is not None:
        statement = statement.where(view.c.tid.in_(tids))
    if exclude_owner_id is not None:
        statement = statement.where(or_(view.c.owner_id != exclude_owner_id, view.c.owner_id.is_(None)))

    rows = session.execute(statement).mappings().all()
    tags = AssetTagRepository(session).get_tags_by_assets(list({row["aid"] for row in rows}))
    assets: dict[int, AssetResponse] = {}
    results = []
    for row in rows:
        if row["aid"] not in assets:
            assets[row["aid"]] = AssetResponse.model_validate({
                **row,
                "created_at": row["asset_created_at"],
                "tags": [TagResponse.model_validate(tag) for tag in tags.get(row["aid"], [])],
                "owner_avatar_url": avatar_url(row["owner_avatar_object_key"], row["owner_avatar_fallback"]),
                "thumbnail_url": (
                    generate_presigned_thumbnail_url(row["thumbnail_object_key"])
                    if row["thumbnail_object_key"] else None
                ),
            })
        results.append({
            **assets[row["aid"]].model_dump(),
            "tid": row["tid"],
            "team_name": row["team_name"],
            "shared_at": row["shared_at"],
            "asset_created_at": row["asset_created_at"],
            "owner_name": row["owner_name"],
        })
    return results
