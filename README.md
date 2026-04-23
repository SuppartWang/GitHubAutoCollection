# GitHubAutoCollection

自动化 GitHub 项目合集生成工具 —— 每天自动发现、分析、分类并整理特定主题的优质开源项目。

## 功能特性

- **自动发现**：通过 GitHub Search API 定时搜索特定主题的仓库
- **智能分析**：提取 README 内容，分析技术栈、活跃度、功能特征
- **自动分类**：基于关键词和 topics 将项目归类到预设分类中
- **统一描述**：为每个项目生成格式统一、信息丰富的 Markdown 卡片
- **定时更新**：通过 GitHub Actions 每天自动运行并推送更新
- **多主题支持**：通过配置文件轻松添加新主题

## 首个主题：机器人 (Robotics)

查看 [themes/robotics/README.md](themes/robotics/README.md) 获取完整的机器人开源项目合集。

分类包括：
- 人形/服务机器人
- 机械臂/运动控制
- AI / 机器人大脑 (SLAM, 导航, 感知)
- 移动机器人/自动驾驶
- 家用/教育机器人
- 工具/仿真平台

## 项目结构

```
GitHubAutoCollection/
├── .github/workflows/      # GitHub Actions 定时任务
├── src/                    # 核心 Python 模块
│   ├── main.py             # 主入口
│   ├── github_api.py       # GitHub API 客户端
│   ├── project_analyzer.py # 项目分析器
│   ├── categorizer.py      # 自动分类器
│   ├── description_generator.py  # Markdown 生成器
│   └── collection_manager.py     # 合集数据管理
├── config/
│   └── themes.yaml         # 主题配置文件
├── themes/
│   └── robotics/           # 各主题合集目录
│       ├── README.md       # 合集展示页
│       └── metadata.json   # 项目元数据
└── requirements.txt
```

## 本地运行

### 环境要求
- Python 3.10+
- GitHub Token (可选，但强烈建议配置以提高 API 限流)

### 安装依赖
```bash
pip install -r requirements.txt
```

### 运行全部主题
```bash
export GITHUB_TOKEN=your_github_token
python src/main.py
```

### 运行指定主题
```bash
python src/main.py --theme robotics
```

### 添加新主题

编辑 `config/themes.yaml`，在 `themes` 下添加新的主题配置：

```yaml
themes:
  your_theme_id:
    name: "主题名称"
    description: "主题描述"
    search_queries:
      - "keyword1"
      - "keyword2"
    filters:
      min_stars: 50
      max_stars: 50000
      updated_within_days: 730
    categories:
      - id: category_id
        name: "分类名称"
        keywords: ["keyword"]
```

运行后，新的主题合集将自动生成在 `themes/your_theme_id/` 目录下。

## GitHub Token

本项目使用 GitHub API 搜索仓库。未认证时每小时限 60 次请求，认证后每小时 5000 次。

获取 Token：
1. 访问 [GitHub Settings > Developer settings > Personal access tokens](https://github.com/settings/tokens)
2. 生成一个 `public_repo` 权限的 token
3. 在仓库 Settings > Secrets and variables > Actions 中添加 `GITHUB_TOKEN` secret

## 许可证

MIT
