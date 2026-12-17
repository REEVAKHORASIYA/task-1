document.addEventListener("DOMContentLoaded", () => {
    // AI assistant
    const form = document.getElementById("assistant-form");
    const log = document.getElementById("chat-log");
    const input = document.getElementById("question");
    const codeText = document.getElementById("code-text");
    const voiceBtn = document.getElementById("start-voice");
    const speakBtn = document.getElementById("speak-answer");
    const assistantStatus = document.getElementById("assistant-status");
    const personaGirl = document.getElementById("persona-girl");
    const personaBoy = document.getElementById("persona-boy");
    const persona = document.getElementById("assistant-persona");
    let recognition = null;
    let selectedVoice = null;
    let currentGender = "female";

    function appendMessage(text, sender) {
        if (!log) return;
        const msg = document.createElement("div");
        msg.className = `bubble ${sender}`;
        msg.textContent = text;
        log.appendChild(msg);
        log.scrollTop = log.scrollHeight;
    }

    async function ask(q) {
        if (!q || !log) return;
        const csrf = document.querySelector("[name=csrfmiddlewaretoken]").value;
        appendMessage(q, "user");
        input.value = "";
        const body = new URLSearchParams({question: q, code_text: codeText ? codeText.value : ""});
        const res = await fetch("/assistant/ask/", {
            method: "POST",
            headers: {"X-CSRFToken": csrf, "Content-Type": "application/x-www-form-urlencoded"},
            body
        });
        const data = await res.json();
        appendMessage(data.answer, "bot");
        speakAnswer(data.answer);
    }

    function setListening(isListening) {
        if (!assistantStatus) return;
        assistantStatus.textContent = isListening ? "Listening..." : "Ready to help";
        if (!persona) return;
        persona.classList.toggle("listening", isListening);
    }

    function setSpeaking(isSpeaking) {
        if (!assistantStatus) return;
        assistantStatus.textContent = isSpeaking ? "Talking..." : "Ready to help";
        if (!persona) return;
        persona.classList.toggle("speaking", isSpeaking);
    }

    function speakAnswer(text) {
        if (!window.speechSynthesis || !text) return;
        const utterance = new SpeechSynthesisUtterance(text);
        if (selectedVoice) {
            utterance.voice = selectedVoice;
        }
        utterance.rate = 1;
        utterance.onstart = () => setSpeaking(true);
        utterance.onend = () => setSpeaking(false);
        utterance.onerror = () => setSpeaking(false);
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(utterance);
    }

    function startVoiceRecognition() {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {
            appendMessage("Speech recognition is not supported by this browser.", "bot");
            return;
        }
        if (!recognition) {
            recognition = new SpeechRecognition();
            recognition.lang = "en-US";
            recognition.interimResults = false;
            recognition.maxAlternatives = 1;
            recognition.onstart = () => setListening(true);
            recognition.onend = () => setListening(false);
            recognition.onresult = event => {
                const transcript = event.results[0][0].transcript;
                input.value = transcript;
                ask(transcript);
            };
            recognition.onerror = () => {
                appendMessage("Voice recognition error. Please try again.", "bot");
                setListening(false);
            };
        }
        recognition.start();
    }

    if (form) {
        form.addEventListener("submit", e => {
            e.preventDefault();
            ask(input.value.trim());
        });
        document.querySelectorAll(".suggestions button").forEach(btn => {
            btn.addEventListener("click", () => ask(btn.dataset.q));
        });
    }

    if (voiceBtn) {
        voiceBtn.addEventListener("click", e => {
            e.preventDefault();
            startVoiceRecognition();
        });
    }

    if (speakBtn) {
        speakBtn.addEventListener("click", e => {
            e.preventDefault();
            speakAnswer(log ? log.lastChild?.textContent : "");
        });
    }

    if (personaGirl) {
        personaGirl.addEventListener("click", e => {
            e.preventDefault();
            setPersona("girl");
        });
    }
    if (personaBoy) {
        personaBoy.addEventListener("click", e => {
            e.preventDefault();
            setPersona("boy");
        });
    }

    function setPersona(mode) {
        if (!persona) return;
        currentGender = mode === "boy" ? "male" : "female";
        if (mode === "boy") {
            persona.classList.add("persona-boy");
            persona.classList.remove("persona-girl");
            persona.textContent = "AI";
            personaGirl.classList.remove("active");
            personaBoy.classList.add("active");
        } else {
            persona.classList.add("persona-girl");
            persona.classList.remove("persona-boy");
            persona.textContent = "AI";
            personaGirl.classList.add("active");
            personaBoy.classList.remove("active");
        }
        selectVoice(currentGender);
    }

    function selectVoice(gender) {
        if (!window.speechSynthesis) return;
        const voices = window.speechSynthesis.getVoices();
        selectedVoice = voices.find(v => {
            const name = v.name.toLowerCase();
            if (gender === "female") return name.includes("female") || name.includes("woman") || name.includes("zira") || name.includes("samantha") || name.includes("alloy");
            if (gender === "male") return name.includes("male") || name.includes("man") || name.includes("david") || name.includes("mark");
            return false;
        }) || voices[0] || null;
    }

    window.speechSynthesis.onvoiceschanged = () => selectVoice(currentGender);

    setPersona("girl");
    setListening(false);
    setSpeaking(false);

    // Kanban drag/drop
    let dragged = null;
    document.querySelectorAll(".kanban-card").forEach(card => {
        card.addEventListener("dragstart", () => { dragged = card; });
    });

    function refreshKanbanColumn(col) {
        const dropzone = col.querySelector(".dropzone");
        const cards = dropzone.querySelectorAll(".kanban-card");
        const count = col.querySelector("header span");
        const empty = dropzone.querySelector(".empty-drop");
        count.textContent = cards.length;
        if (cards.length && empty) {
            empty.remove();
        } else if (!cards.length && !empty) {
            const placeholder = document.createElement("div");
            placeholder.className = "empty-drop";
            placeholder.textContent = "Drop tasks here";
            dropzone.appendChild(placeholder);
        }
    }

    document.querySelectorAll(".kanban-col").forEach(col => {
        col.addEventListener("dragover", e => e.preventDefault());
        col.addEventListener("drop", async e => {
            e.preventDefault();
            if (!dragged) return;
            const task = dragged;
            const sourceCol = task.closest(".kanban-col");
            dragged = null;
            if (sourceCol === col) return;

            const csrfInput = document.querySelector("[name=csrfmiddlewaretoken]");
            const csrf = csrfInput ? csrfInput.value : "";
            const body = new URLSearchParams({task_id: task.dataset.task, status: col.dataset.status});
            try {
                const response = await fetch("/tasks/kanban/update/", {
                    method:"POST",
                    headers: {"X-CSRFToken": csrf, "Content-Type":"application/x-www-form-urlencoded"},
                    body
                });
                const result = await response.json();
                if (!response.ok || !result.ok) {
                    throw new Error(result.error || "Could not move the task.");
                }
                col.querySelector(".dropzone").appendChild(task);
                refreshKanbanColumn(sourceCol);
                refreshKanbanColumn(col);
            } catch (error) {
                window.alert(error.message || "Could not move the task.");
            }
        });
    });
});
