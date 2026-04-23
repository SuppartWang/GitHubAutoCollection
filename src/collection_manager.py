"""
合集管理模块
维护项目元数据、避免重复、生成/更新合集文档
"""

import json
import os
from typing import Dict, List, Any, Optional
from datetime import datetime


class CollectionManager:
    """管理主题的合集数据和 Markdown 输出"""

    def __init__(self, themes_dir: str = "themes"):
        self.themes_dir = themes_dir

    def load_metadata(self, theme_id: str) -> Dict[str, Any]:
        """加载主题的元数据文件"""
        path = os.path.join(self.themes_dir, theme_id, "metadata.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"projects": {}, "last_updated": None, "theme_id": theme_id}

    def save_metadata(self, theme_id: str, metadata: Dict[str, Any]) -> None:
        """保存主题元数据"""
        dir_path = os.path.join(self.themes_dir, theme_id)
        os.makedirs(dir_path, exist_ok=True)
        path = os.path.join(dir_path, "metadata.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

    def save_readme(self, theme_id: str, content: str) -> None:
        """保存主题 README"""
        dir_path = os.path.join(self.themes_dir, theme_id)
        os.makedirs(dir_path, exist_ok=True)
        path = os.path.join(dir_path, "README.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    def merge_projects(
        self,
        existing: Dict[str, Any],
        new_analyses: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        合并新项目到已有合集中，避免重复，更新已有项目信息
        """
        projects_map = existing.get("projects", {})
        merged = []
        now = datetime.utcnow().isoformat()

        # 将新分析结果加入/更新
        for analysis in new_analyses:
            repo_id = str(analysis.get("repo_id"))
            if repo_id in projects_map:
                # 更新已有项目
                old = projects_map[repo_id]
                old["stars"] = analysis.get("stars", old.get("stars", 0))
                old["forks"] = analysis.get("forks", old.get("forks", 0))
                old["open_issues"] = analysis.get("open_issues", old.get("open_issues", 0))
                old["updated_at"] = analysis.get("updated_at", old.get("updated_at"))
                old["pushed_at"] = analysis.get("pushed_at", old.get("pushed_at"))
                old["activity_score"] = analysis.get("activity_score", old.get("activity_score", 0))
                old["category"] = analysis.get("category", old.get("category"))
                old["last_seen"] = now
                merged.append(old)
            else:
                # 新增项目
                analysis["first_seen"] = now
                analysis["last_seen"] = now
                projects_map[repo_id] = analysis
                merged.append(analysis)

        # 标记长期未更新的项目
        for repo_id, proj in projects_map.items():
            if not any(str(m.get("repo_id")) == repo_id for m in merged):
                proj["last_seen"] = now  # 即使没搜到也更新 last_seen

        return merged

    def group_by_category(self, analyses: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """按分类 ID 对项目分组，并按 stars 排序"""
        groups = {}
        for a in analyses:
            cat = a.get("category", {})
            cat_id = cat.get("category_id", "fallback")
            if cat_id not in groups:
                groups[cat_id] = []
            groups[cat_id].append(a)

        for cat_id in groups:
            groups[cat_id].sort(key=lambda x: x.get("stars", 0), reverse=True)

        return groups

    def update_collection(
        self,
        theme_id: str,
        theme_config: Dict[str, Any],
        new_analyses: List[Dict[str, Any]],
        desc_generator,
    ) -> int:
        """
        更新主题的合集文件

        Returns:
            最终项目总数
        """
        metadata = self.load_metadata(theme_id)
        merged = self.merge_projects(metadata, new_analyses)

        # 按活跃度过滤：如果 activity_score < 15 且 stars < 100 则淘汰（可选）
        active_projects = [
            p for p in merged
            if p.get("activity_score", 0) >= 10 or p.get("stars", 0) >= 100
        ]

        categorized = self.group_by_category(active_projects)
        categories_config = theme_config.get("categories", [])

        total = sum(len(v) for v in categorized.values())
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        readme = desc_generator.generate_collection_readme(
            theme_name=theme_config.get("name", theme_id),
            theme_description=theme_config.get("description", ""),
            categorized_projects=categorized,
            categories_config=categories_config,
            total_count=total,
            generation_date=now_str,
        )

        # 更新 metadata
        metadata["last_updated"] = now_str
        metadata["project_count"] = total
        metadata["projects"] = {str(p.get("repo_id")): p for p in active_projects}

        self.save_metadata(theme_id, metadata)
        self.save_readme(theme_id, readme)

        return total
