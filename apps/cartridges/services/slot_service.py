# -*- coding: utf-8 -*-
"""
卡带槽位、分享口令与权限解析服务 (Slot Service)

管理卡带的访问权限判定、分享口令 (SD-XXXX-XXXX) 生成/校验/兑换、
用户热插拔槽位安装/开关/升级/卸载以及安装人数的原子同步。
"""
import secrets
from datetime import datetime
from typing import Optional

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.cartridges.models import (
    Cartridge,
    CartridgeShareCode,
    UserCartridgeInstall,
)

# 避歧义字符集（剔除 0/O/1/I）
SHARE_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def normalize_share_code(code_str: Optional[str]) -> str:
    """规范化分享口令为去空白大写字符串"""
    return (code_str or "").strip().upper()


def _random_segment(length: int = 4) -> str:
    return "".join(secrets.choice(SHARE_CODE_ALPHABET) for _ in range(length))


def generate_share_code(
    cartridge: Cartridge,
    actor,
    label: str = "",
    max_uses: Optional[int] = None,
    expires_at: Optional[datetime] = None,
) -> CartridgeShareCode:
    """为指定卡带生成唯一的 SD-XXXX-XXXX 分享口令"""
    if max_uses is not None and max_uses < 1:
        raise ValueError("最大可用次数必须为正整数")

    for _ in range(20):
        candidate = f"SD-{_random_segment(4)}-{_random_segment(4)}"
        if not CartridgeShareCode.objects.filter(code=candidate).exists():
            return CartridgeShareCode.objects.create(
                cartridge=cartridge,
                code=candidate,
                created_by=actor,
                label=(label or "").strip()[:80],
                max_uses=max_uses,
                expires_at=expires_at,
            )

    raise RuntimeError("生成唯一分享口令失败，请稍后重试")


def validate_share_code(code_str: str) -> tuple[Optional[CartridgeShareCode], str]:
    """
    校验分享口令有效性：存在、未撤销、未过期、未达最大次数、所属卡带未归档。

    返回:
      - (CartridgeShareCode, "") 若有效
      - (None, 中文失败原因) 若无效
    """
    normalized = normalize_share_code(code_str)
    if not normalized:
        return None, "分享口令不能为空"

    code_obj = (
        CartridgeShareCode.objects.select_related(
            "cartridge",
            "cartridge__owner",
            "cartridge__latest_release",
        )
        .filter(code=normalized)
        .first()
    )
    if code_obj is None:
        return None, "分享口令不存在，请核对后重试"

    if code_obj.is_revoked:
        return None, "该分享口令已被作者撤销"

    if code_obj.expires_at is not None and code_obj.expires_at <= timezone.now():
        return None, "该分享口令已过期"

    if code_obj.max_uses is not None and code_obj.used_count >= code_obj.max_uses:
        return None, "该分享口令已达最大兑换次数"

    if code_obj.cartridge.is_archived:
        return None, "该卡带已归档，暂不可兑换"

    return code_obj, ""


def resolve_cartridge_access(
    user,
    cartridge: Cartridge,
    code_str: Optional[str] = None,
) -> tuple[bool, str, Optional[CartridgeShareCode]]:
    """
    解析用户对指定卡带的访问权限：
      - 作者本人或超级管理员永远可访问；
      - PUBLIC 所有人可访问；
      - UNLISTED 凭有效口令或已安装用户可访问；
      - PRIVATE 仅作者本人或超级管理员可访问。

    返回: (是否允许, 拒绝原因, 命中的有效口令对象)
    """
    is_auth = user is not None and getattr(user, "is_authenticated", False)
    if is_auth and (cartridge.owner_id == user.id or getattr(user, "is_superuser", False)):
        return True, "", None

    if cartridge.visibility == "PRIVATE":
        return False, "该卡带为私有卡带，仅作者本人可访问", None

    if cartridge.visibility == "PUBLIC":
        if cartridge.is_archived:
            if is_auth and UserCartridgeInstall.objects.filter(user=user, cartridge=cartridge).exists():
                return True, "", None
            return False, "该卡带已归档，暂不支持新用户访问", None
        return True, "", None

    if cartridge.visibility == "UNLISTED":
        if code_str:
            code_obj, err = validate_share_code(code_str)
            if code_obj is not None and code_obj.cartridge_id == cartridge.id:
                return True, "", code_obj
            if code_obj is not None and code_obj.cartridge_id != cartridge.id:
                return False, "该分享口令不适用于当前卡带", None
            return False, err or "分享口令无效", None

        if is_auth and UserCartridgeInstall.objects.filter(user=user, cartridge=cartridge).exists():
            return True, "", None

        return False, "该卡带需凭有效分享口令访问", None

    return False, "无权访问该卡带", None


def sync_install_count(cartridge: Cartridge) -> int:
    """重新统计并同步卡带的安装人数"""
    count = UserCartridgeInstall.objects.filter(cartridge=cartridge).count()
    Cartridge.objects.filter(pk=cartridge.pk).update(install_count=count)
    cartridge.install_count = count
    return count


