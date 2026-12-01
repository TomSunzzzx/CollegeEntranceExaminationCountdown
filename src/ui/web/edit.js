"use strict";

const C = window.APP_COMMON;
const {
    apiCall,
    reportClientError,
    showToast,
    openConfirmModal,
    deepClone,
    clamp,
    makeIcon,
    createButton,
    createField,
    createNumberInput,
    createRangeInput,
    createColorInput,
    createSwitch,
    createSelect,
    setSelectValue,
    initWindowDrag,
} = C;

const OPACITY_WARNING_THRESHOLD = 0.5;
const MAX_SLOGANS = 200;

const ELEMENT_LABELS = {
    text: "文本",
    days: "倒计时",
    encouragement: "标语",
    image: "图片",
};

const ELEMENT_ICONS = {
    text: "text",
    days: "hash",
    encouragement: "quote",
    image: "image",
};

const FONT_OPTIONS = [
    { value: "Microsoft YaHei UI", label: "微软雅黑" },
    { value: "Microsoft YaHei", label: "微软雅黑" },
    { value: "SimHei", label: "黑体" },
    { value: "SimSun", label: "宋体" },
    { value: "KaiTi", label: "楷体" },
    { value: "FangSong", label: "仿宋" },
    { value: "Arial", label: "Arial" },
    { value: "Segoe UI", label: "Segoe UI" },
];

const WEIGHT_OPTIONS = [
    { value: 300, label: "细" },
    { value: 400, label: "常规" },
    { value: 500, label: "中等" },
    { value: 600, label: "半粗" },
    { value: 700, label: "粗" },
    { value: 800, label: "特粗" },
    { value: 900, label: "黑体" },
];

const STATE = {
    initialized: false,
    isStarting: false,
    eventsBound: false,
    app: null,
    appearance: null,
    windowConfig: null,
    elements: [],
    schedule: null,
    content: { encouragements: [] },
    exam: null,
    countdown: null,
    encouragement: "",
    skins: [],
    hasPassword: false,
    activeTool: "elements",
    selectedElementId: null,
    draft: null,
    initialDraftJson: "",
    suppressClick: false,
    previewMode: "select",
    previewHover: false,
    panX: 0,
    panY: 0,
    panning: false,
    panStartX: 0,
    panStartY: 0,
    panOriginX: 0,
    panOriginY: 0,
    dragElement: {
        active: false,
        startX: 0,
        startY: 0,
        elementX: 0,
        elementY: 0,
        rect: null,
        elementId: "",
    },
};

window.workspaceEvents = {
    onShown: function onShown() {
        reloadState();
    },
    requestClose: function requestClose() {
        handleCancel();
    },
};

document.addEventListener("pywebviewready", bootstrap);
window.addEventListener("DOMContentLoaded", function onDomReady() {
    setTimeout(function checkBridge() {
        if (window.pywebview && window.pywebview.api) {
            bootstrap();
        }
    }, 80);
});

async function bootstrap() {
    if (STATE.initialized || STATE.isStarting) {
        return;
    }
    STATE.isStarting = true;
    try {
        bindEventsOnce();
        const state = await apiCall("get_bootstrap_state");
        loadState(state);
        STATE.initialized = true;
        initWindowDrag({});
        observePreview();
        requestAnimationFrame(updatePreview);
    } catch (error) {
        showToast(error.message, "error");
    } finally {
        STATE.isStarting = false;
    }
}

async function reloadState() {
    if (!STATE.initialized) {
        return;
    }
    try {
        const state = await apiCall("get_bootstrap_state");
        loadState(state);
    } catch (error) {
        reportClientError(error);
    }
}

function loadState(state) {
    STATE.app = state.app || STATE.app;
    STATE.appearance = state.appearance || STATE.appearance;
    STATE.windowConfig = state.window || STATE.windowConfig;
    STATE.elements = state.elements || [];
    STATE.schedule = state.schedule || STATE.schedule;
    STATE.content = state.content || STATE.content;
    STATE.exam = state.exam || STATE.exam;
    STATE.countdown = state.countdown || STATE.countdown;
    STATE.encouragement = state.encouragement || "";
    STATE.skins = state.skins || [];
    STATE.hasPassword = Boolean(state.has_password);
    STATE.previewHover = false;
    initializeDraft(STATE.selectedElementId);
    renderAll();
}

function initializeDraft(selectedId) {
    if (!STATE.appearance) {
        return;
    }
    STATE.draft = {
        appearance: deepClone(STATE.appearance),
        window: deepClone(STATE.windowConfig || {}),
        elements: deepClone(STATE.elements || []),
        schedule: deepClone(STATE.schedule || { normal_ranges: [], special: { enabled: false, dates: [], ranges: [] } }),
        content: deepClone(STATE.content || { encouragements: [] }),
        exam: deepClone(STATE.exam || {}),
    };
    if (!Array.isArray(STATE.draft.schedule.normal_ranges)) {
        STATE.draft.schedule.normal_ranges = [];
    }
    if (!STATE.draft.schedule.special) {
        STATE.draft.schedule.special = { enabled: false, dates: [], ranges: [] };
    }
    if (!Array.isArray(STATE.draft.schedule.special.dates)) {
        STATE.draft.schedule.special.dates = [];
    }
    if (!Array.isArray(STATE.draft.schedule.special.ranges)) {
        STATE.draft.schedule.special.ranges = [];
    }
    const selectedExists = STATE.draft.elements.some(function findSelected(element) {
        return element.id === selectedId;
    });
    STATE.selectedElementId = selectedExists ? selectedId : (STATE.draft.elements[0] ? STATE.draft.elements[0].id : null);
    STATE.initialDraftJson = JSON.stringify(buildPayload());
}

