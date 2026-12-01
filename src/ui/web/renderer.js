"use strict";

window.APP_RENDER = (function buildRenderer() {
    function applyAppearance(container, appearance) {
        container.style.backgroundColor = appearance.background_color || "#0b1220";
        if (appearance.background_type === "image" && appearance.background_image_url) {
            container.style.backgroundImage = `url("${appearance.background_image_url}")`;
        } else {
            container.style.backgroundImage = "none";
        }
        container.style.setProperty("--bg-overlay", String(Number(appearance.background_overlay ?? 0.28)));
    }

    function renderStageElements(container, options) {
        const settings = options || {};
        const elements = settings.elements || [];
        const countdown = settings.countdown || null;
        const encouragement = settings.encouragement || "";
        const interactive = Boolean(settings.interactive);
        const selectedElementId = settings.selectedElementId || "";
        const lastDays = settings.lastDays;
        const fontScale = Math.max(0.1, Number(settings.fontScale) || 1);
        container.replaceChildren();
        const sortedElements = elements.slice().sort(function sortByLayer(left, right) {
            return Number(left.z_index) - Number(right.z_index);
        });
        sortedElements.forEach(function renderElement(element) {
            if (!element.visible) {
                return;
            }
            const node = document.createElement("div");
            node.className = `stage-element type-${element.type}`;
            node.dataset.elementId = element.id;
            node.style.left = `${Number(element.x)}%`;
            node.style.top = `${Number(element.y)}%`;
            node.style.fontSize = `${Number(element.font_size) * fontScale}px`;
            node.style.fontFamily = element.font_family || "Microsoft YaHei UI";
            node.style.color = element.color || "#e2e8f0";
            node.style.fontWeight = String(element.weight || 400);
            node.style.textAlign = element.align || "left";
            node.style.zIndex = String(element.z_index || 1);
            node.style.opacity = String(element.opacity);

            if (Number(element.width) > 0) {
                node.style.width = `${Number(element.width)}%`;
            }
            if (Number(element.height) > 0) {
                node.style.height = `${Number(element.height)}%`;
            }

            if (element.type === "image") {
                const imageWidth = Number(element.width) > 0 ? Number(element.width) : 28;
                const imageHeight = Number(element.height) > 0 ? Number(element.height) : 28;
                node.style.width = `${imageWidth}%`;
                node.style.height = `${imageHeight}%`;
                if (element.image_url) {
                    const image = document.createElement("img");
                    image.src = element.image_url;
                    image.alt = element.name || "图片";
                    image.style.objectFit = element.object_fit || "contain";
                    node.appendChild(image);
                } else {
                    const placeholder = document.createElement("div");
                    placeholder.className = "element-placeholder";
                    placeholder.textContent = "图片";
                    node.appendChild(placeholder);
                }
            } else if (element.type === "days") {
                node.textContent = countdown ? String(countdown.days) : "--";
                if (!interactive && lastDays !== null && countdown && lastDays !== countdown.days) {
                    node.classList.add("days-pop");
                }
            } else if (element.type === "encouragement") {
                node.textContent = encouragement;
            } else {
                node.textContent = element.content || "";
            }

            if (interactive && element.id === selectedElementId) {
                node.classList.add("is-selected");
            }
            container.appendChild(node);
        });
    }

    function renderBranding(node, appearance) {
        if (node && appearance) {
            node.classList.toggle("is-hidden", !appearance.show_branding);
        }
    }

    return {
        applyAppearance: applyAppearance,
        renderStageElements: renderStageElements,
        renderBranding: renderBranding,
    };
}());
