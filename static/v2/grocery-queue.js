(() => {

    const KEY = "moore-v2-grocery-purchase-queue-v1";

    function read() {

        const raw = localStorage.getItem(KEY);

        if (raw === null) return [];

        const data = JSON.parse(raw);

        if (!Array.isArray(data)) {
            throw new Error("Invalid offline purchase queue.");
        }

        return data;
    }

    function write(entries) {

        localStorage.setItem(
            KEY,
            JSON.stringify(entries)
        );
    }

    function enqueue(item, completed) {

        if (
            !Number.isSafeInteger(item.id) ||
            !Number.isSafeInteger(item.revision) ||
            item.revision < 1 ||
            typeof completed !== "boolean"
        ) {

            throw new Error(
                "Synchronize this item before shopping offline."
            );
        }

        const entries = read();

        const existing = entries.find(
            entry => entry.id === item.id
        );

        if (existing?.conflict) {

            throw new Error(
                "Resolve this item's synchronization conflict first."
            );
        }

        const original = existing
            ? existing.original
            : Boolean(item.completed);

        const remaining = entries.filter(
            entry => entry.id !== item.id
        );

        if (completed !== original) {

            remaining.push({
                id: item.id,
                title: item.title,
                revision: existing
                    ? existing.revision
                    : item.revision,
                original,
                completed,
                createdAt: existing
                    ? existing.createdAt
                    : new Date().toISOString(),
                conflict: false
            });
        }

        write(remaining);
    }

    function remove(id) {

        write(
            read().filter(entry => entry.id !== id)
        );
    }

    function conflict(id, reason) {

        write(
            read().map(entry =>
                entry.id === id
                    ? {
                        ...entry,
                        conflict: true,
                        reason
                    }
                    : entry
            )
        );
    }

    function displayCompleted(item) {

        const entry = read().find(
            entry =>
                entry.id === item.id &&
                !entry.conflict
        );

        return entry
            ? entry.completed
            : Boolean(item.completed);
    }

    window.groceryQueueV2 = {
        read,
        enqueue,
        remove,
        conflict,
        displayCompleted
    };

})();
