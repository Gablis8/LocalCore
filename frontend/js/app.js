// ==========================================================================
// YEREL AI - JS APP LOGIC (REFACTORED VOICE PIPELINE WITH STATELESS VAD)
// ==========================================================================

const API_BASE = "http://127.0.0.1:18888";
const WS_BASE = "ws://127.0.0.1:18888/ws";

let socket = null;
let currentScreen = "installer-screen";
let hardwareInfo = null;
let installedModels = [];
let llavaInstalled = false;
let selectedModelTag = "";
let currentConversationId = null;
let conversations = {}; // { id: { title: "", messages: [...] } }
let activeAudio = null;

// Voice Chat & Streaming TTS state
let isVoiceChatActive = false;
let isLlmStreaming = false;
let audioQueue = [];
let isPlayingQueue = false;

// DOM Elements
const installerScreen = document.getElementById("installer-screen");
const chatScreen = document.getElementById("chat-screen");
const detectionLoader = document.getElementById("detection-loader");
const setupPanel = document.getElementById("setup-panel");
const modelsGrid = document.getElementById("models-grid");
const btnStartInstall = document.getElementById("btn-start-install");
const installProgressPanel = document.getElementById("installing-progress-panel");
const progressTitle = document.getElementById("progress-title");
const progressStatusText = document.getElementById("progress-status-text");
const mainProgressBar = document.getElementById("main-progress-bar");
const progressPercent = document.getElementById("progress-percent");

const sidebar = document.getElementById("sidebar");
const btnToggleSidebar = document.getElementById("btn-toggle-sidebar");
const btnCloseSidebar = document.getElementById("btn-close-sidebar");
const btnNewChat = document.getElementById("btn-new-chat");
const conversationsList = document.getElementById("conversations-list");
const chatModelSelect = document.getElementById("chat-model-select");
const chatMessagesContainer = document.getElementById("chat-messages-container");
const chatWelcome = document.getElementById("chat-welcome");
const chatTitle = document.getElementById("chat-title");
const activeModelName = document.getElementById("active-model-name");

const chatTextarea = document.getElementById("chat-textarea");
const btnSend = document.getElementById("btn-send");
const btnMic = document.getElementById("btn-mic");
const btnAttach = document.getElementById("btn-attach");
const fileInput = document.getElementById("file-input");
const imagePreviewPanel = document.getElementById("image-preview-panel");
const attachedImageView = document.getElementById("attached-image-view");
const btnRemoveImage = document.getElementById("btn-remove-image");
const micDeviceSelect = document.getElementById("mic-device-select");

const voiceOverlay = document.getElementById("voice-overlay");
const voiceStatusTitle = document.getElementById("voice-status-title");
const voiceTransPreview = document.getElementById("voice-transcription-preview");
const btnStopVoiceOverlay = document.getElementById("btn-stop-voice-overlay");

let attachedImageBase64 = null;
let currentLoaderMsg = null;

// ==========================================================================
// INITIALIZATION
// ==========================================================================
document.addEventListener("DOMContentLoaded", () => {
    loadConversationsFromStorage();
    checkSystemStatus();
    initEventListeners();
    connectWebSocket();
});

// Connect to backend via WebSocket
function connectWebSocket() {
    socket = new WebSocket(WS_BASE);

    socket.onopen = () => {
        console.log("WebSocket connected.");
        document.getElementById("ollama-status-text").textContent = "Ollama: Bağlı";
        document.getElementById("ollama-status-text").previousElementSibling.className = "status-dot online";
    };

    socket.onmessage = (e) => {
        const event = JSON.parse(e.data);
        handleWebSocketEvent(event);
    };

    socket.onclose = () => {
        console.log("WebSocket disconnected. Retrying...");
        document.getElementById("ollama-status-text").textContent = "Ollama: Bağlantı Koptu";
        document.getElementById("ollama-status-text").previousElementSibling.className = "status-dot offline";
        setTimeout(connectWebSocket, 3000);
    };
}

