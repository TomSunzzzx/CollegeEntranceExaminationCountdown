"use strict";

const C = window.APP_COMMON;
const {
    apiCall,
    reportClientError,
    showToast,
    closeModal,
    openModalShell,
    createButton,
    createPasswordField,
} = C;

const STATE = {
    initialized: false,
    isStarting: false,
    eventsBound: false,
    app: null,
    appearance: null,
    windowConfig: null,
    designWidth: 0,
    designHeight: 0,
    maximized: false,
    elements: [],
    countdown: null,
    encouragement: "",
    hasPassword: false,
    securityError: "",
    lastDays: null,
    ticker: null,
    modal: null,
    setupOpen: false,
    mainHover: false,
    modalActive: false,
    opacityUndoTimer: null,
    opacityUndoCountdown: null,
    opacityUndoNode: null,
};

window.appEvents = {
    requestClose: function requestClose() {
        handleCloseClick();
    },
    onReopened: function onReopened() {
        handleReopened();
    },
    onSettingsSaved: function onSettingsSaved() {
        handleSettingsSaved();
    },
    onOpacityUndo: function onOpacityUndo(previous, seconds) {
        if (previous && typeof previous === "object") {
            seconds = previous.seconds;
            previous = previous.previous;
        }
        showOpacityUndo(previous, seconds);
    },
};

function startBootstrap() {
    if (STATE.initialized || STATE.isStarting) {
        return;
    }
    if (window.pywebview && window.pywebview.api) {
        bootstrap();
        return;
    }
    setTimeout(startBootstrap, 100);
}

document.addEventListener("pywebviewready", startBootstrap);
window.addEventListener("DOMContentLoaded", function onDomReady() {
    setTimeout(startBootstrap, 80);
});
setTimeout(startBootstrap, 300);

async function bootstrap() {
    if (STATE.initialized || STATE.isStarting) {
        return;
    }
    STATE.isStarting = true;
    try {
        const state = await apiCall("get_bootstrap_state");
        bindStaticEventsOnce();
        applyState(state);
        startTicker();
        STATE.initialized = true;
        await refreshWindowState();
        updateDesignSize();
        renderMain();
        if (STATE.securityError) {
            openSecurityAlert();
        } else if (!state.has_password) {
            openSetupPasswordModal();
        }
    } catch (error) {
        showFatalError(error);
    } finally {
        STATE.isStarting = false;
    }
}

function applyState(state) {
    STATE.app = state.app || STATE.app;
    STATE.appearance = state.appearance || STATE.appearance;
    STATE.windowConfig = state.window || STATE.windowConfig;
    STATE.elements = state.elements || [];
    STATE.countdown = state.countdown || STATE.countdown;
    STATE.encouragement = state.encouragement || "";
    STATE.hasPassword = Boolean(state.has_password);
    STATE.securityError = state.security_error || "";
    renderMain();
}

function renderMain() {
    if (!STATE.appearance) {
        return;
    }
    const contentScale = computeContentScale();
    const stage = document.getElementById("main-stage");
    window.APP_RENDER.applyAppearance(stage, STATE.appearance);
    window.APP_RENDER.renderStageElements(stage, {
        elements: STATE.elements,
        countdown: STATE.countdown,
        encouragement: STATE.encouragement,
        interactive: false,
        lastDays: STATE.lastDays,
        fontScale: contentScale,
    });
    const mainView = document.getElementById("main-view");
    mainView.classList.toggle("theme-light", C.isLightColor(STATE.appearance.background_color));
    renderBranding(contentScale);
    STATE.lastDays = STATE.countdown ? STATE.countdown.days : null;
}

function updateDesignSize() {
    if (!STATE.windowConfig) {
        return;
    }
    const dpr = window.devicePixelRatio || 1;
    const configWidth = Math.max(1, Number(STATE.windowConfig.width) || 960);
    const configHeight = Math.max(1, Number(STATE.windowConfig.height) || 560);
    if (STATE.maximized) {
        STATE.designWidth = Math.max(1, configWidth / dpr);
        STATE.designHeight = Math.max(1, configHeight / dpr);
    } else {
        STATE.designWidth = Math.max(1, window.innerWidth);
        STATE.designHeight = Math.max(1, window.innerHeight);
    }
}

