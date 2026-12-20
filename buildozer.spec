[app]
title = Sou Da Che
package.name = soudache
package.domain = org.example
source.dir = .
source.include_exts = py,png,jpg,jpeg,wav,ogg,json,ttf,otf
source.exclude_dirs = tests,build,dist,__pycache__,.git,.github
version = 0.1

# 方案 A（默认，最稳）：用 p4a 自带的 pygame recipe（构建 pygame 2.1.0，非 pygame-ce）。
# 本项目只用 pygame 核心 API，运行正常；字体已自带 assets/font.ttf。
# 注意：pygame 2.1.0 引用 CPython 头文件 longintrepr.h，该文件自 Python 3.11 起被删除，
# 必须把 python3/hostpython3 固定在 3.10。
requirements = python3==3.10.11,hostpython3==3.10.11,pygame

# 方案 B（可选，真 pygame-ce）：取消下面两行注释，改用本地 recipe（见 p4a-recipes/）
# requirements = python3,pygame-ce
# p4a.local_recipes = ./p4a-recipes

orientation = landscape
fullscreen = 1

# Android 目标（不要写死 android.ndk，让 buildozer 自动下载）
android.archs = arm64-v8a
android.api = 33
android.minapi = 21
android.accept_sdk_license = True
# 跳过 buildozer 的 SDK 自动更新：它会把 Google 仓库里已下架的
# build-tools;38.0.0-rc2 当“最新版”去装而失败。CI 里已预装好
# build-tools 34.0.0 / platform-tools / platforms;android-33。
android.skip_update = True
# 用 p4a 的 develop 分支（master 太老、缺 aab 命令，会让 buildozer 直接报错）
p4a.branch = develop

[buildozer]
log_level = 2
warn_on_root = 1
