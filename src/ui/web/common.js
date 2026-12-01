"use strict";

window.APP_COMMON = (function buildCommon() {
    let activeModal = null;

    function deepClone(value) {
        return JSON.parse(JSON.stringify(value));
    }

    function clamp(value, minimum, maximum) {
        if (!Number.isFinite(Number(value))) {
            return minimum;
        }
        return Math.min(maximum, Math.max(minimum, Number(value)));
    }

    function isLightColor(hexColor) {
        const text = String(hexColor || "").replace("#", "");
        if (text.length !== 6) {
            return false;
        }
        const red = parseInt(text.slice(0, 2), 16);
        const green = parseInt(text.slice(2, 4), 16);
        const blue = parseInt(text.slice(4, 6), 16);
        const luminance = (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255;
        return luminance > 0.62;
    }

    function formatTime(isoValue) {
        if (!isoValue) {
            return "";
        }
        const dateValue = new Date(isoValue);
        if (Number.isNaN(dateValue.getTime())) {
            return String(isoValue);
        }
        return `${String(dateValue.getHours()).padStart(2, "0")}:${String(dateValue.getMinutes()).padStart(2, "0")}`;
    }

    function makeIcon(name) {
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
        use.setAttribute("href", `#icon-${name}`);
        svg.appendChild(use);
        return svg;
    }

    function createButton(label, className, iconName) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = className || "ghost";
        if (iconName) {
            button.appendChild(makeIcon(iconName));
        }
        if (label) {
            const text = document.createElement("span");
            text.textContent = label;
            button.appendChild(text);
        }
        return button;
    }

    function createField(labelText, control, fullWidth) {
        const label = document.createElement("label");
        label.className = `field${fullWidth ? " field-full" : ""}`;
        const text = document.createElement("span");
        text.textContent = labelText;
        label.appendChild(text);
        label.appendChild(control);
        return label;
    }

    function createNumberInput(value, minimum, maximum, step) {
        const input = document.createElement("input");
        input.type = "number";
        input.value = value;
        input.min = minimum;
        input.max = maximum;
        input.step = step;
        return input;
    }

    function createRangeInput(value, minimum, maximum, step) {
        const input = document.createElement("input");
        input.type = "range";
        input.value = value;
        input.min = minimum;
        input.max = maximum;
        input.step = step;
        return input;
    }

    function createColorInput(value) {
        const input = document.createElement("input");
        input.type = "color";
        input.value = value;
        return input;
    }

    function createSwitch(checked, onChange) {
        const input = document.createElement("input");
        input.type = "checkbox";
        input.className = "switch";
        input.checked = checked;
        input.addEventListener("change", onChange);
        return input;
    }

    function setSelectValue(select, value) {
        const hasOption = Array.from(select.options).some(function findOption(option) {
            return option.value === value;
        });
        if (!hasOption) {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = value;
            select.appendChild(option);
        }
        select.value = value;
    }

    function createSelect(options, value, onChange) {
        const select = document.createElement("select");
        options.forEach(function addOption(optionData) {
            const option = document.createElement("option");
            option.value = String(optionData.value);
            option.textContent = optionData.label;
            select.appendChild(option);
        });
        setSelectValue(select, String(value));
        select.addEventListener("change", onChange);
        return select;
    }

    async function apiCall(method, ...args) {
        const bridge = window.pywebview && window.pywebview.api;
        if (!bridge || typeof bridge[method] !== "function") {
            throw new Error("界面桥接尚未就绪");
        }
        try {
            const response = await bridge[method](...args);
            if (!response || response.code !== 200) {
                const error = new Error(response && response.message ? response.message : "操作失败");
                error.code = response ? response.code : 500;
                throw error;
            }
            return response.data;
        } catch (error) {
            if (error && error.code) {
                throw error;
            }
            throw new Error(error && error.message ? error.message : "操作失败");
        }
    }

    function reportClientError(error) {
        if (!window.pywebview || !window.pywebview.api) {
            return;
        }
        const message = error && error.message ? error.message : String(error);
        const stack = error && error.stack ? error.stack : "";
        apiCall("report_client_error", message, stack).catch(function ignoreReportError() {
            return undefined;
        });
    }

    function getToastRoot() {
        let root = document.getElementById("toast-root");
        if (!root) {
            root = document.createElement("div");
            root.id = "toast-root";
            root.className = "toast-root";
            document.body.appendChild(root);
        }
        return root;
    }

    function showToast(message, type, duration) {
        const toast = document.createElement("div");
        toast.className = `toast ${type || "info"}`;
        const iconName = type === "success" ? "check" : (type === "error" ? "alert" : "info");
        toast.appendChild(makeIcon(iconName));
        const text = document.createElement("span");
        text.textContent = message;
        toast.appendChild(text);
        getToastRoot().appendChild(toast);
        setTimeout(function removeToast() {
            toast.classList.add("is-leaving");
            setTimeout(function destroyToast() {
                toast.remove();
            }, 220);
        }, duration || 3000);
    }

    function getModalRoot() {
        let root = document.getElementById("modal-root");
        if (!root) {
            root = document.createElement("div");
            root.id = "modal-root";
            root.className = "modal-root";
            document.body.appendChild(root);
        }
        return root;
    }

    function notifyModalState(isOpen) {
        document.dispatchEvent(new CustomEvent("app:modal-state", {
            detail: { open: Boolean(isOpen) },
        }));
    }

    function closeModal(notify) {
        getModalRoot().replaceChildren();
        activeModal = null;
        if (notify !== false) {
            notifyModalState(false);
        }
    }

    function openModalShell(title, note, cancellable) {
        closeModal(false);
        const backdrop = document.createElement("div");
        backdrop.className = "modal-backdrop";
        const card = document.createElement("div");
        card.className = "modal-card";
        const titleNode = document.createElement("h2");
        titleNode.className = "modal-title";
        titleNode.textContent = title;
        card.appendChild(titleNode);
        if (note) {
            const noteNode = document.createElement("p");
            noteNode.className = "modal-note";
            noteNode.textContent = note;
            card.appendChild(noteNode);
        }
        const form = document.createElement("form");
        card.appendChild(form);
        backdrop.appendChild(card);
        getModalRoot().appendChild(backdrop);
        activeModal = { backdrop: backdrop, card: card, form: form, cancellable: Boolean(cancellable) };
        notifyModalState(true);
        return { backdrop: backdrop, card: card, form: form };
    }

    function openConfirmModal(title, message, confirmLabel, onConfirm) {
        const shell = openModalShell(title, message, true);
        const actions = document.createElement("div");
        actions.className = "modal-actions";
        const cancelButton = createButton("取消", "ghost");
        cancelButton.addEventListener("click", closeModal);
        const confirmButton = createButton(confirmLabel || "确认", "primary");
        confirmButton.addEventListener("click", function confirmOnClick() {
            closeModal();
            onConfirm();
        });
        actions.append(cancelButton, confirmButton);
        shell.form.appendChild(actions);
    }

    function createPasswordField(labelText, autocomplete) {
        const wrap = document.createElement("label");
        wrap.className = "field password-field";
        const label = document.createElement("span");
        label.textContent = labelText;
        const passwordWrap = document.createElement("div");
        passwordWrap.className = "password-wrap";
        const input = document.createElement("input");
        input.type = "password";
        input.autocomplete = autocomplete;
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "password-toggle";
        toggle.title = "显示密码";
        toggle.appendChild(makeIcon("eye"));
        toggle.addEventListener("click", function toggleVisibility() {
            const isPassword = input.type === "password";
            input.type = isPassword ? "text" : "password";
            toggle.replaceChildren(makeIcon(isPassword ? "eye-off" : "eye"));
            toggle.title = isPassword ? "隐藏密码" : "显示密码";
        });
        passwordWrap.append(input, toggle);
        wrap.append(label, passwordWrap);
        return { wrap: wrap, input: input };
    }

    function initWindowDrag(options) {
        const settings = options || {};
        const dragState = {
            active: false,
            startX: 0,
            startY: 0,
            windowX: 0,
            windowY: 0,
            nextX: 0,
            nextY: 0,
            frame: 0,
        };

        function isInteractive(target) {
            return Boolean(target.closest("button, input, select, textarea, a, .no-drag"));
        }

        async function startDrag(event) {
            if (event.button !== 0 || activeModal) {
                return;
            }
            if (isInteractive(event.target) || dragState.active) {
                return;
            }
            event.preventDefault();
            try {
                const bounds = await apiCall("get_window_bounds");
                dragState.active = true;
                dragState.startX = event.screenX;
                dragState.startY = event.screenY;
                dragState.windowX = bounds.x;
                dragState.windowY = bounds.y;
                document.addEventListener("mousemove", onDragMove);
                document.addEventListener("mouseup", stopDrag, { once: true });
            } catch (error) {
                reportClientError(error);
            }
        }

        function onDragMove(event) {
            if (!dragState.active) {
                return;
            }
            dragState.nextX = Math.round(dragState.windowX + (event.screenX - dragState.startX));
            dragState.nextY = Math.round(dragState.windowY + (event.screenY - dragState.startY));
            if (dragState.frame) {
                return;
            }
            dragState.frame = requestAnimationFrame(function moveFrame() {
                dragState.frame = 0;
                apiCall("move_window", dragState.nextX, dragState.nextY).catch(reportClientError);
            });
        }

        function stopDrag() {
            dragState.active = false;
            document.removeEventListener("mousemove", onDragMove);
            if (dragState.frame) {
                cancelAnimationFrame(dragState.frame);
                dragState.frame = 0;
            }
            apiCall("save_window_position").catch(reportClientError);
        }

        document.querySelectorAll("[data-drag-region]").forEach(function bindRegion(region) {
            region.addEventListener("mousedown", startDrag);
            region.addEventListener("dblclick", function onDoubleClick(event) {
                if (isInteractive(event.target)) {
                    return;
                }
                if (typeof settings.onDoubleClick === "function") {
                    settings.onDoubleClick();
                }
            });
        });
    }

    document.addEventListener("keydown", function onKeyDown(event) {
        if (event.key === "Escape" && activeModal && activeModal.cancellable) {
            closeModal();
        }
    });

    return {
        deepClone: deepClone,
        clamp: clamp,
        isLightColor: isLightColor,
        formatTime: formatTime,
        makeIcon: makeIcon,
        createButton: createButton,
        createField: createField,
        createNumberInput: createNumberInput,
        createRangeInput: createRangeInput,
        createColorInput: createColorInput,
        createSwitch: createSwitch,
        createSelect: createSelect,
        setSelectValue: setSelectValue,
        apiCall: apiCall,
        reportClientError: reportClientError,
        showToast: showToast,
        closeModal: closeModal,
        openModalShell: openModalShell,
        openConfirmModal: openConfirmModal,
        createPasswordField: createPasswordField,
        initWindowDrag: initWindowDrag,
    };
}());
