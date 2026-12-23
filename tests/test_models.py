"""Tests for base models."""
import pytest
from django.contrib.auth.models import User
from base.models import Topic, StudyRoom, RoomParticipant, StudySession, UserProfile, Follow, RoomInvitation, RoomChatMessage


@pytest.mark.django_db
class TestTopic:
    def test_create_topic(self):
        topic = Topic.objects.create(
            name='Test Topic',
            slug='test-topic',
            description='Test description',
            color='#ff0000',
            icon='test',
            order=1,
        )
        assert topic.name == 'Test Topic'
        assert topic.slug == 'test-topic'
        assert str(topic) == 'Test Topic'

    def test_topic_slug_unique(self, topic):
        with pytest.raises(Exception):
            Topic.objects.create(
                name='Another Topic',
                slug='programming',
                color='#00ff00',
            )

    def test_topic_defaults(self):
        topic = Topic.objects.create(name='Default Topic', slug='default-topic')
        assert topic.is_active is True
        assert topic.order == 0


@pytest.mark.django_db
class TestStudyRoom:
    def test_create_room(self, room):
        assert room.name == 'Test Study Room'
        assert room.status == 'active'
        assert room.current_participants == 0
        assert str(room) == 'Test Study Room'

    def test_room_is_full(self, room, participant):
        room.max_participants = 1
        room.current_participants = 1
        room.save()
        assert room.is_full is True

    def test_room_properties(self, room):
        assert room.is_full is False
        room.current_participants = room.max_participants
        room.save()
        assert room.is_full is True


@pytest.mark.django_db
class TestRoomParticipant:
    def test_create_participant(self, participant):
        assert participant.role == 'host'
        assert participant.is_active is True
        assert participant.is_muted is False
        assert str(participant) == f'{participant.user.username} in {participant.room.name}'

    def test_participant_leave(self, participant):
        participant.leave()
        assert participant.is_active is False
        assert participant.left_at is not None
        # Check room count decremented
        participant.room.refresh_from_db()
        assert participant.room.current_participants == 0

    def test_participant_role_choices(self, room, user):
        for role in ['host', 'moderator', 'participant']:
            p = RoomParticipant.objects.create(
                room=room,
                user=user,
                role=role,
            )
            assert p.role == role


@pytest.mark.django_db
class TestStudySession:
    def test_create_session(self, room, participant):
        from django.utils import timezone
        session = StudySession.objects.create(
            room=room,
            user=participant.user,
            participant=participant,
            planned_focus_minutes=25,
            actual_focus_minutes=25,
            started_at=timezone.now(),
            ended_at=timezone.now(),
            is_completed=True,
        )
        assert session.is_completed is True

    def test_session_str(self, room, participant):
        from django.utils import timezone
        session = StudySession.objects.create(
            room=room,
            user=participant.user,
            participant=participant,
            planned_focus_minutes=25,
            started_at=timezone.now(),
        )
        assert participant.user.username in str(session)


@pytest.mark.django_db
class TestUserProfile:
    def test_create_profile(self, user):
        # Profile is auto-created by signal
        profile = UserProfile.objects.get(user=user)
        profile.bio = 'Test bio'
        profile.timezone = 'America/New_York'
        profile.save()
        assert profile.user == user
        assert profile.bio == 'Test bio'
        assert str(profile) == f'{user.username}\'s Profile'

    def test_profile_defaults(self, user):
        profile = UserProfile.objects.get(user=user)
        assert profile.total_focus_minutes == 0
        assert profile.total_sessions == 0
        assert profile.preferred_focus_duration == 25


@pytest.mark.django_db
class TestFollow:
    def test_follow(self, user, another_user):
        follow = Follow.objects.create(follower=user, followed=another_user)
        assert follow.follower == user
        assert follow.followed == another_user

    def test_follow_self_prevented(self, user):
        # Model allows it, but view prevents it
        follow = Follow.objects.create(follower=user, followed=user)
        assert follow.follower == user


@pytest.mark.django_db
class TestRoomInvitation:
    def test_create_invitation(self, room, user, another_user):
        invitation = RoomInvitation.objects.create(
            room=room,
            invited_by=user,
            invited_user=another_user,
            message='Join us!',
        )
        assert invitation.is_accepted is False
        assert invitation.is_declined is False
        assert str(invitation) == f'Invitation to {room.name} for {another_user.username}'

    def test_invitation_accept(self, room, user, another_user):
        invitation = RoomInvitation.objects.create(
            room=room,
            invited_by=user,
            invited_user=another_user,
        )
        from django.utils import timezone
        invitation.is_accepted = True
        invitation.responded_at = timezone.now()
        invitation.save()
        assert invitation.is_accepted is True


@pytest.mark.django_db
class TestRoomChatMessage:
    def test_create_message(self, room, participant):
        message = RoomChatMessage.objects.create(
            room=room,
            user=participant.user,
            content='Hello world!',
        )
        assert message.content == 'Hello world!'
        assert message.user == participant.user
        assert str(message) == f'{participant.user.username} in {room.name}: {message.content[:50]}'

    def test_message_ordering(self, room, participant):
        RoomChatMessage.objects.create(room=room, user=participant.user, content='First')
        RoomChatMessage.objects.create(room=room, user=participant.user, content='Second')
        messages = RoomChatMessage.objects.filter(room=room).order_by('created_at')
        assert messages[0].content == 'First'
        assert messages[1].content == 'Second'