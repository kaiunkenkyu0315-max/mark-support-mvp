"""教育管理の事実データのSQLite保存。

保存対象は事実データのみ（従業者・教育実績・計画の登録状態）。
適合／要対応の判定結果は保存せず、常に evaluate_training で再計算する。
DBファイルの場所は環境変数 PMARK_DB_PATH で変更できる（テスト用）。
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from app.schemas import (
    ComprehensionResult,
    Employee,
    EmployeeRole,
    EmployeeStatus,
    TrainingRecord,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "pmark.db"


def db_path() -> Path:
    override = os.environ.get("PMARK_DB_PATH")
    return Path(override) if override else DEFAULT_DB_PATH


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS training_records (
            employee_id INTEGER PRIMARY KEY,
            completed INTEGER NOT NULL,
            comprehension_result TEXT
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS plan_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            material_evidence_registered INTEGER NOT NULL,
            approved INTEGER NOT NULL
        )
        """
    )
    return connection


def has_data() -> bool:
    with _connect() as connection:
        row = connection.execute("SELECT COUNT(*) FROM employees").fetchone()
    return bool(row and row[0] > 0)


def save_education_facts(
    employees: list[Employee],
    records: list[TrainingRecord],
    material_evidence_registered: bool,
    approved: bool,
) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM employees")
        connection.execute("DELETE FROM training_records")
        connection.executemany(
            "INSERT INTO employees (id, name, role, status) VALUES (?, ?, ?, ?)",
            [
                (employee.id, employee.name, employee.role.value, employee.status.value)
                for employee in employees
            ],
        )
        connection.executemany(
            "INSERT INTO training_records (employee_id, completed, comprehension_result)"
            " VALUES (?, ?, ?)",
            [
                (
                    record.employee_id,
                    int(record.completed),
                    record.comprehension_result.value
                    if record.comprehension_result is not None
                    else None,
                )
                for record in records
            ],
        )
        connection.execute(
            "INSERT INTO plan_state (id, material_evidence_registered, approved)"
            " VALUES (1, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET"
            " material_evidence_registered = excluded.material_evidence_registered,"
            " approved = excluded.approved",
            (int(material_evidence_registered), int(approved)),
        )


def load_education_facts() -> (
    tuple[list[Employee], list[TrainingRecord], bool, bool] | None
):
    """保存済みの事実データを返す。未保存なら None。"""

    if not has_data():
        return None
    with _connect() as connection:
        employee_rows = connection.execute(
            "SELECT id, name, role, status FROM employees ORDER BY id"
        ).fetchall()
        record_rows = connection.execute(
            "SELECT employee_id, completed, comprehension_result"
            " FROM training_records ORDER BY employee_id"
        ).fetchall()
        plan_row = connection.execute(
            "SELECT material_evidence_registered, approved FROM plan_state WHERE id = 1"
        ).fetchone()
    employees = [
        Employee(
            id=row[0],
            name=row[1],
            role=EmployeeRole(row[2]),
            status=EmployeeStatus(row[3]),
        )
        for row in employee_rows
    ]
    records = [
        TrainingRecord(
            employee_id=row[0],
            completed=bool(row[1]),
            comprehension_result=ComprehensionResult(row[2]) if row[2] else None,
        )
        for row in record_rows
    ]
    material_evidence_registered = bool(plan_row[0]) if plan_row else False
    approved = bool(plan_row[1]) if plan_row else False
    return employees, records, material_evidence_registered, approved