// Check system specs and model statuses
async function checkSystemStatus() {
    try {
        const res = await fetch(`${API_BASE}/api/status`);
        const status = await res.json();
        
        hardwareInfo = status.recommendations;
        installedModels = status.installed_models;
        llavaInstalled = status.llava_installed;

        // Configure LLaVA visual analysis availability in UI
        if (!llavaInstalled) {
            btnAttach.style.opacity = "0.5";
            btnAttach.title = "Görsel analiz için LLaVA modeli yerel sisteminizde bulunamadı.";
        } else {
            btnAttach.style.opacity = "1";
            btnAttach.title = "Görsel Ekle (Drag-Drop da yapılabilir)";
        }

        // Auto transition to chat screen if Ollama has ready-to-use models
        if (status.ollama_running && installedModels.length > 0) {
            setupChatScreen();
            showScreen("chat-screen");
        } else {
            // Render Installer Screen
            renderInstallerOptions(status);
            detectionLoader.classList.add("hidden");
            setupPanel.classList.remove("hidden");
            showScreen("installer-screen");
        }
    } catch (err) {
        console.error("Status check failed", err);
        setTimeout(checkSystemStatus, 2500);
    }
}

function showScreen(screenId) {
    if (screenId === "installer-screen") {
        installerScreen.classList.add("active");
        chatScreen.classList.remove("active");
    } else {
        chatScreen.classList.add("active");
        installerScreen.classList.remove("active");
    }
    currentScreen = screenId;
}

// ==========================================================================
// SMART INSTALLER UI RENDERING & LOGIC
// ==========================================================================
function renderInstallerOptions(status) {
    const ram = status.recommendations.total_ram;
    const level = status.recommendations.level.toUpperCase();
    
    document.getElementById("detected-ram").textContent = `${ram} GB`;
    const levelBadge = document.getElementById("hardware-level");
    levelBadge.textContent = level === "LOW" ? "Düşük (Hafif)" : level === "MEDIUM" ? "Orta Dengeli" : "Yüksek Performans";
    levelBadge.className = level === "LOW" ? "neon-text-blue" : level === "MEDIUM" ? "neon-text-purple" : "neon-text-purple";

    const recs = status.recommendations.recommendations;
    modelsGrid.innerHTML = "";

    recs.forEach((model, index) => {
        const card = document.createElement("div");
        card.className = `model-option-card glass ${index === 0 ? 'selected' : ''}`;
        card.setAttribute("data-tag", model.tag);

        card.innerHTML = `
            <div class="radio-dot"></div>
            <div class="model-info">
                <div class="name-row">
                    <span class="name">${model.name}</span>
                    <span class="badge size">${model.size}</span>
                </div>
                <span class="desc">${model.desc}</span>
            </div>
        `;

        card.addEventListener("click", () => {
            document.querySelectorAll(".model-option-card").forEach(c => c.classList.remove("selected"));
            card.classList.add("selected");
            selectedModelTag = model.tag;
        });

        if (index === 0) {
            selectedModelTag = model.tag;
        }

        modelsGrid.appendChild(card);
    });
}

async function startInstallation() {
    setupPanel.classList.add("hidden");
    installProgressPanel.classList.remove("hidden");
    
    progressTitle.textContent = "Kurulum Başlatılıyor...";
    updateProgressBar(0, "Bağlantı kuruluyor...");

    try {
        const statusRes = await fetch(`${API_BASE}/api/status`);
        const status = await statusRes.json();
        
        if (!status.ollama_running) {
            progressTitle.textContent = "Ollama Kuruluyor...";
            await fetch(`${API_BASE}/api/install-ollama`, { method: "POST" });
        } else {
            startPullingModel();
        }
    } catch (err) {
        showInstallerError("Başlatma hatası oluştu: " + err.message);
    }
}

async function startPullingModel() {
    progressTitle.textContent = `Model İndiriliyor: ${selectedModelTag}`;
    updateProgressBar(0, "İndirme sırasına alınıyor...");
    
    try {
        await fetch(`${API_BASE}/api/pull-model?model_tag=${encodeURIComponent(selectedModelTag)}`, { method: "POST" });
        
        if (document.getElementById("install-llava").checked) {
            setTimeout(async () => {
                await fetch(`${API_BASE}/api/pull-model?model_tag=llava:7b`, { method: "POST" });
            }, 1000);
        }

        if (document.getElementById("install-tts").checked) {
            setTimeout(async () => {
                await fetch(`${API_BASE}/api/download-premium-voice`, { method: "POST" });
            }, 2000);
        }
    } catch (err) {
        showInstallerError("Model indirme başlatılamadı: " + err.message);
    }
}

