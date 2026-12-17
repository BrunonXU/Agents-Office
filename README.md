# Agents Office 🐈

把 Codex 和 Antigravity 放进同一间像素办公室。每个任务有一组工位，戴皇冠的是主 Agent，下面是它派出去的成员。点一下工位，就能看分工、最近动作和已上报的计划进度。

打开 **只看工作中**，两个隔间只留下正在做事的成员和他们的上级。离开一会儿再回来，点右上角的 **老板汇报**，就能看哪些团队有了新进展、哪些问题需要你决定。

![Agents Office 演示办公室，左边是 Codex 城市漫游地图团队，右边是 Antigravity 旅行手帐团队，右栏展示成员关系和进度](assets/office.png)

*截图来自演示模式，任务、成员、进度、时间和额度均为虚构示例。*

## 让 Agent 帮你打开

把下面这句话交给运行在自己电脑上的 Codex。

> 请把 https://github.com/BrunonXU/Agents-Office.git 安装为 agents-office Skill，按仓库根目录的 SKILL.md 立即启动，检查本机的 Codex 和 Antigravity 记录，并在默认浏览器打开办公室。

以后直接说「用 `$agents-office` 打开办公室」。首次安装后，部分客户端需要新开会话才能识别 Skill。

## 也可以自己运行

安装 Git 和 Python 3.10 或更新版本。把仓库克隆到本机的技能目录后，执行启动命令。已克隆过的用户直接执行最后一行。

**Windows PowerShell**

```powershell
git clone https://github.com/BrunonXU/Agents-Office.git "$HOME\.codex\skills\agents-office"
py -3 "$HOME\.codex\skills\agents-office\scripts\office.py"
```

**macOS 或 Linux**

```bash
git clone https://github.com/BrunonXU/Agents-Office.git "$HOME/.codex/skills/agents-office"
python3 "$HOME/.codex/skills/agents-office/scripts/office.py"
```

启动器会自动打开浏览器。重复运行会重新打开现有办公室。在启动命令最后加上 `--demo` 可以离线体验截图里的示例。加上 `status` 查看状态，`doctor` 检查数据源，`stop` 停止后台服务。演示版用 `stop --demo` 单独关闭。

## 怎么看工位

- **小电脑**表示有工作活动。Codex 根据近期工具调用推断，后台静默时可能有延迟。绿色勾表示本轮收尾，举手表示有问题需要你决定。
- **最近任务**每个隔间保留五个，正在工作的团队单独展示。隐藏团队不会删除会话。能确认上下级的跨平台委派归入发起团队。
- **老板汇报**按上海时间回看最近七个自然日。离开汇报以当前浏览器最近一次查看为起点。主 Agent 的回复只显示简短预览。
- **额度**按本地记录展示。当前支持 Codex 会话上报的剩余额度与重置时间。没有可靠读数的额度条会收起，演示中的 Gemini 额度是样例。

## 本地数据

办公室查找当前用户的 `~/.codex/sessions`、`~/.codex/archived_sessions`、`~/.gemini/antigravity` 和 `~/.gemini/antigravity-cli`，也识别自定义的 `CODEX_HOME`。请在存有这些记录的电脑上运行。连接远程服务器时，办公室看到的是那台服务器上的记录。

检测到数据源后，首次启动会下载并校验 [AgentsView v0.52.0](https://github.com/kenn-io/agentsview/releases/tag/v0.52.0) 的官方命令行程序，作为本地索引器。办公室有自己的界面和启动器，无需安装完整桌面客户端。启动器支持 Windows、Linux、macOS 的 x64 和 ARM64 包。

服务只监听本机回环地址，启动器自动完成浏览器授权。个人索引包含会话内容，连同偏好和运行凭据保存在 `~/.agents-office`。请勿共享这个目录、私有启动链接或真实工作截图。关闭浏览器后服务仍在本机运行，重启电脑后按需再打开。
