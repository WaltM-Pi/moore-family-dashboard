(() => {
    "use strict";

    const page = document.querySelector('[data-page="eva"]');

    if (!page) return;

    const input = page.querySelector("#ev-input");
    const form = page.querySelector("#ev-form");
    const toolbar = page.querySelector(".ev-toolbar");

    if (!input || !form || !toolbar) return;

    const Recognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    const synthesis = window.speechSynthesis;

    const canSpeak = Boolean(
        synthesis && window.SpeechSynthesisUtterance
    );

    const STORAGE_KEY = "moore-eva-voice-v1";

    const defaults = {
        speak: false,
        voice: "",
        rate: 1
    };

    let settings = { ...defaults };

    try {
        const saved = JSON.parse(
            localStorage.getItem(STORAGE_KEY) || "{}"
        );

        settings = {
            speak: saved.speak === true,
            voice: typeof saved.voice === "string"
                ? saved.voice : "",
            rate: Number.isFinite(saved.rate)
                ? Math.min(1.3, Math.max(0.7, saved.rate))
                : 1
        };

    } catch {
        // Continue with default preferences.
    }

    function save() {
        try {
            localStorage.setItem(
                STORAGE_KEY,
                JSON.stringify(settings)
            );
        } catch {
            // Preferences remain available this session.
        }
    }

    function element(tag, text = "", className = "") {
        const node = document.createElement(tag);
        node.textContent = text;
        node.className = className;
        return node;
    }

    function button(text, handler) {
        const node = element(
            "button", text, "ev-secondary"
        );

        node.type = "button";
        node.onclick = handler;

        return node;
    }

    const status = element(
        "p", "", "ev-voice-status"
    );

    status.setAttribute("role", "status");

    const controls = element(
        "div", "", "ev-voice-controls"
    );

    let recognition = null;
    let listening = false;
    let listenTimeout = null;
    let utterance = null;

    function report(text) {
        status.textContent = text;
    }

    function updateMic() {
        mic.classList.toggle(
            "is-listening", listening
        );

        mic.setAttribute(
            "aria-pressed",
            String(listening)
        );

        mic.setAttribute(
            "aria-label",
            listening
                ? "Stop listening"
                : "Speak to EVA"
        );

        mic.title = listening
            ? "Stop listening"
            : "Speak to EVA";

        mic.disabled =
            !Recognition ||
            !window.isSecureContext ||
            input.disabled;
    }

    function stopSpeaking() {
        if (canSpeak) synthesis.cancel();
        utterance = null;
    }

    function availableVoices() {
        if (!canSpeak) return [];

        return synthesis.getVoices();
    }

    function speak(text, force = false) {
        if (
            !canSpeak ||
            (!settings.speak && !force) ||
            page.hidden ||
            document.hidden ||
            listening
        ) return;

        const cleaned = String(text)
            .replace(/[*#`]/g, "")
            .replace(/https?:\/\/\S+/g, "")
            .trim()
            .slice(0, 2800);

        if (!cleaned) return;

        stopSpeaking();

        const speech =
            new SpeechSynthesisUtterance(cleaned);

        speech.lang = "en-US";
        speech.rate = settings.rate;

        const voice = availableVoices().find(
            item => item.voiceURI === settings.voice
        );

        if (voice) {
            speech.voice = voice;
        } else {
            const english = availableVoices().find(
                item => item.lang === "en-US"
                    && item.localService
            );

            if (english) speech.voice = english;
        }

        utterance = speech;

        speech.onstart = () => {
            if (utterance === speech) {
                report("EVA is speaking...");
            }
        };

        speech.onend = () => {
            if (utterance !== speech) return;

            utterance = null;
            report("");
        };

        speech.onerror = event => {
            if (utterance !== speech) return;

            utterance = null;

            if (!["canceled", "interrupted"].includes(
                event.error
            )) {
                report(
                    "Speech playback unavailable. " +
                    "Try the Read aloud button."
                );
            }
        };

        try {
            synthesis.speak(speech);
        } catch {
            report("Unable to play EVA's voice.");
        }
    }

    function resetRecognition(instance) {
        if (instance !== recognition) return;

        recognition = null;
        listening = false;

        clearTimeout(listenTimeout);
        listenTimeout = null;

        updateMic();
    }

    function stopListening(discard = false) {
        const instance = recognition;

        if (!instance) return;

        if (discard) {
            resetRecognition(instance);

            try {
                instance.abort();
            } catch {}

            report("Microphone stopped.");
            return;
        }

        try {
            instance.stop();
        } catch {
            resetRecognition(instance);
        }
    }

    function startListening() {
        if (listening) {
            stopListening();
            return;
        }

        if (
            !Recognition ||
            !window.isSecureContext ||
            input.disabled ||
            page.hidden ||
            document.hidden
        ) return;

        stopSpeaking();

        const instance = new Recognition();

        recognition = instance;

        instance.lang = "en-US";
        instance.continuous = false;
        instance.interimResults = false;
        instance.maxAlternatives = 1;

        const previous = input.value.trim();

        let transcriptReceived = false;

        instance.onstart = () => {
            if (recognition !== instance) return;

            listening = true;
            report("Listening...");

            updateMic();
        };

        instance.onresult = event => {
            if (recognition !== instance) return;

            if (
                page.hidden ||
                document.hidden ||
                input.disabled
            ) {
                stopListening(true);
                return;
            }

            const transcript = Array.from(
                event.results
            )
                .filter(result => result.isFinal)
                .map(result => result[0].transcript)
                .join(" ")
                .trim();

            if (!transcript) return;

            transcriptReceived = true;

            input.value = [
                previous,
                transcript
            ].filter(Boolean).join(" ").slice(0, 1000);

            input.dispatchEvent(
                new Event("input", { bubbles: true })
            );

            report(
                "Review your message, then tap Send."
            );
        };

        instance.onerror = event => {
            if (recognition !== instance) return;

            const errors = {
                "not-allowed":
                    "Microphone permission was denied.",
                "service-not-allowed":
                    "Speech recognition service is unavailable.",
                "audio-capture":
                    "No usable microphone was found.",
                "no-speech":
                    "I didn't hear anything. Try again.",
                "network":
                    "Speech recognition requires a connection.",
                "aborted":
                    "Listening stopped."
            };

            report(
                errors[event.error] ||
                "Speech recognition unavailable."
            );

            resetRecognition(instance);
        };

        instance.onend = () => {
            if (recognition !== instance) return;

            resetRecognition(instance);

            if (!transcriptReceived) {
                report("Listening ended. Tap to try again.");
            }
        };

        try {
            listening = true;
            updateMic();
            report("Starting microphone...");

            instance.start();

            listenTimeout = setTimeout(
                () => stopListening(),
                20000
            );

        } catch {
            resetRecognition(instance);

            report(
                "Unable to start microphone. " +
                "Use your keyboard's dictation instead."
            );
        }
    }

    const mic = button("", startListening);

    mic.className = "ev-mic";

    mic.innerHTML = `
        <svg viewBox="0 0 24 24"
             fill="none"
             stroke="currentColor"
             stroke-width="1.8"
             stroke-linecap="round"
             aria-hidden="true">
            <rect x="9" y="2" width="6" height="13" rx="3"/>
            <path d="M5 10v2a7 7 0 0 0 14 0v-2"/>
            <path d="M12 19v3M9 22h6"/>
        </svg>
    `;

    form.insertBefore(
        mic,
        page.querySelector("#ev-send")
    );

    controls.appendChild(
        button("Stop speaking", () => {
            stopSpeaking();
            report("Speech stopped.");
        })
    );

    form.after(status, controls);

    const panel = element(
        "section", "", "ev-voice-settings"
    );

    panel.hidden = true;

    const toggle = button(
        "Voice",
        () => {
            panel.hidden = !panel.hidden;
            toggle.textContent = panel.hidden
                ? "Voice"
                : "Hide voice";

            populateVoices();
        }
    );

    toolbar.appendChild(toggle);
    toolbar.after(panel);

    panel.innerHTML = `
        <h2>Voice settings</h2>

        <label class="ev-voice-option">
            <input id="ev-speak-enabled" type="checkbox">
            Speak EVA's responses automatically
        </label>

        <label class="ev-voice-field">
            Voice
            <select id="ev-voice-select"></select>
        </label>

        <label class="ev-voice-field">
            Speaking speed
            <input id="ev-voice-rate"
                   type="range"
                   min="0.7"
                   max="1.3"
                   step="0.1">
            <span id="ev-rate-label"></span>
        </label>

        <button id="ev-test-voice"
                class="ev-primary"
                type="button">
            Test EVA's voice
        </button>

        <p class="muted">
            Voice settings are saved on this device.
            Microphone audio may be processed by your
            browser's speech service. Recognition does
            not run continuously in the background.
        </p>
    `;

    const enabled = panel.querySelector(
        "#ev-speak-enabled"
    );

    const select = panel.querySelector(
        "#ev-voice-select"
    );

    const rate = panel.querySelector(
        "#ev-voice-rate"
    );

    const rateLabel = panel.querySelector(
        "#ev-rate-label"
    );

    function populateVoices() {
        select.replaceChildren();

        const automatic = element(
            "option", "Automatic voice"
        );

        automatic.value = "";
        select.appendChild(automatic);

        const voices = availableVoices();

        for (const voice of voices) {
            if (!voice.lang.startsWith("en")) continue;

            const option = element(
                "option",
                voice.name + (
                    voice.localService
                        ? " · On-device"
                        : ""
                )
            );

            option.value = voice.voiceURI;

            select.appendChild(option);
        }

        select.value = settings.voice;

        if (select.selectedIndex < 0) {
            select.value = "";
        }
    }

    enabled.checked = settings.speak;
    enabled.disabled = !canSpeak;

    enabled.onchange = () => {
        settings.speak = enabled.checked;
        save();

        if (!settings.speak) stopSpeaking();
    };

    select.onchange = () => {
        settings.voice = select.value;
        save();
    };

    rate.value = settings.rate;
    rateLabel.textContent =
        settings.rate.toFixed(1) + "×";

    rate.oninput = () => {
        settings.rate = Number(rate.value);

        rateLabel.textContent =
            settings.rate.toFixed(1) + "×";

        save();
    };

    panel.querySelector("#ev-test-voice").onclick = () => {
        speak(
            "Hi, I'm EVA. Your everyday virtual assistant. " +
            "How can I help your family today?",
            true
        );
    };

    if (canSpeak) {
        synthesis.addEventListener(
            "voiceschanged",
            populateVoices
        );
    }

    populateVoices();

    new MutationObserver(() => {
        if (input.disabled && recognition) {
            stopListening(true);
        }

        updateMic();
    }).observe(input, {
        attributes: true,
        attributeFilter: ["disabled"]
    });

    new MutationObserver(() => {
        if (page.hidden) {
            stopListening(true);
            stopSpeaking();
        }
    }).observe(page, {
        attributes: true,
        attributeFilter: ["hidden"]
    });

    document.addEventListener(
        "visibilitychange",
        () => {
            if (document.hidden) {
                stopListening(true);
                stopSpeaking();
            }
        }
    );

    window.addEventListener("pagehide", () => {
        stopListening(true);
        stopSpeaking();
    });

    window.evaVoiceV2 = {
        speak,
        stopSpeaking,

        addPlayback(bubble, text) {
            if (!canSpeak) return;

            const playback = button(
                "Read aloud",
                () => speak(text, true)
            );

            playback.classList.add(
                "ev-read-aloud"
            );

            bubble.appendChild(playback);
        }
    };

    updateMic();

    if (!Recognition || !window.isSecureContext) {
        report(
            "Browser microphone unavailable. " +
            "Use keyboard dictation instead."
        );
    }

    console.log("EVA voice controls initialized.");

})();
