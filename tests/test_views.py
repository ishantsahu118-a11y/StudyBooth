"""Tests for base views."""
import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from base.models import StudyRoom, Topic, RoomParticipant, RoomInvitation


@pytest.mark.django_db
class TestHomeView:
    def test_home_page_loads(self, client):
        response = client.get(reverse('Home'))
        assert response.status_code == 200
        assert 'StudyLimitless' in response.content.decode()

    def test_home_shows_stats(self, client, room, user):
        response = client.get(reverse('Home'))
        assert response.status_code == 200
        # Stats are rendered in the page
        assert 'stat-value' in response.content.decode()


@pytest.mark.django_db
class TestRoomListView:
    def test_room_list_loads(self, client, room):
        response = client.get(reverse('Study Rooms'))
        assert response.status_code == 200
        assert 'Test Study Room' in response.content.decode()

    def test_room_list_filter_by_topic(self, client, room, topic):
        response = client.get(reverse('Study Rooms'), {'topic': topic.slug})
        assert response.status_code == 200
        assert 'Test Study Room' in response.content.decode()

    def test_room_list_filter_by_status(self, client, room):
        response = client.get(reverse('Study Rooms'), {'status': 'active'})
        assert response.status_code == 200
        assert 'Test Study Room' in response.content.decode()

    def test_room_list_search(self, client, room):
        response = client.get(reverse('Study Rooms'), {'q': 'Test'})
        assert response.status_code == 200
        assert 'Test Study Room' in response.content.decode()

    def test_room_list_pagination(self, client, room, topic, user):
        # Create more rooms
        for i in range(15):
            StudyRoom.objects.create(
                name=f'Room {i}',
                topic=topic,
                created_by=user,
                status='active',
            )
        response = client.get(reverse('Study Rooms'))
        assert response.status_code == 200


@pytest.mark.django_db
class TestRoomDetailView:
    def test_room_detail_loads(self, authenticated_client, room, participant):
        response = authenticated_client.get(reverse('Room Detail', args=[room.id]))
        assert response.status_code == 200
        assert 'Test Study Room' in response.content.decode()
        assert 'Pomodoro Timer' in response.content.decode()

    def test_room_detail_shows_participants(self, authenticated_client, room, participant):
        response = authenticated_client.get(reverse('Room Detail', args=[room.id]))
        assert response.status_code == 200
        assert 'testuser' in response.content.decode()

    def test_room_detail_unauthenticated(self, client, room):
        response = client.get(reverse('Room Detail', args=[room.id]))
        assert response.status_code == 200
        assert 'Login to Join' in response.content.decode()


