"""多类型撤离逻辑单元测试。"""
from __future__ import annotations

from game.extract import active_zone, condition_reason, step
from game.inventory import ItemDef
from game.player import Player
from game.state import GameState
from game.world import ExtractionZone, GenConfig, World, generate_world


def _world(zones: list[ExtractionZone]) -> World:
    w = World(width=20, height=20, tile_size_px=32)
    w.extraction_zones = zones
    return w


def _key_defs() -> dict[str, ItemDef]:
    return {"extract_key": ItemDef("extract_key", "撤离钥匙", 0.2, 5, 100, False, None)}


def test_two_distinct_zones_generated() -> None:
    w = generate_world(GenConfig(seed=11), {})
    kinds = [z.kind for z in w.extraction_zones]
    assert len(kinds) == 2
    assert kinds[0] != kinds[1]


def test_condition_normal_ok() -> None:
    zone = ExtractionZone(rect=(5, 5, 3, 3), kind="normal")
    assert condition_reason(zone, Player(), 100.0) == ""


def test_condition_timed_closed() -> None:
    zone = ExtractionZone(rect=(5, 5, 3, 3), kind="timed", open_time_s=30.0)
    assert condition_reason(zone, Player(), 30.0) == ""
    assert condition_reason(zone, Player(), 30.5) == "closed"


def test_condition_key_needed() -> None:
    zone = ExtractionZone(rect=(5, 5, 3, 3), kind="key", key_item="extract_key")
    player = Player()
    assert condition_reason(zone, player, 0.0) == "need_key"
    player.inventory.add("extract_key", 1, _key_defs())
    assert condition_reason(zone, player, 0.0) == ""


def test_step_normal_success_after_stay() -> None:
    zone = ExtractionZone(rect=(5, 5, 3, 3), kind="normal", extract_time_s=3.0)
    world = _world([zone])
    player = Player(position=(5 * 32.0, 5 * 32.0))
    t = 0.0
    ok = False
    z = None
    for _ in range(200):
        t, z, ok, _reason = step(player, world, 0.0, t, 0.016)
    assert ok is True
    assert z is zone


def test_step_timed_closed() -> None:
    zone = ExtractionZone(rect=(5, 5, 3, 3), kind="timed", open_time_s=10.0, extract_time_s=3.0)
    world = _world([zone])
    player = Player(position=(5 * 32.0, 5 * 32.0))
    t, _z, ok, reason = step(player, world, 20.0, 0.0, 0.016)
    assert ok is False
    assert reason == "closed"
    assert t == 0.0


def test_step_key_needed() -> None:
    zone = ExtractionZone(rect=(5, 5, 3, 3), kind="key", key_item="extract_key", extract_time_s=3.0)
    world = _world([zone])
    player = Player(position=(5 * 32.0, 5 * 32.0))
    _t, _z, ok, reason = step(player, world, 0.0, 0.0, 0.016)
    assert ok is False
    assert reason == "need_key"


def test_key_consumed_on_extract() -> None:
    world = _world([ExtractionZone(rect=(5, 5, 3, 3), kind="key", key_item="extract_key", extract_time_s=0.05)])
    player = Player(position=(5 * 32.0, 5 * 32.0))
    player.inventory.add("extract_key", 2, _key_defs())
    state = GameState(player=player, world=world, item_defs=_key_defs())
    for _ in range(10):
        state.update(0.016)
    assert state.extracted is True
    assert state.extracted_kind == "key"
    assert player.inventory.counts()["extract_key"] == 1  # 消耗 1 把
