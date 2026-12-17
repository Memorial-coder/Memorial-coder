# Memorial-coder 的 GitHub 个人主页卡片

> 仓库根目录的 `README.md` 是**给个人主页看的**，只有图片；本文是使用说明，不影响主页显示。

把头像转成 ASCII 字符画，和 Neofetch 风格的资料面板一起渲染成 SVG，显示在 GitHub 个人主页顶部。深色、浅色主题各一张，GitHub 会按访客的系统主题自动切换。

主页结构从上到下一共三层：**主页卡片 → 三个像素风链接按钮 → 吃豆人贡献图**（Pac-Man 吃格子，三只 Claude 珊瑚色小人在后面追）。

![预览](preview.png)

## 目录结构

```text
├── profile.json                 个人资料（标题、资料行、联系方式）
├── assets/
│   ├── avatar.jpg               头像原图
│   ├── ascii-art.txt            深色主题字符画（自动生成）
│   └── ascii-art-light.txt      浅色主题字符画（自动生成）
├── tools/
│   ├── image_to_ascii.py        头像 → 字符画
│   ├── build_card.py            字符画 + 资料 → 两张 SVG
│   ├── build_pacman.py          贡献日历 → 吃豆人动画（含三只 Claude）
│   ├── build_links.py           三个像素风链接按钮
│   └── fetch_stats.py           拉取 GitHub 统计（可选，需在 Actions 里跑）
├── cache/stats.json             统计数据缓存（fetch_stats.py 写入）
├── cache/calendar.json          贡献日历缓存（吃豆人图的数据源）
├── dark_mode.svg / light_mode.svg  最终卡片（自动生成）
├── link_{remote,taoyuan,email}_{dark,light}.svg  三个按钮（自动生成）
├── pacman_dark.svg / pacman_light.svg  吃豆人贡献图（自动生成）
├── README.md                    个人主页显示内容：只有三层图片
├── GUIDE.md                     本文
└── .github/workflows/profile-card.yml  每天自动刷新统计并重新生成卡片
```

## 本地使用

改完 `profile.json` 或换了头像后，在项目目录里跑：

```bash
python tools/image_to_ascii.py   # 头像 → 字符画（依赖 Pillow）
python tools/build_card.py       # 生成两张 SVG
python tools/build_pacman.py     # 生成吃豆人贡献图
python tools/build_links.py      # 生成三个链接按钮
```

本地浏览器打开 `preview.html` 可以看深色卡片，改里面的 `src` 可预览按钮和贡献图。

吃豆人图和链接按钮依赖 `cache/calendar.json`（贡献日历）和 `cache/stats.json`（统计）。本地没有这两份缓存时，可以先从 GitHub 仓库里拉下来，或者跑一次 `GITHUB_TOKEN=... python tools/fetch_stats.py`。

追赶 Pac-Man 的角色默认是 DeepSeek 蓝色鲸鱼（30 列像素位图，源文件 `assets/whale-src.svg` 来自 Simple Icons 的 DeepSeek 官方标志）。想换回 Claude 珊瑚色小人：

```bash
python tools/build_pacman.py --character claude
```

本地对比两版：`python tools/build_pacman.py --character claude --suffix _claude` 会生成 `pacman_claude_*.svg`（已 gitignore），浏览器打开 `compare.html` 即可 A/B 对比。

卡片左侧字符画默认是 `logo-matrix` 模式：`profile.json` 里 `logos` 列表的标志（DeepSeek 鲸鱼、OpenAI、Claude、Gemini）轮流由随机字符闪动组成，标志之间插三帧全屏乱码过渡，整体带同步的上下跳动。轮播成员和顺序改 `logos`；节奏改 `tools/build_card.py` 顶部的 `MATRIX_FLICKER`（闪动速度）、`MATRIX_FRAMES_PER`（每个标志停留帧数）、`MATRIX_NOISE_FRAMES`（过渡乱码帧数）。想换回猫头像字符画，把 `profile.json` 的 `art` 改成其他任意值即可。

字符画效果可调：`python tools/image_to_ascii.py --columns 96 --gamma 1.3`。
`--columns` 控制精度（24-160），`--gamma` 大于 1 时中间调更暗、背景更干净。

## 发布到 GitHub 个人主页

1. 在 GitHub 新建一个**与你用户名同名**的公开仓库：`Memorial-coder/Memorial-coder`。
2. 把本目录内容推送上去（README.md 必须在仓库根目录）。
3. 个人主页即显示三层图片；仓库里的 Actions 会每天自动刷新统计、贡献日历并提交新 SVG。

统计数字的更新依赖 Actions 里的内置 `GITHUB_TOKEN`（公开数据够用）；想统计私有仓库贡献，需要在仓库 Settings → Secrets 里加一个带 `read:user` 权限的 PAT，命名为 `STATS_TOKEN`。

## 修改链接按钮

按钮标签和图标在 `tools/build_links.py` 的 `LINKS` 里；按钮**实际跳转地址**在 `README.md` 里（GitHub 的 `<img>` 内部不可点击，所以每个按钮外面包一个 `<a>`）：

- 第一个按钮 → `https://remote.ymzcc.com/dsh-remote/`
- 第二个按钮 → `https://taoyuanxiang.ymzcc.com/#/`
- 第三个按钮 → `mailto:2401809969@qq.com`

## README 写法

三层图片都通过 `<picture>` 适配深浅主题，以卡片为例：

```html
<a href="https://remote.ymzcc.com/dsh-remote/">
  <picture>
    <source media="(prefers-color-scheme: dark)"
            srcset="https://raw.githubusercontent.com/Memorial-coder/Memorial-coder/main/dark_mode.svg">
    <img alt="Memorial-coder 的 GitHub 主页卡片"
         src="https://raw.githubusercontent.com/Memorial-coder/Memorial-coder/main/light_mode.svg">
  </picture>
</a>
```

## 修改资料

所有文字都在 `profile.json`：

- `title`：面板首行的终端标题，如 `memorial@coder`。
- `info`：中间的资料行。`null` 表示空行；键里带 `.` 会把点两侧分别着色（如 `Languages.Code`）。
- `contact`：联系方式区。
- 面板固定 58 列，单行放不下时生成脚本会直接报错，改短文字即可。

统计区文字固定为 Repos / Contributed / Stars / Commits / Followers / Lines of Code，数字来自 `cache/stats.json`；没有缓存时显示 `--` 占位。

## 致谢

卡片思路、排版算法、吃豆人贡献图与链接按钮均参考（部分直接移植）自 [ignaciochiappero](https://github.com/ignaciochiappero/ignaciochiappero) 的个人主页仓库。吃豆人后面追的三只珊瑚色小人是 Claude Code 吉祥物。
