// 🎮 GameLauncherPro - Enhanced Frontend with JWT & WebSocket Support
// Version 2.1.0 - April 11, 2026

class GameLauncher {
    constructor() {
        this.baseURL = window.location.origin;
        this.socket = null;
        this.currentSection = 'dashboard';
        this.currentFilter = 'all';
        this.currentLobby = null;
        this.auth = new AuthManager();
        this.store = new StoreManager();
        this.lobby = new LobbyManager();
        this.updateChecker = new UpdateManager();

        // Initialize when DOM is ready
        document.addEventListener('DOMContentLoaded', () => this.init());
    }

    async init() {
        // Check authentication
        if (!this.auth.isAuthenticated()) {
            window.location.href = 'login.html';
            return;
        }

        // Show loading screen
        this.showLoading('Initializing GameLauncher Pro...');

        try {
            // Initialize components
            await this.initializeWebSocket();
            await this.loadUserData();
            this.setupEventListeners();
            this.loadAnnouncements();

            // Check for updates
            this.updateChecker.checkForUpdates();

            // Hide loading screen
            this.hideLoading();

            // Show welcome message
            this.showToast('Welcome back, ' + this.auth.getUsername() + '!', 'success');
        } catch (error) {
            console.error('Initialization error:', error);
            this.hideLoading();
            this.showToast('Failed to initialize application', 'error');
        }
    }

    // 🔐 Authentication Manager
    async makeAuthenticatedRequest(url, options = {}) {
        const token = this.auth.getAccessToken();

        if (!token) {
            this.auth.logout();
            return null;
        }

        const headers = {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json',
            ...options.headers
        };

        try {
            const response = await fetch(url, { ...options, headers });

            if (response.status === 401) {
                // Token expired, try refresh
                const newToken = await this.auth.refreshAccessToken();
                if (newToken) {
                    headers['Authorization'] = `Bearer ${newToken}`;
                    return fetch(url, { ...options, headers });
                } else {
                    this.auth.logout();
                    return null;
                }
            }

            return response;
        } catch (error) {
            console.error('Request failed:', error);
            this.showToast('Network error. Please check your connection.', 'error');
            return null;
        }
    }

    // 🌐 WebSocket Manager
    async initializeWebSocket() {
        try {
            this.socket = io(this.baseURL, {
                auth: {
                    token: this.auth.getAccessToken()
                },
                transports: ['websocket', 'polling']
            });

            this.socket.on('connect', () => {
                console.log('WebSocket connected');
                this.updateOnlineCount();
            });

            this.socket.on('disconnect', () => {
                console.log('WebSocket disconnected');
                this.showToast('Connection lost. Attempting to reconnect...', 'warning');
            });

            this.socket.on('connect_error', (error) => {
                console.error('WebSocket connection error:', error);
                this.showToast('Failed to connect to multiplayer servers', 'error');
            });

            // Lobby events
            this.socket.on('lobby_joined', (data) => {
                this.currentLobby = data;
                this.updateCurrentLobbyDisplay();
                this.showToast(`Joined lobby: ${data.room_code}`, 'success');
            });

            this.socket.on('player_joined', (data) => {
                this.showToast(`${data.username} joined the lobby`, 'info');
                this.updateCurrentLobbyDisplay();
            });

            this.socket.on('player_left', (data) => {
                this.showToast(`${data.username} left the lobby`, 'info');
                this.updateCurrentLobbyDisplay();
            });

            this.socket.on('chat_message', (data) => {
                this.addChatMessage(data);
            });

            this.socket.on('lobby_updated', (data) => {
                this.handleLobbyUpdate(data);
            });

        } catch (error) {
            console.error('WebSocket initialization failed:', error);
        }
    }

