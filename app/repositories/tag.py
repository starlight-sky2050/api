from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.tag import Tag
from app.models.asset_tag import AssetTag
from app.models.asset import Asset
from app.models.team_asset import TeamAsset
from app.models.user_tag import UserTag
from app.models.user_team import UserTeam

SYSTEM_TAGS = ("角色", "場景", "道具", "建築", "載具", "植物自然", "動物生物", "貼圖材質", "AI生成")


class TagRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_all(self) -> list[Tag]:
        return list(self.session.scalars(select(Tag).order_by(Tag.tgid)).all())

    def get_by_id(self, tgid: int) -> Tag | None:
        return self.session.get(Tag, tgid)

    def get_by_name(self, tag_name: str) -> Tag | None:
        return self.session.scalar(select(Tag).where(func.lower(Tag.tag_name) == func.lower(tag_name)))

    def get_available(self, uid: int, team_scope: bool) -> tuple[list[Tag], list[Tag]]:
        system = list(self.session.scalars(select(Tag).where(Tag.tag_type == "system").order_by(Tag.tgid)))
        owned = select(UserTag.tgid).where(UserTag.uid == uid)
        condition = Tag.tgid.in_(owned)
        if team_scope:
            shared = (
                select(AssetTag.tgid)
                .join(TeamAsset, TeamAsset.aid == AssetTag.aid)
                .join(UserTeam, UserTeam.tid == TeamAsset.tid)
                .where(UserTeam.uid == uid)
            )
            condition = or_(condition, Tag.tgid.in_(shared))
        custom = list(self.session.scalars(select(Tag).where(Tag.tag_type == "custom", condition).order_by(Tag.tgid)))
        return system, custom

    def get_owned_ids(self, uid: int) -> set[int]:
        return set(self.session.scalars(select(UserTag.tgid).where(UserTag.uid == uid)))

    def remove_personal(self, uid: int, tag: Tag) -> None:
        self.session.execute(delete(AssetTag).where(
            AssetTag.tgid == tag.tgid,
            AssetTag.aid.in_(select(Asset.aid).where(Asset.owner_id == uid)),
        ))
        self.session.execute(delete(UserTag).where(UserTag.uid == uid, UserTag.tgid == tag.tgid))
        self.session.flush()
        has_users = self.session.scalar(select(UserTag.tgid).where(UserTag.tgid == tag.tgid).limit(1))
        has_assets = self.session.scalar(select(AssetTag.tgid).where(AssetTag.tgid == tag.tgid).limit(1))
        if has_users is None and has_assets is None:
            self.session.delete(tag)

    def find_or_create(self, name: str, tag_type: str) -> Tag:
        tag = self.get_by_name(name)
        if tag is not None:
            return tag
        try:
            with self.session.begin_nested():
                tag = Tag(tag_name=name, tag_type=tag_type)
                self.session.add(tag)
                self.session.flush()
        except IntegrityError:
            tag = self.get_by_name(name)
            if tag is None:
                raise
        return tag

    def add_association(self, model: type[UserTag] | type[AssetTag], **keys: int) -> None:
        if self.session.get(model, tuple(keys.values())) is not None:
            return
        try:
            with self.session.begin_nested():
                self.session.add(model(**keys))
                self.session.flush()
        except IntegrityError:
            if self.session.get(model, tuple(keys.values())) is None:
                raise

    def seed_system_tags(self) -> None:
        for name in SYSTEM_TAGS:
            tag = self.find_or_create(name, "system")
            tag.tag_type = "system"
        self.session.commit()

    def create(self, tag_data: dict[str, Any]) -> Tag:
        tag = Tag(**tag_data)
        self.session.add(tag)
        self.session.commit()
        self.session.refresh(tag)
        return tag

    def update(self, tgid: int, tag_data: dict[str, Any]) -> Tag | None:
        tag = self.get_by_id(tgid)
        if tag is None:
            return None

        for field, value in tag_data.items():
            setattr(tag, field, value)
        self.session.commit()
        self.session.refresh(tag)
        return tag

    def delete(self, tgid: int) -> Tag | None:
        tag = self.get_by_id(tgid)
        if tag is None:
            return None

        self.session.delete(tag)
        self.session.commit()
        return tag