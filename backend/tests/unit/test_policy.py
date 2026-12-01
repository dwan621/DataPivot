import uuid

import pytest

from app.errors import ApiError
from app.models import Permission, Role, User
from app.modules.policy.schemas import DataPolicyCreate
from app.modules.policy.service import PolicyService, mask_value
from app.security.passwords import hash_password


def _user(db):
    suffix = uuid.uuid4().hex[:8]
    permission = Permission(code=f"test:{suffix}", name="test", type="action")
    role = Role(code=f"role-{suffix}", name="role", permissions=[permission])
    user = User(
        username=f"user-{suffix}",
        password_hash=hash_password("123456"),
        display_name="User",
        roles=[role],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_mask_value_modes():
    assert mask_value("13812345678", "partial") == "13*******78"
    assert mask_value("secret", "full") == "***"
    assert len(str(mask_value("secret", "hash"))) == 8
    assert mask_value(None, "partial") is None


def test_policy_denies_table(db_session):
    user = _user(db_session)
    PolicyService(db_session).create(
        DataPolicyCreate(
            name=f"deny-{uuid.uuid4().hex[:8]}",
            subject_type="role",
            subject=user.roles[0].code,
            table_name="ods_payment",
            effect="deny",
        )
    )
    with pytest.raises(ApiError) as exc:
        PolicyService(db_session).authorize(user, {"ods_payment"})
    assert exc.value.status_code == 403


def test_policy_masks_column(db_session):
    user = _user(db_session)
    PolicyService(db_session).create(
        DataPolicyCreate(
            name=f"mask-{uuid.uuid4().hex[:8]}",
            subject_type="role",
            subject=user.roles[0].code,
            table_name="ods_payment",
            column_name="payer_name",
            effect="allow",
            mask_type="partial",
        )
    )
    masks = PolicyService(db_session).authorize(user, {"ods_payment"})
    assert masks == {"payer_name": "partial"}
    masked = PolicyService.mask_rows(["payer_name"], [["张三丰"]], masks)
    assert masked == [["***"]]


def test_policy_allow_list_blocks_other_tables(db_session):
    user = _user(db_session)
    PolicyService(db_session).create(
        DataPolicyCreate(
            name=f"allow-{uuid.uuid4().hex[:8]}",
            subject_type="role",
            subject=user.roles[0].code,
            table_name="ods_payment",
            effect="allow",
        )
    )
    PolicyService(db_session).authorize(user, {"ods_payment"})
    with pytest.raises(ApiError):
        PolicyService(db_session).authorize(user, {"ods_project"})