    // 👤 User Data Management
    async loadUserData() {
        try {
            const response = await this.makeAuthenticatedRequest(`${this.baseURL}/sync/load/${this.auth.getUsername()}`);
            if (!response) return;

            const data = await response.json();

            if (data.success) {
                this.userData = data;
                this.updateUserDisplay();
                this.loadDashboard();
                this.loadStore();
                this.loadLobbies();
            } else {
                console.error('Failed to load user data');
                this.showToast('Failed to load user data', 'error');
            }
        } catch (error) {
            console.error('Error loading user data:', error);
            this.showToast('Error loading user data', 'error');
        }
    }

    updateUserDisplay() {
        const userDisplay = document.getElementById('userDisplay');
        const roleBadge = document.getElementById('roleBadge');

        if (userDisplay) userDisplay.textContent = this.auth.getUsername();
        if (roleBadge) {
            roleBadge.textContent = (this.userData?.role || 'free').toUpperCase();
            roleBadge.className = `role-badge ${this.userData?.role || 'free'}`;
        }
    }

    // 🎮 Dashboard Management
    loadDashboard() {
        this.loadRecentGames();
        this.loadStats();
        this.loadFavorites();
        this.loadGames();
    }

    loadRecentGames() {
        const recent = this.userData?.recent || [];
        const content = document.getElementById('recentContent');

        if (recent.length === 0) {
            content.innerHTML = '<p class="empty-state">No recent games</p>';
            return;
        }

        content.innerHTML = recent.map(game => `
            <div class="recent-item" onclick="launcher.openGame('${game}')">
                <span class="game-name">${game}</span>
                <span class="play-btn">▶</span>
            </div>
        `).join('');
    }

    loadStats() {
        const stats = {
            launches: this.userData?.launch_count || 0,
            role: this.userData?.role || 'free',
            favorites: (this.userData?.favorites || []).length
        };

        const content = document.getElementById('statsContent');
        content.innerHTML = `
            <div class="stat-item">
                <span class="stat-label">Total Launches:</span>
                <span class="stat-value">${stats.launches}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">Account Type:</span>
                <span class="stat-value role-${stats.role}">${stats.role.toUpperCase()}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">Favorites:</span>
                <span class="stat-value">${stats.favorites}</span>
            </div>
        `;
    }

    loadFavorites() {
        const favorites = this.userData?.favorites || [];
        const content = document.getElementById('favoritesContent');

        if (favorites.length === 0) {
            content.innerHTML = '<p class="empty-state">No favorite games</p>';
            return;
        }

        content.innerHTML = favorites.map(game => `
            <div class="favorite-item" onclick="launcher.openGame('${game}')">
                <span class="game-name">${game}</span>
                <button class="remove-fav" onclick="event.stopPropagation(); launcher.toggleFavorite('${game}')">✖</button>
            </div>
        `).join('');
    }

    // 🎮 Games Management
    async loadGames() {
        try {
            this.showLoading('Loading games...');

            // Load games from JSON file
            const response = await fetch('games.json');
            const games = await response.json();

            // Filter games based on user role
            const userRole = this.userData?.role || 'free';
            const filteredGames = games.filter(game => {
                if (userRole === 'free' && game.type === 'paid') return false;
                return true;
            });

            const grid = document.getElementById('gamesGrid');
            grid.innerHTML = filteredGames.map(game => `
                <div class="game-card" data-game="${game.name}" data-category="${game.type}" data-url="${game.url}">
                    <div class="game-header">
                        <h3>${game.name}</h3>
                        <div class="game-rating">⭐ ${Math.floor(Math.random() * 2) + 4}.${Math.floor(Math.random() * 9) + 1}</div>
                    </div>
                    <div class="game-category">${game.type === 'free' ? 'Free Game' : 'Premium Game'}</div>
                    <div class="game-actions">
                        <button onclick="launcher.openGame('${game.url}', '${game.name}')" class="play-btn">▶ Play</button>
                        <button onclick="launcher.toggleFavorite('${game.name}')" class="fav-btn">⭐</button>
                    </div>
                </div>
            `).join('');

            this.hideLoading();
        } catch (error) {
            console.error('Failed to load games:', error);
            this.hideLoading();
            this.showToast('Failed to load games', 'error');
        }
    }