function bindEventsOnce() {
    if (STATE.eventsBound) {
        return;
    }
    STATE.eventsBound = true;

    document.getElementById("btn-edit-save").addEventListener("click", handleSave);
    document.getElementById("btn-edit-cancel").addEventListener("click", handleCancel);
    document.getElementById("btn-edit-close").addEventListener("click", handleCancel);

    document.querySelectorAll(".tool-tab").forEach(function bindToolTab(button) {
        button.addEventListener("click", function onToolTabClick() {
            switchToolTab(button.dataset.tool);
        });
    });

    document.getElementById("btn-collapse-toolbar").addEventListener("click", function collapseToolbar() {
        setToolbarCollapsed(true);
    });
    document.getElementById("btn-expand-toolbar").addEventListener("click", function expandToolbar() {
        setToolbarCollapsed(false);
    });

    document.getElementById("background-type").addEventListener("click", handleBackgroundTypeClick);
    document.getElementById("appearance-bg-color").addEventListener("input", function onBackgroundColor(event) {
        if (!STATE.draft) return;
        STATE.draft.appearance.background_color = event.target.value;
        updatePreview();
        updateDirtyState();
    });
    document.getElementById("appearance-text-color").addEventListener("input", function onTextColor(event) {
        if (!STATE.draft) return;
        applyDefaultElementColor("text_color", event.target.value);
        STATE.draft.appearance.text_color = event.target.value;
        renderInspector();
        updatePreview();
        updateDirtyState();
    });
    document.getElementById("appearance-accent-color").addEventListener("input", function onAccentColor(event) {
        if (!STATE.draft) return;
        applyDefaultElementColor("accent_color", event.target.value);
        STATE.draft.appearance.accent_color = event.target.value;
        renderInspector();
        updatePreview();
        updateDirtyState();
    });
    document.getElementById("appearance-font-family").addEventListener("change", function onFontFamily(event) {
        if (!STATE.draft) return;
        const previousFont = STATE.draft.appearance.font_family;
        STATE.draft.appearance.font_family = event.target.value;
        STATE.draft.elements.forEach(function updateElementFont(element) {
            if ((element.font_family || "Microsoft YaHei UI") === previousFont) {
                element.font_family = event.target.value;
            }
        });
        renderInspector();
        updatePreview();
        updateDirtyState();
    });
    document.getElementById("appearance-overlay").addEventListener("input", function onOverlay(event) {
        if (!STATE.draft) return;
        STATE.draft.appearance.background_overlay = Number(event.target.value);
        document.getElementById("appearance-overlay-value").textContent = `${Math.round(Number(event.target.value) * 100)}%`;
        updatePreview();
        updateDirtyState();
    });
    document.getElementById("appearance-show-branding").addEventListener("change", function onShowBranding(event) {
        if (!STATE.draft) return;
        STATE.draft.appearance.show_branding = event.target.checked;
        updateDirtyState();
    });
    document.getElementById("btn-pick-background").addEventListener("click", handlePickBackground);
    document.getElementById("btn-clear-background").addEventListener("click", handleClearBackground);
    document.getElementById("btn-import-skin").addEventListener("click", handleImportSkin);
    document.getElementById("btn-export-skin").addEventListener("click", handleExportSkin);

    document.getElementById("window-width").addEventListener("input", function onWindowWidth(event) {
        updateWindowNumber(event, "width");
    });
    document.getElementById("window-height").addEventListener("input", function onWindowHeight(event) {
        updateWindowNumber(event, "height");
    });
    document.getElementById("window-x").addEventListener("input", function onWindowX(event) {
        updateWindowPosition(event, "x");
    });
    document.getElementById("window-y").addEventListener("input", function onWindowY(event) {
        updateWindowPosition(event, "y");
    });
    document.getElementById("window-opacity").addEventListener("input", function onWindowOpacity(event) {
        if (!STATE.draft) return;
        STATE.draft.window.opacity = Number(event.target.value);
        document.getElementById("window-opacity-value").textContent = `${Math.round(Number(event.target.value) * 100)}%`;
        updatePreviewOpacity();
        updateDirtyState();
    });
    document.getElementById("window-always-bottom").addEventListener("change", function onAlwaysBottom(event) {
        if (!STATE.draft) return;
        STATE.draft.window.always_bottom = event.target.checked;
        updateDirtyState();
    });

    document.querySelectorAll("[data-add-type]").forEach(function bindAddElement(button) {
        button.addEventListener("click", function addOnClick() {
            handleAddElement(button.dataset.addType);
        });
    });

    document.getElementById("btn-edit-add-slogan").addEventListener("click", handleAddSlogan);
    document.getElementById("edit-slogan-input").addEventListener("keydown", function onSloganKeyDown(event) {
        if (event.key === "Enter") {
            event.preventDefault();
            handleAddSlogan();
        }
    });

    document.getElementById("preview-viewport").addEventListener("mousedown", handlePreviewMouseDown);
    document.getElementById("preview-viewport").addEventListener("click", handlePreviewClick);
    document.getElementById("preview-viewport").addEventListener("mouseenter", function onPreviewEnter() {
        STATE.previewHover = true;
        updatePreviewOpacity();
    });
    document.getElementById("preview-viewport").addEventListener("mouseleave", function onPreviewLeave() {
        STATE.previewHover = false;
        updatePreviewOpacity();
    });
    document.getElementById("btn-preview-select").addEventListener("click", function selectMode() {
        setPreviewMode("select");
    });
    document.getElementById("btn-preview-hand").addEventListener("click", function handMode() {
        setPreviewMode("hand");
    });

    window.addEventListener("resize", function onWindowResize() {
        requestAnimationFrame(updatePreview);
    });
    window.addEventListener("error", function onWindowError(event) {
        reportClientError(event.error || new Error(event.message));
    });
    window.addEventListener("unhandledrejection", function onUnhandledRejection(event) {
        reportClientError(event.reason || new Error("未处理的异步错误"));
    });
}

