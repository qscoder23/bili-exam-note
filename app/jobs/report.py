from __future__ import annotations

from datetime import datetime, timezone

from app.config import settings
from app.db.database import get_connection


class ReportGenerator:
    """Generates a Markdown-formatted batch processing report from DB state.

    Pure read operation — no side effects. Reads status counts and
    failure details from collection_videos table.
    """

    @staticmethod
    def generate(collection_id: int, elapsed_seconds: float) -> str:
        """Produce a Markdown processing report.

        Args:
            collection_id: The DB collection ID.
            elapsed_seconds: Wall-clock duration of the batch run.

        Returns:
            Markdown string with summary table and per-failure details.
        """
        conn = get_connection()

        # Count by status
        status_rows = conn.execute(
            """SELECT status, COUNT(*) as cnt FROM collection_videos
               WHERE collection_id = ? GROUP BY status""",
            (collection_id,),
        ).fetchall()

        counts: dict[str, int] = {row["status"]: row["cnt"] for row in status_rows}
        succeeded = counts.get("complete", 0)
        failed = counts.get("failed", 0)
        skipped = counts.get("skipped", 0)
        total = succeeded + failed + skipped

        # Total token usage
        token_row = conn.execute(
            "SELECT COALESCE(SUM(token_usage), 0) as total_tokens "
            "FROM collection_videos WHERE collection_id = ?",
            (collection_id,),
        ).fetchone()
        total_tokens = token_row["total_tokens"] if token_row else 0

        # Cost estimation
        price = settings.llm_price_per_1k_tokens
        if price > 0:
            cost = (total_tokens / 1000) * price
            cost_line = f"\n**预估费用:** ${cost:.4f}"
        else:
            cost_line = "\n**预估费用:** 未配置 (设置 LLM_PRICE_PER_1K_TOKENS 到 .env)"

        # Failed video details
        failures = conn.execute(
            """SELECT order_index, title, error, retry_count
               FROM collection_videos
               WHERE collection_id = ? AND status = 'failed'
               ORDER BY order_index""",
            (collection_id,),
        ).fetchall()

        conn.close()

        # Format duration
        hours, remainder = divmod(int(elapsed_seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        duration_str = f"{hours}h {minutes}m {seconds}s"

        # Build report
        report = f"""# 批处理报告

**完成时间:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
**���耗时:** {duration_str}

## 统计摘要

| 状态 | 数量 |
|------|------|
| 已成功 | {succeeded} |
| 已失败 | {failed} |
| 已跳过 | {skipped} |
| **总计** | **{total}** |

**累计 Token:** {total_tokens}{cost_line}

"""
        if failures:
            report += "## 失败详情\n\n"
            for f in failures:
                report += f"- **视频 {f['order_index']}** — {f['title']}\n"
                report += f"  - 错误: {f['error']}\n"
                report += f"  - 重试次数: {f['retry_count']}\n\n"
        else:
            report += "## 失败详情\n\n无失败记录。\n"

        return report
