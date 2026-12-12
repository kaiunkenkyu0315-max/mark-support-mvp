"""教育管理デモ画面のFastAPIルーティング。

HTTP処理（リクエスト受付・リダイレクト）のみを担当する。
事実データの更新は app.demo_state に、適合／要対応の判定は
app.education.evaluate_training に委譲し、ここでは業務判定を行わない。
"""

from __future__ import annotations

import html
from datetime import datetime

from fastapi import APIRouter, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app import demo_state
from app.csv_import import parse_employee_csv
from app.education import evaluate_training
from app.education_record import render_education_record
from app.education_view import render_education_page

router = APIRouter(prefix="/education", tags=["education"])


def _render_current_page() -> str:
    state = demo_state.get_state()
    result = evaluate_training(state.employees, state.control, state.plan, state.records)
    return render_education_page(state, result)


@router.get("", response_class=HTMLResponse)
def education_page() -> str:
    return _render_current_page()


@router.get("/record", response_class=HTMLResponse)
def education_record() -> str:
    state = demo_state.get_state()
    result = evaluate_training(state.employees, state.control, state.plan, state.records)
    return render_education_record(state, result, datetime.now())


@router.post("/actions/complete-trainings")
def complete_trainings() -> RedirectResponse:
    demo_state.complete_all_trainings()
    return RedirectResponse(url="/education", status_code=303)


@router.post("/actions/register-comprehension")
def register_comprehension() -> RedirectResponse:
    demo_state.register_missing_comprehension()
    return RedirectResponse(url="/education", status_code=303)


@router.post("/actions/register-material-evidence")
def register_material_evidence() -> RedirectResponse:
    demo_state.register_material_evidence()
    return RedirectResponse(url="/education", status_code=303)


@router.post("/actions/approve")
def approve() -> RedirectResponse:
    demo_state.approve_plan()
    return RedirectResponse(url="/education", status_code=303)


@router.post("/import", response_class=HTMLResponse)
async def import_employees(file: UploadFile) -> HTMLResponse:
    """従業者・教育実績CSVを取り込む。エラー時は取り込まず行番号つきで返す。"""

    result = parse_employee_csv(await file.read())
    if not result.ok:
        items = "".join(
            f"<li>{html.escape(error)}</li>" for error in result.errors
        )
        return HTMLResponse(
            f"""<!DOCTYPE html>
<html lang="ja">
<head><meta charset="utf-8"><title>CSV取り込みエラー</title></head>
<body style="font-family: sans-serif; margin: 2rem; line-height: 1.6;">
  <h1>CSV取り込みエラー</h1>
  <p>以下の問題があるため、取り込みは行っていません。CSVを直して再アップロードしてください。</p>
  <ul>{items}</ul>
  <p><a href="/education">« 教育管理へ戻る</a></p>
</body>
</html>
""",
            status_code=400,
        )
    demo_state.replace_employees(result.employees, result.records)
    return RedirectResponse(url="/education", status_code=303)


@router.post("/reset")
def reset() -> RedirectResponse:
    demo_state.reset_state()
    return RedirectResponse(url="/education", status_code=303)