function observePreview() {
    if (!window.ResizeObserver) {
        return;
    }
    const observer = new ResizeObserver(function onPreviewResize() {
        updatePreview();
    });
    observer.observe(document.getElementById("preview-viewport"));
}

function renderAll() {
    if (!STATE.draft) {
        return;
    }
    syncAppearanceControls();
    renderSkinList();
    renderElementList();
    renderInspector();
    renderSloganLibrary();
    updatePreview();
    updateDirtyState();
}

function syncAppearanceControls() {
    const appearance = STATE.draft.appearance;
    const windowConfig = STATE.draft.window;
    document.getElementById("appearance-bg-color").value = appearance.background_color || "#0b1220";
    document.getElementById("appearance-text-color").value = appearance.text_color || "#e2e8f0";
    document.getElementById("appearance-accent-color").value = appearance.accent_color || "#38bdf8";
    setSelectValue(document.getElementById("appearance-font-family"), appearance.font_family || "Microsoft YaHei UI");
    document.getElementById("appearance-overlay").value = String(appearance.background_overlay ?? 0.28);
    document.getElementById("appearance-overlay-value").textContent = `${Math.round(Number(appearance.background_overlay ?? 0.28) * 100)}%`;
    document.getElementById("appearance-show-branding").checked = Boolean(appearance.show_branding);
    document.getElementById("window-width").value = windowConfig.width || 960;
    document.getElementById("window-height").value = windowConfig.height || 560;
    document.getElementById("window-x").value = windowConfig.x ?? "";
    document.getElementById("window-y").value = windowConfig.y ?? "";
    document.getElementById("window-opacity").value = String(windowConfig.opacity ?? 1);
    document.getElementById("window-opacity-value").textContent = `${Math.round(Number(windowConfig.opacity ?? 1) * 100)}%`;
    document.getElementById("window-always-bottom").checked = Boolean(windowConfig.always_bottom);
    renderBackgroundType();
    renderBackgroundPreview();
}

function renderBackgroundType() {
    const backgroundType = STATE.draft.appearance.background_type || "color";
    document.querySelectorAll("#background-type button").forEach(function updateButton(button) {
        button.classList.toggle("is-active", button.dataset.value === backgroundType);
    });
}

function renderBackgroundPreview() {
    const preview = document.getElementById("background-image-preview");
    const appearance = STATE.draft.appearance;
    if (appearance.background_type === "image" && appearance.background_image_url) {
        preview.classList.remove("is-empty");
        preview.style.backgroundImage = `url("${appearance.background_image_url}")`;
    } else {
        preview.classList.add("is-empty");
        preview.style.backgroundImage = "none";
    }
}

function updatePreview() {
    if (!STATE.draft) {
        return;
    }
    const viewport = document.getElementById("preview-viewport");
    const previewWindow = document.getElementById("preview-window");
    const previewStage = document.getElementById("preview-stage");
    const configWidth = Math.max(1, Number(STATE.draft.window.width) || 960);
    const configHeight = Math.max(1, Number(STATE.draft.window.height) || 560);
    const dpiScale = Math.max(1, Number(window.devicePixelRatio) || 1);
    const cssWidth = Math.max(1, Math.round(configWidth / dpiScale));
    const cssHeight = Math.max(1, Math.round(configHeight / dpiScale));
    previewWindow.style.width = `${cssWidth}px`;
    previewWindow.style.height = `${cssHeight}px`;
    updatePreviewOpacity();
    previewWindow.classList.toggle("theme-light", C.isLightColor(STATE.draft.appearance.background_color));
    window.APP_RENDER.applyAppearance(previewStage, STATE.draft.appearance);
    window.APP_RENDER.renderStageElements(previewStage, {
        elements: STATE.draft.elements,
        countdown: STATE.countdown,
        encouragement: STATE.encouragement,
        interactive: true,
        selectedElementId: STATE.selectedElementId,
    });
    window.APP_RENDER.renderBranding(
        document.getElementById("preview-branding"),
        STATE.draft.appearance,
    );
    document.getElementById("preview-size").textContent = `${Math.round(configWidth)} × ${Math.round(configHeight)}`;
    viewport.classList.toggle("is-hand", STATE.previewMode === "hand");
    clampPan();
    applyPan();
}

function updatePreviewOpacity() {
    if (!STATE.draft) {
        return;
    }
    const previewWindow = document.getElementById("preview-window");
    const configuredOpacity = Math.max(
        0.2,
        Number(STATE.draft.window.opacity ?? 1),
    );
    previewWindow.style.opacity = String(STATE.previewHover ? 1 : configuredOpacity);
}

