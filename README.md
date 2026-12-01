# 高考倒计时

面向高考一体机展示场景的倒计时桌面程序。2.0.0 起使用 pywebview + HTML / CSS / JavaScript 重写，支持无边框置底展示、可视化编辑、皮肤、时间表和管理密码。

作者：孙培煊  
Copyright © 2026 苏州矽励科技有限公司  
公司官网：https://xili-ai.github.io/

## 功能

- 自动计算并显示高考剩余天数。
- 主窗口无边框、可置底，适合一体机长期展示。
- 主界面悬浮设置菜单，支持编辑、时间表和修改密码。
- 编辑窗口左侧 1:1 预览，右侧工具栏可收起。
- 支持元素拖动、字体、颜色、图片、层级、透明度和显示状态。
- 支持窗口尺寸、位置、透明度、置底和居中。
- 支持皮肤预设、皮肤导入导出和背景图片。
- 支持日常时间段、特殊日期和特殊时间段。
- 编辑窗口元素设置内支持标语库的添加、删除和保存。
- 管理密码使用 PBKDF2 哈希，并通过 Windows DPAPI 保护。
- 配置自动校验和修复，损坏时不会导致程序崩溃。
- 支持临时关闭和 5 秒透明度撤销。
- 提供 EXE 与一键安装包，支持开机自启、快捷方式、卸载和重置密码。

## 环境

- Windows 10 / 11
- Python 3.8+
- 依赖见 `requirements.txt`

## 开发运行

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m src.main
```

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## 构建

```powershell
.\build\build_all.ps1
```

构建产物位于 `build\output\`。详细说明见 [build/README.md](build/README.md)。

## 数据目录

- 开发环境：项目根目录下的 `config`、`storage`、`logs`。
- 打包运行：安装目录下的 `data`，例如 `D:\GaoKaoCountdown\data`。
- 配置、管理密码、导入图片、日志和 WebView2 缓存均位于该目录。

## 重置管理密码

- 开发环境：运行 `scripts\reset_security.bat`。
- 已安装环境：开始菜单 → 高考倒计时 → 重置管理密码。

## 旧版本

2.0.0 之前的 Tkinter 版本源码归档在 [src/legacy](src/legacy/README.md)。

## 更新记录

见 [CHANGELOG.md](CHANGELOG.md)。