    async openGame(url, name) {
        document.getElementById('popupGameTitle').textContent = name;
        document.getElementById('gameFrame').src = url;
        document.getElementById('gamePopup').classList.remove('hidden');

        // Update recent games
        const recent = this.userData?.recent || [];
        const filtered = recent.filter(g => g !== name);
        filtered.unshift(name);
        this.userData.recent = filtered.slice(0, 5);

        // Increment launch count
        this.userData.launch_count = (this.userData.launch_count || 0) + 1;

        await this.saveUserData();

        // Track launch
        try {
            await this.makeAuthenticatedRequest(`${this.baseURL}/launch`, {
                method: 'POST',
                body: JSON.stringify({ username: this.auth.getUsername(), game: name })
            });
        } catch (error) {
            console.error('Failed to track launch:', error);
        }

        this.loadDashboard();
    }

    async toggleFavorite(gameName) {
        const favorites = this.userData?.favorites || [];
        const index = favorites.indexOf(gameName);

        if (index > -1) {
            favorites.splice(index, 1);
            this.showToast(`Removed ${gameName} from favorites`, 'info');
        } else {
            favorites.push(gameName);
            this.showToast(`Added ${gameName} to favorites`, 'success');
        }

        this.userData.favorites = favorites;
        await this.saveUserData();
        this.loadDashboard();
    }

    async saveUserData() {
        try {
            await this.makeAuthenticatedRequest(`${this.baseURL}/sync/save`, {
                method: 'POST',
                body: JSON.stringify({
                    username: this.auth.getUsername(),
                    favorites: this.userData.favorites,
                    recent: this.userData.recent
                })
            });
        } catch (error) {
            console.error('Failed to save user data:', error);
            // Fallback to localStorage
            localStorage.setItem('userData', JSON.stringify(this.userData));
        }
    }

    // 🛒 Store Management
    getStoreItems() {
        return [
            {
                id: 1,
                title: "Premium Pass",
                description: "Unlock all premium games and features",
                price: 499,
                category: "subscriptions",
                image: "🎫",
                featured: true,
                role: 'paid'
            },
            {
                id: 2,
                title: "Ultra Gaming Pack",
                description: "Exclusive games and cosmetics",
                price: 799,
                category: "subscriptions",
                image: "💎",
                featured: true,
                role: 'ultra'
            },
            {
                id: 3,
                title: "Racing Championship",
                description: "Complete racing game collection",
                price: 299,
                category: "games",
                image: "🏎️",
                featured: false,
                role: 'paid'
            },
            {
                id: 4,
                title: "Neon Theme Pack",
                description: "Cyberpunk visual customization",
                price: 199,
                category: "cosmetics",
                image: "🌈",
                featured: false,
                role: 'paid'
            }
        ];
    }

    async loadStore() {
        const storeItems = this.getStoreItems();
        const grid = document.getElementById('storeGrid');
        grid.innerHTML = storeItems.map(item => `
            <div class="store-item ${item.featured ? 'featured' : ''}" data-category="${item.category}">
                ${item.featured ? '<div class="featured-badge">🔥 Featured</div>' : ''}
                <div class="store-image">${item.image}</div>
                <div class="store-info">
                    <h4>${item.title}</h4>
                    <p>${item.description}</p>
                    <div class="store-price">₹${item.price}</div>
                </div>
                <button onclick="launcher.purchaseItem(${item.id})" class="purchase-btn">
                    ${this.userData?.role === 'free' ? '🛒 Buy Now' : '✅ Owned'}
                </button>
            </div>
        `).join('');

        this.loadPurchaseHistory();
    }