function updateProgressBar(percent, statusMsg) {
    mainProgressBar.style.width = `${percent}%`;
    progressPercent.textContent = `${percent}%`;
    progressStatusText.textContent = statusMsg;
}

function showInstallerError(msg) {
    progressTitle.textContent = "Kurulum Hatası";
    progressStatusText.textContent = msg;
    progressStatusText.style.color = "var(--accent-danger)";
    mainProgressBar.style.backgroundColor = "var(--accent-danger)";
}

// ==========================================================================
// CHAT SCREEN LOGIC & MANAGEMENT
// ==========================================================================
async function setupChatScreen() {
    chatModelSelect.innerHTML = "";
    
    installedModels.forEach(model => {
        const option = document.createElement("option");
        option.value = model;
        option.textContent = model;
        chatModelSelect.appendChild(option);
    });

    if (installedModels.length > 0) {
        activeModelName.textContent = chatModelSelect.value;
    }

    renderConversationsList();
    if (Object.keys(conversations).length === 0) {
        createNewConversation();
    } else {
        const lastId = Object.keys(conversations)[0];
        loadConversation(lastId);
    }

    // Load available hardware microphones
    await loadMicrophones();
}

async function loadMicrophones() {
    try {
        const res = await fetch(`${API_BASE}/api/microphones`);
        const devices = await res.json();
        
        micDeviceSelect.innerHTML = "";
        
        if (devices.length === 0) {
            const opt = document.createElement("option");
            opt.value = "-1";
            opt.textContent = "Mikrofon Bulunamadı";
            micDeviceSelect.appendChild(opt);
            return;
        }

        devices.forEach(dev => {
            const opt = document.createElement("option");
            opt.value = dev.id;
            opt.textContent = dev.name.length > 25 ? dev.name.substring(0, 25) + "..." : dev.name;
            micDeviceSelect.appendChild(opt);
        });
    } catch (err) {
        console.error("Microphones list failed", err);
    }
}

function initEventListeners() {
    // Sidebar Actions
    btnToggleSidebar.addEventListener("click", () => {
        sidebar.classList.remove("closed");
        btnToggleSidebar.classList.add("hidden");
    });

    btnCloseSidebar.addEventListener("click", () => {
        sidebar.classList.add("closed");
        btnToggleSidebar.classList.remove("hidden");
    });

    btnNewChat.addEventListener("click", createNewConversation);

    // Chat Inputs
    chatTextarea.addEventListener("input", () => {
        chatTextarea.style.height = 'auto';
        chatTextarea.style.height = `${chatTextarea.scrollHeight}px`;
    });

    chatTextarea.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    btnSend.addEventListener("click", sendMessage);

    // Attachment
    btnAttach.addEventListener("click", () => {
        if (!llavaInstalled) {
            alert("Görsel analiz özelliği için yerel sisteminizde LLaVA modeli kurulu olmalıdır.");
            return;
        }
        fileInput.click();
    });
    
    fileInput.addEventListener("change", (e) => {
        const file = e.target.files[0];
        if (file) handleImageFile(file);
    });

    btnRemoveImage.addEventListener("click", removeAttachedImage);

    // Drag and drop images to Chat Area
    window.addEventListener("dragover", (e) => e.preventDefault());
    window.addEventListener("drop", (e) => {
        e.preventDefault();
        const file = e.dataTransfer.files[0];
        if (file && file.type.startsWith("image/")) {
            if (!llavaInstalled) {
                alert("Görsel analiz özelliği için yerel sisteminizde LLaVA modeli kurulu olmalıdır.");
                return;
            }
            handleImageFile(file);
        }
    });

    // Paste image from Clipboard
    window.addEventListener("paste", (e) => {
        const items = e.clipboardData.items;
        for (let i = 0; i < items.length; i++) {
            if (items[i].type.indexOf("image") !== -1) {
                if (!llavaInstalled) {
                    alert("Görsel analiz özelliği için yerel sisteminizde LLaVA modeli kurulu olmalıdır.");
                    return;
                }
                const blob = items[i].getAsFile();
                handleImageFile(blob);
            }
        }
    });

    // Smart Installer
    btnStartInstall.addEventListener("click", startInstallation);

    // Voice mode triggers
    btnMic.addEventListener("click", toggleVoiceChat);
    btnStopVoiceOverlay.addEventListener("click", toggleVoiceChat);

    chatModelSelect.addEventListener("change", () => {
        activeModelName.textContent = chatModelSelect.value;
    });
}

