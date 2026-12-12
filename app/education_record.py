"""教育実施記録の印刷可能HTML出力。

審査・運用で残す記録として、現在の事実データと判定結果を1枚にまとめる。
ここでは業務判定を一切行わない。判定は渡された EducationEvaluationResult
（app.education.evaluate_training の結果）をそのまま記載する。
ブラウザ印刷でPDF化できるよう、印刷用CSSのみで構成し新規ライブラリは使わない。
"""

from __future__ import annotations

import html
from datetime import datetime

from app.demo_state import EducationDemoState
from app.schemas import (
    ComprehensionResult,
    EducationEvaluationResult,
    EducationEvaluationStatus,
)

STATUS_LABELS = {
    EducationEvaluationStatus.COMPLIANT: "適合",
    EducationEvaluationStatus.NEEDS_ACTION: "要対応",
}


def _escape(value: object) -> str:
    return html.escape(str(value))


def render_education_record(
    state: EducationDemoState,
    result: EducationEvaluationResult,
    generated_at: datetime,
) -> str:
    records_by_employee = {record.employee_id: record for record in state.records}
    employees_by_id = {employee.id: employee for employee in state.employees}

    target_ids = result.target_employee_ids
    completed_ids = [
        employee_id
        for employee_id in target_ids
        if (record := records_by_employee.get(employee_id)) is not None and record.completed
    ]
    not_completed_ids = [
        employee_id for employee_id in target_ids if employee_id not in completed_ids
    ]
    missing_comprehension_ids = [
        employee_id
        for employee_id in completed_ids
        if records_by_employee[employee_id].comprehension_result is None
    ]
    comprehension_passed = sum(
        1
        for employee_id in completed_ids
        if records_by_employee[employee_id].comprehension_result
        == ComprehensionResult.PASSED
    )

    def _names(employee_ids: list[int]) -> str:
        if not employee_ids:
            return "なし"
        return "、".join(
            _escape(employees_by_id[employee_id].name)
            for employee_id in employee_ids
            if employee_id in employees_by_id
        )

    if result.issues:
        issue_rows = "".join(
            f"<tr><td>{_escape(issue.rule_id)}</td><td>{_escape(issue.message)}</td></tr>"
            for issue in result.issues
        )
        issues_section = f"""
    <h2>判定詳細</h2>
    <table>
      <tr><th>判定コード</th><th>内容</th></tr>
      {issue_rows}
    </table>"""
    else:
        issues_section = """
    <h2>判定詳細</h2>
    <p>対応が必要な項目はありません。</p>"""

    status_label = STATUS_LABELS[result.status]
    material_label = "登録済み" if state.plan.material_evidence_registered else "未登録"
    approval_label = "承認済み" if state.plan.approved else "未承認"

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <title>教育実施記録 - {_escape(state.company.name)}</title>
  <style>
    body {{ font-family: sans-serif; margin: 2rem; line-height: 1.6; max-width: 800px; }}
    table {{ border-collapse: collapse; margin-bottom: 1rem; }}
    th, td {{ border: 1px solid #999; padding: 0.3rem 0.8rem; text-align: left; }}
    .status {{ font-weight: bold; }}
    @media print {{
      body {{ margin: 0; }}
      .no-print {{ display: none; }}
    }}
  </style>
</head>
<body>
  <h1>教育実施記録</h1>
  <p class="no-print"><a href="/education">« 教育管理へ戻る</a>（ブラウザ印刷でPDF化できます）</p>

  <h2>概要</h2>
  <table>
    <tr><th>会社名</th><td>{_escape(state.company.name)}</td></tr>
    <tr><th>教育名称</th><td>{_escape(state.plan.title)}</td></tr>
    <tr><th>対象年度</th><td>{state.plan.fiscal_year}年度</td></tr>
    <tr><th>判定結果</th><td class="status">{status_label}</td></tr>
    <tr><th>生成日時</th><td>{generated_at.strftime("%Y-%m-%d %H:%M")}</td></tr>
  </table>

  <h2>実施状況</h2>
  <table>
    <tr><th>対象者数</th><td>{len(target_ids)}名</td></tr>
    <tr><th>受講済み</th><td>{len(completed_ids)}名</td></tr>
    <tr><th>未受講</th><td>{len(not_completed_ids)}名（{_names(not_completed_ids)}）</td></tr>
    <tr><th>理解度確認</th><td>合格 {comprehension_passed}名 / 未登録 {len(missing_comprehension_ids)}名（{_names(missing_comprehension_ids)}）</td></tr>
    <tr><th>教材証跡</th><td>{material_label}</td></tr>
    <tr><th>承認状態</th><td>{approval_label}</td></tr>
  </table>
{issues_section}
</body>
</html>
"""
