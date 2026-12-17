// MOORE FAMILY HUB — OFFLINE APPLICATION

const CACHE_NAME = "moore-family-offline-v16";
const OFFLINE_URL = "/static/offline.html";
const APP_URL = "/static/v2/index.html";

const APP_ASSETS = [
    "/static/icons/apple-touch-icon.png?v=2",
    "/static/icons/family-brand.png?v=2",
    "/static/icons/favicon-32.png?v=2",
    "/static/icons/icon-192.png?v=2",
    "/static/icons/icon-512.png?v=2",
    "/static/icons/icon-maskable-512.png?v=2",
    "/static/manifest.webmanifest",
    "/static/pwa.js?v=1",
    "/static/recipe-import.js?v=1",
    "/static/recipe-quantities.js?v=1",
    "/static/recipe-scaling.js?v=2",
    "/static/v2/app.css?v=4",
    "/static/v2/app.js?v=3",
    "/static/v2/calendar.css?v=2",
    "/static/v2/calendar.js?v=2",
    "/static/v2/chore-editor.js?v=1",
    "/static/v2/eva-memory.css?v=1",
    "/static/v2/eva-memory.js?v=1",
    "/static/v2/eva-voice.css?v=1",
    "/static/v2/eva-voice.js?v=1",
    "/static/v2/eva-week.js?v=1",
    "/static/v2/eva.css?v=2",
    "/static/v2/eva.js?v=5",
    "/static/v2/groceries.css?v=3",
    "/static/v2/groceries.js?v=3",
    "/static/v2/grocery-queue.js?v=1",
    "/static/v2/meals.css?v=4",
    "/static/v2/meals.js?v=5",
    "/static/v2/notifications.css?v=1",
    "/static/v2/notifications.js?v=1",
    "/static/v2/recipe-scheduling.js?v=1",
    "/static/v2/recipes.css?v=3",
    "/static/v2/recipes.js?v=4",
    "/static/v2/tasks.css?v=5",
    "/static/v2/tasks.js?v=5",
    "/static/v2/today.css?v=2",
    "/static/v2/today.js?v=2"
];

const ALLOWED_ASSETS = new Set(APP_ASSETS);

self.addEventListener("install", event => {

    event.waitUntil((async () => {

        const cache = await caches.open(CACHE_NAME);

        await cache.addAll([
            OFFLINE_URL,
            APP_URL,
            ...APP_ASSETS
        ]);

        await self.skipWaiting();

    })());
});

self.addEventListener("activate", event => {

    event.waitUntil((async () => {

        const keys = await caches.keys();

        await Promise.all(
            keys.filter(key =>
                key.startsWith("moore-family-offline-") &&
                key !== CACHE_NAME
            ).map(key => caches.delete(key))
        );

        await self.clients.claim();

    })());
});

self.addEventListener("fetch", event => {

    const request = event.request;
    const url = new URL(request.url);

    if (request.method !== "GET") return;

    if (url.origin !== self.location.origin) return;

    if (url.pathname.startsWith("/api/")) return;

    if (request.mode === "navigate") {

        event.respondWith((async () => {

            const cache = await caches.open(CACHE_NAME);

            try {

                return await fetch(
                    request,
                    {cache: "no-store"}
                );

            } catch (error) {

                const target =
                    (
                        url.pathname === APP_URL ||
                        (
                            url.pathname === "/" &&
                            url.searchParams.get("kiosk") !== "1"
                        )
                    )
                        ? APP_URL
                        : OFFLINE_URL;

                return (
                    await cache.match(target)
                ) || new Response(
                    "Family Hub is offline.",
                    {
                        status: 503,
                        headers: {
                            "Content-Type": "text/plain"
                        }
                    }
                );
            }

        })());

        return;
    }

    const assetKey = url.pathname + url.search;

    if (ALLOWED_ASSETS.has(assetKey)) {

        event.respondWith((async () => {

            const cache = await caches.open(CACHE_NAME);

            try {

                const response = await fetch(request);

                return response;

            } catch (error) {

                return (
                    await cache.match(assetKey)
                ) || Response.error();
            }

        })());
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
