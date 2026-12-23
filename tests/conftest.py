"""Pytest configuration and fixtures for StudyLimitless."""
import pytest
from django.contrib.auth.models import User
from base.models import Topic, StudyRoom, RoomParticipant, UserProfile


@pytest.fixture
def user(db):
    """Create a test user."""
    return User.objects.create_user(
        username='testuser',
        email='test@example.com',
        password='testpass123',
        first_name='Test',
        last_name='User'
    )


@pytest.fixture
def another_user(db):
    """Create another test user."""
    return User.objects.create_user(
        username='anotheruser',
        email='another@example.com',
        password='testpass123',
    )


@pytest.fixture
def admin_user(db):
    """Create an admin user."""
    return User.objects.create_superuser(
        username='admin',
        email='admin@example.com',
        password='adminpass123',
    )


@pytest.fixture
def user_profile(user):
    """Create a user profile."""
    return UserProfile.objects.create(
        user=user,
        bio='Test bio',
        timezone='UTC',
    )


@pytest.fixture
def topic(db):
    """Create a test topic."""
    return Topic.objects.create(
        name='Programming',
        slug='programming',
        description='Programming related study',
        color='#6366f1',
        icon='code',
        order=1,
    )


@pytest.fixture
def room(db, user, topic):
    """Create a test study room."""
    return StudyRoom.objects.create(
        name='Test Study Room',
        topic=topic,
        description='A test room for studying',
        room_type='pomodoro',
        max_participants=10,
        focus_duration=25,
        break_duration=5,
        long_break_duration=15,
        cycles=4,
        enable_chat=True,
        enable_video=False,
        enable_voice=False,
        is_private=False,
        created_by=user,
        status='active',
    )


@pytest.fixture
def private_room(db, user, topic):
    """Create a private test study room."""
    return StudyRoom.objects.create(
        name='Private Study Room',
        topic=topic,
        description='A private test room',
        room_type='pomodoro',
        max_participants=5,
        focus_duration=25,
        break_duration=5,
        is_private=True,
        invite_code='abc12345',
        created_by=user,
        status='active',
    )


@pytest.fixture
def participant(db, room, user):
    """Create a room participant."""
    return RoomParticipant.objects.create(
        room=room,
        user=user,
        role='host',
        is_active=True,
    )


@pytest.fixture
def api_client():
    """Create a Django test client."""
    from django.test import Client
    return Client()


@pytest.fixture
def authenticated_client(api_client, user):
    """Create an authenticated test client."""
    api_client.force_login(user)
    return api_client