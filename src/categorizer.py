"""
智能分类模块
基于项目元数据和 README 内容将项目自动分类到预定义类别中
"""

from typing import Dict, List, Any


class Categorizer:
    """基于规则的项目自动分类器"""

    def __init__(self, categories_config: List[Dict[str, Any]], fallback_name: str = "其他"):
        """
        Args:
            categories_config: 主题配置中的 categories 列表
            fallback_name: 无法分类时的默认类别名称
        """
        self.categories = categories_config
        self.fallback_name = fallback_name
        self._build_keyword_index()

    def _build_keyword_index(self):
        """构建关键词到类别的快速索引"""
        self.keyword_map = {}
        for cat in self.categories:
            cat_id = cat["id"]
            for kw in cat.get("keywords", []):
                self.keyword_map[kw.lower()] = cat_id

    def categorize(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        对项目进行分类

        Returns:
            {"category_id": str, "category_name": str, "confidence": float, "matched_keywords": List[str]}
        """
        scores = {cat["id"]: 0.0 for cat in self.categories}
        matched = {cat["id"]: [] for cat in self.categories}

        # 构建用于匹配的文本池
        text_pool = []
        text_pool.append(analysis.get("name", "").lower())
        text_pool.append(analysis.get("description", "").lower())
        text_pool.append(" ".join(analysis.get("topics", [])).lower())
        text_pool.append(" ".join(analysis.get("key_sentences", [])).lower())
        detected_tech = analysis.get("detected_tech", {})
        for tech_list in detected_tech.values():
            text_pool.append(" ".join(tech_list).lower())

        combined_text = " ".join(text_pool)

        # 基于关键词匹配计分
        for cat in self.categories:
            cat_id = cat["id"]
            for kw in cat.get("keywords", []):
                kw_lower = kw.lower()
                # 完整单词/短语匹配权重更高
                is_full_word = (
                    f" {kw_lower} " in f" {combined_text} "
                    or any(word == kw_lower for word in combined_text.split())
                    or combined_text.startswith(kw_lower + " ")
                    or combined_text.endswith(" " + kw_lower)
                )
                if is_full_word:
                    scores[cat_id] += 2.0
                    matched[cat_id].append(kw)
                elif kw_lower in combined_text:
                    # 子串匹配权重较低，短关键词（<=3字符）不计子串匹配
                    if len(kw_lower) > 3:
                        scores[cat_id] += 1.0
                        matched[cat_id].append(kw)

        # 找到最高分类别
        best_cat_id = None
        best_score = 0.0
        for cat_id, score in scores.items():
            if score > best_score:
                best_score = score
                best_cat_id = cat_id

        # 如果最高分太低，使用 fallback
        if best_score < 1.0 or best_cat_id is None:
            return {
                "category_id": "fallback",
                "category_name": self.fallback_name,
                "confidence": 0.0,
                "matched_keywords": [],
            }

        cat_name = next(
            (c["name"] for c in self.categories if c["id"] == best_cat_id),
            self.fallback_name,
        )

        # 归一化置信度 (简单处理：分数越高越可信)
        confidence = min(best_score / 5.0, 1.0)

        return {
            "category_id": best_cat_id,
            "category_name": cat_name,
            "confidence": confidence,
            "matched_keywords": list(set(matched[best_cat_id])),
        }

    def categorize_all(self, analyses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量分类"""
        results = []
        for analysis in analyses:
            cat_result = self.categorize(analysis)
            analysis["category"] = cat_result
            results.append(analysis)
        return results
