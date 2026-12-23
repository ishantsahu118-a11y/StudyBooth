"""Tests for WebSocket consumers."""
import pytest
from channels.testing import WebsocketCommunicator
from studylimitless.asgi import application
from base.models import StudyRoom, RoomParticipant, User, Topic
from asgiref.sync import sync_to_async


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
class TestRoomChatConsumer:
    async def test_chat_connect(self, room, user, participant):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/chat/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        # Should receive history
        response = await comm.receive_json_from()
        assert response['type'] == 'history'
        assert 'messages' in response

        await comm.disconnect()

    async def test_chat_send_message(self, room, user, participant):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/chat/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        # Clear history response
        await comm.receive_json_from()

        # Send message
        await comm.send_json_to({'type': 'message', 'content': 'Hello WebSocket!'})
        response = await comm.receive_json_from()
        assert response['type'] == 'message'
        assert response['message']['content'] == 'Hello WebSocket!'
        assert response['message']['username'] == user.username

        await comm.disconnect()

    async def test_chat_reject_unauthenticated(self, room):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/chat/')
        from django.contrib.auth.models import AnonymousUser
        comm.scope['user'] = AnonymousUser()
        connected, _ = await comm.connect()
        assert connected is False

    async def test_chat_reject_non_participant(self, room, another_user):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/chat/')
        comm.scope['user'] = another_user
        connected, _ = await comm.connect()
        assert connected is False


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
class TestRoomPresenceConsumer:
    async def test_presence_connect(self, room, user, participant):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/presence/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        # Should receive presence list
        response = await comm.receive_json_from()
        assert response['type'] == 'presence_list'
        assert 'users' in response
        assert len(response['users']) >= 1

        await comm.disconnect()

    async def test_presence_status_update(self, room, user, participant):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/presence/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        await comm.receive_json_from()  # presence list

        # Update status
        await comm.send_json_to({'type': 'status_update', 'status': 'on_break'})
        # The sender doesn't receive the broadcast, so just verify no error
        await comm.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
class TestRoomTimerConsumer:
    async def test_timer_connect(self, room, user, participant):
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/timer/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        # Should receive timer state
        response = await comm.receive_json_from()
        assert response['type'] == 'timer_state'
        assert 'phase' in response
        assert 'time_remaining' in response
        assert 'running' in response

        await comm.disconnect()

    async def test_timer_start_pause(self, room, user, participant):
        # Need host permissions - update participant role
        await sync_to_async(participant.save)(update_fields=['role'])
        participant.role = 'host'
        await sync_to_async(participant.save)(update_fields=['role'])

        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/timer/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        await comm.receive_json_from()  # initial state

        # Start timer
        await comm.send_json_to({'type': 'timer_control', 'action': 'start'})
        response = await comm.receive_json_from()
        assert response['type'] == 'timer_tick'
        assert response['running'] is True

        # Pause timer
        await comm.send_json_to({'type': 'timer_control', 'action': 'pause'})
        response = await comm.receive_json_from()
        assert response['running'] is False

        await comm.disconnect()

    async def test_timer_reset(self, room, user, participant):
        participant.role = 'host'
        await sync_to_async(participant.save)(update_fields=['role'])

        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/timer/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        await comm.receive_json_from()  # initial state

        await comm.send_json_to({'type': 'timer_control', 'action': 'start'})
        await comm.receive_json_from()  # started

        await comm.send_json_to({'type': 'timer_control', 'action': 'reset'})
        response = await comm.receive_json_from()
        assert response['running'] is False
        assert response['phase'] == 'focus'

        await comm.disconnect()

    async def test_timer_reject_non_host(self, room, user, participant):
        # participant is already a participant but not host
        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/timer/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        await comm.receive_json_from()  # initial state

        # Try to start (should fail - not host)
        await comm.send_json_to({'type': 'timer_control', 'action': 'start'})
        response = await comm.receive_json_from()
        assert response['type'] == 'error'
        assert 'host' in response['message'].lower()

        await comm.disconnect()

    async def test_timer_settings_update(self, room, user, participant):
        participant.role = 'host'
        await sync_to_async(participant.save)(update_fields=['role'])

        comm = WebsocketCommunicator(application, f'/ws/room/{room.id}/timer/')
        comm.scope['user'] = user
        connected, _ = await comm.connect()
        assert connected is True

        await comm.receive_json_from()  # initial state

        # Update settings
        await comm.send_json_to({
            'type': 'timer_settings',
            'focus_duration': 30,
            'short_break': 10,
            'long_break': 20,
            'cycles': 3,
        })
        response = await comm.receive_json_from()
        assert response['type'] == 'settings_updated'
        assert response['settings']['focus_duration'] == 30

        await comm.disconnect()


# Fixtures for async tests
@pytest.fixture
def topic(db):
    return Topic.objects.create(
        name='Test Topic',
        slug='test-topic',
        color='#6366f1',
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        username='testuser',
        email='test@example.com',
        password='testpass123',
    )


@pytest.fixture
def room(db, user, topic):
    return StudyRoom.objects.create(
        name='Test Room',
        topic=topic,
        created_by=user,
        status='active',
        focus_duration=25,
        break_duration=5,
        cycles=4,
    )


@pytest.fixture
def participant(db, room, user):
    return RoomParticipant.objects.create(
        room=room,
        user=user,
        role='participant',
        is_active=True,
    )


@pytest.fixture
def another_user(db):
    return User.objects.create_user(
        username='anotheruser',
        email='another@example.com',
        password='testpass123',
    )