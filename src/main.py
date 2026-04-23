#!/usr/bin/env python3
"""
GitHubAutoCollection 主入口
执行流程: 搜索 -> 获取详情 -> 分析 -> 分类 -> 生成合集
"""

import os
import sys
import yaml
import argparse
from datetime import datetime

from github_api import GitHubAPI
from project_analyzer import ProjectAnalyzer
from categorizer import Categorizer
from description_generator import DescriptionGenerator
from collection_manager import CollectionManager


def load_config(config_path: str = "config/themes.yaml") -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_github_username(github: GitHubAPI) -> str:
    """获取当前 GitHub 用户名"""
    user = github._request("GET", "/user")
    if user and "login" in user:
        return user["login"]
    return ""


def push_to_remote_repo(
    github: GitHubAPI,
    theme_id: str,
    theme_config: dict,
    manager: CollectionManager,
) -> bool:
    """
    将生成的合集推送到指定的远程 GitHub 仓库。
    如果仓库不存在，自动创建。
    """
    target_repo = theme_config.get("target_repo")
    if not target_repo:
        print("No target_repo configured, skipping remote push.")
        return False

    # 解析 owner/repo
    if "/" in target_repo:
        owner, repo_name = target_repo.split("/", 1)
    else:
        owner = get_github_username(github)
        repo_name = target_repo

    if not owner:
        print("Could not determine GitHub owner. Skipping remote push.")
        return False

    full_repo = f"{owner}/{repo_name}"
    print(f"\nStep 5: Pushing collection to remote repo: {full_repo}")

    # 检查仓库是否存在
    if not github.repo_exists(owner, repo_name):
        print(f"  Repository {full_repo} does not exist. Creating...")
        created = github.create_repository(
            name=repo_name,
            description=theme_config.get("description", f"Auto-generated collection for {theme_id}"),
            private=False,
            auto_init=True,
        )
        if not created:
            print(f"  Failed to create repository {full_repo}.")
            return False
        print(f"  Repository created: {created.get('html_url')}")

    # 读取生成的文件
    theme_dir = os.path.join(manager.themes_dir, theme_id)
    readme_path = os.path.join(theme_dir, "README.md")
    metadata_path = os.path.join(theme_dir, "metadata.json")

    files_to_push = {}
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            files_to_push["README.md"] = f.read()
    if os.path.exists(metadata_path):
        with open(metadata_path, "r", encoding="utf-8") as f:
            files_to_push["metadata.json"] = f.read()

    if not files_to_push:
        print("No files to push.")
        return False

    # 推送
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    commit_msg = f"Auto-update collection - {theme_config.get('name', theme_id)} ({now})"
    ok = github.push_files(owner, repo_name, files_to_push, commit_msg)

    if ok:
        print(f"  Successfully pushed to https://github.com/{full_repo}")
    else:
        print(f"  Failed to push some files to {full_repo}.")
    return ok


def process_theme(
    theme_id: str,
    theme_config: dict,
    github: GitHubAPI,
    manager: CollectionManager,
    limit: int = 0,
    push_remote: bool = True,
) -> int:
    """处理单个主题，返回收录项目数"""
    print(f"\n{'='*60}")
    print(f"Processing theme: {theme_config.get('name', theme_id)}")
    print(f"{'='*60}\n")

    filters = theme_config.get("filters", {})
    queries = theme_config.get("search_queries", [theme_id])

    # 1. 搜索项目
    print("Step 1: Searching GitHub repositories...")
    repos = github.search_all_for_theme(
        queries=queries,
        min_stars=filters.get("min_stars"),
        max_stars=filters.get("max_stars"),
        updated_within_days=filters.get("updated_within_days"),
        max_results_per_query=theme_config.get("max_results_per_query", 30),
        sort=theme_config.get("sort", "stars"),
        order=theme_config.get("order", "desc"),
    )
    print(f"Found {len(repos)} unique repositories\n")

    if not repos:
        print("No repositories found.")
        return 0

    # 2. 获取详情并分析
    analyzer = ProjectAnalyzer()
    analyses = []

    print("Step 2: Analyzing repositories...")
    process_count = len(repos) if limit == 0 else min(limit, len(repos))
    for i, repo in enumerate(repos[:process_count], 1):
        owner = repo["owner"]["login"]
        name = repo["name"]
        print(f"  [{i}/{process_count}] {owner}/{name} ", end="", flush=True)

        # 获取 README
        readme = github.get_readme(owner, name)
        print("[readme]", end="", flush=True)

        # 分析
        analysis = analyzer.analyze(repo, readme)
        analyses.append(analysis)
        print(f" -> score={analysis['activity_score']:.0f}")

    # 3. 分类
    print("\nStep 3: Categorizing projects...")
    categorizer = Categorizer(
        categories_config=theme_config.get("categories", []),
        fallback_name=theme_config.get("fallback_category", "Others"),
    )
    categorized = categorizer.categorize_all(analyses)

    # 打印分类统计
    cat_counts = {}
    for a in categorized:
        cid = a["category"]["category_id"]
        cat_counts[cid] = cat_counts.get(cid, 0) + 1
    for cid, count in cat_counts.items():
        cat_name = next(
            (c["name"] for c in theme_config.get("categories", []) if c["id"] == cid),
            "Others",
        )
        print(f"  {cat_name}: {count}")

    # 4. 生成合集
    print("\nStep 4: Generating collection...")
    desc_generator = DescriptionGenerator()
    total = manager.update_collection(theme_id, theme_config, categorized, desc_generator)

    print(f"\nCollection updated locally: {total} projects in themes/{theme_id}/")

    # 5. 推送到远程仓库
    if push_remote:
        push_to_remote_repo(github, theme_id, theme_config, manager)

    return total


def main():
    parser = argparse.ArgumentParser(description="GitHubAutoCollection")
    parser.add_argument("--theme", type=str, help="Process specific theme only")
    parser.add_argument("--config", type=str, default="config/themes.yaml", help="Config file path")
    parser.add_argument("--token", type=str, default=os.environ.get("GITHUB_TOKEN"), help="GitHub token")
    parser.add_argument("--limit", type=int, default=0, help="Max projects to process per theme (0 = no limit)")
    args = parser.parse_args()

    if not args.token:
        print("Warning: No GITHUB_TOKEN provided. API rate limits will be strict (60 requests/hour).")
        print("Set GITHUB_TOKEN environment variable for higher limits.")

    config = load_config(args.config)
    github = GitHubAPI(token=args.token)
    manager = CollectionManager(themes_dir="themes")

    themes = config.get("themes", {})
    if args.theme:
        if args.theme not in themes:
            print(f"Error: Theme '{args.theme}' not found in config.")
            sys.exit(1)
        theme_configs = {args.theme: themes[args.theme]}
    else:
        theme_configs = themes

    total_all = 0
    for theme_id, theme_config in theme_configs.items():
        count = process_theme(theme_id, theme_config, github, manager, args.limit)
        total_all += count

    print(f"\n{'='*60}")
    print(f"All done. Total projects across all themes: {total_all}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