function computeContentScale() {
    if (!STATE.designWidth || !STATE.designHeight) {
        return 1;
    }
    const widthScale = window.innerWidth / STATE.designWidth;
    const heightScale = window.innerHeight / STATE.designHeight;
    return Math.max(0.1, Math.min(widthScale, heightScale));
}

function renderBranding(contentScale) {
    const branding = document.getElementById("branding");
    const scale = Math.max(0.1, Number(contentScale) || 1);
    branding.style.fontSize = `${11 * scale}px`;
    branding.style.gap = `${6 * scale}px`;
    branding.style.setProperty("--branding-scale", scale);
    window.APP_RENDER.renderBranding(
        branding,
        STATE.appearance,
    );
}

function startTicker() {
    if (STATE.ticker) {
        clearInterval(STATE.ticker);
    }
    STATE.ticker = setInterval(refreshDashboard, 30000);
    window.addEventListener("visibilitychange", function onVisibilityChange() {
        if (!document.hidden) {
            refreshDashboard();
        }
    });
}

async function refreshDashboard() {
    try {
        const data = await apiCall("get_dashboard");
        STATE.countdown = data.countdown;
        STATE.encouragement = data.encouragement;
        renderMain();
    } catch (error) {
        reportClientError(error);
    }
}

async function handleSettingsSaved() {
    try {
        const state = await apiCall("get_bootstrap_state");
        applyState(state);
        await refreshWindowState();
        updateDesignSize();
        renderMain();
        await refreshDashboard();
    } catch (error) {
        reportClientError(error);
    }
}

function handleReopened() {
    refreshDashboard();
    showToast("已恢复显示", "info");
}

function bindStaticEventsOnce() {
    if (STATE.eventsBound) {
        return;
    }
    STATE.eventsBound = true;

    bindSettingsMenu();
    document.getElementById("btn-about").addEventListener("click", openAboutModal);
    document.getElementById("btn-temp-close").addEventListener("click", handleTempClose);
    document.getElementById("btn-close").addEventListener("click", handleCloseClick);
    document.getElementById("btn-maximize").addEventListener("click", handleToggleMaximize);
    document.getElementById("btn-github").addEventListener("click", function openGithub() {
        openExternal(STATE.app ? STATE.app.website : "https://xili-ai.github.io/");
    });

    window.addEventListener("error", function onWindowError(event) {
        reportClientError(event.error || new Error(event.message));
    });
    window.addEventListener("unhandledrejection", function onUnhandledRejection(event) {
        reportClientError(event.reason || new Error("未处理的异步错误"));
    });

    document.documentElement.addEventListener("mouseenter", function onMouseEnter() {
        setMainHover(true);
    });
    document.documentElement.addEventListener("mouseleave", function onMouseLeave() {
        setMainHover(false);
    });
    document.addEventListener("app:modal-state", function onModalState(event) {
        STATE.modalActive = Boolean(event.detail && event.detail.open);
        applyMainOpacity();
        apiCall("set_main_modal_state", STATE.modalActive).catch(reportClientError);
    });
    let resizeFrame = 0;
    window.addEventListener("resize", function onWindowResize() {
        if (resizeFrame) {
            cancelAnimationFrame(resizeFrame);
        }
        resizeFrame = requestAnimationFrame(function renderAfterResize() {
            resizeFrame = 0;
            renderMain();
        });
    });
}

async function setMainHover(focused) {
    STATE.mainHover = focused;
    await applyMainOpacity();
}

async function applyMainOpacity() {
    const shouldBeOpaque = STATE.mainHover || STATE.modalActive;
    try {
        await apiCall("set_main_opacity_hover", shouldBeOpaque);
    } catch (error) {
        reportClientError(error);
    }
}

function showOpacityUndo(previous, seconds) {
    hideOpacityUndo();
    const duration = Math.max(1, Number(seconds) || 5);
    const node = document.createElement("div");
    node.className = "undo-toast";
    const text = document.createElement("span");
    text.textContent = `透明度已保存，${duration} 秒内可撤销`;
    const button = createButton("撤销", "ghost", "refresh");
    button.addEventListener("click", async function undoOpacity() {
        hideOpacityUndo();
        try {
            await apiCall("restore_opacity", previous);
            STATE.mainHover = false;
            await applyMainOpacity();
            showToast("透明度已恢复", "success");
        } catch (error) {
            showToast(error.message, "error");
        }
    });
    node.append(text, button);
    document.getElementById("undo-root").appendChild(node);
    STATE.opacityUndoNode = node;
    let remaining = duration;
    STATE.opacityUndoCountdown = setInterval(function updateCountdown() {
        remaining -= 1;
        if (remaining <= 0) {
            hideOpacityUndo();
            return;
        }
        text.textContent = `透明度已保存，${remaining} 秒内可撤销`;
    }, 1000);
    STATE.opacityUndoTimer = setTimeout(function finishUndoWindow() {
        hideOpacityUndo();
    }, duration * 1000);
}

