"use strict";

const C = window.APP_COMMON;
const {
    apiCall,
    reportClientError,
    showToast,
    openConfirmModal,
    deepClone,
    makeIcon,
    initWindowDrag,
} = C;

const STATE = {
    initialized: false,
    isStarting: false,
    eventsBound: false,
    draft: null,
    initialJson: "",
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
        loadSchedule(state.schedule);
        STATE.initialized = true;
        initWindowDrag({});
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
        loadSchedule(state.schedule);
    } catch (error) {
        reportClientError(error);
    }
}

function loadSchedule(scheduleData) {
    STATE.draft = deepClone(scheduleData || { normal_ranges: [], special: { enabled: false, dates: [], ranges: [] } });
    if (!Array.isArray(STATE.draft.normal_ranges)) {
        STATE.draft.normal_ranges = [];
    }
    if (!STATE.draft.special) {
        STATE.draft.special = { enabled: false, dates: [], ranges: [] };
    }
    if (!Array.isArray(STATE.draft.special.dates)) {
        STATE.draft.special.dates = [];
    }
    if (!Array.isArray(STATE.draft.special.ranges)) {
        STATE.draft.special.ranges = [];
    }
    STATE.initialJson = JSON.stringify(STATE.draft);
    renderAll();
}

function bindEventsOnce() {
    if (STATE.eventsBound) {
        return;
    }
    STATE.eventsBound = true;

    document.getElementById("btn-schedule-save").addEventListener("click", handleSave);
    document.getElementById("btn-schedule-cancel").addEventListener("click", handleCancel);
    document.getElementById("btn-schedule-close").addEventListener("click", handleCancel);
    document.getElementById("btn-add-normal-range").addEventListener("click", function addNormalRange() {
        if (!STATE.draft) return;
        STATE.draft.normal_ranges.push(["08:00", "08:45"]);
        renderRangeEditors();
    });
    document.getElementById("btn-add-special-range").addEventListener("click", function addSpecialRange() {
        if (!STATE.draft) return;
        STATE.draft.special.ranges.push(["08:00", "08:45"]);
        renderRangeEditors();
    });
    document.getElementById("special-enabled").addEventListener("change", function onSpecialEnabled(event) {
        if (!STATE.draft) return;
        STATE.draft.special.enabled = event.target.checked;
    });
    document.getElementById("btn-add-special-date").addEventListener("click", handleAddSpecialDate);

    window.addEventListener("error", function onWindowError(event) {
        reportClientError(event.error || new Error(event.message));
    });
    window.addEventListener("unhandledrejection", function onUnhandledRejection(event) {
        reportClientError(event.reason || new Error("未处理的异步错误"));
    });
}

function renderAll() {
    renderRangeEditors();
}

function renderRangeEditors() {
    if (!STATE.draft) {
        return;
    }
    renderRangeList(
        document.getElementById("normal-range-list"),
        STATE.draft.normal_ranges,
    );
    renderRangeList(
        document.getElementById("special-range-list"),
        STATE.draft.special.ranges,
    );
    document.getElementById("special-enabled").checked = Boolean(STATE.draft.special.enabled);
    renderDateList();
}

function renderRangeList(container, ranges) {
    container.replaceChildren();
    if (!ranges.length) {
        const empty = document.createElement("div");
        empty.className = "empty-hint";
        empty.textContent = "暂无时间段";
        container.appendChild(empty);
        return;
    }
    ranges.forEach(function renderRange(range, index) {
        const row = document.createElement("div");
        row.className = "range-row";
        const startInput = document.createElement("input");
        startInput.type = "time";
        startInput.value = normalizeTimeValue(range[0]);
        startInput.addEventListener("change", function onStartChange() {
            ranges[index][0] = startInput.value;
        });
        const arrow = document.createElement("span");
        arrow.className = "range-arrow";
        arrow.textContent = "→";
        const endInput = document.createElement("input");
        endInput.type = "time";
        endInput.value = normalizeTimeValue(range[1]);
        endInput.addEventListener("change", function onEndChange() {
            ranges[index][1] = endInput.value;
        });
        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.className = "range-delete";
        deleteButton.title = "删除时间段";
        deleteButton.appendChild(makeIcon("trash"));
        deleteButton.addEventListener("click", function deleteRange() {
            ranges.splice(index, 1);
            renderRangeEditors();
        });
        row.append(startInput, arrow, endInput, deleteButton);
        container.appendChild(row);
    });
}

function renderDateList() {
    const container = document.getElementById("special-date-list");
    container.replaceChildren();
    const dates = STATE.draft.special.dates;
    if (!dates.length) {
        const empty = document.createElement("div");
        empty.className = "empty-hint";
        empty.textContent = "暂无日期";
        container.appendChild(empty);
        return;
    }
    dates.forEach(function renderDate(dateValue, index) {
        const chip = document.createElement("span");
        chip.className = "date-chip";
        const text = document.createElement("span");
        text.textContent = dateValue;
        const removeButton = document.createElement("button");
        removeButton.type = "button";
        removeButton.title = "删除日期";
        removeButton.appendChild(makeIcon("close"));
        removeButton.addEventListener("click", function removeDate() {
            dates.splice(index, 1);
            renderDateList();
        });
        chip.append(text, removeButton);
        container.appendChild(chip);
    });
}

function handleAddSpecialDate() {
    if (!STATE.draft) {
        return;
    }
    const input = document.getElementById("special-date-input");
    const dateValue = input.value;
    if (!dateValue) {
        showToast("请选择日期", "error");
        return;
    }
    const dates = STATE.draft.special.dates;
    if (!dates.includes(dateValue)) {
        dates.push(dateValue);
        dates.sort();
    }
    input.value = "";
    renderDateList();
}

function normalizeTimeValue(value) {
    const text = String(value || "").trim();
    const parts = text.split(":");
    if (parts.length !== 2) {
        return "08:00";
    }
    return `${String(Number(parts[0])).padStart(2, "0")}:${String(Number(parts[1])).padStart(2, "0")}`;
}

function isDirty() {
    return Boolean(STATE.draft) && JSON.stringify(STATE.draft) !== STATE.initialJson;
}

async function handleSave() {
    if (!STATE.draft) {
        return;
    }
    try {
        const state = await apiCall("save_schedule", STATE.draft);
        loadSchedule(state.schedule);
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
