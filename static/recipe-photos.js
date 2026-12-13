// ========================================
// MOORE FAMILY HUB - RECIPE PHOTOGRAPHS
// ========================================

(() => {

    const MAX_UPLOAD = 10 * 1024 * 1024;

    function validPhotoPath(path) {

        return typeof path === "string" &&
            /^\/static\/recipe-images\/recipe-\d+-[a-f0-9]{32}\.jpg$/
                .test(path);
    }

    function createImage(recipe, className) {

        if (!validPhotoPath(recipe.photo_path)) {
            return null;
        }

        const image = document.createElement("img");

        image.src = recipe.photo_path;

        image.alt = recipe.title;

        image.className = className;

        image.loading = "lazy";

        image.addEventListener("error", () => {
            image.hidden = true;
        });

        return image;
    }

    async function requestPhoto(url, options) {

        const response = await fetch(url, {
            cache: "no-store",
            ...options
        });

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error(
                `Photo request failed (${response.status})`
            );
        }

        if (!response.ok) {

            throw new Error(
                data.error || "Photo request failed"
            );
        }

        return data;
    }

    function createPhotoControls(
        recipe,
        onChange
    ) {

        const section = document.createElement("section");

        section.className = "recipe-photo-section";

        const preview = document.createElement("div");

        preview.className = "recipe-photo-preview";

        const image = createImage(
            recipe,
            "recipe-detail-photo"
        );

        if (image) {

            preview.appendChild(image);

        } else {

            const placeholder =
                document.createElement("div");

            placeholder.className =
                "recipe-photo-placeholder";

            placeholder.textContent =
                "📷 Add a photo of your meal";

            preview.appendChild(placeholder);
        }

        const actions = document.createElement("div");

        actions.className = "recipe-photo-actions";

        const galleryInput =
            document.createElement("input");

        galleryInput.type = "file";

        galleryInput.accept =
            "image/jpeg,image/png,image/webp";

        galleryInput.hidden = true;

        const cameraInput =
            galleryInput.cloneNode();

        cameraInput.setAttribute(
            "capture",
            "environment"
        );

        const uploadButton =
            document.createElement("button");

        uploadButton.type = "button";

        uploadButton.textContent = recipe.photo_path
            ? "Replace Photo"
            : "Upload Photo";

        const cameraButton =
            document.createElement("button");

        cameraButton.type = "button";

        cameraButton.textContent = "Take Photo";

        const removeButton =
            document.createElement("button");

        removeButton.type = "button";

        removeButton.className =
            "recipe-photo-remove";

        removeButton.textContent = "Remove Photo";

        removeButton.hidden = !recipe.photo_path;

        const status = document.createElement("p");

        status.className = "recipe-photo-status";

        status.setAttribute("role", "status");

        const help = document.createElement("small");

        help.textContent =
            "JPEG, PNG or WebP · Maximum 10 MB";

        let busy = false;

        function setBusy(value) {

            busy = value;

            for (const button of [
                uploadButton,
                cameraButton,
                removeButton
            ]) {

                button.disabled = value;
            }
        }

        async function upload(file) {

            if (!file || busy) return;

            if (file.size > MAX_UPLOAD) {

                status.textContent =
                    "Photo exceeds the 10 MB limit.";

                return;
            }

            setBusy(true);

            status.textContent =
                "Uploading and optimizing photo...";

            try {

                const form = new FormData();

                form.append("photo", file);

                const result = await requestPhoto(
                    `/api/recipes/${recipe.id}/photo`,
                    {
                        method: "POST",
                        body: form
                    }
                );

                if (section.isConnected) {
                    onChange(result.photo_path);
                }

            } catch (error) {

                status.textContent = error.message;

            } finally {

                setBusy(false);

                galleryInput.value = "";

                cameraInput.value = "";
            }
        }

        uploadButton.addEventListener(
            "click",
            () => galleryInput.click()
        );

        cameraButton.addEventListener(
            "click",
            () => cameraInput.click()
        );

        for (const input of [
            galleryInput,
            cameraInput
        ]) {

            input.addEventListener("change", () => {

                upload(input.files[0]);
            });
        }

        removeButton.addEventListener(
            "click",
            async () => {

                if (busy) return;

                setBusy(true);

                try {

                    const confirmed = await familyConfirm(
                        "Remove this recipe photograph?",
                        {
                            title: "Remove Photo?",
                            confirmText: "Remove Photo"
                        }
                    );

                    if (!confirmed) return;

                    const result = await requestPhoto(
                        `/api/recipes/${recipe.id}/photo`,
                        { method: "DELETE" }
                    );

                    if (section.isConnected) {
                        onChange(result.photo_path);
                    }

                } catch (error) {

                    status.textContent = error.message;

                } finally {

                    setBusy(false);
                }
            }
        );

        actions.append(
            uploadButton,
            cameraButton,
            removeButton
        );

        section.append(
            preview,
            actions,
            galleryInput,
            cameraInput,
            help,
            status
        );

        return section;
    }

    window.recipePhotos = {

        createImage,

        createPhotoControls
    };

    console.log("Recipe photo interface ready.");

})();
