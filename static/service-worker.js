// ========================================
// MOORE FAMILY HUB - SERVICE WORKER
// ========================================

const CACHE_NAME = "moore-family-offline-v1";
const OFFLINE_URL = "/static/offline.html";

self.addEventListener("install", event => {

    event.waitUntil(
        caches.open(CACHE_NAME)
            .then(cache => cache.add(OFFLINE_URL))
            .then(() => self.skipWaiting())
    );

});

self.addEventListener("activate", event => {

    event.waitUntil(
        caches.keys()
            .then(keys => Promise.all(
                keys.filter(key =>
                    key.startsWith("moore-family-offline-") &&
                    key !== CACHE_NAME
                ).map(key => caches.delete(key))
            ))
            .then(() => self.clients.claim())
    );

});

self.addEventListener("fetch", event => {

    const request = event.request;

    if (request.method !== "GET") return;

    const url = new URL(request.url);

    if (url.origin !== self.location.origin) return;

    // Never cache or intercept API requests.

    if (url.pathname.startsWith("/api/")) return;

    // Use the network for page navigation.
    // Only serve the generic offline page on failure.

    if (request.mode === "navigate") {

        event.respondWith(
            fetch(request, { cache: "no-store" })
                .catch(async () => {

                    const cache = await caches.open(
                        CACHE_NAME
                    );

                    return (
                        await cache.match(OFFLINE_URL)
                    ) || new Response(
                        "Family Hub is offline.",
                        {
                            status: 503,
                            headers: {
                                "Content-Type": "text/plain"
                            }
                        }
                    );

                })
        );

    }

});


// ========================================
// MOORE FAMILY HUB - PUSH NOTIFICATIONS
// ========================================

self.addEventListener("push", event => {

    let payload = {};

    try {
        payload = event.data ? event.data.json() : {};
    } catch (error) {
        payload = {};
    }

    if (!payload || typeof payload !== "object") {
        payload = {};
    }

    const title = String(
        payload.title || "Moore Family Hub"
    );

    const options = {
        body: String(
            payload.body || "You have a new reminder."
        ),
        icon: "/static/icons/icon-192.png",
        badge: "/static/icons/icon-192.png",
        data: {
            url: "/"
        }
    };

    if (payload.tag) {
        options.tag = String(payload.tag);
    }

    event.waitUntil(
        self.registration.showNotification(
            title,
            options
        )
    );

});

self.addEventListener("notificationclick", event => {

    event.notification.close();

    event.waitUntil((async () => {

        const windows = await self.clients.matchAll({
            type: "window",
            includeUncontrolled: true
        });

        for (const client of windows) {

            if (
                new URL(client.url).origin ===
                self.location.origin &&
                "focus" in client
            ) {
                return client.focus();
            }

        }

        return self.clients.openWindow("/");

    })());

});
