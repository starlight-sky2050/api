import hashlib
import secrets
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.member import Member
from app.models.user import User
from app.models.user_team import UserTeam


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_all(self) -> list[User]:
        return list(self.session.scalars(select(User).order_by(User.id)).all())

    def get_by_id(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def get_by_username(self, username: str) -> User | None:
        return self.session.scalar(select(User).where(User.username == username))

    def get_profile_data(self, user_id: int) -> dict[str, Any] | None:
        asset_count = (
            select(func.count(Asset.aid))
            .where(Asset.owner_id == User.id)
            .correlate(User)
            .scalar_subquery()
        )
        team_count = (
            select(func.count())
            .select_from(UserTeam)
            .where(UserTeam.uid == User.id)
            .correlate(User)
            .scalar_subquery()
        )
        statement = (
            select(
                User.id.label("id"),
                User.display_name,
                User.email.label("user_email"),
                Member.email.label("member_email"),
                Member.picture.label("member_picture"),
                User.avatar_url,
                User.bio,
                asset_count.label("asset_count"),
                team_count.label("team_count"),
            )
            .outerjoin(Member, Member.user_id == User.id)
            .where(User.id == user_id)
        )
        row = self.session.execute(statement).mappings().one_or_none()
        if row is None:
            return None

        profile_id = row["id"]
        return {
            "id": profile_id,
            "user_code": f"{profile_id:010d}",
            "email": row["user_email"] or row["member_email"] or "",
            "display_name": row["display_name"] or "User",
            "avatar_url": row["avatar_url"] or row["member_picture"],
            "bio": row["bio"],
            "asset_count": row["asset_count"],
            "team_count": row["team_count"],
        }

    def create(self, user_data: dict[str, Any]) -> User:
        user_data = dict(user_data)
        user_data["password"] = self._hash_password(user_data["password"])
        user = User(**user_data)
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user

    def update(self, user_id: int, user_data: dict[str, Any]) -> User | None:
        user = self.get_by_id(user_id)
        if user is None:
            return None

        user_data = dict(user_data)
        if user_data.get("password") is not None:
            user_data["password"] = self._hash_password(user_data["password"])
        for field, value in user_data.items():
            setattr(user, field, value)
        self.session.commit()
        self.session.refresh(user)
        return user

    def delete(self, uid: int) -> User | None:
        user = self.get_by_id(uid)
        if user is None:
            return None

        self.session.delete(user)
        self.session.commit()
        return user

    @staticmethod
    def _hash_password(password: str) -> str:
        salt = secrets.token_bytes(16)
        password_hash = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=64
        )
        return f"scrypt$16384${salt.hex()}${password_hash.hex()}"