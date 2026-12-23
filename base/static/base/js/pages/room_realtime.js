class RoomRealtime {
    constructor() {
        this.config = JSON.parse(document.getElementById('ws-config').textContent);
        this.chatSocket = null;
        this.presenceSocket = null;
        this.timerSocket = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        this.reconnectDelay = 1000;
        this.isConnected = false;
        this.init();
    }

    init() {
        if (this.config.userId === 0) {
            console.warn('User not authenticated, skipping WebSocket connections');
            return;
        }
        this.connectChat();
        this.connectPresence();
        this.connectTimer();
        this.setupEventListeners();
    }

    connectChat() {
        const wsUrl = `${this.config.wsBaseUrl.replace('http', 'ws')}/ws/room/${this.config.roomId}/chat/`;
        this.chatSocket = new WebSocket(wsUrl);

        this.chatSocket.onopen = () => {
            console.log('Chat WebSocket connected');
            this.reconnectAttempts = 0;
            this.requestChatHistory();
        };

        this.chatSocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleChatMessage(data);
        };

        this.chatSocket.onclose = () => {
            console.log('Chat WebSocket disconnected');
            this.scheduleReconnect('chat');
        };

        this.chatSocket.onerror = (error) => {
            console.error('Chat WebSocket error:', error);
        };
    }

    connectPresence() {
        const wsUrl = `${this.config.wsBaseUrl.replace('http', 'ws')}/ws/room/${this.config.roomId}/presence/`;
        this.presenceSocket = new WebSocket(wsUrl);

        this.presenceSocket.onopen = () => {
            console.log('Presence WebSocket connected');
        };

        this.presenceSocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handlePresenceMessage(data);
        };

        this.presenceSocket.onclose = () => {
            console.log('Presence WebSocket disconnected');
            this.scheduleReconnect('presence');
        };
    }

    connectTimer() {
        const wsUrl = `${this.config.wsBaseUrl.replace('http', 'ws')}/ws/room/${this.config.roomId}/timer/`;
        this.timerSocket = new WebSocket(wsUrl);

        this.timerSocket.onopen = () => {
            console.log('Timer WebSocket connected');
            this.isConnected = true;
            this.requestTimerState();
        };

        this.timerSocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleTimerMessage(data);
        };

        this.timerSocket.onclose = () => {
            console.log('Timer WebSocket disconnected');
            this.isConnected = false;
            this.scheduleReconnect('timer');
        };
    }

    scheduleReconnect(type) {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
            setTimeout(() => {
                if (type === 'chat') this.connectChat();
                else if (type === 'presence') this.connectPresence();
                else if (type === 'timer') this.connectTimer();
            }, delay);
        }
    }

    requestChatHistory() {
        if (this.chatSocket && this.chatSocket.readyState === WebSocket.OPEN) {
            this.chatSocket.send(JSON.stringify({ type: 'history_request' }));
        }
    }

    requestTimerState() {
        if (this.timerSocket && this.timerSocket.readyState === WebSocket.OPEN) {
            this.timerSocket.send(JSON.stringify({ type: 'get_state' }));
        }
    }

    handleChatMessage(data) {
        switch (data.type) {
            case 'history':
                data.messages.forEach(msg => this.renderChatMessage(msg, false));
                break;
            case 'message':
                this.renderChatMessage(data.message, true);
                break;
            case 'user_joined':
            case 'user_left':
                this.showSystemMessage(`${data.username || data.user?.username} ${data.type === 'user_joined' ? 'joined' : 'left'} the room`);
                break;
            case 'silent_mode':
                this.updateSilentMode(data.enabled);
                break;
            case 'error':
                console.error('Chat error:', data.message);
                break;
        }
    }

    handlePresenceMessage(data) {
        switch (data.type) {
            case 'presence_list':
                data.users.forEach(user => this.addParticipant(user));
                break;
            case 'user_joined':
                this.addParticipant(data.user);
                break;
            case 'user_left':
                this.removeParticipant(data.user_id);
                break;
            case 'status_changed':
                this.updateParticipantStatus(data.user_id, data.status);
                break;
            case 'muted':
            case 'unmuted':
                this.updateParticipantMuted(data.user_id, data.type === 'muted');
                break;
            case 'removed':
                this.removeParticipant(data.user_id);
                break;
            case 'banned':
                this.removeParticipant(data.user_id);
                break;
        }
    }

    handleTimerMessage(data) {
        switch (data.type) {
            case 'timer_state':
                this.syncTimerState(data);
                break;
            case 'timer_tick':
                this.updateTimerDisplay(data.time_remaining, data.phase);
                this.updateTimerRunningState(data.running);
                break;
            case 'phase_complete':
                this.onPhaseComplete(data);
                break;
            case 'settings_updated':
                this.onSettingsUpdated(data.settings);
                break;
            case 'error':
                console.error('Timer error:', data.message);
                break;
        }
    }

    renderChatMessage(msg, isNew) {
        const container = document.getElementById('chatMessages');
        const messageEl = document.createElement('div');
        messageEl.className = `chat-message ${msg.is_system ? 'system' : ''} ${msg.is_own || msg.user_id === this.config.userId ? 'own' : ''}`;
        messageEl.dataset.messageId = msg.id;

        const time = new Date(msg.created_at || msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        if (msg.is_system) {
            messageEl.innerHTML = `<div class="system-message">${this.escapeHtml(msg.content || msg.message)}</div>`;
        } else {
            messageEl.innerHTML = `
                <div class="message-header">
                    <span class="message-author">${this.escapeHtml(msg.username)}</span>
                    <span class="message-time">${time}</span>
                </div>
                <div class="message-content">${this.escapeHtml(msg.content || msg.message)}</div>
            `;
        }

        container.appendChild(messageEl);
        container.scrollTop = container.scrollHeight;
    }

    showSystemMessage(text) {
        const container = document.getElementById('chatMessages');
        const messageEl = document.createElement('div');
        messageEl.className = 'chat-message system';
        messageEl.innerHTML = `<div class="system-message">${this.escapeHtml(text)}</div>`;
        container.appendChild(messageEl);
        container.scrollTop = container.scrollHeight;
    }

    updateParticipantStatus(userId, status) {
        const participantEl = document.querySelector(`#participantsList .participant-item[data-user-id="${userId}"]`);
        if (participantEl) {
            const statusEl = participantEl.querySelector('.participant-status');
            if (statusEl) {
                statusEl.className = `participant-status ${status}`;
                statusEl.title = status.charAt(0).toUpperCase() + status.slice(1);
            }
        }
    }

    addParticipant(participant) {
        const container = document.getElementById('participantsList');
        if (!container) return;

        // Skip if already exists
        if (container.querySelector(`[data-user-id="${participant.id}"]`)) return;

        const emptyState = container.querySelector('.sidebar-empty');
        if (emptyState) emptyState.remove();

        const participantEl = document.createElement('div');
        participantEl.className = 'participant-item';
        participantEl.dataset.userId = participant.id;
        const displayName = participant.full_name || participant.username;
        const role = participant.role || 'member';
        const status = participant.status || 'focusing';
        participantEl.innerHTML = `
            <div class="participant-avatar">${displayName.charAt(0).toUpperCase()}</div>
            <div class="participant-info">
                <div class="participant-name">${this.escapeHtml(displayName)}</div>
                <div class="participant-role">${this.escapeHtml(role)}</div>
            </div>
            <div class="participant-status ${status}" title="${status.charAt(0).toUpperCase() + status.slice(1)}"></div>
        `;
        container.appendChild(participantEl);
        this.updateParticipantCount(1);
    }

    removeParticipant(userId) {
        const participantEl = document.querySelector(`#participantsList .participant-item[data-user-id="${userId}"]`);
        if (participantEl) {
            participantEl.remove();
            this.updateParticipantCount(-1);
        }
    }

    updateParticipantMuted(userId, muted) {
        const participantEl = document.querySelector(`#participantsList .participant-item[data-user-id="${userId}"]`);
        if (participantEl) {
            participantEl.classList.toggle('muted', muted);
        }
    }

    updateParticipantCount(delta) {
        const countEl = document.querySelector('.sidebar-card-header h3 span');
        if (countEl) {
            const text = countEl.textContent;
            const match = text.match(/\((\d+)\/(\d+)\)/);
            if (match) {
                const current = parseInt(match[1]) + delta;
                const max = parseInt(match[2]);
                countEl.textContent = `(${current}/${max})`;
            }
        }
    }

    syncTimerState(data) {
        this.updateTimerDisplay(data.time_remaining, data.phase);
        document.getElementById('sessionCount').textContent = data.cycle;
        this.updatePhaseIndicator(data.phase);
        this.updateTimerRunningState(data.running);
    }

    updateTimerRunningState(running) {
        const startBtn = document.getElementById('timerStartBtn');
        const pauseBtn = document.getElementById('timerPauseBtn');
        const resetBtn = document.getElementById('timerResetBtn');

        if (running) {
            startBtn.style.display = 'none';
            pauseBtn.style.display = 'inline-flex';
            resetBtn.disabled = false;
        } else {
            startBtn.style.display = 'inline-flex';
            pauseBtn.style.display = 'none';
            resetBtn.disabled = data.time_remaining === this.getModeDuration(data.phase);
        }
    }

    updateTimerDisplay(seconds, phase) {
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        document.getElementById('timerTime').textContent = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;

        const circumference = 2 * Math.PI * 140;
        const offset = circumference * (1 - seconds / this.getModeDuration(phase));
        document.getElementById('timerCircle').style.strokeDashoffset = offset;

        this.updatePhaseIndicator(phase);
    }

    getModeDuration(phase) {
        const workInput = document.getElementById('workDuration');
        const shortBreakInput = document.getElementById('shortBreakDuration');
        const longBreakInput = document.getElementById('longBreakDuration');

        switch (phase) {
            case 'focus': return (workInput ? parseInt(workInput.value) : 25) * 60;
            case 'short_break': return (shortBreakInput ? parseInt(shortBreakInput.value) : 5) * 60;
            case 'long_break': return (longBreakInput ? parseInt(longBreakInput.value) : 15) * 60;
            default: return 25 * 60;
        }
    }

    updatePhaseIndicator(mode) {
        const phaseIcon = document.getElementById('phaseIcon');
        const phaseText = document.getElementById('phaseText');
        const timerLabel = document.getElementById('timerLabel');

        phaseIcon.className = `phase-icon ${mode}`;
        switch (mode) {
            case 'work':
                phaseIcon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>';
                phaseText.textContent = 'Focus Time';
                timerLabel.textContent = 'Focus Time';
                break;
            case 'shortBreak':
                phaseIcon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><path d="M12 6v6l4 2"></path></svg>';
                phaseText.textContent = 'Short Break';
                timerLabel.textContent = 'Short Break';
                break;
            case 'longBreak':
                phaseIcon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg>';
                phaseText.textContent = 'Long Break';
                timerLabel.textContent = 'Long Break';
                break;
        }
    }

    onTimerStarted(data) {
        const startBtn = document.getElementById('timerStartBtn');
        const pauseBtn = document.getElementById('timerPauseBtn');
        const resetBtn = document.getElementById('timerResetBtn');
        startBtn.style.display = 'none';
        pauseBtn.style.display = 'inline-flex';
        resetBtn.disabled = false;
        this.updatePhaseIndicator(data.mode);
    }

    onTimerPaused() {
        const startBtn = document.getElementById('timerStartBtn');
        const pauseBtn = document.getElementById('timerPauseBtn');
        startBtn.style.display = 'inline-flex';
        pauseBtn.style.display = 'none';
    }

    onTimerReset() {
        const startBtn = document.getElementById('timerStartBtn');
        const pauseBtn = document.getElementById('timerPauseBtn');
        const resetBtn = document.getElementById('timerResetBtn');
        startBtn.style.display = 'inline-flex';
        pauseBtn.style.display = 'none';
        resetBtn.disabled = true;
        this.syncTimerState({ time_remaining: this.getModeDuration('work'), mode: 'work', session_count: 0, is_running: false });
    }

    onPhaseComplete(data) {
        this.playNotificationSound();
        if (window.showToast) {
            const isFocus = data.phase === 'focus';
            window.showToast(isFocus
                ? `Session ${data.cycle} complete! Time for a ${data.cycle === data.total_cycles ? 'long' : 'short'} break.`
                : `Break over! Starting session ${data.cycle}.`
            );
        }
    }

    onSettingsUpdated(settings) {
        // Update local inputs
        document.getElementById('workDuration').value = settings.focus_duration;
        document.getElementById('shortBreakDuration').value = settings.short_break;
        document.getElementById('longBreakDuration').value = settings.long_break;
        document.getElementById('sessionsBeforeLongBreak').value = settings.cycles;
    }

    playNotificationSound() {
        const soundEnabled = document.getElementById('soundEnabled');
        if (soundEnabled && soundEnabled.checked) {
            const audio = new Audio('data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBSuBzvLZiTYIG2m98OScTgwOUarm7blmHg6ADk6tva7rnyNQIFBmm9c+mbQKAIFBml9c+mbQKAIFBml9c+mbQKAI=');
            audio.volume = 0.3;
            audio.play().catch(() => {});
        }
    }

    updateSilentMode(enabled) {
        const toggle = document.getElementById('silentModeToggle');
        if (toggle) {
            toggle.classList.toggle('active', enabled);
            toggle.setAttribute('aria-pressed', enabled);
        }
    }

    setupEventListeners() {
        // Chat form
        const chatForm = document.getElementById('chatInputForm');
        const chatInput = document.getElementById('chatInput');
        if (chatForm && chatInput) {
            chatForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const message = chatInput.value.trim();
                if (message && this.chatSocket && this.chatSocket.readyState === WebSocket.OPEN) {
                    this.chatSocket.send(JSON.stringify({ type: 'message', content: message }));
                    chatInput.value = '';
                }
            });
        }

        // Silent mode toggle
        const silentToggle = document.getElementById('silentModeToggle');
        if (silentToggle) {
            silentToggle.addEventListener('click', () => {
                const newState = !silentToggle.classList.contains('active');
                if (this.chatSocket && this.chatSocket.readyState === WebSocket.OPEN) {
                    this.chatSocket.send(JSON.stringify({ type: 'silent_mode', enabled: newState }));
                }
            });
        }

        // Timer controls - send to WebSocket
        const startBtn = document.getElementById('timerStartBtn');
        const pauseBtn = document.getElementById('timerPauseBtn');
        const resetBtn = document.getElementById('timerResetBtn');

        if (startBtn) {
            startBtn.addEventListener('click', () => {
                if (this.timerSocket && this.timerSocket.readyState === WebSocket.OPEN) {
                    this.timerSocket.send(JSON.stringify({ type: 'timer_control', action: 'start' }));
                }
            });
        }

        if (pauseBtn) {
            pauseBtn.addEventListener('click', () => {
                if (this.timerSocket && this.timerSocket.readyState === WebSocket.OPEN) {
                    this.timerSocket.send(JSON.stringify({ type: 'timer_control', action: 'pause' }));
                }
            });
        }

        if (resetBtn) {
            resetBtn.addEventListener('click', () => {
                if (this.timerSocket && this.timerSocket.readyState === WebSocket.OPEN) {
                    this.timerSocket.send(JSON.stringify({ type: 'timer_control', action: 'reset' }));
                }
            });
        }

        // Timer mode buttons
        document.querySelectorAll('.timer-mode-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const phase = btn.dataset.mode;
                document.querySelectorAll('.timer-mode-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                if (this.timerSocket && this.timerSocket.readyState === WebSocket.OPEN) {
                    // Map JS mode to consumer phase
                    const phaseMap = { work: 'focus', shortBreak: 'short_break', longBreak: 'long_break' };
                    this.timerSocket.send(JSON.stringify({ type: 'timer_control', action: 'skip' }));
                }
            });
        });

        // Settings inputs - sync with server
        ['workDuration', 'shortBreakDuration', 'longBreakDuration', 'sessionsBeforeLongBreak', 'autoStartBreaks', 'autoStartWork'].forEach(id => {
            const input = document.getElementById(id);
            if (input) {
                input.addEventListener('change', () => {
                    if (this.timerSocket && this.timerSocket.readyState === WebSocket.OPEN) {
                        this.timerSocket.send(JSON.stringify({
                            type: 'timer_settings',
                            ...this.getTimerSettings()
                        }));
                    }
                });
            }
        });

        // Moderator action buttons (delegated)
        document.addEventListener('click', (e) => {
            const muteBtn = e.target.closest('.mute-btn');
            const removeBtn = e.target.closest('.remove-btn');
            const banBtn = e.target.closest('.ban-btn');

            if (muteBtn && this.presenceSocket && this.presenceSocket.readyState === WebSocket.OPEN) {
                const participantId = muteBtn.dataset.participantId;
                this.presenceSocket.send(JSON.stringify({ type: 'mute', participant_id: participantId }));
            }

            if (removeBtn && this.presenceSocket && this.presenceSocket.readyState === WebSocket.OPEN) {
                const participantId = removeBtn.dataset.participantId;
                if (confirm('Remove this participant?')) {
                    this.presenceSocket.send(JSON.stringify({ type: 'remove', participant_id: participantId }));
                }
            }

            if (banBtn && this.presenceSocket && this.presenceSocket.readyState === WebSocket.OPEN) {
                const participantId = banBtn.dataset.participantId;
                if (confirm('Ban this participant? They cannot rejoin.')) {
                    this.presenceSocket.send(JSON.stringify({ type: 'ban', participant_id: participantId }));
                }
            }
        });
    }

    getTimerSettings() {
        return {
            focus_duration: parseInt(document.getElementById('workDuration')?.value) || 25,
            short_break: parseInt(document.getElementById('shortBreakDuration')?.value) || 5,
            long_break: parseInt(document.getElementById('longBreakDuration')?.value) || 15,
            cycles: parseInt(document.getElementById('sessionsBeforeLongBreak')?.value) || 4,
        };
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    disconnect() {
        [this.chatSocket, this.presenceSocket, this.timerSocket].forEach(socket => {
            if (socket) socket.close();
        });
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.roomRealtime = new RoomRealtime();
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.roomRealtime) {
        window.roomRealtime.disconnect();
    }
});