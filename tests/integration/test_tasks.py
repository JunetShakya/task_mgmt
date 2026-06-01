import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _create_task(client: AsyncClient, token: str, **overrides) -> dict:
    payload = {"title": "Sample Task", "description": "desc", **overrides}
    resp = await client.post(
        "/api/v1/tasks",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    return resp


# ── Creation ──────────────────────────────────────────────────────────────────

async def test_admin_can_create_task(client: AsyncClient, admin_token: str):
    resp = await _create_task(client, admin_token)
    assert resp.status_code == 201
    assert resp.json()["title"] == "Sample Task"
    assert resp.json()["status"] == "PENDING"


async def test_manager_can_create_task(client: AsyncClient, manager_token: str):
    resp = await _create_task(client, manager_token)
    assert resp.status_code == 201


async def test_user_cannot_create_task(client: AsyncClient, user_token: str):
    resp = await _create_task(client, user_token)
    assert resp.status_code == 403


# ── Listing / scoping ─────────────────────────────────────────────────────────

async def test_admin_sees_all_tasks(client: AsyncClient, admin_token: str, manager_token: str):
    await _create_task(client, admin_token, title="Admin Task")
    await _create_task(client, manager_token, title="Manager Task")

    resp = await client.get(
        "/api/v1/tasks", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert resp.status_code == 200
    titles = [t["title"] for t in resp.json()["data"]]
    assert "Admin Task" in titles
    assert "Manager Task" in titles


# ── Status workflow ───────────────────────────────────────────────────────────

async def test_valid_status_transition(client: AsyncClient, admin_token: str):
    task_id = (await _create_task(client, admin_token)).json()["id"]

    resp = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "IN_PROGRESS"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "IN_PROGRESS"


async def test_invalid_status_transition_blocked(client: AsyncClient, admin_token: str):
    task_id = (await _create_task(client, admin_token)).json()["id"]

    # Try to jump straight from PENDING to COMPLETED
    resp = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "COMPLETED"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 422


async def test_completed_task_cannot_revert(client: AsyncClient, admin_token: str):
    task_id = (await _create_task(client, admin_token)).json()["id"]

    await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "IN_PROGRESS"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "COMPLETED"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    resp = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "PENDING"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 422


# ── Deletion ──────────────────────────────────────────────────────────────────

async def test_admin_can_delete_task(client: AsyncClient, admin_token: str):
    task_id = (await _create_task(client, admin_token)).json()["id"]
    resp = await client.delete(
        f"/api/v1/tasks/{task_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200


async def test_manager_cannot_delete_task(client: AsyncClient, admin_token: str, manager_token: str):
    task_id = (await _create_task(client, admin_token)).json()["id"]
    resp = await client.delete(
        f"/api/v1/tasks/{task_id}",
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert resp.status_code == 403


# ── 404 ───────────────────────────────────────────────────────────────────────

async def test_get_nonexistent_task(client: AsyncClient, admin_token: str):
    resp = await client.get(
        "/api/v1/tasks/999999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 404
