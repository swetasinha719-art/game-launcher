let role = localStorage.getItem("role") || "free";
let gamesCache = [];

function fetchGames() {
    fetch(`/games?role=${role}`)
        .then(res => res.json())
        .then(data => {
            gamesCache = data;
            renderGames(data);
        });
}

function renderGames(list) {
    let html = '';
    list.forEach(g => {
        html += `
        <div class="game-card">
            <img src="${g.img}" alt="${g.name}">
            <h3>${g.name}</h3>
            <button onclick="openGame('${g.url}')">Play</button>
        </div>`;
    });
    document.getElementById("games").innerHTML = html;
}

function openGame(url) {
    document.getElementById("gamePopup").style.display = "block";
    document.getElementById("gameFrame").src = url;
}

function closeGame() {
    document.getElementById("gamePopup").style.display = "none";
    document.getElementById("gameFrame").src = "";
}

function searchGame(query) {
    query = query.toLowerCase();
    let filtered = gamesCache.filter(g => g.name.toLowerCase().includes(query));
    renderGames(filtered);
}

function logout() {
    localStorage.removeItem("role");
    window.location.href = "login.html";
}

function toggleMaintenance() {
    fetch("/maintenance", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({status: true})
    });
}