from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import User
from app.modules.asset.models import (
    AssetGrant,
    AssetPermissionRequest,
    DataAsset,
)
from app.modules.asset.schemas import PermissionRequestCreate


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class AssetPermissionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_request(
        self, user: User, asset_id: str, payload: PermissionRequestCreate
    ) -> AssetPermissionRequest:
        asset = self.db.get(DataAsset, _uuid(asset_id, "资产"))
        if asset is None:
            raise ApiError("not_found", "资产不存在", status_code=404)
        if payload.valid_to <= payload.valid_from:
            raise ApiError("invalid_validity", "有效期结束必须晚于开始", status_code=400)
        request = AssetPermissionRequest(
            asset_id=asset.id,
            applicant_id=user.id,
            department_id=user.departments[0].id if user.departments else None,
            permissions=payload.permissions,
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            reason=payload.reason,
            status="pending",
        )
        self.db.add(request)
        self.db.commit()
        self.db.refresh(request)
        return request

    def list_requests(
        self, user: User, status: str | None, mine: bool
    ) -> list[AssetPermissionRequest]:
        stmt = select(AssetPermissionRequest).order_by(AssetPermissionRequest.created_at.desc())
        if mine or "admin" not in {role.code for role in user.roles}:
            stmt = stmt.where(AssetPermissionRequest.applicant_id == user.id)
        if status:
            stmt = stmt.where(AssetPermissionRequest.status == status)
        return list(self.db.scalars(stmt))

    def act(self, request_id: str, approve: bool, actor: User) -> AssetPermissionRequest:
        request = self.db.get(AssetPermissionRequest, _uuid(request_id, "权限申请"))
        if request is None:
            raise ApiError("not_found", "权限申请不存在", status_code=404)
        if request.status != "pending":
            raise ApiError("invalid_status", "申请已处理", status_code=409)
        request.status = "approved" if approve else "rejected"
        request.approved_by = actor.id
        request.approved_at = datetime.now(UTC)
        if approve:
            grant = AssetGrant(
                asset_id=request.asset_id,
                subject_type="user",
                subject_id=str(request.applicant_id),
                permissions=request.permissions,
                valid_from=request.valid_from,
                valid_to=request.valid_to,
                status="active",
                request_id=request.id,
            )
            self.db.add(grant)
        self.db.commit()
        self.db.refresh(request)
        return request

    def cancel(self, request_id: str, user: User) -> AssetPermissionRequest:
        request = self.db.get(AssetPermissionRequest, _uuid(request_id, "权限申请"))
        if request is None:
            raise ApiError("not_found", "权限申请不存在", status_code=404)
        if request.applicant_id != user.id:
            raise ApiError("forbidden", "只能撤销自己的申请", status_code=403)
        if request.status != "pending":
            raise ApiError("invalid_status", "只能撤销待审核申请", status_code=409)
        request.status = "cancelled"
        self.db.commit()
        self.db.refresh(request)
        return request

    def list_grants(self, user: User, asset_id: str | None) -> list[AssetGrant]:
        stmt = select(AssetGrant).order_by(AssetGrant.valid_to.desc())
        if "admin" not in {role.code for role in user.roles}:
            stmt = stmt.where(AssetGrant.subject_id == str(user.id))
        if asset_id:
            stmt = stmt.where(AssetGrant.asset_id == _uuid(asset_id, "资产"))
        grants = list(self.db.scalars(stmt))
        now = datetime.now(UTC)
        for grant in grants:
            if grant.status == "active" and grant.valid_to < now:
                grant.status = "expired"
        self.db.commit()
        return grants

    def revoke(self, grant_id: str) -> AssetGrant:
        grant = self.db.get(AssetGrant, _uuid(grant_id, "授权"))
        if grant is None:
            raise ApiError("not_found", "授权不存在", status_code=404)
        grant.status = "revoked"
        self.db.commit()
        self.db.refresh(grant)
        return grant

    def check(self, user: User, asset_id: str) -> dict[str, object]:
        grants = self.list_grants(user, asset_id)
        active = [grant for grant in grants if grant.status == "active"]
        permissions = sorted({permission for grant in active for permission in grant.permissions})
        return {
            "asset_id": asset_id,
            "allowed": bool(active),
            "permissions": permissions,
        }
