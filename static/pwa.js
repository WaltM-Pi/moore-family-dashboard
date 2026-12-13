// ========================================
// MOORE FAMILY HUB - PWA REGISTRATION
// ========================================

(() => {

    const kioskMode = new URLSearchParams(
        window.location.search
    ).get("kiosk") === "1";

    if (kioskMode) return;

    if (!window.isSecureContext) {

        console.log(
            "PWA requires a secure HTTPS connection."
        );

        return;
    }

    if ("serviceWorker" in navigator) {

        navigator.serviceWorker.register(
            "/service-worker.js",
            { scope: "/" }
        ).then(registration => {

            console.log(
                "Family Hub PWA registered:",
                registration.scope
            );

        }).catch(error => {

            console.error(
                "PWA registration failed:",
                error
            );

        });
    }

    if (
        window.matchMedia(
            "(display-mode: standalone)"
        ).matches
    ) {

        document.body.classList.add("installed-pwa");

        console.log(
            "Moore Family Hub running as installed app."
        );
    }

})();