    async purchaseItem(itemId) {
        if (this.userData?.role !== 'free') {
            this.showToast('You already have premium access!', 'info');
            return;
        }

        const item = this.getStoreItems().find(entry => entry.id === itemId);
        if (!item) {
            this.showToast('Selected item not found', 'error');
            return;
        }

        const amount = item.price * 100;
        const newRole = item.role || 'paid';

        try {
            this.showToast('Preparing secure checkout...', 'info');

            const orderResponse = await this.makeAuthenticatedRequest(`${this.baseURL}/create-order`, {
                method: 'POST',
                body: JSON.stringify({
                    amount,
                    currency: 'INR',
                    new_role: newRole,
                    item_id: item.id,
                    item_title: item.title
                })
            });

            if (!orderResponse || !orderResponse.ok) {
                const errorBody = orderResponse ? await orderResponse.json().catch(() => null) : null;
                const message = errorBody?.message || 'Failed to create payment order';
                this.showToast(message, 'error');
                return;
            }

            const orderData = await orderResponse.json();
            if (!orderData.success) {
                this.showToast(orderData.message || 'Unable to create Razorpay order', 'error');
                return;
            }

            const razorpayOptions = {
                key: orderData.key,
                amount: orderData.order.amount,
                currency: orderData.order.currency,
                name: 'GameLauncherPro',
                description: item.title,
                order_id: orderData.order.id,
                handler: async (paymentResponse) => {
                    try {
                        const verifyResponse = await this.makeAuthenticatedRequest(`${this.baseURL}/verify-payment`, {
                            method: 'POST',
                            body: JSON.stringify({
                                order_id: paymentResponse.razorpay_order_id,
                                payment_id: paymentResponse.razorpay_payment_id,
                                signature: paymentResponse.razorpay_signature,
                                amount,
                                currency: 'INR',
                                new_role: newRole,
                                payment_method: paymentResponse.method
                            })
                        });

                        if (!verifyResponse || !verifyResponse.ok) {
                            const errorBody = verifyResponse ? await verifyResponse.json().catch(() => null) : null;
                            const message = errorBody?.message || 'Payment verification failed';
                            this.showToast(message, 'error');
                            return;
                        }

                        const verifyData = await verifyResponse.json();
                        if (verifyData.success) {
                            this.userData.role = verifyData.new_role || newRole;
                            this.updateUserDisplay();
                            this.showToast('Payment successful! Premium unlocked.', 'success');
                            window.location.href = 'payment-success.html?status=success&plan=' + encodeURIComponent(this.userData.role);
                        } else {
                            this.showToast(verifyData.message || 'Unable to verify payment', 'error');
                        }
                    } catch (error) {
                        console.error('Payment verification error:', error);
                        this.showToast('Payment verification failed', 'error');
                    }
                },
                modal: {
                    ondismiss: () => {
                        this.showToast('Payment cancelled. No charge applied.', 'warning');
                    }
                },
                prefill: {
                    name: this.auth.getUsername(),
                    email: this.userData?.email || ''
                },
                theme: {
                    color: '#1f2937'
                }
            };

            const razorpay = new Razorpay(razorpayOptions);
            razorpay.on('payment.failed', (response) => {
                console.error('Razorpay payment failed:', response);
                this.showToast('Payment failed. Please try again or contact support.', 'error');
            });
            razorpay.open();
        } catch (error) {
            console.error('Purchase failed:', error);
            this.showToast('Payment initialization failed. Please try again.', 'error');
        }
    }

    async loadPurchaseHistory() {
        try {
            const response = await this.makeAuthenticatedRequest(`${this.baseURL}/payment/history`);
            if (!response) return;

            const data = await response.json();
            const history = document.getElementById('purchaseHistory');

            if (data.success && data.payments.length > 0) {
                history.innerHTML = data.payments.map(payment => `
                    <div class="history-item">
                        <div class="history-info">
                            <span class="history-title">${payment.new_role} Plan</span>
                            <span class="history-date">${new Date(payment.created_at).toLocaleDateString()}</span>
                        </div>
                        <span class="history-amount">₹${payment.amount}</span>
                    </div>
                `).join('');
            } else {
                history.innerHTML = '<p class="empty-state">No purchase history</p>';
            }
        } catch (error) {
            console.error('Failed to load purchase history:', error);
        }
    }