function getPanLimits() {
    const viewport = document.getElementById("preview-viewport");
    const previewWindow = document.getElementById("preview-window");
    const viewportRect = viewport.getBoundingClientRect();
    const windowWidth = parseFloat(previewWindow.style.width) || 0;
    const windowHeight = parseFloat(previewWindow.style.height) || 0;
    return {
        maxX: Math.max(0, (windowWidth - viewportRect.width) / 2),
        maxY: Math.max(0, (windowHeight - viewportRect.height) / 2),
    };
}

function clampPan() {
    const limits = getPanLimits();
    STATE.panX = clamp(STATE.panX, -limits.maxX, limits.maxX);
    STATE.panY = clamp(STATE.panY, -limits.maxY, limits.maxY);
}

function applyPan() {
    const previewWindow = document.getElementById("preview-window");
    previewWindow.style.transform = `translate(-50%, -50%) translate(${STATE.panX}px, ${STATE.panY}px)`;
}

function setPreviewMode(mode) {
    STATE.previewMode = mode;
    document.getElementById("btn-preview-select").classList.toggle("is-active", mode === "select");
    document.getElementById("btn-preview-hand").classList.toggle("is-active", mode === "hand");
    document.getElementById("preview-viewport").classList.toggle("is-hand", mode === "hand");
    document.getElementById("preview-viewport").classList.remove("is-panning");
    STATE.panning = false;
    STATE.suppressClick = false;
    if (STATE.dragElement.active) {
        stopPreviewDrag();
    }
}

function switchToolTab(toolName) {
    STATE.activeTool = toolName;
    document.querySelectorAll(".tool-tab").forEach(function updateTab(button) {
        button.classList.toggle("is-active", button.dataset.tool === toolName);
    });
    document.querySelectorAll(".tool-panel").forEach(function updatePanel(panel) {
        panel.classList.toggle("is-hidden", panel.dataset.panel !== toolName);
    });
    if (toolName === "elements") {
        renderElementList();
        renderInspector();
        renderSloganLibrary();
        updatePreview();
    } else if (toolName === "appearance") {
        syncAppearanceControls();
        updatePreview();
    } else if (toolName === "window") {
        syncAppearanceControls();
        updatePreview();
    } else if (toolName === "skins") {
        renderSkinList();
    }
}

function setToolbarCollapsed(collapsed) {
    const editorBody = document.getElementById("editor-body");
    editorBody.classList.toggle("is-collapsed", collapsed);
    document.getElementById("btn-expand-toolbar").classList.toggle("is-hidden", !collapsed);
    if (!collapsed) {
        requestAnimationFrame(updatePreview);
    }
}

function applyDefaultElementColor(fieldName, newColor) {
    if (!STATE.draft) {
        return;
    }
    const previousColor = STATE.draft.appearance[fieldName];
    if (!previousColor || previousColor === newColor) {
        return;
    }
    STATE.draft.elements.forEach(function updateElementColor(element) {
        if (element.type === "image" || element.color !== previousColor) {
            return;
        }
        if (fieldName === "accent_color" && element.type !== "days") {
            return;
        }
        if (fieldName === "text_color" && element.type === "days") {
            return;
        }
        element.color = newColor;
    });
}

function handleBackgroundTypeClick(event) {
    const button = event.target.closest("button[data-value]");
    if (!button || !STATE.draft) {
        return;
    }
    STATE.draft.appearance.background_type = button.dataset.value;
    renderBackgroundType();
    renderBackgroundPreview();
    updatePreview();
    updateDirtyState();
}

async function handlePickBackground() {
    try {
        const imageInfo = await apiCall("select_image");
        if (!imageInfo) {
            return;
        }
        STATE.draft.appearance.background_type = "image";
        STATE.draft.appearance.background_image = imageInfo.path;
        STATE.draft.appearance.background_image_url = imageInfo.data_url;
        renderBackgroundType();
        renderBackgroundPreview();
        updatePreview();
        updateDirtyState();
    } catch (error) {
        showToast(error.message, "error");
    }
}

function handleClearBackground() {
    if (!STATE.draft) {
        return;
    }
    STATE.draft.appearance.background_image = "";
    STATE.draft.appearance.background_image_url = "";
    STATE.draft.appearance.background_type = "color";
    renderBackgroundType();
    renderBackgroundPreview();
    updatePreview();
    updateDirtyState();
}

function updateWindowNumber(event, fieldName) {
    if (!STATE.draft) {
        return;
    }
    const value = Number(event.target.value);
    if (!Number.isFinite(value) || value <= 0) {
        return;
    }
    STATE.draft.window[fieldName] = value;
    if (fieldName === "width" || fieldName === "height") {
        STATE.draft.window.x = null;
        STATE.draft.window.y = null;
        const xInput = document.getElementById("window-x");
        const yInput = document.getElementById("window-y");
        if (xInput) {
            xInput.value = "";
        }
        if (yInput) {
            yInput.value = "";
        }
    }
    updatePreview();
    updateDirtyState();
}

function updateWindowPosition(event, fieldName) {
    if (!STATE.draft) {
        return;
    }
    const rawValue = event.target.value.trim();
    STATE.draft.window[fieldName] = rawValue === "" ? null : Number(rawValue);
    updateDirtyState();
}

