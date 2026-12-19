"""物品与背包：物品静态定义、物品堆叠、8 格(4×2)背包。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class ItemDef:
    """物品静态定义，对应 config/items.json 的一项。"""

    id: str
    name: str
    weight_kg: float
    max_stack: int
    value: int
    usable: bool
    use: Optional[dict] = None


@dataclass
class ItemStack:
    """背包/仓库中的一格：物品 id 与数量。"""

    item_id: str
    count: int = 1


@dataclass
class Inventory:
    """玩家背包：8 格（4×2），每格放一个堆叠或为空。"""

    cols: int = 4
    rows: int = 2
    slots: list[Optional[ItemStack]] = field(default_factory=list)

    def __post_init__(self) -> None:
        """初始化为 cols*rows 个空格。"""
        if not self.slots:
            self.slots = [None] * (self.cols * self.rows)

    def total_weight_kg(self, item_defs: dict[str, ItemDef]) -> float:
        """按物品重量累加当前总负重。"""
        total = 0.0
        for slot in self.slots:
            if slot is not None:
                total += item_defs[slot.item_id].weight_kg * slot.count
        return total

    def add(self, item_id: str, count: int, item_defs: dict[str, ItemDef]) -> bool:
        """尝试放入物品；成功返回 True（自动堆叠、占新格）。"""
        if count <= 0 or item_id not in item_defs:
            return False
        max_stack = item_defs[item_id].max_stack
        # 优先并入已有同类堆叠
        for slot in self.slots:
            if slot is not None and slot.item_id == item_id and slot.count < max_stack:
                addable = min(count, max_stack - slot.count)
                slot.count += addable
                count -= addable
                if count == 0:
                    return True
        # 再占新空格
        for i, slot in enumerate(self.slots):
            if slot is None:
                addable = min(count, max_stack)
                self.slots[i] = ItemStack(item_id, addable)
                count -= addable
                if count == 0:
                    return True
        return count == 0

    def remove(self, item_id: str, count: int) -> bool:
        """取出指定数量的物品；不足返回 False。"""
        if count <= 0 or not self.has(item_id, count):
            return False
        remaining = count
        for i, slot in enumerate(self.slots):
            if slot is not None and slot.item_id == item_id:
                take = min(remaining, slot.count)
                slot.count -= take
                remaining -= take
                if slot.count == 0:
                    self.slots[i] = None
                if remaining == 0:
                    return True
        return remaining == 0

    def has(self, item_id: str, count: int = 1) -> bool:
        """是否持有至少 count 个指定物品。"""
        total = sum(s.count for s in self.slots if s is not None and s.item_id == item_id)
        return total >= count

    def total_items(self) -> int:
        """背包内物品总数量（用于结算显示）。"""
        return sum(s.count for s in self.slots if s is not None)

    def counts(self) -> dict[str, int]:
        """按物品 id 汇总数量。"""
        result: dict[str, int] = {}
        for slot in self.slots:
            if slot is not None:
                result[slot.item_id] = result.get(slot.item_id, 0) + slot.count
        return result

    def clear(self) -> None:
        """清空背包。"""
        for i in range(len(self.slots)):
            self.slots[i] = None
