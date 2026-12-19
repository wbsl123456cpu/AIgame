"""撤离：多类型撤离点判定（普通/限时/钥匙）。"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from .world import point_in_rect

if TYPE_CHECKING:
    from .player import Player
    from .world import ExtractionZone, World


def active_zone(player: Player, world: World) -> Optional[ExtractionZone]:
    """返回玩家中心所在撤离区；不在任何区返回 None。"""
    for zone in world.extraction_zones:
        if point_in_rect(player.center(), world.rect_px(zone.rect)):
            return zone
    return None


def condition_reason(zone: ExtractionZone, player: Player, raid_time_s: float) -> str:
    """返回撤离条件未满足的原因；满足返回空字符串。"""
    if zone.kind == "timed" and raid_time_s > zone.open_time_s:
        return "closed"
    if zone.kind == "key" and not player.inventory.has(zone.key_item):
        return "need_key"
    return ""


def step(
    player: Player,
    world: World,
    raid_time_s: float,
    in_zone_time_s: float,
    dt: float,
) -> tuple[float, Optional[ExtractionZone], bool, str]:
    """推进撤离判定。

    返回 (新的区内停留秒数, 所在撤离区, 是否撤离成功, 未满足原因)。
    """
    zone = active_zone(player, world)
    if zone is None:
        return 0.0, None, False, ""
    reason = condition_reason(zone, player, raid_time_s)
    if reason:
        return 0.0, zone, False, reason
    t = in_zone_time_s + dt
    if t >= zone.extract_time_s:
        return t, zone, True, ""
    return t, zone, False, ""
