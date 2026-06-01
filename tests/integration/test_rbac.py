import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_admin_can_list_users(client: AsyncClient, admin_token: str):
    resp = await client.get(
        "/api/v1/users", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert resp.status_code == 200


async def test_manager_cannot_list_users(client: AsyncClient, manager_token: str):
    resp = await client.get(
        "/api/v1/users", headers={"Authorization": f"Bearer {manager_token}"}
    )
    assert resp.status_code == 403


async def test_user_cannot_list_users(client: AsyncClient, user_token: str):
    resp = await client.get(
        "/api/v1/users", headers={"Authorization": f"Bearer {user_token}"}
    )
    assert resp.status_code == 403


async def test_user_can_view_own_profile(client: AsyncClient, user_token: str):
    resp = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {user_token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "user@test.com"


async def test_user_cannot_assign_task(client: AsyncClient, admin_token: str, user_token: str):
    # Admin creates a task
    create_resp = await client.post(
        "/api/v1/tasks",
        json={"title": "To Assign"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    task_id = create_resp.json()["id"]

    # User tries to assign it
    resp = await client.patch(
        f"/api/v1/tasks/{task_id}/assign",
        json={"assigned_to": 1},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403
