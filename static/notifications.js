(() => {

    const enable = document.getElementById("enable");
    const test = document.getElementById("test");
    const disable = document.getElementById("disable");
    const device = document.getElementById("device");
    const status = document.getElementById("status");

    let registration;
    let publicKey;

    function report(message) {
        status.textContent = message;
    }

    function decodeKey(key) {

        const padding = "=".repeat(
            (4 - key.length % 4) % 4
        );

        const base64 = (key + padding)
            .replace(/-/g, "+")
            .replace(/_/g, "/");

        return Uint8Array.from(
            atob(base64),
            character => character.charCodeAt(0)
        );
    }

    async function api(route, payload) {

        const response = await fetch(
            "/api/notifications/" + route,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Request failed"
            );
        }

        return result;
    }

    async function refresh() {

        const subscription =
            await registration.pushManager.getSubscription();

        enable.disabled = false;
        test.disabled = !subscription;
        disable.disabled = !subscription;

        report(
            subscription
                ? "Device subscribed. Ready to test."
                : "Notifications are not enabled."
        );
    }

    enable.addEventListener("click", async () => {

        enable.disabled = true;

        try {

            const permission =
                await Notification.requestPermission();

            if (permission !== "granted") {
                throw new Error(
                    "Notification permission was not granted."
                );
            }

            let subscription =
                await registration.pushManager.getSubscription();

            if (!subscription) {

                subscription =
                    await registration.pushManager.subscribe({
                        userVisibleOnly: true,
                        applicationServerKey: publicKey
                    });
            }

            await api("subscribe", {
                subscription: subscription.toJSON(),
                device_name: device.value || "Family device"
            });

            localStorage.setItem(
                "family-hub-device",
                device.value
            );

            await refresh();

            report("Notifications enabled successfully.");

        } catch (error) {

            report(error.message);

        } finally {

            enable.disabled = false;

        }
    });

    test.addEventListener("click", async () => {

        test.disabled = true;
        report("Sending test notification...");

        try {

            const subscription =
                await registration.pushManager.getSubscription();

            if (!subscription) {
                throw new Error("Enable notifications first.");
            }

            await api("test", {
                subscription: subscription.toJSON()
            });

            report("Test notification accepted by push service!");

        } catch (error) {

            report(error.message);

        } finally {

            test.disabled = false;

        }
    });

    disable.addEventListener("click", async () => {

        try {

            const subscription =
                await registration.pushManager.getSubscription();

            if (subscription) {

                await api("unsubscribe", {
                    subscription: subscription.toJSON()
                });

                await subscription.unsubscribe();
            }

            await refresh();

        } catch (error) {

            report(error.message);

        }
    });

    async function initialize() {

        try {

            if (
                !window.isSecureContext ||
                !("serviceWorker" in navigator) ||
                !("PushManager" in window) ||
                !("Notification" in window)
            ) {
                throw new Error(
                    "Push unavailable. On iPhone, open the installed Home Screen app."
                );
            }

            device.value = localStorage.getItem(
                "family-hub-device"
            ) || "";

            await navigator.serviceWorker.register(
                "/service-worker.js",
                { scope: "/" }
            );

            registration =
                await navigator.serviceWorker.ready;

            await registration.update();

            const response = await fetch(
                "/api/notifications/public-key"
            );

            if (!response.ok) {
                throw new Error(
                    "Unable to load notification configuration."
                );
            }

            const result = await response.json();

            publicKey = decodeKey(result.publicKey);

            await refresh();

        } catch (error) {

            report(error.message);

        }
    }

    initialize();

})();