function handleImageFile(file) {
    const reader = new FileReader();
    reader.onload = (event) => {
        attachedImageBase64 = event.target.result;
        attachedImageView.src = attachedImageBase64;
        imagePreviewPanel.classList.remove("hidden");
        
        // Auto select LLaVA in model selector
        const llavaOption = Array.from(chatModelSelect.options).find(opt => opt.value.includes("llava"));
        if (llavaOption) {
            chatModelSelect.value = llavaOption.value;
            activeModelName.textContent = llavaOption.value;
        }
    };
    reader.readAsDataURL(file);
}

function removeAttachedImage() {
    attachedImageBase64 = null;
    attachedImageView.src = "";
    imagePreviewPanel.classList.add("hidden");
    fileInput.value = "";
}

// Conversation Storage & Management
function loadConversationsFromStorage() {
    const stored = localStorage.getItem("conversations");
    if (stored) {
        conversations = JSON.parse(stored);
    }
}

function saveConversationsToStorage() {
    localStorage.setItem("conversations", JSON.stringify(conversations));
}

function createNewConversation() {
    const id = "conv_" + Date.now();
    conversations[id] = {
        title: "Yeni Sohbet",
        messages: []
    };
    saveConversationsToStorage();
    renderConversationsList();
    loadConversation(id);
}

function loadConversation(id) {
    currentConversationId = id;
    const conv = conversations[id];
    chatTitle.textContent = conv.title;

    document.querySelectorAll(".chat-history-item").forEach(item => {
        item.classList.remove("active");
        if (item.getAttribute("data-id") === id) {
            item.classList.add("active");
        }
    });

    chatMessagesContainer.innerHTML = "";
    removeAttachedImage();

    if (conv.messages.length === 0) {
        chatWelcome.classList.remove("hidden");
    } else {
        chatWelcome.classList.add("hidden");
        conv.messages.forEach(msg => {
            appendMessageUI(msg.role, msg.content, msg.image);
        });
        scrollToBottom();
    }
}

function deleteConversation(id, e) {
    e.stopPropagation();
    delete conversations[id];
    saveConversationsToStorage();
    renderConversationsList();

    if (currentConversationId === id) {
        const keys = Object.keys(conversations);
        if (keys.length > 0) {
            loadConversation(keys[0]);
        } else {
            createNewConversation();
        }
    }
}

function renameConversation(id, e) {
    e.stopPropagation();
    const newName = prompt("Sohbet için yeni bir isim girin:", conversations[id].title);
    if (newName && newName.trim()) {
        conversations[id].title = newName.trim();
        saveConversationsToStorage();
        renderConversationsList();
        if (currentConversationId === id) {
            chatTitle.textContent = newName.trim();
        }
    }
}

function renderConversationsList() {
    conversationsList.innerHTML = "";
    const sortedIds = Object.keys(conversations).sort((a, b) => b.split("_")[1] - a.split("_")[1]);

    sortedIds.forEach(id => {
        const item = document.createElement("div");
        item.className = `chat-history-item ${id === currentConversationId ? 'active' : ''}`;
        item.setAttribute("data-id", id);
        
        item.innerHTML = `
            <i class="fa-regular fa-message chat-icon"></i>
            <span class="chat-title-text">${conversations[id].title}</span>
            <div class="chat-item-actions">
                <button class="chat-item-btn edit-btn" title="Yeniden Adlandır"><i class="fa-solid fa-pen"></i></button>
                <button class="chat-item-btn delete-btn" title="Sil"><i class="fa-solid fa-trash-can"></i></button>
            </div>
        `;

        item.addEventListener("click", () => loadConversation(id));
        item.querySelector(".edit-btn").addEventListener("click", (e) => renameConversation(id, e));
        item.querySelector(".delete-btn").addEventListener("click", (e) => deleteConversation(id, e));

        conversationsList.appendChild(item);
    });
}