    // 👥 Lobby Management
    async loadLobbies() {
        try {
            this.showLoading('Loading lobbies...');
            const response = await this.makeAuthenticatedRequest(`${this.baseURL}/lobby/list`);
            if (!response) return;

            const data = await response.json();
            this.displayLobbies(data.lobbies || []);
            this.hideLoading();
        } catch (error) {
            console.error('Failed to load lobbies:', error);
            this.displayLobbies([]);
            this.hideLoading();
            this.showToast('Failed to load lobbies', 'error');
        }
    }

    displayLobbies(lobbies) {
        const grid = document.getElementById('lobbiesGrid');

        if (lobbies.length === 0) {
            grid.innerHTML = '<div class="empty-state">No active lobbies. Create one to get started!</div>';
            return;
        }

        grid.innerHTML = lobbies.map(lobby => `
            <div class="lobby-card" onclick="launcher.joinLobby('${lobby.room_code}')">
                <div class="lobby-header">
                    <h4>${lobby.room_code}</h4>
                    <span class="lobby-host">Host: ${lobby.host}</span>
                </div>
                <div class="lobby-info">
                    <span class="lobby-players">${lobby.players.length}/${lobby.max_players}</span>
                    <span class="lobby-mode">${lobby.game_mode}</span>
                    ${lobby.is_private ? '<span class="lobby-private">🔒 Private</span>' : '<span class="lobby-public">🌐 Public</span>'}
                </div>
                <div class="lobby-actions">
                    <button onclick="event.stopPropagation(); launcher.joinLobby('${lobby.room_code}')" class="join-btn">
                        🚀 Join
                    </button>
                </div>
            </div>
        `).join('');
    }

    async createLobby() {
        document.getElementById('createLobbyModal').classList.remove('hidden');
    }

    async submitCreateLobby() {
        const name = document.getElementById('lobbyName').value.trim();
        const gameMode = document.getElementById('lobbyGameMode').value;
        const maxPlayers = parseInt(document.getElementById('lobbyMaxPlayers').value);
        const isPrivate = document.getElementById('lobbyPrivate').checked;
        const password = document.getElementById('lobbyPassword').value;

        if (!name) {
            this.showToast('Please enter a lobby name', 'error');
            return;
        }

        try {
            const response = await this.makeAuthenticatedRequest(`${this.baseURL}/lobby/create`, {
                method: 'POST',
                body: JSON.stringify({
                    host: this.auth.getUsername(),
                    game_mode: gameMode,
                    max_players: maxPlayers,
                    is_private: isPrivate,
                    password: isPrivate ? password : null
                })
            });

            if (response && response.ok) {
                const data = await response.json();
                if (data.success) {
                    this.closeModal('createLobbyModal');
                    this.showToast('Lobby created successfully!', 'success');
                    this.loadLobbies();

                    // Auto-join the created lobby
                    setTimeout(() => this.joinLobby(data.lobby.room_code), 1000);
                }
            }
        } catch (error) {
            console.error('Failed to create lobby:', error);
            this.showToast('Failed to create lobby', 'error');
        }
    }

    async joinLobby(roomCode) {
        if (this.socket) {
            this.socket.emit('join_lobby', {
                room_code: roomCode,
                username: this.auth.getUsername()
            });
        }
    }

    updateCurrentLobbyDisplay() {
        const panel = document.getElementById('currentLobbyPanel');

        if (this.currentLobby) {
            document.getElementById('currentLobbyName').textContent = `Lobby: ${this.currentLobby.room_code}`;
            document.getElementById('lobbyCode').textContent = `Code: ${this.currentLobby.room_code}`;
            document.getElementById('lobbyPlayers').textContent = `Players: ${this.currentLobby.players.length}/${this.currentLobby.max_players}`;
            document.getElementById('lobbyMode').textContent = `Mode: ${this.currentLobby.game_mode}`;

            panel.style.display = 'block';
            this.showSection('lobby');
        } else {
            panel.style.display = 'none';
        }
    }

