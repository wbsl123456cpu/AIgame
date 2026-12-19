"""Inventory 单元测试。"""
from __future__ import annotations

from game.inventory import Inventory, ItemDef


def _defs() -> dict[str, ItemDef]:
    return {
        "scrap": ItemDef("scrap", "废金属", 0.1, 20, 50, False, None),
        "medkit": ItemDef("medkit", "医疗包", 1.0, 1, 300, True, {"heal_hp": 50}),
    }


def test_add_stacks_same_item() -> None:
    inv = Inventory()
    assert inv.add("scrap", 5, _defs()) is True
    assert inv.add("scrap", 3, _defs()) is True
    assert inv.counts()["scrap"] == 8
    assert sum(1 for s in inv.slots if s is not None) == 1  # 堆叠到同一格


def test_add_when_full() -> None:
    inv = Inventory()
    defs = _defs()
    for _ in range(8):  # medkit 不可堆叠，8 个塞满
        assert inv.add("medkit", 1, defs) is True
    assert inv.add("medkit", 1, defs) is False


def test_remove_and_has() -> None:
    inv = Inventory()
    inv.add("scrap", 5, _defs())
    assert inv.has("scrap", 3) is True
    assert inv.remove("scrap", 3) is True
    assert inv.counts()["scrap"] == 2
    assert inv.has("scrap", 3) is False


def test_total_items_and_clear() -> None:
    inv = Inventory()
    inv.add("scrap", 5, _defs())
    inv.add("medkit", 2, _defs())
    assert inv.total_items() == 7
    inv.clear()
    assert inv.total_items() == 0
    assert inv.counts() == {}


def test_total_weight() -> None:
    inv = Inventory()
    inv.add("scrap", 5, _defs())
    assert abs(inv.total_weight_kg(_defs()) - 0.5) < 1e-9
