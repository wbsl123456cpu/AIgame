"""资源加载：贴图与音效，缺失时安全回退，不依赖当前工作目录。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import pygame

# 资源根目录：PyInstaller 打包后从 sys._MEIPASS 读；开发 / p4a(Android) 用 __file__ 所在目录
if getattr(sys, "_MEIPASS", None):
    ROOT = Path(sys._MEIPASS)
else:
    ROOT = Path(__file__).resolve().parent
SOUNDS_DIR = ROOT / "assets" / "sounds"
IMAGES_DIR = ROOT / "assets" / "images"


def save_dir() -> Path:
    """可写存档目录：PyInstaller 打包后放可执行文件旁，否则用项目/应用私有目录。"""
    if getattr(sys, "_MEIPASS", None):
        return Path(sys.executable).resolve().parent
    return ROOT

IMAGE_FILES: dict[str, str] = {
    "player": "player.png",
    "enemy": "enemy.png",
    "crate": "crate.png",
    "extraction": "extraction.png",
    "obstacle": "obstacle.png",
}

SOUND_FILES: dict[str, str] = {
    "shoot": "shoot.wav",
    "hit": "hit.wav",
    "pickup": "pickup.wav",
    "extract": "extract.wav",
    "player_death": "player_death.wav",
    "enemy_death": "enemy_death.wav",
}

_images: dict[str, Optional[pygame.Surface]] = {}
_sounds: dict[str, Optional[pygame.mixer.Sound]] = {}


def init() -> None:
    """初始化混音器并加载全部资源；缺文件置 None，绝不抛错。"""
    try:
        pygame.mixer.init()
    except pygame.error:
        pass  # 无音频设备时忽略
    for name, fname in IMAGE_FILES.items():
        _images[name] = _load_image(IMAGES_DIR / fname)
    for name, fname in SOUND_FILES.items():
        _sounds[name] = _load_sound(SOUNDS_DIR / fname)


def _load_image(path: Path) -> Optional[pygame.Surface]:
    try:
        return pygame.image.load(str(path)).convert_alpha()
    except (pygame.error, OSError):
        return None


def _load_sound(path: Path) -> Optional[pygame.mixer.Sound]:
    try:
        return pygame.mixer.Sound(str(path))
    except (pygame.error, OSError):
        return None


def get_image(name: str) -> Optional[pygame.Surface]:
    """返回贴图；缺失返回 None（调用方回退纯色矩形）。"""
    return _images.get(name)


def play_sound(name: str) -> None:
    """播放音效；无此音效或无资源时静默跳过。"""
    snd = _sounds.get(name)
    if snd is not None:
        try:
            snd.play()
        except pygame.error:
            pass