function hideOpacityUndo() {
    if (STATE.opacityUndoTimer) {
        clearTimeout(STATE.opacityUndoTimer);
        STATE.opacityUndoTimer = null;
    }
    if (STATE.opacityUndoCountdown) {
        clearInterval(STATE.opacityUndoCountdown);
        STATE.opacityUndoCountdown = null;
    }
    if (STATE.opacityUndoNode) {
        STATE.opacityUndoNode.remove();
        STATE.opacityUndoNode = null;
    }
}

async function refreshWindowState() {
    try {
        const state = await apiCall("get_window_state");
        STATE.maximized = Boolean(state.maximized);
        updateMaximizeButton(STATE.maximized);
    } catch (error) {
        reportClientError(error);
    }
}

function updateMaximizeButton(isMaximized) {
    const button = document.getElementById("btn-maximize");
    if (!button) {
        return;
    }
    const icon = button.querySelector("use");
    if (icon) {
        icon.setAttribute("href", isMaximized ? "#icon-restore" : "#icon-maximize");
    }
    button.title = isMaximized ? "还原" : "最大化";
    button.setAttribute("aria-label", button.title);
}

function bindSettingsMenu() {
    const menu = document.getElementById("settings-menu");
    const trigger = document.getElementById("btn-settings");
    trigger.addEventListener("click", function toggleSettingsMenu(event) {
        event.stopPropagation();
        setSettingsMenuOpen(!menu.classList.contains("is-open"));
    });
    menu.addEventListener("mouseenter", function openMenu() {
        setSettingsMenuOpen(true);
    });
    menu.addEventListener("mouseleave", function closeMenu() {
        setSettingsMenuOpen(false);
    });
    document.querySelectorAll(".toolbar-menu-item").forEach(function bindMenuItem(button) {
        button.addEventListener("click", function onMenuItemClick() {
            setSettingsMenuOpen(false);
            handleSettingsPage(button.dataset.settingsPage);
        });
    });
    document.addEventListener("click", function closeMenuOnOutside(event) {
        if (!menu.contains(event.target)) {
            setSettingsMenuOpen(false);
        }
    });
    document.addEventListener("keydown", function closeMenuOnEscape(event) {
        if (event.key === "Escape") {
            setSettingsMenuOpen(false);
        }
    });
}

function setSettingsMenuOpen(isOpen) {
    const menu = document.getElementById("settings-menu");
    const trigger = document.getElementById("btn-settings");
    if (!menu || !trigger) {
        return;
    }
    menu.classList.toggle("is-open", isOpen);
    trigger.setAttribute("aria-expanded", String(isOpen));
}

async function handleSettingsPage(page) {
    if (page === "about") {
        openAboutModal();
        return;
    }
    if (STATE.securityError) {
        openSecurityAlert();
        return;
    }
    if (!STATE.hasPassword) {
        openSetupPasswordModal(page);
        return;
    }
    openPasswordModal({
        title: "输入管理密码",
        submitLabel: "打开",
        onSubmit: async function submitSettings(password) {
            await apiCall("open_settings_page", page, password);
            closeModal();
        },
    });
}

function openSecurityAlert() {
    if (!STATE.securityError) {
        return;
    }
    const shell = openModalShell("安全配置损坏", "", true);
    const content = document.createElement("div");
    content.className = "about-modal";
    const message = document.createElement("p");
    message.textContent = STATE.securityError;
    const command = document.createElement("p");
    command.className = "about-path";
    command.textContent = "恢复命令：.\\.venv\\Scripts\\python.exe main.py --reset-security";
    content.append(message, command);
    const actions = document.createElement("div");
    actions.className = "modal-actions";
    const locationButton = createButton("打开程序位置", "ghost", "monitor");
    locationButton.addEventListener("click", openAppLocation);
    const closeButton = createButton("知道了", "primary");
    closeButton.addEventListener("click", closeModal);
    actions.append(locationButton, closeButton);
    shell.form.append(content, actions);
}