@pytest.mark.django_db
class TestJoinLeaveRoom:
    def test_join_public_room(self, authenticated_client, room):
        response = authenticated_client.post(reverse('Join Room', args=[room.id]))
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        room.refresh_from_db()
        assert room.current_participants == 1

    def test_join_private_room_without_invite(self, client, private_room, another_user):
        # Login as a different user who is not host
        client.force_login(another_user)
        response = client.post(reverse('Join Room', args=[private_room.id]))
        assert response.status_code == 403
        data = response.json()
        assert data['success'] is False

    def test_join_private_room_with_invite_code(self, client, private_room, another_user):
        client.force_login(another_user)
        response = client.post(
            reverse('Join Room', args=[private_room.id]),
            {'invite_code': private_room.invite_code}
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True

    def test_leave_room(self, authenticated_client, room, participant):
        response = authenticated_client.post(reverse('Leave Room', args=[room.id]))
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        room.refresh_from_db()
        assert room.current_participants == 0


@pytest.mark.django_db
class TestCreateRoom:
    def test_create_room_get(self, authenticated_client, topic):
        response = authenticated_client.get(reverse('Create Room'))
        assert response.status_code == 200
        assert 'Create Study Room' in response.content.decode()

    def test_create_room_post(self, authenticated_client, topic):
        data = {
            'name': 'New Test Room',
            'topic': topic.id,
            'description': 'A new test room',
            'room_type': 'pomodoro',
            'max_participants': 10,
            'focus_duration': 25,
            'break_duration': 5,
            'long_break_duration': 15,
            'cycles': 4,
            'enable_chat': True,
        }
        response = authenticated_client.post(reverse('Create Room'), data)
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert 'room_id' in data

    def test_create_room_invalid(self, authenticated_client):
        # Invalid data (non-integer max_participants) should fail
        response = authenticated_client.post(reverse('Create Room'), {
            'name': 'Test',
            'max_participants': 'invalid',
        })
        assert response.status_code == 400
        data = response.json()
        assert data['success'] is False


@pytest.mark.django_db
class TestProfileView:
    def test_own_profile(self, authenticated_client, user):
        response = authenticated_client.get(reverse('Profile'))
        assert response.status_code == 200
        assert 'testuser' in response.content.decode()

    def test_other_profile(self, authenticated_client, another_user):
        response = authenticated_client.get(reverse('User Profile', args=[another_user.username]))
        assert response.status_code == 200
        assert 'anotheruser' in response.content.decode()


@pytest.mark.django_db
class TestFollowViews:
    def test_toggle_follow(self, authenticated_client, another_user):
        response = authenticated_client.post(reverse('Toggle Follow', args=[another_user.username]))
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert data['following'] is True

    def test_unfollow(self, authenticated_client, another_user):
        # First follow
        authenticated_client.post(reverse('Toggle Follow', args=[another_user.username]))
        # Then unfollow
        response = authenticated_client.post(reverse('Toggle Follow', args=[another_user.username]))
        assert response.status_code == 200
        data = response.json()
        assert data['following'] is False


@pytest.mark.django_db
class TestModeratorActions:
    def test_mute_participant(self, authenticated_client, room, participant, another_user):
        # participant fixture creates host for authenticated_client user
        # Create another participant to mute
        target = RoomParticipant.objects.create(
            room=room, user=another_user, role='participant', is_active=True
        )
        response = authenticated_client.post(
            reverse('Mute Participant', args=[room.id, target.id])
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert data['muted'] is True

    def test_remove_participant(self, authenticated_client, room, participant, another_user):
        target = RoomParticipant.objects.create(
            room=room, user=another_user, role='participant', is_active=True
        )
        response = authenticated_client.post(
            reverse('Remove Participant', args=[room.id, target.id])
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        target.refresh_from_db()
        assert target.is_active is False

    def test_ban_participant(self, authenticated_client, room, participant, another_user):
        target = RoomParticipant.objects.create(
            room=room, user=another_user, role='participant', is_active=True
        )
        response = authenticated_client.post(
            reverse('Ban Participant', args=[room.id, target.id])
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        target.refresh_from_db()
        assert target.is_active is False


@pytest.mark.django_db
class TestInvitationViews:
    def test_send_invitation(self, authenticated_client, private_room, another_user):
        response = authenticated_client.post(
            reverse('Send Invitation', args=[private_room.id]),
            {'username': another_user.username}
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert 'invitation_id' in data

    def test_accept_invitation(self, authenticated_client, private_room, another_user, client):
        invitation = RoomInvitation.objects.create(
            room=private_room,
            invited_by=another_user,
            invited_user=another_user,  # Will change
        )
        # Actually create for another_user
        invitation.invited_user = another_user
        invitation.save()

        # Login as invited user
        client.force_login(another_user)
        response = client.post(
            reverse('Respond Invitation', args=[invitation.id]),
            {'action': 'accept'}
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert data['action'] == 'accepted'


@pytest.mark.django_db
class TestTopicRoomsView:
    def test_topic_rooms(self, client, room, topic):
        response = client.get(reverse('Topic Rooms', args=[topic.slug]))
        assert response.status_code == 200
        assert topic.name in response.content.decode()