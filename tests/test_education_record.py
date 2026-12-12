import pytest
from fastapi.testclient import TestClient

from app import demo_state
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_demo_state():
    """各テストの前後でデモ状態を初期化し、テスト間の状態汚染を防ぐ。"""

    demo_state.reset_state()
    yield
    demo_state.reset_state()


def test_record_initial_state_is_needs_action():
    response = client.get("/education/record")

    assert response.status_code == 200
    assert "教育実施記録" in response.text
    assert "株式会社サンプル" in response.text
    assert "要対応" in response.text
    assert "EDU-003" in response.text


def test_record_lists_not_completed_employee_names():
    response = client.get("/education/record")

    assert "一般従業員49" in response.text
    assert "一般従業員50" in response.text


def test_record_after_all_actions_is_compliant():
    demo_state.complete_all_trainings()
    demo_state.register_missing_comprehension()
    demo_state.register_material_evidence()
    demo_state.approve_plan()

    response = client.get("/education/record")

    assert response.status_code == 200
    assert "適合" in response.text
    assert "対応が必要な項目はありません" in response.text
    assert "EDU-003" not in response.text


def test_education_page_links_to_record():
    response = client.get("/education")

    assert "/education/record" in response.text
