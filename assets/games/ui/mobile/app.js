// Mobile MQTT + Game Launcher
const MQTT_BROKER = "ws://127.0.0.1:9001"; // Server WebSocket broker
let client = null;

// Connect to MQTT broker
function connectMQTT(userId) {
    client = new Paho.MQTT.Client(MQTT_BROKER, "mobile_" + userId);

    client.onConnectionLost = (responseObject) => {
        console.log("MQTT disconnected", responseObject.errorMessage);
        setTimeout(() => connectMQTT(userId), 3000);
    };

    client.onMessageArrived = (message) => {
        console.log("Message arrived:", message.payloadString);
        // Launch game if server sends game path
        if (message.payloadString.startsWith("GAME:")) {
            let gamePath = message.payloadString.replace("GAME:", "");
            openGame(gamePath);
        }
    };

    client.connect({onSuccess: () => {
        console.log("MQTT connected");
        client.subscribe("launcher/" + userId);
    }});
}

// Open game in iframe or external link
function openGame(url){
    if(url.startsWith("http")){
        window.open(url, "_blank");
    } else {
        alert("Native APK launcher not implemented yet.");
    }
}

// Initialize
window.onload = () => {
    let userId = localStorage.getItem("userId") || "guest";
    connectMQTT(userId);
};