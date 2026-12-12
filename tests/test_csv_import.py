import pytest
from fastapi.testclient import TestClient

from app import db, demo_state
from app.csv_import import parse_employee_csv
from app.main import app

client = TestClient(app)

VALID_CSV = (
    "氏名,役割,受講状態,理解度確認\n"
    "山田 太郎,経営者,受講済み,合格\n"
    "佐藤 花子,一般従業員,未受講,\n"
    "鈴木 一郎,一般従業員,受講済み,\n"
)


@pytest.fixture(autouse=True)
def reset_demo_state():
    demo_state.reset_state()
    yield
    demo_state.reset_state()


def _upload(content: bytes):
    return client.post(
        "/education/import",
        files={"file": ("employees.csv", content, "text/csv")},
        follow_redirects=False,
    )


def test_parse_valid_csv():
    result = parse_employee_csv(VALID_CSV.encode("utf-8"))

    assert result.ok
    assert len(result.employees) == 3
    assert result.records[1].completed is False


def test_parse_shift_jis_csv():
    result = parse_employee_csv(VALID_CSV.encode("cp932"))

    assert result.ok
    assert result.employees[0].name == "山田 太郎"


def test_import_replaces_employees_and_persists():
    response = _upload(VALID_CSV.encode("utf-8"))

    assert response.status_code == 303
    state = demo_state.get_state()
    assert [employee.name for employee in state.employees] == [
        "山田 太郎",
        "佐藤 花子",
        "鈴木 一郎",
    ]
    saved = db.load_education_facts()
    assert saved is not None
    assert len(saved[0]) == 3


def test_import_with_errors_does_not_change_state():
    bad_csv = (
        "氏名,役割,受講状態,理解度確認\n"
        "山田 太郎,社長,受講済み,合格\n"
        "佐藤 花子,一般従業員,未受講,合格\n"
    )
    response = _upload(bad_csv.encode("utf-8"))

    assert response.status_code == 400
    assert "2行目" in response.text
    assert "3行目" in response.text
    assert len(demo_state.get_state().employees) == 50


def test_import_bad_header_is_rejected():
    response = _upload("name,role\n山田 太郎,一般従業員\n".encode("utf-8"))

    assert response.status_code == 400
    assert "ヘッダー" in response.text
