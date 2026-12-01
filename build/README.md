# 构建与安装包

## 目录说明

- `build_exe.ps1`：使用 PyInstaller 构建 `GaoKaoCountdown.exe`。
- `build_installer.ps1`：使用 Inno Setup 把 EXE 打包成一键安装程序。
- `build_all.ps1`：依次构建 EXE 和安装包。
- 开发环境重置密码脚本位于项目根目录：`scripts\reset_security.bat`。
- `app.spec`：PyInstaller 配置。
- `installer.iss`：Inno Setup 安装脚本。
- `tools/InnoSetup/`：随构建目录附带的 Inno Setup 编译器。
- `redist/`：WebView2 Runtime 引导程序。

## 构建

在项目根目录运行：

```powershell
.\build\build_all.ps1
```

输出：

- 程序目录：`build\output\GaoKaoCountdown\`
- 可执行文件：`build\output\GaoKaoCountdown\GaoKaoCountdown.exe`
- 一键安装包：`build\output\GaoKaoCountdown-Setup-2.1.0.exe`

## 安装行为

- 默认安装到当前用户目录：`%LOCALAPPDATA%\Programs\GaoKaoCountdown`，无需管理员权限；安装时可修改路径。
- 配置、密码、导入图片、日志和 WebView2 缓存保存在安装目录下的 `data` 子目录，例如 `D:\GaoKaoCountdown\data`。
- 创建桌面快捷方式、开始菜单快捷方式、卸载入口和“重置管理密码”快捷方式。
- 默认勾选“开机自动启动”，在当前用户登录时启动高考倒计时。
- 安装包内附带 WebView2 Runtime 引导程序；目标机器没有 WebView2 时会尝试静默安装。
- 主程序和安装程序均为无命令行窗口模式。

## 重置管理密码

- 开发环境：双击 `scripts\reset_security.bat`。
- 已安装环境：开始菜单 → 高考倒计时 → 重置管理密码。
- 也可以直接运行：`GaoKaoCountdown.exe --reset-security`。

## 注意

- 当前安装包未做代码签名，首次运行可能触发 Windows SmartScreen 提示。
- 安装包为当前用户安装；如需给多个 Windows 用户共用，需要改为 ProgramData/Program Files 方案。