function renderSkinList() {
    const container = document.getElementById("skin-list");
    if (!container) {
        return;
    }
    container.replaceChildren();
    if (!STATE.skins.length) {
        const empty = document.createElement("div");
        empty.className = "empty-hint";
        empty.textContent = "暂无皮肤";
        container.appendChild(empty);
        return;
    }
    STATE.skins.forEach(function renderSkin(skin) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "skin-card";
        const isActive = STATE.draft.appearance.background_color === skin.background_color
            && STATE.draft.appearance.accent_color === skin.accent_color;
        if (isActive) {
            button.classList.add("is-active");
        }
        const swatch = document.createElement("span");
        swatch.className = "skin-swatch";
        swatch.style.backgroundColor = skin.background_color;
        const accent = document.createElement("span");
        accent.className = "skin-swatch-accent";
        accent.style.backgroundColor = skin.accent_color;
        swatch.appendChild(accent);
        const name = document.createElement("span");
        name.className = "skin-name";
        name.textContent = skin.name;
        const source = document.createElement("span");
        source.className = "skin-source";
        source.textContent = skin.source === "builtin" ? "内置" : "导入";
        name.appendChild(source);
        button.append(swatch, name);
        button.addEventListener("click", function applyOnClick() {
            handleApplySkin(skin.id);
        });
        container.appendChild(button);
    });
}

async function handleApplySkin(skinId) {
    try {
        const skin = await apiCall("get_skin", skinId);
        applySkinDraft(skin);
        showToast("皮肤已应用", "info");
    } catch (error) {
        showToast(error.message, "error");
    }
}

function applySkinDraft(skin) {
    if (!STATE.draft) {
        return;
    }
    STATE.draft.appearance = deepClone(skin.appearance);
    STATE.draft.elements = deepClone(skin.elements);
    if (skin.window && skin.window.width && skin.window.height) {
        STATE.draft.window.width = skin.window.width;
        STATE.draft.window.height = skin.window.height;
    }
    STATE.selectedElementId = STATE.draft.elements[0] ? STATE.draft.elements[0].id : null;
    renderAll();
}

async function handleImportSkin() {
    try {
        const skin = await apiCall("select_skin_file");
        if (!skin) {
            return;
        }
        applySkinDraft(skin);
        showToast("皮肤已应用", "info");
    } catch (error) {
        showToast(error.message, "error");
    }
}

async function handleExportSkin() {
    try {
        const payload = {
            name: "我的皮肤",
            appearance: pickAppearance(STATE.draft.appearance),
            elements: STATE.draft.elements.map(pickElement),
            window: { width: STATE.draft.window.width, height: STATE.draft.window.height },
        };
        const result = await apiCall("export_skin_file", payload);
        if (result) {
            showToast("皮肤已导出", "success");
        }
    } catch (error) {
        showToast(error.message, "error");
    }
}

function getSlogans() {
    if (!STATE.draft.content || !Array.isArray(STATE.draft.content.encouragements)) {
        STATE.draft.content = STATE.draft.content || {};
        STATE.draft.content.encouragements = [];
    }
    return STATE.draft.content.encouragements;
}

function renderSloganLibrary() {
    const container = document.getElementById("edit-slogan-list");
    if (!container || !STATE.draft) {
        return;
    }
    const slogans = getSlogans();
    container.replaceChildren();
    document.getElementById("edit-slogan-count").textContent = `${slogans.length} 条`;
    if (!slogans.length) {
        const empty = document.createElement("div");
        empty.className = "empty-hint";
        empty.textContent = "暂无标语";
        container.appendChild(empty);
        return;
    }
    slogans.forEach(function renderSlogan(text, index) {
        const item = document.createElement("div");
        item.className = "slogan-item";
        item.appendChild(makeIcon("quote"));
        const textNode = document.createElement("span");
        textNode.className = "slogan-item-text";
        textNode.textContent = text;
        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.className = "slogan-delete";
        deleteButton.title = "删除此标语";
        deleteButton.appendChild(makeIcon("trash"));
        deleteButton.addEventListener("click", function deleteOnClick() {
            slogans.splice(index, 1);
            renderSloganLibrary();
            updateDirtyState();
        });
        item.append(textNode, deleteButton);
        container.appendChild(item);
    });
}

function handleAddSlogan() {
    if (!STATE.draft) {
        return;
    }
    const input = document.getElementById("edit-slogan-input");
    const value = input.value.trim();
    if (!value) {
        showToast("请输入标语内容", "error");
        return;
    }
    const slogans = getSlogans();
    if (slogans.includes(value)) {
        showToast("这条标语已存在", "error");
        return;
    }
    if (slogans.length >= MAX_SLOGANS) {
        showToast(`标语数量不能超过 ${MAX_SLOGANS} 条`, "error");
        return;
    }
    slogans.push(value);
    input.value = "";
    renderSloganLibrary();
    updateDirtyState();
    input.focus();
}

function renderElementList() {
    const container = document.getElementById("element-list");
    container.replaceChildren();
    if (!STATE.draft || !STATE.draft.elements.length) {
        const empty = document.createElement("div");
        empty.className = "empty-hint";
        empty.textContent = "暂无元素";
        container.appendChild(empty);
        return;
    }
    STATE.draft.elements.forEach(function renderElementItem(element) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "element-item";
        if (element.id === STATE.selectedElementId) {
            button.classList.add("is-active");
        }
        button.appendChild(makeIcon(ELEMENT_ICONS[element.type] || "layers"));
        const text = document.createElement("span");
        text.textContent = element.name || ELEMENT_LABELS[element.type] || element.type;
        button.appendChild(text);
        button.addEventListener("click", function selectOnClick() {
            selectElement(element.id);
        });
        container.appendChild(button);
    });
}

