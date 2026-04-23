"""
GitHub API 封装模块
负责搜索项目、获取项目详情、README 内容等
"""

import os
import time
import base64
import requests
from typing import List, Dict, Optional, Any
from urllib.parse import quote


class GitHubAPI:
    """GitHub API 客户端，支持搜索和元数据获取"""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: Optional[str] = None):
        self.token = token or os.environ.get("GITHUB_TOKEN")
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "GitHubAutoCollection/1.0"
        })
        if self.token:
            self.session.headers["Authorization"] = f"token {self.token}"
        self._rate_limit_remaining = 5000
        self._rate_limit_reset = 0

    def _handle_rate_limit(self, response: requests.Response) -> None:
        """记录并处理速率限制"""
        self._rate_limit_remaining = int(
            response.headers.get("X-RateLimit-Remaining", self._rate_limit_remaining)
        )
        self._rate_limit_reset = int(
            response.headers.get("X-RateLimit-Reset", self._rate_limit_reset)
        )

        if self._rate_limit_remaining < 5:
            wait_time = max(self._rate_limit_reset - time.time(), 0) + 1
            print(f"⏳ 接近速率限制，等待 {wait_time:.0f} 秒...")
            time.sleep(wait_time)

    def _request(self, method: str, endpoint: str, **kwargs) -> Optional[Any]:
        """带重试的通用请求方法"""
        url = f"{self.BASE_URL}{endpoint}"
        max_retries = 3

        for attempt in range(max_retries):
            try:
                response = self.session.request(method, url, **kwargs)
                self._handle_rate_limit(response)

                if response.status_code in (200, 201):
                    return response.json()
                elif response.status_code == 404:
                    print(f"⚠️ 404 Not Found: {url}")
                    return None
                elif response.status_code == 403:
                    print(f"⚠️ 403 Forbidden (可能是速率限制): {url}")
                    if self._rate_limit_remaining < 5:
                        continue
                    return None
                else:
                    print(f"⚠️ HTTP {response.status_code}: {url}")
                    if attempt < max_retries - 1:
                        time.sleep(2 ** attempt)
                        continue
                    return None
            except requests.RequestException as e:
                print(f"⚠️ 请求异常 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    return None
        return None

    def search_repositories(
        self,
        query: str,
        sort: str = "stars",
        order: str = "desc",
        per_page: int = 30,
        page: int = 1,
        min_stars: Optional[int] = None,
        max_stars: Optional[int] = None,
        updated_within_days: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """搜索 GitHub 仓库"""
        q = query
        if min_stars is not None:
            q += f" stars:>={min_stars}"
        if max_stars is not None:
            q += f" stars:<={max_stars}"
        if updated_within_days is not None:
            from datetime import datetime, timedelta
            since = (datetime.utcnow() - timedelta(days=updated_within_days)).strftime("%Y-%m-%d")
            q += f" pushed:>={since}"

        params = {
            "q": q,
            "sort": sort,
            "order": order,
            "per_page": min(per_page, 100),
            "page": page,
        }

        data = self._request("GET", "/search/repositories", params=params)
        if data and "items" in data:
            return data["items"]
        return []

    def get_repository(self, owner: str, repo: str) -> Optional[Dict[str, Any]]:
        """获取仓库详细信息"""
        return self._request("GET", f"/repos/{owner}/{repo}")

    def get_readme(self, owner: str, repo: str) -> Optional[str]:
        """获取仓库 README 内容（原始文本）"""
        # 先尝试获取 README 的 base64 内容
        readme_info = self._request("GET", f"/repos/{owner}/{repo}/readme")
        if not readme_info:
            return None

        content = readme_info.get("content", "")
        encoding = readme_info.get("encoding", "")

        if encoding == "base64" and content:
            try:
                decoded = base64.b64decode(content).decode("utf-8", errors="replace")
                return decoded
            except Exception as e:
                print(f"⚠️ README 解码失败 {owner}/{repo}: {e}")
                return None
        return None

    def get_repo_languages(self, owner: str, repo: str) -> Optional[Dict[str, int]]:
        """获取仓库使用的编程语言及代码量"""
        return self._request("GET", f"/repos/{owner}/{repo}/languages")

    def get_recent_commits(self, owner: str, repo: str, per_page: int = 5) -> List[Dict[str, Any]]:
        """获取最近的提交记录"""
        data = self._request("GET", f"/repos/{owner}/{repo}/commits", params={"per_page": per_page})
        return data or []

    def repo_exists(self, owner: str, repo: str) -> bool:
        """检查仓库是否存在"""
        response = self.session.head(f"{self.BASE_URL}/repos/{owner}/{repo}")
        self._handle_rate_limit(response)
        return response.status_code == 200

    def get_repo_info(self, owner: str, repo: str) -> Optional[Dict[str, Any]]:
        """获取仓库信息"""
        return self._request("GET", f"/repos/{owner}/{repo}")

    def create_repository(
        self,
        name: str,
        description: str = "",
        private: bool = False,
        has_issues: bool = True,
        has_wiki: bool = False,
        auto_init: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        创建新的 GitHub 仓库 (个人仓库)
        需要 token 有 'repo' 或 'public_repo' 权限
        """
        payload = {
            "name": name,
            "description": description,
            "private": private,
            "has_issues": has_issues,
            "has_wiki": has_wiki,
            "auto_init": auto_init,
        }
        return self._request("POST", "/user/repos", json=payload)

    def get_file_sha(self, owner: str, repo: str, path: str, branch: str = "main") -> Optional[str]:
        """获取仓库中文件的 SHA（用于更新）"""
        data = self._request("GET", f"/repos/{owner}/{repo}/contents/{path}", params={"ref": branch})
        if data and isinstance(data, dict):
            return data.get("sha")
        return None

    def push_file(
        self,
        owner: str,
        repo: str,
        path: str,
        content: str,
        message: str,
        branch: str = "main",
    ) -> bool:
        """
        推送/更新单个文件到指定仓库（使用 GitHub Contents API）
        """
        import base64
        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")

        payload = {
            "message": message,
            "content": encoded,
            "branch": branch,
        }

        # 如果文件已存在，需要 sha 来更新
        sha = self.get_file_sha(owner, repo, path, branch)
        if sha:
            payload["sha"] = sha

        result = self._request("PUT", f"/repos/{owner}/{repo}/contents/{path}", json=payload)
        return result is not None and "content" in result

    def push_files(
        self,
        owner: str,
        repo: str,
        files: Dict[str, str],
        message: str,
        branch: str = "main",
    ) -> bool:
        """
        推送多个文件到指定仓库
        注意：GitHub Contents API 不支持批量，这里逐个推送
        """
        all_ok = True
        for path, content in files.items():
            ok = self.push_file(owner, repo, path, content, message, branch)
            if not ok:
                print(f"⚠️ Failed to push {path}")
                all_ok = False
            # 避免触发限流
            time.sleep(0.5)
        return all_ok

    def search_all_for_theme(
        self,
        queries: List[str],
        min_stars: Optional[int] = None,
        max_stars: Optional[int] = None,
        updated_within_days: Optional[int] = None,
        max_results_per_query: int = 30,
        sort: str = "stars",
        order: str = "desc",
    ) -> List[Dict[str, Any]]:
        """为主题执行多个搜索查询，合并并去重结果"""
        all_repos = []
        seen_ids = set()

        for q in queries:
            print(f"🔍 搜索: {q}")
            repos = self.search_repositories(
                query=q,
                sort=sort,
                order=order,
                per_page=max_results_per_query,
                min_stars=min_stars,
                max_stars=max_stars,
                updated_within_days=updated_within_days,
            )
            for repo in repos:
                repo_id = repo.get("id")
                if repo_id and repo_id not in seen_ids:
                    seen_ids.add(repo_id)
                    all_repos.append(repo)
            print(f"   找到 {len(repos)} 个，累计不重复 {len(all_repos)} 个")
            # 搜索间隔，避免触发速率限制
            time.sleep(1)

        # 按 stars 排序
        all_repos.sort(key=lambda r: r.get("stargazers_count", 0), reverse=True)
        return all_repos