    async leaveLobby() {
        if (this.socket && this.currentLobby) {
            this.socket.emit('leave_lobby', {
                room_code: this.currentLobby.room_code,
                username: this.auth.getUsername()
            });
            this.currentLobby = null;
            this.updateCurrentLobbyDisplay();
            this.showToast('Left lobby', 'info');
        }
    }

    handleChatKeypress(event) {
        if (event.key === 'Enter') {
            this.sendChatMessage();
        }
    }

    sendChatMessage() {
        const input = document.getElementById('chatInput');
        const message = input.value.trim();

        if (message && this.socket && this.currentLobby) {
            this.socket.emit('lobby_message', {
                room_code: this.currentLobby.room_code,
                username: this.auth.getUsername(),
                message: message
            });
            input.value = '';
        }
    }

    addChatMessage(data) {
        const messages = document.getElementById('chatMessages');
        const messageEl = document.createElement('div');
        messageEl.className = 'chat-message';
        messageEl.innerHTML = `
            <span class="chat-user">${data.username}:</span>
            <span class="chat-text">${data.message}</span>
            <span class="chat-time">${new Date(data.timestamp).toLocaleTimeString()}</span>
        `;
        messages.appendChild(messageEl);
        messages.scrollTop = messages.scrollHeight;
    }

    handleLobbyUpdate(data) {
        // Handle real-time lobby updates
        console.log('Lobby update:', data);
        this.loadLobbies();
    }

    // 🎨 UI Management
    showSection(sectionName) {
        // Hide all sections
        document.querySelectorAll('.section').forEach(section => {
            section.classList.remove('active');
        });

        // Remove active class from nav buttons
        document.querySelectorAll('.nav-btn').forEach(btn => {
            btn.classList.remove('active');
        });

        // Show selected section
        document.getElementById(sectionName + 'Section').classList.add('active');
        document.getElementById(sectionName + 'Btn').classList.add('active');

        this.currentSection = sectionName;
    }
    showLoading(message = 'Loading...') {
        let loader = document.getElementById('loadingScreen');
        if (!loader) {
            loader = document.createElement('div');
            loader.id = 'loadingScreen';
            loader.innerHTML = `
                <div class="loading-overlay">
                    <div class="loading-content">
                        <div class="loading-spinner"></div>
                        <div class="loading-text">${message}</div>
                    </div>
                </div>
            `;
            document.body.appendChild(loader);
        } else {
            loader.querySelector('.loading-text').textContent = message;
        }
        loader.style.display = 'flex';
    }

    hideLoading() {
        const loader = document.getElementById('loadingScreen');
        if (loader) {
            loader.style.display = 'none';
        }
    }

    setupEventListeners() {
        // Lobby modal events
        document.getElementById('lobbyPrivate').addEventListener('change', (e) => {
            document.getElementById('passwordGroup').style.display = e.target.checked ? 'block' : 'none';
        });

        // Search and filter events
        document.getElementById('search').addEventListener('input', () => this.filterContent());

        // Online count updates
        setInterval(() => this.updateOnlineCount(), 30000); // Update every 30 seconds
    }

    filterContent() {
        const searchTerm = document.getElementById('search').value.toLowerCase();

        // Filter games
        document.querySelectorAll('.game-card').forEach(card => {
            const gameName = card.dataset.game.toLowerCase();
            const category = card.dataset.category.toLowerCase();
            const matches = gameName.includes(searchTerm) || category.includes(searchTerm);
            card.style.display = matches ? 'block' : 'none';
        });

        // Filter store items
        document.querySelectorAll('.store-item').forEach(item => {
            const title = item.querySelector('h4').textContent.toLowerCase();
            const description = item.querySelector('p').textContent.toLowerCase();
            const matches = title.includes(searchTerm) || description.includes(searchTerm);
            item.style.display = matches ? 'block' : 'none';
        });
    }

    setFilter(filterType) {
        this.currentFilter = filterType;

        // Update filter button states
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        document.querySelector(`[data-filter="${filterType}"]`).classList.add('active');

        // Apply filter logic based on current section
        if (this.currentSection === 'dashboard') {
            this.filterGames(filterType);
        } else if (this.currentSection === 'store') {
            this.filterStore(filterType);
        }
    }