function getSelectedElement() {
    if (!STATE.draft) {
        return null;
    }
    return STATE.draft.elements.find(function findElement(element) {
        return element.id === STATE.selectedElementId;
    }) || null;
}

function selectElement(elementId) {
    STATE.selectedElementId = elementId;
    renderElementList();
    renderInspector();
    updatePreview();
}

function renderInspector() {
    const container = document.getElementById("element-inspector");
    container.replaceChildren();
    const element = getSelectedElement();
    if (!element) {
        const empty = document.createElement("div");
        empty.className = "inspector-empty";
        empty.textContent = "未选择元素";
        container.appendChild(empty);
        return;
    }

    const head = document.createElement("div");
    head.className = "inspector-head";
    const title = document.createElement("h3");
    title.textContent = `${element.name || "元素"} · ${ELEMENT_LABELS[element.type] || element.type}`;
    const deleteButton = createButton("删除", "ghost danger-text", "trash");
    deleteButton.addEventListener("click", function deleteOnClick() {
        handleDeleteElement(element.id);
    });
    head.append(title, deleteButton);

    const grid = document.createElement("div");
    grid.className = "inspector-grid";

    const nameInput = document.createElement("input");
    nameInput.type = "text";
    nameInput.value = element.name || "";
    nameInput.addEventListener("input", function onNameChange() {
        element.name = nameInput.value;
        title.textContent = `${element.name || element.type} · ${ELEMENT_LABELS[element.type] || element.type}`;
        renderElementList();
        updateDirtyState();
    });
    grid.appendChild(createField("名称", nameInput, true));

    if (element.type === "text") {
        const contentInput = document.createElement("textarea");
        contentInput.value = element.content || "";
        contentInput.addEventListener("input", function onContentChange() {
            element.content = contentInput.value;
            updatePreview();
            updateDirtyState();
        });
        grid.appendChild(createField("内容", contentInput, true));
    }

    if (element.type === "image") {
        const imageRow = document.createElement("div");
        imageRow.className = "field field-full";
        const label = document.createElement("span");
        label.textContent = "图片";
        const preview = document.createElement("div");
        preview.className = "image-preview";
        if (element.image_url) {
            preview.style.backgroundImage = `url("${element.image_url}")`;
        } else {
            preview.classList.add("is-empty");
        }
        const pickButton = createButton("选择图片", "ghost", "image");
        pickButton.addEventListener("click", function pickImage() {
            handlePickElementImage(element);
        });
        imageRow.append(label, preview, pickButton);
        grid.appendChild(imageRow);
    }

    const xInput = createNumberInput(element.x, 0, 100, 0.1);
    xInput.id = "element-x";
    xInput.addEventListener("input", function onXChange() {
        element.x = clamp(Number(xInput.value), 0, 100);
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("X (%)", xInput));

    const yInput = createNumberInput(element.y, 0, 100, 0.1);
    yInput.id = "element-y";
    yInput.addEventListener("input", function onYChange() {
        element.y = clamp(Number(yInput.value), 0, 100);
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("Y (%)", yInput));

    const widthInput = createNumberInput(element.width || 0, 0, 100, 0.1);
    widthInput.addEventListener("input", function onWidthChange() {
        element.width = clamp(Number(widthInput.value), 0, 100);
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("宽度 (%)", widthInput));

    const heightInput = createNumberInput(element.height || 0, 0, 100, 0.1);
    heightInput.addEventListener("input", function onHeightChange() {
        element.height = clamp(Number(heightInput.value), 0, 100);
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("高度 (%)", heightInput));

    if (element.type === "image") {
        const fitSelect = createSelect(
            [
                { value: "contain", label: "完整显示" },
                { value: "cover", label: "填满裁切" },
            ],
            element.object_fit || "contain",
            function onFitChange(event) {
                element.object_fit = event.target.value;
                updatePreview();
                updateDirtyState();
            },
        );
        grid.appendChild(createField("填充", fitSelect));
    } else {
        const fontSizeInput = createNumberInput(element.font_size, 8, 400, 1);
        fontSizeInput.addEventListener("input", function onFontSizeChange() {
            element.font_size = clamp(Number(fontSizeInput.value), 8, 400);
            updatePreview();
            updateDirtyState();
        });
        grid.appendChild(createField("字号", fontSizeInput));

        const weightSelect = createSelect(WEIGHT_OPTIONS, element.weight, function onWeightChange(event) {
            element.weight = Number(event.target.value);
            updatePreview();
            updateDirtyState();
        });
        grid.appendChild(createField("字重", weightSelect));

        const fontSelect = createSelect(FONT_OPTIONS, element.font_family, function onFontChange(event) {
            element.font_family = event.target.value;
            updatePreview();
            updateDirtyState();
        });
        grid.appendChild(createField("字体", fontSelect, true));

        const colorInput = createColorInput(element.color || "#e2e8f0");
        colorInput.addEventListener("input", function onColorChange() {
            element.color = colorInput.value;
            updatePreview();
            updateDirtyState();
        });
        grid.appendChild(createField("颜色", colorInput));

        const alignSelect = createSelect(
            [
                { value: "left", label: "左对齐" },
                { value: "center", label: "居中" },
                { value: "right", label: "右对齐" },
            ],
            element.align || "left",
            function onAlignChange(event) {
                element.align = event.target.value;
                updatePreview();
                updateDirtyState();
            },
        );
        grid.appendChild(createField("对齐", alignSelect));
    }

    const opacityInput = createRangeInput(element.opacity ?? 1, 0.05, 1, 0.01);
    opacityInput.addEventListener("input", function onOpacityChange() {
        element.opacity = Number(opacityInput.value);
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("透明度", opacityInput));

    const zIndexInput = createNumberInput(element.z_index ?? 10, 0, 999, 1);
    zIndexInput.addEventListener("input", function onZIndexChange() {
        element.z_index = clamp(Number(zIndexInput.value), 0, 999);
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("层级", zIndexInput));

    const visibleSwitch = createSwitch(Boolean(element.visible), function onVisibleChange(event) {
        element.visible = event.target.checked;
        updatePreview();
        updateDirtyState();
    });
    grid.appendChild(createField("显示", visibleSwitch));

    container.append(head, grid);
}

async function handlePickElementImage(element) {
    try {
        const imageInfo = await apiCall("select_image");
        if (!imageInfo) {
            return;
        }
        element.image_path = imageInfo.path;
        element.image_url = imageInfo.data_url;
        if (!element.width) {
            element.width = 28;
        }
        if (!element.height) {
            element.height = 28;
        }
        renderInspector();
        updatePreview();
        updateDirtyState();
    } catch (error) {
        showToast(error.message, "error");
    }
}

function handleDeleteElement(elementId) {
    if (!STATE.draft) {
        return;
    }
    const index = STATE.draft.elements.findIndex(function findElement(element) {
        return element.id === elementId;
    });
    if (index < 0) {
        return;
    }
    STATE.draft.elements.splice(index, 1);
    const nextElement = STATE.draft.elements[index] || STATE.draft.elements[index - 1] || null;
    STATE.selectedElementId = nextElement ? nextElement.id : null;
    renderElementList();
    renderInspector();
    updatePreview();
    updateDirtyState();
}

async function handleAddElement(elementType) {
    if (!STATE.draft) {
        return;
    }
    let imageInfo = null;
    if (elementType === "image") {
        try {
            imageInfo = await apiCall("select_image");
            if (!imageInfo) {
                return;
            }
        } catch (error) {
            showToast(error.message, "error");
            return;
        }
    }

    const count = STATE.draft.elements.length;
    const element = {
        id: `element-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
        name: ELEMENT_LABELS[elementType] || "元素",
        type: elementType,
        content: elementType === "text" ? "新文本" : "",
        x: clamp(10 + (count % 5) * 6, 0, 100),
        y: clamp(10 + (count % 5) * 8, 0, 100),
        width: elementType === "image" ? 28 : (elementType === "encouragement" ? 70 : 0),
        height: elementType === "image" ? 28 : 0,
        font_size: elementType === "days" ? 120 : (elementType === "text" ? 32 : 20),
        font_family: STATE.draft.appearance.font_family,
        color: elementType === "days"
            ? STATE.draft.appearance.accent_color
            : STATE.draft.appearance.text_color,
        weight: elementType === "days" ? 800 : 600,
        align: "left",
        opacity: 1,
        visible: true,
        z_index: 10 + count,
        object_fit: "contain",
        image_path: imageInfo ? imageInfo.path : "",
        image_url: imageInfo ? imageInfo.data_url : "",
    };
    STATE.draft.elements.push(element);
    STATE.selectedElementId = element.id;
    renderElementList();
    renderInspector();
    updatePreview();
    updateDirtyState();
}

function buildPayload() {
    return {
        appearance: pickAppearance(STATE.draft.appearance),
        window: {
            width: Number(STATE.draft.window.width),
            height: Number(STATE.draft.window.height),
            x: STATE.draft.window.x,
            y: STATE.draft.window.y,
            opacity: Number(STATE.draft.window.opacity),
            always_bottom: Boolean(STATE.draft.window.always_bottom),
            resizable: Boolean(STATE.draft.window.resizable),
        },
        elements: STATE.draft.elements.map(pickElement),
        schedule: deepClone(STATE.draft.schedule),
        content: deepClone(STATE.draft.content),
        exam: deepClone(STATE.draft.exam),
    };
}

function pickAppearance(appearance) {
    return {
        background_type: appearance.background_type,
        background_color: appearance.background_color,
        background_image: appearance.background_image || "",
        background_overlay: Number(appearance.background_overlay),
        text_color: appearance.text_color,
        accent_color: appearance.accent_color,
        font_family: appearance.font_family,
        show_branding: Boolean(appearance.show_branding),
    };
}

function pickElement(element) {
    return {
        id: element.id,
        name: element.name,
        type: element.type,
        content: element.content || "",
        x: Number(element.x),
        y: Number(element.y),
        width: Number(element.width || 0),
        height: Number(element.height || 0),
        font_size: Number(element.font_size),
        font_family: element.font_family,
        color: element.color,
        weight: Number(element.weight),
        align: element.align,
        opacity: Number(element.opacity),
        visible: Boolean(element.visible),
        z_index: Number(element.z_index),
        object_fit: element.object_fit || "contain",
        image_path: element.image_path || "",
    };
}

function isDirty() {
    return Boolean(STATE.draft) && JSON.stringify(buildPayload()) !== STATE.initialDraftJson;
}

function updateDirtyState() {
    const node = document.getElementById("dirty-state");
    if (!node) {
        return;
    }
    const dirty = isDirty();
    node.textContent = dirty ? "未保存" : "已保存";
    node.classList.toggle("is-dirty", dirty);
}

function handlePreviewMouseDown(event) {
    if (event.button !== 0 || !STATE.draft) {
        return;
    }
    if (STATE.previewMode === "hand") {
        event.preventDefault();
        STATE.panning = true;
        STATE.panStartX = event.clientX;
        STATE.panStartY = event.clientY;
        STATE.panOriginX = STATE.panX;
        STATE.panOriginY = STATE.panY;
        document.getElementById("preview-viewport").classList.add("is-panning");
        document.addEventListener("mousemove", onPanMove);
        document.addEventListener("mouseup", stopPan, { once: true });
        return;
    }
    const target = event.target.closest(".stage-element");
    if (!target) {
        return;
    }
    const elementId = target.dataset.elementId;
    const element = STATE.draft.elements.find(function findElement(item) {
        return item.id === elementId;
    });
    if (!element) {
        return;
    }
    event.preventDefault();
    event.stopPropagation();
    selectElement(elementId);
    const previewStage = document.getElementById("preview-stage");
    STATE.dragElement.active = true;
    STATE.dragElement.startX = event.clientX;
    STATE.dragElement.startY = event.clientY;
    STATE.dragElement.elementX = Number(element.x);
    STATE.dragElement.elementY = Number(element.y);
    STATE.dragElement.rect = previewStage.getBoundingClientRect();
    STATE.dragElement.elementId = elementId;
    document.addEventListener("mousemove", onPreviewMouseMove);
    document.addEventListener("mouseup", stopPreviewDrag, { once: true });
}

function onPanMove(event) {
    if (!STATE.panning) {
        return;
    }
    const limits = getPanLimits();
    STATE.panX = clamp(STATE.panOriginX + (event.clientX - STATE.panStartX), -limits.maxX, limits.maxX);
    STATE.panY = clamp(STATE.panOriginY + (event.clientY - STATE.panStartY), -limits.maxY, limits.maxY);
    applyPan();
}

function stopPan() {
    STATE.panning = false;
    document.getElementById("preview-viewport").classList.remove("is-panning");
    document.removeEventListener("mousemove", onPanMove);
}

function onPreviewMouseMove(event) {
    if (!STATE.dragElement.active) {
        return;
    }
    const element = STATE.draft.elements.find(function findElement(item) {
        return item.id === STATE.dragElement.elementId;
    });
    if (!element) {
        return;
    }
    const rect = STATE.dragElement.rect;
    const nextX = clamp(STATE.dragElement.elementX + ((event.clientX - STATE.dragElement.startX) / rect.width) * 100, 0, 100);
    const nextY = clamp(STATE.dragElement.elementY + ((event.clientY - STATE.dragElement.startY) / rect.height) * 100, 0, 100);
    element.x = Math.round(nextX * 100) / 100;
    element.y = Math.round(nextY * 100) / 100;
    const node = Array.from(document.querySelectorAll("#preview-stage .stage-element")).find(function findNode(item) {
        return item.dataset.elementId === element.id;
    });
    if (node) {
        node.style.left = `${element.x}%`;
        node.style.top = `${element.y}%`;
    }
    const xInput = document.getElementById("element-x");
    const yInput = document.getElementById("element-y");
    if (xInput) {
        xInput.value = element.x;
    }
    if (yInput) {
        yInput.value = element.y;
    }
    STATE.suppressClick = true;
    updateDirtyState();
}

function stopPreviewDrag() {
    STATE.dragElement.active = false;
    document.removeEventListener("mousemove", onPreviewMouseMove);
    setTimeout(function clearSuppress() {
        STATE.suppressClick = false;
    }, 0);
}

function handlePreviewClick(event) {
    if (STATE.suppressClick || STATE.previewMode === "hand") {
        return;
    }
    if (event.target === document.getElementById("preview-stage")) {
        STATE.selectedElementId = null;
        renderElementList();
        renderInspector();
        updatePreview();
    }
}

function handleSave() {
    if (!STATE.draft) {
        return;
    }
    const previousOpacity = Number(STATE.windowConfig.opacity ?? 1);
    const nextOpacity = Number(STATE.draft.window.opacity ?? 1);
    if (
        nextOpacity <= OPACITY_WARNING_THRESHOLD
        && Math.abs(nextOpacity - previousOpacity) > 0.001
    ) {
        openConfirmModal(
            "窗口过于透明",
            `透明度将保存为 ${Math.round(nextOpacity * 100)}%，可能难以找到右上角按钮。保存后 5 秒内可在主界面撤销。`,
            "仍然保存",
            performSave,
        );
        return;
    }
    performSave();
}

async function performSave() {
    if (!STATE.draft) {
        return;
    }
    try {
        const state = await apiCall("save_settings", buildPayload());
        STATE.appearance = state.appearance;
        STATE.windowConfig = state.window;
        STATE.elements = state.elements;
        STATE.schedule = state.schedule;
        STATE.content = state.content;
        STATE.exam = state.exam;
        STATE.skins = state.skins || STATE.skins;
        initializeDraft(STATE.selectedElementId);
        renderAll();
        await apiCall("back_to_settings");
    } catch (error) {
        showToast(error.message, "error");
    }
}

function handleCancel() {
    if (!isDirty()) {
        backToSettings();
        return;
    }
    openConfirmModal("放弃未保存的修改？", "未保存的修改将丢失。", "放弃", function confirmLeave() {
        backToSettings();
    });
}

async function backToSettings() {
    try {
        await apiCall("back_to_settings");
    } catch (error) {
        showToast(error.message, "error");
    }
}