def install_cartridge(
    user,
    cartridge: Cartridge,
    code_obj: Optional[CartridgeShareCode] = None,
) -> tuple[UserCartridgeInstall, bool]:
    """
    将卡带最新版本安装并插入用户卡槽。

    返回:
      - (UserCartridgeInstall, created_bool)
    """
    if not cartridge.latest_release_id:
        raise ValueError("该卡带尚未发布任何版本，暂时无法安装")

    with transaction.atomic():
        existing = (
            UserCartridgeInstall.objects.select_for_update()
            .select_related("cartridge", "cartridge__owner", "cartridge__latest_release", "installed_release")
            .filter(user=user, cartridge=cartridge)
            .first()
        )
        if existing is not None:
            if not existing.is_mounted:
                existing.is_mounted = True
                existing.save(update_fields=["is_mounted", "updated_at"])
            return existing, False

        # 若通过分享口令首次兑换，锁定口令行并二次核验余量
        locked_code: Optional[CartridgeShareCode] = None
        if code_obj is not None:
            locked_code = (
                CartridgeShareCode.objects.select_for_update()
                .filter(pk=code_obj.pk)
                .first()
            )
            if locked_code is None or locked_code.is_revoked:
                raise ValueError("该分享口令已被作者撤销")
            if locked_code.expires_at is not None and locked_code.expires_at <= timezone.now():
                raise ValueError("该分享口令已过期")
            if locked_code.max_uses is not None and locked_code.used_count >= locked_code.max_uses:
                raise ValueError("该分享口令已达最大兑换次数")

        install = UserCartridgeInstall.objects.create(
            user=user,
            cartridge=cartridge,
            installed_release=cartridge.latest_release,
            is_mounted=True,
            redeemed_via_code=locked_code,
        )
        Cartridge.objects.filter(pk=cartridge.pk).update(install_count=F("install_count") + 1)
        cartridge.refresh_from_db(fields=["install_count"])

        if locked_code is not None:
            CartridgeShareCode.objects.filter(pk=locked_code.pk).update(
                used_count=F("used_count") + 1
            )
            locked_code.refresh_from_db(fields=["used_count"])

        return install, True


def redeem_share_code(user, code_str: str, preview_only: bool = False) -> dict:
    """凭分享口令预览卡带信息或直接兑换插卡"""
    code_obj, err = validate_share_code(code_str)
    if code_obj is None:
        raise ValueError(err)

    cartridge = code_obj.cartridge
    if not cartridge.latest_release_id:
        raise ValueError("该卡带尚未发布任何版本，暂时无法兑换")

    already_installed = UserCartridgeInstall.objects.filter(user=user, cartridge=cartridge).exists()
    if preview_only:
        return {
            "preview": True,
            "already_installed": already_installed,
            "cartridge": cartridge,
            "share_code": code_obj,
            "install": None,
            "created": False,
        }

    install, created = install_cartridge(user, cartridge, code_obj=code_obj)
    return {
        "preview": False,
        "already_installed": already_installed,
        "cartridge": cartridge,
        "share_code": code_obj,
        "install": install,
        "created": created,
    }


def toggle_mount(user, install_id: int, is_mounted: bool) -> UserCartridgeInstall:
    """热插拔切换卡带槽位生效状态"""
    install = (
        UserCartridgeInstall.objects.select_related(
            "cartridge",
            "cartridge__owner",
            "cartridge__latest_release",
            "installed_release",
        )
        .filter(id=install_id, user=user)
        .first()
    )
    if install is None:
        raise UserCartridgeInstall.DoesNotExist("未找到对应的卡带槽位")

    target_state = bool(is_mounted)
    if install.is_mounted != target_state:
        install.is_mounted = target_state
        install.save(update_fields=["is_mounted", "updated_at"])
    return install


def upgrade_install(user, install_id: int) -> UserCartridgeInstall:
    """将用户卡带槽位一键升级至卡带最新发布版本"""
    install = (
        UserCartridgeInstall.objects.select_related(
            "cartridge",
            "cartridge__owner",
            "cartridge__latest_release",
            "installed_release",
        )
        .filter(id=install_id, user=user)
        .first()
    )
    if install is None:
        raise UserCartridgeInstall.DoesNotExist("未找到对应的卡带槽位")

    latest = install.cartridge.latest_release
    if latest is None:
        raise ValueError("该卡带暂无可升级的版本")

    if install.installed_release_id != latest.id:
        install.installed_release = latest
        install.save(update_fields=["installed_release", "updated_at"])
    return install


def uninstall_cartridge(user, install_id: int) -> None:
    """从用户卡带盒卸载卡带并同步安装人数"""
    with transaction.atomic():
        install = (
            UserCartridgeInstall.objects.select_related("cartridge")
            .filter(id=install_id, user=user)
            .first()
        )
        if install is None:
            raise UserCartridgeInstall.DoesNotExist("未找到对应的卡带槽位")
        cartridge = install.cartridge
        install.delete()
        sync_install_count(cartridge)