function openAboutModal() {
    const shell = openModalShell("关于本软件", "", true);
    shell.card.classList.add("about-dialog-card");
    const content = document.createElement("div");
    content.className = "about-modal";
    const title = document.createElement("h3");
    title.textContent = `高考倒计时 v${STATE.app ? STATE.app.version : "2.1.0"}`;
    const appPath = STATE.app && STATE.app.path ? STATE.app.path : "";
    const lines = [
        "面向高考的一体机倒计时展示工具",
        "作者：孙培煊 · 邮箱：2979987115@qq.com",
        "Copyright © 2026 苏州矽励科技有限公司",
        `运行路径：${appPath}`,
        "公司官网：https://xili-ai.github.io/",
    ];
    content.appendChild(title);
    lines.forEach(function appendLine(line) {
        const paragraph = document.createElement("p");
        paragraph.textContent = line;
        if (line.startsWith("运行路径：")) {
            paragraph.className = "about-path";
        }
        content.appendChild(paragraph);
    });
    const actions = document.createElement("div");
    actions.className = "modal-actions";
    const changelogButton = createButton("更新日志", "ghost", "clock");
    changelogButton.addEventListener("click", openChangelogModal);
    const locationButton = createButton("打开程序位置", "ghost", "monitor");
    locationButton.addEventListener("click", openAppLocation);
    const githubButton = createButton("打开公司官网", "ghost", "link");
    githubButton.addEventListener("click", function openGithubFromAbout() {
        openExternal(STATE.app ? STATE.app.website : "https://xili-ai.github.io/");
    });
    const closeButton = createButton("关闭", "primary");
    closeButton.addEventListener("click", closeModal);
    actions.append(changelogButton, locationButton, githubButton, closeButton);
    shell.form.append(content, actions);
}

async function openChangelogModal() {
    try {
        const notes = await apiCall("get_changelog");
        const shell = openModalShell("更新日志", "", true);
        shell.card.classList.add("changelog-card");
        const list = document.createElement("div");
        list.className = "changelog-list";
        (notes || []).forEach(function renderNote(note) {
            const section = document.createElement("section");
            section.className = "changelog-version";
            const heading = document.createElement("h3");
            heading.textContent = `v${note.version}`;
            if (note.title) {
                const subtitle = document.createElement("span");
                subtitle.textContent = note.title;
                heading.appendChild(subtitle);
            }
            const items = document.createElement("ul");
            (note.items || []).forEach(function renderItem(item) {
                const listItem = document.createElement("li");
                listItem.textContent = item;
                items.appendChild(listItem);
            });
            section.append(heading, items);
            list.appendChild(section);
        });
        const actions = document.createElement("div");
        actions.className = "modal-actions";
        const backButton = createButton("返回关于", "ghost", "chevron-left");
        backButton.addEventListener("click", function backToAbout() {
            openAboutModal();
        });
        const closeButton = createButton("关闭", "primary");
        closeButton.addEventListener("click", closeModal);
        actions.append(backButton, closeButton);
        shell.form.append(list, actions);
    } catch (error) {
        showToast(error.message, "error");
    }
}

async function openAppLocation() {
    try {
        await apiCall("open_app_location");
    } catch (error) {
        showToast(error.message, "error");
    }
}

async function handleTempClose() {
    try {
        const status = await apiCall("request_temporary_close");
        if (!status.allowed) {
            openTempCloseWarning(status.reason || "当前时段不可临时关闭");
            return;
        }
        const result = await apiCall("temporary_close");
        showToast(`已临时关闭，${C.formatTime(result.reopen_at)} 自动恢复`, "success", 2400);
    } catch (error) {
        showToast(error.message, "error");
    }
}

function openTempCloseWarning(message) {
    const shell = openModalShell("无法临时关闭", message, true);
    const actions = document.createElement("div");
    actions.className = "modal-actions";
    const closeButton = createButton("知道了", "primary");
    closeButton.addEventListener("click", closeModal);
    actions.appendChild(closeButton);
    shell.form.appendChild(actions);
}

async function handleCloseClick() {
    if (STATE.securityError) {
        try {
            await apiCall("close_app", "");
            showToast("正在关闭", "info", 1200);
        } catch (error) {
            showToast(error.message, "error");
        }
        return;
    }
    if (!STATE.hasPassword) {
        openSetupPasswordModal();
        return;
    }
    openPasswordModal({
        title: "输入管理密码",
        submitLabel: "关闭",
        onSubmit: async function submitClose(password) {
            await apiCall("close_app", password);
            closeModal();
            showToast("正在关闭", "info", 1200);
        },
    });
}