    filterGames(filter) {
        const cards = document.querySelectorAll('.game-card');
        cards.forEach(card => {
            const category = card.dataset.category;
            card.style.display = (filter === 'all' || category.toLowerCase() === filter) ? 'block' : 'none';
        });
    }

    filterStore(category) {
        const items = document.querySelectorAll('.store-item');
        items.forEach(item => {
            const itemCategory = item.dataset.category;
            item.style.display = (category === 'all' || itemCategory === category) ? 'block' : 'none';
        });
    }

    filterLobbies() {
        // Implement lobby filtering logic
        this.loadLobbies();
    }

    updateOnlineCount() {
        // This would typically get data from the server
        const count = Math.floor(Math.random() * 1000) + 100; // Mock data
        const onlineEl = document.getElementById('onlineCount');
        if (onlineEl) {
            onlineEl.textContent = `🔴 ${count} online`;
        }
    }

    showToast(message, type = 'info') {
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerHTML = `
            <span class="toast-message">${message}</span>
            <button class="toast-close" onclick="this.parentElement.remove()">✖</button>
        `;

        document.getElementById('toastContainer').appendChild(toast);

        setTimeout(() => {
            if (toast.parentElement) {
                toast.remove();
            }
        }, 5000);
    }

    closePopup() {
        document.getElementById('gamePopup').classList.add('hidden');
        document.getElementById('gameFrame').src = '';
    }

    toggleFullscreen() {
        const iframe = document.getElementById('gameFrame');
        if (iframe.requestFullscreen) {
            iframe.requestFullscreen();
        }
    }

    upgradePlan() {
        this.showSection('store');
        this.showToast('Check out our premium plans!', 'info');
    }

    logout() {
        if (this.socket) {
            this.socket.disconnect();
        }
        this.auth.logout();
    }

    closeModal(modalId) {
        document.getElementById(modalId).classList.add('hidden');
    }

    // Utility functions
    clearRecent() {
        this.userData.recent = [];
        this.saveUserData();
        this.loadDashboard();
        this.showToast('Recent games cleared', 'info');
    }

    clearFavorites() {
        this.userData.favorites = [];
        this.saveUserData();
        this.loadDashboard();
        this.showToast('Favorites cleared', 'info');
    }

    refreshStats() {
        this.loadDashboard();
        this.showToast('Stats refreshed', 'info');
    }

    clearSearch() {
        document.getElementById('search').value = '';
        this.filterContent();
    }

    loadAnnouncements() {
        // This could load from server
        const announcements = [
            "🔥 AAA Dark Theme Active",
            "⚡ WebSocket Multiplayer Connected",
            "☁ JWT Authentication Enabled",
            "🛒 Premium Store Live",
            "👥 Real-time Lobby Updates"
        ];

        const notesEl = document.getElementById('notes');
        if (notesEl) {
            notesEl.innerHTML = announcements.map(note => `<li>${note}</li>`).join('');
        }
    }
}

// 🔐 Authentication Manager Class
class AuthManager {
    constructor() {
        this.baseURL = window.location.origin;
        this.refreshPromise = null;
    }

    async makeRequest(url, options = {}) {
        const response = await fetch(url, {
            headers: { 'Content-Type': 'application/json', ...options.headers },
            ...options
        });
        return response;
    }

    async login(username, password) {
        try {
            const response = await this.makeRequest(`${this.baseURL}/login`, {
                method: 'POST',
                body: JSON.stringify({ username, password })
            });

            const data = await response.json();

            if (data.success) {
                localStorage.setItem('access_token', data.access_token);
                localStorage.setItem('refresh_token', data.refresh_token);
                localStorage.setItem('username', data.username);
                localStorage.setItem('role', data.role);
                return { success: true, user: data };
            } else {
                return { success: false, message: data.message };
            }
        } catch (error) {
            console.error('Login error:', error);
            return { success: false, message: 'Network error' };
        }
    }

