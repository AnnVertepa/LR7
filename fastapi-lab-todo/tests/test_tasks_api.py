import pytest
from fastapi.testclient import TestClient

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_create_task_success(client):
    payload = {
        "title": "cделать лабораторную работу",
        "details": "написать код",
        "priority": 2,
        "due_date": "2025-12-01"
    }
    response = client.post("/tasks", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == payload["title"]
    assert data["priority"] == payload["priority"]
    assert data["is_done"] == False
    assert "id" in data
    assert "created_at" in data


def test_create_task_minimal_fields(client):
    payload = {"title": "простая задача"}
    response = client.post("/tasks", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == payload["title"]
    assert data["priority"] == 1
    assert data["is_done"] == False
    assert data["details"] is None


def test_create_task_validation_errors(client):
    response = client.post("/tasks", json={"title": "ab"})
    assert response.status_code == 422
    response = client.post("/tasks", json={"title": "Задача", "priority": 5})
    assert response.status_code == 422
    response = client.post("/tasks", json={
        "title": "задача",
        "due_date": "неправильная дата"
    })
    assert response.status_code == 422

def test_get_tasks_empty(client):
    response = client.get("/tasks")
    assert response.status_code == 200

def test_filter_by_priority(client):
    client.post("/tasks", json={"title": "тестовая", "priority": 3})
    response = client.get("/tasks?priority=3")
    assert response.status_code == 200
    data = response.json()
    assert len(data) > 0
    for task in data:
        assert task["priority"] == 3

def test_filter_by_is_done(client):
    client.post("/tasks", json={"title": "Задача 1", "is_done": True})
    response = client.get("/tasks?is_done=true")
    assert response.status_code == 200
    data = response.json()
    for task in data:
        assert task["is_done"] == True

def test_search_tasks(client):
    unique_title = "уникальная задача поиск 123"
    client.post("/tasks", json={
        "title": unique_title,
        "details": "тест для поиска"
    })
    response = client.get("/tasks?q=123")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    found = False
    for task in data:
        title = task.get("title", "").lower()
        details = task.get("details", "").lower() if task.get("details") else ""
        if "123" in title or "123" in details:
            found = True
            break
    assert found, f"не найдена задача с '123' в {data}"

def test_invalid_sort_parameters(client):
    response = client.get("/tasks?sort=invalid_field")
    assert response.status_code == 400
    response = client.get("/tasks?sort=priority&order=invalid")
    assert response.status_code == 400

def test_get_existing_task(client):
    create_resp = client.post("/tasks", json={"title": "Тестовая задача"})
    task_id = create_resp.json()["id"]
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == task_id
    assert data["title"] == "тестовая задача"

def test_get_nonexistent_task(client):
    response = client.get("/tasks/999")
    assert response.status_code == 404

def test_get_task_invalid_id(client):
    response = client.get("/tasks/abc")
    assert response.status_code == 422

def test_update_task_partial(client):
    create_resp = client.post("/tasks", json={
        "title": "исходная задача",
        "priority": 1,
        "is_done": False
    })
    task_id = create_resp.json()["id"]
    original_updated_at = create_resp.json()["updated_at"]

    update_resp = client.put(f"/tasks/{task_id}", json={
        "title": "обновленная задача",
        "is_done": True
    })
    assert update_resp.status_code == 200
    data = update_resp.json()

    assert data["title"] == "обновленная задача"
    assert data["is_done"] == True
    assert data["priority"] == 1
    assert data["updated_at"] != original_updated_at

def test_update_with_validation_errors(client):
    create_resp = client.post("/tasks", json={
        "title": "исходная задача",
        "priority": 2
    })
    task_id = create_resp.json()["id"]
    update_resp = client.put(f"/tasks/{task_id}", json={"title": "ab"})
    assert update_resp.status_code == 422
    update_resp = client.put(f"/tasks/{task_id}", json={"priority": 5})
    assert update_resp.status_code == 422

def test_update_nonexistent_task(client):
    response = client.put("/tasks/999", json={"title": "новое название"})
    assert response.status_code == 404

def test_delete_task(client):
    create_resp = client.post("/tasks", json={"title": "задача для удаления"})
    task_id = create_resp.json()["id"]
    delete_resp = client.delete(f"/tasks/{task_id}")
    assert delete_resp.status_code == 204
    get_resp = client.get(f"/tasks/{task_id}")
    assert get_resp.status_code == 404

def test_delete_nonexistent_task(client):
    response = client.delete("/tasks/999")
    assert response.status_code == 404