// Message DOM builder (Fixes raw HTML tags rendering issues)
function appendMessageUI(role, text, imageUrl = null, isLoader = false) {
    chatWelcome.classList.add("hidden");
    const msgElement = document.createElement("div");
    msgElement.className = `message ${role}`;
    
    if (isLoader) {
        msgElement.classList.add("loader-message");
    }

    let contentHtml = "";
    if (imageUrl) {
        contentHtml += `<img class="chat-image" src="${imageUrl}" alt="Gönderilen Görsel">`;
    }
    
    let formattedContent = "";
    if (isLoader) {
        formattedContent = `
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        `;
    } else {
        formattedContent = text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/\n/g, "<br>")
            .replace(/`([^`]+)`/g, "<code>$1</code>")
            .replace(/```([^`]+)```/g, "<pre><code>$1</code></pre>");
    }

    contentHtml += `<div class="message-bubble">${formattedContent}</div>`;
    
    const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    contentHtml += `
        <div class="message-meta">
            <span>${role === 'user' ? 'Siz' : 'Asistan'}</span> • <span>${time}</span>
        </div>
    `;

    msgElement.innerHTML = contentHtml;
    chatMessagesContainer.appendChild(msgElement);
    scrollToBottom();
    return msgElement;
}

function scrollToBottom() {
    chatMessagesContainer.scrollTop = chatMessagesContainer.scrollHeight;
}

// Compile history of conversations
function getConversationHistory() {
    const rawList = conversations[currentConversationId]?.messages || [];
    return rawList.slice(-20).map(msg => ({
        role: msg.role,
        content: msg.content
    }));
}

// ==========================================================================
// SEND MESSAGE & STREAMING RESPONSE LOGIC
// ==========================================================================
async function sendMessage() {
    const text = chatTextarea.value.trim();
    const image = attachedImageBase64;
    
    if (!text && !image) return;

    chatTextarea.value = "";
    chatTextarea.style.height = "auto";
    
    stopAudioPlayback();

    appendMessageUI("user", text, image);
    conversations[currentConversationId].messages.push({
        role: "user",
        content: text,
        image: image
    });
    saveConversationsToStorage();
    removeAttachedImage();

    if (conversations[currentConversationId].title === "Yeni Sohbet") {
        conversations[currentConversationId].title = text.substring(0, 24) + (text.length > 24 ? "..." : "");
        saveConversationsToStorage();
        renderConversationsList();
    }

    const loaderMsg = appendMessageUI("assistant", "", null, true);

    const history = getConversationHistory();
    isLlmStreaming = true;

    if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({
            type: "chat_stream",
            model: chatModelSelect.value,
            messages: history,
            image_base64: image
        }));

        let fullAIResponse = "";
        
        const tempListener = (e) => {
            const event = JSON.parse(e.data);
            if (event.type === "chat_token") {
                if (loaderMsg && loaderMsg.parentNode) {
                    loaderMsg.remove();
                }
                
                fullAIResponse += event.token;
                
                let activeBubble = chatMessagesContainer.querySelector(".message.assistant:last-child:not(.loader-message)");
                if (!activeBubble) {
                    activeBubble = appendMessageUI("assistant", "");
                }
                
                let formattedText = fullAIResponse
                    .replace(/&/g, "&amp;")
                    .replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;")
                    .replace(/\n/g, "<br>")
                    .replace(/`([^`]+)`/g, "<code>$1</code>")
                    .replace(/```([^`]+)```/g, "<pre><code>$1</code></pre>");
                
                activeBubble.querySelector(".message-bubble").innerHTML = formattedText;
                scrollToBottom();
                
                if (event.done) {
                    isLlmStreaming = false;
                    conversations[currentConversationId].messages.push({
                        role: "assistant",
                        content: fullAIResponse
                    });
                    saveConversationsToStorage();
                    socket.removeEventListener("message", tempListener);
                }
            }
        };

        socket.addEventListener("message", tempListener);
    } else {
        isLlmStreaming = false;
        if (loaderMsg) loaderMsg.remove();
        appendMessageUI("assistant", "Hata: Sunucu bağlantısı kesildi.");
    }
}