    async refreshAccessToken() {
        if (this.refreshPromise) {
            return this.refreshPromise;
        }

        this.refreshPromise = this._doRefresh();
        const result = await this.refreshPromise;
        this.refreshPromise = null;
        return result;
    }

    async _doRefresh() {
        const refreshToken = localStorage.getItem('refresh_token');
        if (!refreshToken) {
            throw new Error('No refresh token');
        }

        try {
            const response = await this.makeRequest(`${this.baseURL}/refresh`, {
                method: 'POST',
                body: JSON.stringify({ refresh_token: refreshToken })
            });

            const data = await response.json();

            if (data.success) {
                localStorage.setItem('access_token', data.access_token);
                return data.access_token;
            } else {
                this.logout();
                throw new Error('Refresh failed');
            }
        } catch (error) {
            this.logout();
            throw error;
        }
    }

    getAccessToken() {
        return localStorage.getItem('access_token');
    }

    getUsername() {
        return localStorage.getItem('username');
    }

    isAuthenticated() {
        return !!this.getAccessToken();
    }

    logout() {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('username');
        localStorage.removeItem('role');
        window.location.href = 'login.html';
    }
}

// 🛒 Store Manager Class
class StoreManager {
    constructor() {
        this.items = [];
    }

    async loadItems() {
        // This would load from server
        this.items = [
            { id: 1, name: 'Premium Pass', price: 499, category: 'subscription' },
            { id: 2, name: 'Ultra Pack', price: 799, category: 'subscription' }
        ];
    }
}

// 👥 Lobby Manager Class
class LobbyManager {
    constructor() {
        this.currentLobby = null;
    }

    async createLobby(options) {
        // Implementation for creating lobbies
    }

    async joinLobby(roomCode) {
        // Implementation for joining lobbies
    }
}

// 🔄 Update Manager Class
class UpdateManager {
    constructor() {
        this.updateModal = null;
        this.updateAvailable = false;
    }

    async checkForUpdates() {
        try {
            const response = await fetch(`${window.location.origin}/version/check`);
            const data = await response.json();

            if (data.update_available) {
                this.updateAvailable = true;
                this.showUpdateNotification(data);
            }
        } catch (error) {
            console.error('Failed to check for updates:', error);
        }
    }

    showUpdateNotification(updateData) {
        const notification = document.createElement('div');
        notification.className = 'update-notification';
        notification.innerHTML = `
            <div class="update-content">
                <div class="update-icon">⬆️</div>
                <div class="update-info">
                    <h4>Update Available!</h4>
                    <p>Version ${updateData.latest_version} is now available</p>
                    ${updateData.changelog ? `<p class="changelog">${updateData.changelog}</p>` : ''}
                </div>
                <div class="update-actions">
                    <button onclick="launcher.updateChecker.installUpdate()" class="update-btn">Install Now</button>
                    <button onclick="launcher.updateChecker.dismissUpdate()" class="dismiss-btn">Later</button>
                </div>
            </div>
        `;

        document.body.appendChild(notification);

        // Auto-hide after 30 seconds
        setTimeout(() => {
            if (notification.parentElement) {
                notification.remove();
            }
        }, 30000);
    }

    async installUpdate() {
        try {
            this.showLoading('Downloading update...');

            // Download the update
            const response = await fetch(`${window.location.origin}/GameLauncherPro_Update.exe`);
            const blob = await response.blob();

            // Create download link
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'GameLauncherPro_Update.exe';
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);

            this.hideLoading();
            this.showToast('Update downloaded! Please run the installer.', 'success');

            // Hide notification
            document.querySelector('.update-notification')?.remove();

        } catch (error) {
            console.error('Update installation failed:', error);
            this.hideLoading();
            this.showToast('Failed to download update', 'error');
        }
    }

    dismissUpdate() {
        document.querySelector('.update-notification')?.remove();
    }
}

// Initialize the launcher on non-free pages
if (!document.body.classList.contains('free-games-page')) {
    const launcher = new GameLauncher();
}