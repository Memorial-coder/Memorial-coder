# Memorial-coder 的 GitHub 个人主页卡片

把头像转成 ASCII 字符画，和 Neofetch 风格的资料面板一起渲染成 SVG，显示在 GitHub 个人主页顶部。深色、浅色主题各一张，GitHub 会按访客的系统主题自动切换。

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
│   └── fetch_stats.py           拉取 GitHub 统计（可选，需在 Actions 里跑）
├── cache/stats.json             统计数据缓存（fetch_stats.py 写入）
├── dark_mode.svg / light_mode.svg  最终卡片（自动生成）
└── .github/workflows/profile-card.yml  每天自动刷新统计并重新生成卡片
```

## 本地使用

改完 `profile.json` 或换了头像后，在项目目录里跑：

```bash
python tools/image_to_ascii.py   # 头像 → 字符画（依赖 Pillow）
python tools/build_card.py       # 生成两张 SVG
```

本地浏览器打开 `preview.html` 可以同时看两张卡片的实际渲染效果。

字符画效果可调：`python tools/image_to_ascii.py --columns 96 --gamma 1.3`。
`--columns` 控制精度（24-160），`--gamma` 大于 1 时中间调更暗、背景更干净。

## 发布到 GitHub 个人主页

1. 在 GitHub 新建一个**与你用户名同名**的公开仓库：`Memorial-coder/Memorial-coder`。
2. 把本目录内容推送上去（README.md 必须在仓库根目录）。
3. 个人主页即显示卡片；仓库里的 Actions 会每天自动刷新 GitHub 统计并提交新 SVG。

统计数字的更新依赖 Actions 里的内置 `GITHUB_TOKEN`（公开数据够用）；想统计私有仓库贡献，需要在仓库 Settings → Secrets 里加一个带 `read:user` 权限的 PAT，命名为 `STATS_TOKEN`。

## README 写法

卡片通过 `<picture>` 适配深浅主题：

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

卡片思路与排版算法参考了 [ignaciochiappero](https://github.com/ignaciochiappero/ignaciochiappero) 的个人主页仓库。
