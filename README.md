# 智能查词 - Smart Dictionary

基于 [ECDict](https://github.com/skywind3000/ECDict) 完整词典（770,611 词条）的纯前端离线英语查词网页。

## ✨ 功能特性

- 📖 **770,611 词条**：涵盖 CET-4/CET-6/考研/雅思/托福/GRE 等全量词汇
- 🔌 **离线可用**：首次加载后完全离线使用
- 🔍 **中英搜索**：支持英文单词和中文释义双向查询
- 💡 **搜索建议**：输入时实时显示匹配单词
- ❤️ **生词本**：单词收藏，localStorage 本地持久化
- 🔊 **语音发音**：浏览器 SpeechSynthesis，支持英式/美式
- 📊 **词频标注**：BNC 词频排名，辅助学习优先级
- 📱 **响应式设计**：手机/平板/桌面均可使用

## 📁 项目结构

```
smart-dictionary/
├── scripts/
│   └── convert.py          # Python 转换脚本（CSV → 分块 JS）
├── docs/
│   ├── index.html          # 主页面
│   └── chunks/             # 词典数据（用户自行生成）
│       ├── dict-index.js   # 索引文件 (~14MB)
│       ├── dict_0.js ~ dict_15.js  # 分块文件 (各 ~4MB)
│       ├── wordroot.js     # 词根数据
│       └── resemble.js     # 近义词数据
├── .gitignore
└── README.md
```

> **注意**：`docs/chunks/` 目录下的文件由用户运行脚本生成，**不包含在 Git 仓库中**。

---

## 🚀 快速开始

### 方法一：本地构建（推荐）

#### 前置要求

- Python 3.6+
- 网络连接（用于下载词典数据）

#### 步骤

```bash
# 1. 克隆仓库
git clone https://github.com/你的用户名/smart-dictionary.git
cd smart-dictionary

# 2. 运行转换脚本（自动下载词典数据并生成分块文件）
python3 scripts/convert.py

# 3. 启动本地服务器
cd docs
python3 -m http.server 8080

# 4. 打开浏览器访问
# http://localhost:8080
```

#### 转换脚本参数

```bash
# 使用默认设置（自动下载 + 输出到 docs/chunks/）
python3 scripts/convert.py

# 指定已有的 stardict.csv 文件
python3 scripts/convert.py --input /path/to/stardict.csv

# 指定输出目录
python3 scripts/convert.py --output ./my-chunks/

# 调整分块大小（默认 50000 条/块）
python3 scripts/convert.py --chunk-size 30000

# 仅下载 stardict.csv（不转换）
python3 scripts/convert.py --download
```

### 方法二：从 npm 包获取数据

如果你已经安装了 Node.js，可以通过 npm 获取 ECDict 数据：

```bash
# 1. 安装 ecdict npm 包
npm install ecdict

# 2. 运行转换脚本（自动检测 node_modules/ecdict/data/dict.json）
python3 scripts/convert.py

# 3. 启动服务器
cd docs && python3 -m http.server 8080
```

### 方法三：手动下载 CSV

如果自动下载失败，可以手动下载：

1. 访问 [ECDict Releases](https://github.com/skywind3000/ECDict/releases)
2. 下载 `ecdict-csv-28.7z`（需要 7z 解压）
3. 解压得到 `stardict.csv`
4. 运行转换脚本：

```bash
python3 scripts/convert.py --input /path/to/stardict.csv
```

---

## 🌐 在线部署

### GitHub Pages

```bash
# 1. 克隆仓库
git clone https://github.com/你的用户名/smart-dictionary.git
cd smart-dictionary

# 2. 生成分块文件
python3 scripts/convert.py

# 3. 提交并推送
git add docs/chunks/
git commit -m "Add dictionary chunks"
git push

# 4. 在 GitHub 仓库设置中启用 Pages
#    Settings → Pages → Source → main → /docs
```

> ⚠️ **注意**：GitHub 有单文件 100MB 限制。分块文件各约 4MB，索引文件约 14MB，均符合要求。但总文件较大（~74MB），首次推送可能较慢。

### Netlify（推荐，支持拖拽部署）

1. 运行 `python3 scripts/convert.py` 生成分块文件
2. 访问 [https://app.netlify.com/drop](https://app.netlify.com/drop)
3. 将 `docs/` 文件夹拖拽到页面中
4. 等待部署完成，获得网址

### Vercel

```bash
# 1. 安装 Vercel CLI
npm i -g vercel

# 2. 在 docs 目录下部署
cd docs
vercel

# 3. 按提示操作即可
```

---

## 📖 使用说明

### 英文查询
在搜索框输入英文单词（如 `beautiful`、`serendipity`），点击查询或按回车。

### 中文查询
在搜索框输入中文释义（如 `美丽`、`勇气`），系统会搜索所有包含该中文的词条。

### 搜索建议
输入英文时，会实时显示匹配的单词建议，点击即可查询。

### 生词本
点击结果卡片上的 ❤️ 按钮收藏单词，切换到"生词本"标签查看所有收藏。

### 发音
点击结果卡片上的 🔊 按钮，使用浏览器语音合成朗读单词。

---

## 🔧 技术说明

### 数据加载策略

| 阶段 | 操作 | 大小 |
|------|------|------|
| 页面打开 | 检测本地分块文件是否存在 | - |
| 索引加载 | 加载 `dict-index.js` | ~14MB |
| 单词查询 | 根据索引按需加载对应分块 | ~4MB/次 |
| 后续查询 | 从内存缓存读取 | 0 |

### 分块文件格式

```javascript
// 索引文件 (dict-index.js)
var ECDictIndex = {"hello": 0, "world": 0, "serendipity": 12, ...};

// 分块文件 (dict_0.js)
var ECDictChunk0 = [
  {"w": "hello", "p": "həˈloʊ", "t": "int. 你好；喂", "b": 187, "f": 4563},
  ...
];

// 词根文件 (wordroot.js)
var ECDictWordRoot = {
  "hom": {"m": "man, human", "o": "Latin", "e": ["homage", "homicide"]},
  ...
};

// 近义词文件 (resemble.js)
var ECDictResemble = {
  "happy": [{"w": "glad", "d": "feeling happy"}, ...],
  ...
};
```

### 字段说明

| 字段 | 全称 | 说明 |
|------|------|------|
| w | word | 单词（小写） |
| p | phonetic | 音标 |
| t | translation | 中文释义（含词性前缀） |
| b | bnc | BNC 词频排名（数字越小越常用） |
| f | frq | 频率值 |

---

## ❓ 常见问题

### Q: 首次加载很慢？
A: 首次需要下载 ~14MB 索引文件，之后查询按需加载分块。建议在 WiFi 环境下首次使用。

### Q: 中文搜索结果不准确？
A: 中文搜索会遍历所有分块，可能需要加载多个分块。建议优先使用英文搜索。

### Q: 如何更新词典数据？
A: 重新运行 `python3 scripts/convert.py` 即可。如果使用 `--download` 参数会自动获取最新版本。

### Q: 可以在手机上使用吗？
A: 可以。页面采用响应式设计，手机浏览器可直接访问。

### Q: 数据存储在哪里？
A: 生词本数据存储在浏览器 localStorage 中。词典分块缓存在内存中，刷新页面需要重新加载。

---

## 📄 License

[MIT License](LICENSE)

ECDict 数据来源：[skywind3000/ECDict](https://github.com/skywind3000/ECDict)（MIT License）
