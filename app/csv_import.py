"""従業者・教育実績CSVの取り込み。

想定フォーマット（1行目ヘッダー）:
    氏名,役割,受講状態,理解度確認
    山田 太郎,一般従業員,受講済み,合格
    佐藤 花子,経営者,未受講,

役割: 経営者 / 個人情報保護管理者 / Pマーク担当者 / 一般従業員
受講状態: 受講済み / 未受講
理解度確認: 合格 / 不合格 / 空欄（未登録）。未受講の場合は空欄のみ。

検証は全行分まとめて行い、エラーが1件でもあれば取り込まない。
エラーは行番号つきで返し、利用者が元CSVを直せるようにする。
文字コードは UTF-8（BOM可）と Shift_JIS（Excel保存）に対応する。
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from app.schemas import (
    ComprehensionResult,
    Employee,
    EmployeeRole,
    EmployeeStatus,
    TrainingRecord,
)

EXPECTED_HEADER = ["氏名", "役割", "受講状態", "理解度確認"]

ROLE_BY_LABEL = {
    "経営者": EmployeeRole.EXECUTIVE,
    "個人情報保護管理者": EmployeeRole.PRIVACY_MANAGER,
    "Pマーク担当者": EmployeeRole.PMARK_STAFF,
    "一般従業員": EmployeeRole.GENERAL_EMPLOYEE,
}

COMPLETED_BY_LABEL = {"受講済み": True, "未受講": False}

COMPREHENSION_BY_LABEL = {
    "合格": ComprehensionResult.PASSED,
    "不合格": ComprehensionResult.FAILED,
    "": None,
}


@dataclass
class CsvImportResult:
    employees: list[Employee] = field(default_factory=list)
    records: list[TrainingRecord] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _decode(content: bytes) -> str | None:
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def parse_employee_csv(content: bytes) -> CsvImportResult:
    result = CsvImportResult()
    text = _decode(content)
    if text is None:
        result.errors.append("ファイルの文字コードを読み取れませんでした（UTF-8またはShift_JISで保存してください）。")
        return result

    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        result.errors.append("ファイルが空です。")
        return result

    header = [cell.strip() for cell in rows[0]]
    if header != EXPECTED_HEADER:
        result.errors.append(
            f"1行目: ヘッダーは「{','.join(EXPECTED_HEADER)}」にしてください"
            f"（現在: 「{','.join(header)}」）。"
        )
        return result

    seen_names: set[str] = set()
    next_id = 1
    for line_number, row in enumerate(rows[1:], start=2):
        if not row or all(not cell.strip() for cell in row):
            continue
        if len(row) != len(EXPECTED_HEADER):
            result.errors.append(
                f"{line_number}行目: 列数が{len(row)}列です（{len(EXPECTED_HEADER)}列にしてください）。"
            )
            continue
        name, role_label, completed_label, comprehension_label = (
            cell.strip() for cell in row
        )
        row_ok = True
        if not name:
            result.errors.append(f"{line_number}行目: 氏名が空です。")
            row_ok = False
        elif name in seen_names:
            result.errors.append(f"{line_number}行目: 氏名「{name}」が重複しています。")
            row_ok = False
        role = ROLE_BY_LABEL.get(role_label)
        if role is None:
            result.errors.append(
                f"{line_number}行目: 役割「{role_label}」は使えません"
                f"（{' / '.join(ROLE_BY_LABEL)} のいずれか）。"
            )
            row_ok = False
        completed = COMPLETED_BY_LABEL.get(completed_label)
        if completed is None:
            result.errors.append(
                f"{line_number}行目: 受講状態「{completed_label}」は使えません（受講済み / 未受講）。"
            )
            row_ok = False
        if comprehension_label not in COMPREHENSION_BY_LABEL:
            result.errors.append(
                f"{line_number}行目: 理解度確認「{comprehension_label}」は使えません（合格 / 不合格 / 空欄）。"
            )
            row_ok = False
        elif completed is False and comprehension_label:
            result.errors.append(
                f"{line_number}行目: 未受講の場合、理解度確認は空欄にしてください。"
            )
            row_ok = False
        if not row_ok:
            continue
        seen_names.add(name)
        result.employees.append(
            Employee(
                id=next_id, name=name, role=role, status=EmployeeStatus.ACTIVE
            )
        )
        result.records.append(
            TrainingRecord(
                employee_id=next_id,
                completed=completed,
                comprehension_result=COMPREHENSION_BY_LABEL[comprehension_label],
            )
        )
        next_id += 1

    if not result.employees and not result.errors:
        result.errors.append("取り込む行がありません。")
    if result.errors:
        result.employees = []
        result.records = []
    return result
