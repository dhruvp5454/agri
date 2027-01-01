"""Shared test helpers for the AgriSathi suite."""
from django.contrib.auth.models import User
from rest_framework.test import APIClient


def make_user(username="farmer1", password="TestPass!234", **fields):
    user = User.objects.create_user(username=username, password=password, **fields)
    return user


def auth_client(user=None, password="TestPass!234", username="farmer1"):
    user = user or make_user(username=username, password=password)
    client = APIClient()
    response = client.post(
        "/api/v1/auth/login/", {"username": user.username, "password": password}, format="json"
    )
    assert response.status_code == 200, response.data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    client.user = user
    return client