async function handleToggleMaximize() {
    try {
        const result = await apiCall("toggle_maximize_window");
        STATE.maximized = Boolean(result.maximized);
        updateMaximizeButton(STATE.maximized);
        requestAnimationFrame(function renderAfterToggle() {
            if (!STATE.maximized) {
                updateDesignSize();
            }
            renderMain();
        });
    } catch (error) {
        reportClientError(error);
    }
}

async function openExternal(url) {
    try {
        await apiCall("open_external_url", url);
    } catch (error) {
        showToast(error.message, "error");
    }
}

function openPasswordModal(options) {
    const shell = openModalShell(options.title, options.note, true);
    const field = createPasswordField("密码", "current-password");
    shell.form.appendChild(field.wrap);
    const errorNode = document.createElement("div");
    errorNode.className = "modal-error";
    shell.form.appendChild(errorNode);
    const actions = document.createElement("div");
    actions.className = "modal-actions";
    const cancelButton = createButton("取消", "ghost");
    cancelButton.addEventListener("click", closeModal);
    const submitButton = createButton(options.submitLabel || "确认", "primary");
    submitButton.type = "submit";
    actions.append(cancelButton, submitButton);
    shell.form.appendChild(actions);

    shell.form.addEventListener("submit", async function onSubmit(event) {
        event.preventDefault();
        errorNode.textContent = "";
        submitButton.disabled = true;
        try {
            await options.onSubmit(field.input.value);
        } catch (error) {
            errorNode.textContent = error.message;
        } finally {
            submitButton.disabled = false;
        }
    });
    field.input.focus();
}

function openSetupPasswordModal(afterPage) {
    if (STATE.setupOpen) {
        return;
    }
    const shell = openModalShell("设置管理密码", "进入设置、临时关闭和关闭程序都需要此密码。", false);
    STATE.setupOpen = true;
    const newField = createPasswordField("新密码", "new-password");
    newField.input.placeholder = "至少 6 位";
    const confirmField = createPasswordField("确认密码", "confirm-password");
    const errorNode = document.createElement("div");
    errorNode.className = "modal-error";
    const actions = document.createElement("div");
    actions.className = "modal-actions";
    const exitButton = createButton("退出", "ghost");
    exitButton.addEventListener("click", async function exitSetup() {
        try {
            await apiCall("exit_before_setup");
        } catch (error) {
            errorNode.textContent = error.message;
        }
    });
    const submitButton = createButton("保存密码", "primary");
    submitButton.type = "submit";
    actions.append(exitButton, submitButton);
    shell.form.append(newField.wrap, confirmField.wrap, errorNode, actions);

    shell.form.addEventListener("submit", async function onSubmit(event) {
        event.preventDefault();
        errorNode.textContent = "";
        if (newField.input.value.length < 6) {
            errorNode.textContent = "密码至少需要 6 位";
            return;
        }
        if (newField.input.value !== confirmField.input.value) {
            errorNode.textContent = "两次输入的密码不一致";
            return;
        }
        submitButton.disabled = true;
        const newPassword = newField.input.value;
        try {
            const state = await apiCall("set_password", newPassword, confirmField.input.value, "");
            STATE.hasPassword = Boolean(state.has_password);
            STATE.setupOpen = false;
            closeModal();
            showToast("管理密码已设置", "success");
            if (afterPage) {
                await apiCall("open_settings_page", afterPage, newPassword);
            }
        } catch (error) {
            if (STATE.setupOpen) {
                errorNode.textContent = error.message;
            } else {
                showToast(error.message, "error");
            }
        } finally {
            submitButton.disabled = false;
        }
    });
    newField.input.focus();
}

function showFatalError(error) {
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    const card = document.createElement("div");
    card.className = "modal-card";
    const title = document.createElement("h2");
    title.className = "modal-title";
    title.textContent = "启动失败";
    const message = document.createElement("p");
    message.className = "modal-note";
    message.textContent = error && error.message ? error.message : "无法连接本地界面桥接";
    card.append(title, message);
    backdrop.appendChild(card);
    document.getElementById("modal-root").appendChild(backdrop);
}
