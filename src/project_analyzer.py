"""
项目分析模块
分析 GitHub 项目的 README、技术栈、活跃度等信息
"""

import re
from typing import Dict, List, Optional, Any
from datetime import datetime


class ProjectAnalyzer:
    """分析 GitHub 项目的功能和特征"""

    # 常用机器人相关技术/框架关键词
    TECH_KEYWORDS = {
        "ros": ["ROS", "ROS2", "ros", "ros2"],
        "ros_distro": ["Noetic", "Humble", "Foxy", "Galactic", "Iron", "Jazzy"],
        "simulation": ["Gazebo", "Mujoco", "Isaac Sim", "Isaac Gym", "PyBullet", "CoppeliaSim", "Webots"],
        "ml_framework": ["PyTorch", "TensorFlow", "JAX", "OpenCV", "Open3D", "PCL"],
        "hardware": ["Arduino", "Raspberry Pi", "Jetson", "ESP32", "STM32"],
        "control": ["MPC", "PID", "LQR", "impedance control", "admittance control"],
    }

    def __init__(self):
        pass

    def analyze(self, repo_data: Dict[str, Any], readme: Optional[str]) -> Dict[str, Any]:
        """
        对单个项目进行全面分析

        Args:
            repo_data: GitHub API 返回的仓库基础数据
            readme: README 原始文本

        Returns:
            分析结果字典
        """
        analysis = {
            "repo_id": repo_data.get("id"),
            "full_name": repo_data.get("full_name"),
            "name": repo_data.get("name"),
            "owner": repo_data.get("owner", {}).get("login"),
            "html_url": repo_data.get("html_url"),
            "description": repo_data.get("description") or "",
            "stars": repo_data.get("stargazers_count", 0),
            "forks": repo_data.get("forks_count", 0),
            "open_issues": repo_data.get("open_issues_count", 0),
            "language": repo_data.get("language"),
            "topics": repo_data.get("topics", []),
            "created_at": repo_data.get("created_at"),
            "updated_at": repo_data.get("updated_at"),
            "pushed_at": repo_data.get("pushed_at"),
            "license": (repo_data.get("license") or {}).get("spdx_id"),
            "homepage": repo_data.get("homepage"),
        }

        # README 分析
        readme_text = readme or ""
        analysis["readme_length"] = len(readme_text)
        analysis["has_installation_guide"] = self._has_installation_guide(readme_text)
        analysis["has_demo"] = self._has_demo(readme_text)
        analysis["detected_tech"] = self._detect_technologies(readme_text, analysis["topics"])

        # 活跃度评估
        analysis["activity_score"] = self._calculate_activity_score(repo_data)

        # 提取关键句子作为潜在描述
        analysis["key_sentences"] = self._extract_key_sentences(readme_text, repo_data.get("description"))

        return analysis

    def _has_installation_guide(self, readme: str) -> bool:
        """检测 README 是否包含安装指南"""
        patterns = [
            r"##\s*install",
            r"##\s*setup",
            r"##\s*getting started",
            r"##\s*quick start",
            r"```bash\s*\n\s*(pip install|apt install|cmake|make|rosdep)",
        ]
        lower_readme = readme.lower()
        return any(re.search(p, lower_readme) for p in patterns)

    def _has_demo(self, readme: str) -> bool:
        """检测是否包含演示/视频"""
        patterns = [
            r"demo",
            r"video",
            r"gif",
            r"youtube",
            r"bilibili",
            r"screenshot",
        ]
        lower_readme = readme.lower()
        return any(re.search(p, lower_readme) for p in patterns)

    def _detect_technologies(self, readme: str, topics: List[str]) -> Dict[str, List[str]]:
        """检测项目中使用的技术和框架（使用单词边界匹配）"""
        detected = {}
        combined_text = f" {readme.lower()} "
        combined_topics = f" {' '.join(topics).lower()} "

        for category, keywords in self.TECH_KEYWORDS.items():
            found = []
            for kw in keywords:
                kw_lower = kw.lower()
                # 使用单词边界匹配，避免短关键词误匹配
                text_match = (
                    f" {kw_lower} " in combined_text
                    or combined_text.startswith(f" {kw_lower} ")
                )
                topic_match = (
                    f" {kw_lower} " in combined_topics
                    or combined_topics.startswith(f" {kw_lower} ")
                    or combined_topics.endswith(f" {kw_lower} ")
                )
                # 对于包含特殊字符的关键词（如 C++, C#, ROS2），允许子串匹配
                if not text_match and not topic_match:
                    has_special = any(not c.isalnum() for c in kw_lower)
                    if has_special and len(kw_lower) > 1:
                        if kw_lower in combined_text or kw_lower in combined_topics:
                            text_match = True
                if text_match or topic_match:
                    found.append(kw)
            if found:
                detected[category] = list(set(found))

        return detected

    def _calculate_activity_score(self, repo_data: Dict[str, Any]) -> float:
        """
        计算项目活跃度评分 (0-100)
        基于 stars 增长、最近更新、issue 活跃度等
        """
        score = 0.0

        # 基础分：stars 数量
        stars = repo_data.get("stargazers_count", 0)
        if stars > 10000:
            score += 30
        elif stars > 1000:
            score += 25
        elif stars > 500:
            score += 20
        elif stars > 100:
            score += 15
        elif stars > 50:
            score += 10
        else:
            score += 5

        # 最近更新加分
        pushed_at = repo_data.get("pushed_at")
        if pushed_at:
            try:
                pushed_date = datetime.strptime(pushed_at.replace("Z", "+00:00").replace("+00:00", ""), "%Y-%m-%dT%H:%M:%S")
                days_since_push = (datetime.utcnow() - pushed_date).days
                if days_since_push < 7:
                    score += 25
                elif days_since_push < 30:
                    score += 20
                elif days_since_push < 90:
                    score += 15
                elif days_since_push < 180:
                    score += 10
                elif days_since_push < 365:
                    score += 5
            except Exception:
                pass

        # 是否有 issue 和 PR 活跃（用 open issues 作为代理指标）
        open_issues = repo_data.get("open_issues_count", 0)
        if open_issues > 50:
            score += 15
        elif open_issues > 10:
            score += 10
        elif open_issues > 0:
            score += 5

        # forks 数量
        forks = repo_data.get("forks_count", 0)
        if forks > 1000:
            score += 15
        elif forks > 100:
            score += 10
        elif forks > 10:
            score += 5

        return min(score, 100)

    def _extract_key_sentences(self, readme: str, description: Optional[str]) -> List[str]:
        """从 README 中提取关键描述句子"""
        sentences = []

        if description:
            sentences.append(description.strip())

        if not readme:
            return sentences

        # 提取 README 中前几个非空、非标题的行
        lines = readme.split("\n")
        for line in lines[:30]:
            line = line.strip()
            # 跳过 markdown 标题、徽章链接、空行
            if not line or line.startswith("#") or line.startswith("!") or line.startswith("["):
                continue
            # 跳过过短的行
            if len(line) < 20:
                continue
            # 跳过常见非描述行
            skip_patterns = ["build", "version", "license", "copyright", "author", "contributor"]
            if any(line.lower().startswith(p) for p in skip_patterns):
                continue
            sentences.append(line)
            if len(sentences) >= 3:
                break

        return sentences
