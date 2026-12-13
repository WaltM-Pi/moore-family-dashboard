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