// ==========================================================================
// ASYNCHRONOUS BACKEND AUDIO RECORDING PIPELINE
// ==========================================================================
function toggleVoiceChat() {
    if (isVoiceChatActive) {
        isVoiceChatActive = false;
        stopAudioPlayback();
        
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "stop_recording" }));
        }

        voiceOverlay.classList.add("hidden");
        btnMic.querySelector("i").className = "fa-solid fa-microphone";
        btnMic.classList.remove("neon-text-purple");
        
    } else {
        const deviceId = parseInt(micDeviceSelect.value);
        if (deviceId === -1) {
            alert("Sistemde aktif kayıt cihazı bulunamadı.");
            return;
        }

        isVoiceChatActive = true;
        stopAudioPlayback();
        voiceOverlay.classList.remove("hidden");
        btnMic.querySelector("i").className = "fa-solid fa-phone-slash";
        btnMic.classList.add("neon-text-purple");

        // Start backend recording session
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({
                type: "start_recording",
                device_id: deviceId
            }));
        }
    }
}

// Queue based playback system for streaming sentence-by-sentence TTS
function playNextInQueue() {
    if (audioQueue.length === 0) {
        isPlayingQueue = false;
        
        // Continuous Listening Loop:
        // Automatically restart recording ONLY when AI is fully done writing AND speaking
        if (isVoiceChatActive && !isLlmStreaming && !activeAudio) {
            const deviceId = parseInt(micDeviceSelect.value);
            socket.send(JSON.stringify({
                type: "start_recording",
                device_id: deviceId
            }));
        }
        return;
    }
    
    isPlayingQueue = true;
    const base64Data = audioQueue.shift();
    const audioUrl = "data:audio/wav;base64," + base64Data;
    activeAudio = new Audio(audioUrl);
    
    activeAudio.onended = () => {
        activeAudio = null;
        playNextInQueue();
    };

    activeAudio.play().catch(err => {
        console.error("Queue audio playback failure", err);
        activeAudio = null;
        playNextInQueue();
    });
}

function queueAudio(base64Data) {
    audioQueue.push(base64Data);
    if (!isPlayingQueue) {
        playNextInQueue();
    }
}

function stopAudioPlayback() {
    if (activeAudio) {
        activeAudio.pause();
        activeAudio = null;
    }
    audioQueue = [];
    isPlayingQueue = false;
}

