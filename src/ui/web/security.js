"use strict";

const C = window.APP_COMMON;
const {
    apiCall,
    reportClientError,
    showToast,
    initWindowDrag,
} = C;

const STATE = {
    initialized: false,
    isStarting: false,
    eventsBound: false,
    hasPassword: false,
};

window.workspaceEvents = {
    onShown: function onShown() {
        refreshState();
    },
    requestClose: function requestClose() {
        backToSettings();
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
        STATE.hasPassword = Boolean(state.has_password);
        renderSecurityPanel();
        STATE.initialized = true;
        initWindowDrag({});
    } catch (error) {
        showToast(error.message, "error");
    } finally {
        STATE.isStarting = false;
    }
}

async function refreshState() {
    if (!STATE.initialized) {
        return;
    }
    try {
        const state = await apiCall("get_bootstrap_state");
        STATE.hasPassword = Boolean(state.has_password);
        document.getElementById("security-current-password").value = "";
        document.getElementById("security-new-password").value = "";
        document.getElementById("security-confirm-password").value = "";
        renderSecurityPanel();
    } catch (error) {
        reportClientError(error);
    }
}

function bindEventsOnce() {
    if (STATE.eventsBound) {
        return;
    }
    STATE.eventsBound = true;

    document.getElementById("btn-security-save").addEventListener("click", handleSavePassword);
    document.getElementById("btn-security-cancel").addEventListener("click", backToSettings);
    document.getElementById("btn-security-close").addEventListener("click", backToSettings);
    document.getElementById("security-confirm-password").addEventListener("keydown", function onEnter(event) {
        if (event.key === "Enter") {
            event.preventDefault();
            handleSavePassword();
        }
    });

    window.addEventListener("error", function onWindowError(event) {
        reportClientError(event.error || new Error(event.message));
    });
    window.addEventListener("unhandledrejection", function onUnhandledRejection(event) {
        reportClientError(event.reason || new Error("未处理的异步错误"));
    });
}

function renderSecurityPanel() {
    document.getElementById("security-title").textContent = STATE.hasPassword ? "修改密码" : "设置密码";
    document.getElementById("current-password-field").classList.toggle("is-hidden", !STATE.hasPassword);
    document.getElementById("security-error").textContent = "";
}

async function handleSavePassword() {
    const currentPassword = document.getElementById("security-current-password").value;
    const newPassword = document.getElementById("security-new-password").value;
    const confirmPassword = document.getElementById("security-confirm-password").value;
    const errorNode = document.getElementById("security-error");
    errorNode.textContent = "";

    if (newPassword.length < 6) {
        errorNode.textContent = "密码至少需要 6 位";
        return;
    }
    if (newPassword !== confirmPassword) {
        errorNode.textContent = "两次输入的密码不一致";
        return;
    }
    try {
        const state = await apiCall("set_password", newPassword, confirmPassword, currentPassword);
        STATE.hasPassword = Boolean(state.has_password);
        document.getElementById("security-current-password").value = "";
        document.getElementById("security-new-password").value = "";
        document.getElementById("security-confirm-password").value = "";
        renderSecurityPanel();
        showToast("密码已保存", "success");
        setTimeout(backToSettings, 500);
    } catch (error) {
        errorNode.textContent = error.message;
    }
}

async function backToSettings() {
    try {
        await apiCall("back_to_settings");
    } catch (error) {
        showToast(error.message, "error");
    }
}