// ==========================================================================
// SYSTEM PROGRESS & RESPONSE EVENT HANDLING
// ==========================================================================
function handleWebSocketEvent(event) {
    // 1. Smart Installer Events
    if (event.type === "ollama_install_progress") {
        const data = event.data;
        if (data.status === "downloading") {
            updateProgressBar(data.progress, data.message);
        } else if (data.status === "installing" || data.status === "starting") {
            updateProgressBar(50, data.message);
        } else if (data.status === "success") {
            updateProgressBar(100, "Ollama başarıyla kuruldu. Model indiriliyor...");
            startPullingModel();
        } else if (data.status === "error") {
            showInstallerError(data.message);
        }
    }

    if (event.type === "model_pull_progress") {
        const data = event.data;
        if (data.status === "pulling") {
            updateProgressBar(data.percent, data.message);
        } else if (data.status === "success") {
            updateProgressBar(100, "Model indirilmesi tamamlandı!");
            setTimeout(checkSystemStatus, 1500);
        } else if (data.status === "error") {
            showInstallerError(data.message);
        }
    }

    // 2. Recording Status Updates
    if (event.type === "recording_started") {
        voiceStatusTitle.textContent = "Sizi Dinliyorum...";
        voiceTransPreview.textContent = "Konuşmaya başlayın. Konuşmanız bittiğinde (1.2 sn sessizlik algılandığında) yanıt otomatik oluşturulacaktır...";
    }

    if (event.type === "recording_failed") {
        voiceStatusTitle.textContent = "Kayıt Başarısız";
        voiceTransPreview.textContent = event.message;
        
        // Loop back to start recording
        if (isVoiceChatActive) {
            setTimeout(() => {
                if (isVoiceChatActive) {
                    socket.send(JSON.stringify({
                        type: "start_recording",
                        device_id: parseInt(micDeviceSelect.value)
                    }));
                }
            }, 1000);
        }
    }

    // 3. Audio Transcribed Successfully (Stateless Auto-Cutoff or Manual Stop)
    if (event.type === "transcription_complete") {
        const text = event.text;
        
        // Append user prompt to UI and local storage
        appendMessageUI("user", text);
        conversations[currentConversationId].messages.push({
            role: "user",
            content: text
        });
        saveConversationsToStorage();

        if (conversations[currentConversationId].title === "Yeni Sohbet") {
            conversations[currentConversationId].title = text.substring(0, 24) + (text.length > 24 ? "..." : "");
            saveConversationsToStorage();
            renderConversationsList();
        }

        voiceStatusTitle.textContent = "Yapay Zeka Düşünüyor...";
        voiceTransPreview.textContent = `Deşifre edilen: "${text}"`;

        // Reset queue and prepare to stream
        stopAudioPlayback();
        isLlmStreaming = true;

        currentLoaderMsg = appendMessageUI("assistant", "", null, true);

        // Retrieve current history mapping (including the user transcription prompt we just added)
        const history = getConversationHistory();
        
        // Send unified chat stream event with complete history to run Ollama and stream TTS
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({
                type: "chat_stream",
                model: chatModelSelect.value,
                messages: history,
                synthesize_voice: true
            }));
        }
    }

    // 4. Token responses from audio prompt
    if (event.type === "chat_token") {
        if (currentLoaderMsg && currentLoaderMsg.parentNode) {
            currentLoaderMsg.remove();
            currentLoaderMsg = null;
        }

        let activeBubble = chatMessagesContainer.querySelector(".message.assistant:last-child:not(.loader-message)");
        if (!activeBubble) {
            activeBubble = appendMessageUI("assistant", "");
        }
        
        let currentText = activeBubble.querySelector(".message-bubble").textContent;
        // Verify token append in voice chat mode
        if (isVoiceChatActive && isLlmStreaming) {
            let nextText = currentText + event.token;
            activeBubble.querySelector(".message-bubble").innerHTML = nextText.replace(/\n/g, "<br>");
            scrollToBottom();
            
            if (event.done) {
                isLlmStreaming = false;
                conversations[currentConversationId].messages.push({
                    role: "assistant",
                    content: nextText
                });
                saveConversationsToStorage();
                
                // If there were no audio outputs synthesized, trigger continuous recording loop
                if (audioQueue.length === 0 && !isPlayingQueue) {
                    const deviceId = parseInt(micDeviceSelect.value);
                    socket.send(JSON.stringify({
                        type: "start_recording",
                        device_id: deviceId
                    }));
                }
            }
        }
    }

    // 5. Speech Synthesis status and Playback
    if (event.type === "tts_status" && event.status === "synthesizing") {
        voiceStatusTitle.textContent = "Yapay Zeka Konuşuyor...";
        voiceTransPreview.textContent = "Cevap yerel TTS motoruyla seslendiriliyor...";
    }

    if (event.type === "tts_audio") {
        queueAudio(event.audio_base64);
    }

    if (event.type === "tts_fallback_played") {
        // Fallback TTS finished
        if (isVoiceChatActive && !isLlmStreaming && audioQueue.length === 0) {
            const deviceId = parseInt(micDeviceSelect.value);
            socket.send(JSON.stringify({
                type: "start_recording",
                device_id: deviceId
            }));
        }
    }
}
