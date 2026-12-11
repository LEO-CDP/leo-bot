/* ==============================================
   MARKDOWN PARSER
============================================== */

function parseSurvey(markdown) {

    const html = marked.parse(markdown);

    const documentNode = new DOMParser().parseFromString(
        html,
        "text/html"
    );

    const result = {
        title: "",
        description: "",
        sections: []
    };

    const nodes = Array.from(documentNode.body.children);

    let currentSection = null;
    let currentQuestion = null;

    for (let i = 0; i < nodes.length; i++) {

        const node = nodes[i];

        if (node.tagName === "H1") {
            result.title = node.textContent.trim();
        }

        else if (node.tagName === "BLOCKQUOTE") {
            result.description = node.textContent.trim();
        }

        else if (
            node.tagName === "P"
            && !result.description
            && !currentSection
        ) {
            result.description = node.textContent.trim();
        }

        else if (node.tagName === "H2") {

            currentSection = {
                id: slugify(node.textContent),
                title: node.textContent.trim(),
                questions: []
            };

            result.sections.push(currentSection);
            currentQuestion = null;
        }

        else if (node.tagName === "H3") {

            if (!currentSection) continue;

            currentQuestion = {
                id: slugify(node.textContent),
                title: node.textContent.trim(),
                type: "text",
                required: false,
                placeholder: "",
                options: []
            };

            currentSection.questions.push(currentQuestion);
        }

        else if (node.tagName === "UL" && currentQuestion) {

            const items = Array.from(node.querySelectorAll(":scope > li"));

            items.forEach(item => {

                const text = item.textContent.trim();

                if (text.startsWith("type:")) {
                    currentQuestion.type =
                        text.replace("type:", "").trim();
                }

                else if (text.startsWith("required:")) {
                    currentQuestion.required =
                        text.replace("required:", "").trim() === "true";
                }

                else if (text.startsWith("placeholder:")) {
                    currentQuestion.placeholder =
                        text.replace("placeholder:", "").trim();
                }

                else if (text.startsWith("options:")) {
                    // Options are nested in the current list item.
                    Array.from(item.querySelectorAll("ul > li"))
                        .forEach(option => {
                            currentQuestion.options.push(
                                option.textContent.trim()
                            );
                        });
                }

            });
        }
    }

    return result;
}

function slugify(text) {
    return text
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_|_$/g, "");
}


/* ==============================================
   RENDER ENGINE
============================================== */

let survey = null;
let currentStep = 0;
const answers = {};
const content = document.getElementById("surveyContent");

function renderQuestion(question) {

    const id = question.id;
    const label = question.label || question.title;
    const questionIcon = {
        radio: "bi-record-circle",
        checkbox: "bi-check2-square",
        select: "bi-menu-button-wide",
        textarea: "bi-text-paragraph",
        email: "bi-envelope",
        tel: "bi-telephone",
        number: "bi-123"
    }[question.type] || "bi-chat-left-text";
    const requiredMark = question.required
        ? `<span class="question-required" title="Câu hỏi bắt buộc"><i class="bi bi-asterisk" aria-hidden="true"></i><span class="visually-hidden">Bắt buộc</span></span>`
        : "";
    const questionHeader = `
        <div class="question-heading">
            <span class="question-icon" aria-hidden="true"><i class="bi ${questionIcon}"></i></span>
            <span class="question-title">${escapeHTML(label)} ${requiredMark}</span>
        </div>`;

    if (["radio", "checkbox", "select"].includes(question.type)) {

        if (question.type === "select") {
            return `
                <section class="question-card">
                    <label for="question-${id}">${questionHeader}</label>
                    <select id="question-${id}" name="${id}"
                        ${question.required ? "required" : ""}
                        class="survey-input">
                        <option value="">Chọn câu trả lời</option>
                        ${question.options.map(option => `
                            <option value="${escapeHTML(option)}">
                                ${escapeHTML(option)}
                            </option>
                        `).join("")}
                    </select>
                </section>
            `;
        }

        return `
            <section class="question-card">
                ${questionHeader}
                <p class="question-help">${question.type === "checkbox" ? "Có thể chọn nhiều phương án" : "Chọn một phương án phù hợp"}</p>
                <div class="question-options">

                    ${question.options.map(option => {

                        const checked = question.type === "checkbox"
                            ? (answers[id] || []).includes(option)
                            : answers[id] === option;

                        return `
                            <label class="option">

                                <input
                                    type="${question.type}"
                                    name="${id}"
                                    value="${escapeHTML(option)}"
                                    ${checked ? "checked" : ""}
                                >

                                ${escapeHTML(option)}
                            </label>
                        `;
                    }).join("")}

                </div>
            </section>
        `;
    }

    if (question.type === "textarea") {
        return `
            <section class="question-card">
            <label for="question-${id}">${questionHeader}</label>
            <textarea id="question-${id}" name="${id}"
                    placeholder="${escapeHTML(question.placeholder)}"
                    ${question.required ? "required" : ""}
                class="survey-input"
                    rows="4">${escapeHTML(answers[id] || "")}</textarea>
            </section>
        `;
    }

    return `
        <section class="question-card">
            <label for="question-${id}">${questionHeader}</label>
            <input id="question-${id}"
                type="${["text","email","tel","number"].includes(question.type)
                    ? question.type : "text"}"
                name="${id}"
                value="${escapeHTML(answers[id] || "")}"
                placeholder="${escapeHTML(question.placeholder)}"
                ${question.required ? "required" : ""}
                class="survey-input"
            >
        </section>
    `;
}

function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}


/* ==============================================
   COLLECT ANSWERS
============================================== */

function collectAnswers() {

    const section = survey.sections[currentStep];

    section.questions.forEach(question => {

        const inputs = content.querySelectorAll(
            `[name="${question.id}"]`
        );

        if (question.type === "checkbox") {
            answers[question.id] = Array.from(inputs)
                .filter(input => input.checked)
                .map(input => input.value);
        }

        else if (question.type === "radio") {
            const selected = Array.from(inputs)
                .find(input => input.checked);

            answers[question.id] = selected
                ? selected.value
                : null;
        }

        else {
            answers[question.id] = inputs[0]?.value || "";
        }
    });
}


/* ==============================================
   VALIDATION
============================================== */

function validateStep() {

    const section = survey.sections[currentStep];

    const invalid = section.questions.find(question => {

        if (!question.required) return false;

        const value = answers[question.id];

        if (question.type === "checkbox") {
            return !Array.isArray(value) || value.length === 0;
        }

        return !value;
    });

    if (invalid) {
        alert("Vui lòng trả lời: " + (invalid.label || invalid.title));
        return false;
    }

    return true;
}


/* ==============================================
   RENDER STEP
============================================== */

function renderStep() {

    const section = survey.sections[currentStep];

    content.innerHTML = `
        <div class="step active">
            <div class="step-heading">
                <span class="step-number" aria-hidden="true">${currentStep + 1}</span>
                <div>
                    <span class="step-eyebrow">Phần ${currentStep + 1} / ${survey.sections.length}</span>
                    <h2>${escapeHTML(section.title)}</h2>
                </div>
            </div>
            <div class="question-list">${section.questions.map(renderQuestion).join("")}</div>
        </div>
    `;

    document.getElementById("prevBtn").disabled =
        currentStep === 0;
    document.getElementById("nextBtn").disabled = false;
    document.getElementById("submitBtn").disabled = false;

    document.getElementById("nextBtn").classList.toggle(
        "hidden",
        currentStep === survey.sections.length - 1
    );

    document.getElementById("submitBtn").classList.toggle(
        "hidden",
        currentStep !== survey.sections.length - 1
    );

    const percentage = Math.round(
        ((currentStep + 1) / survey.sections.length) * 100
    );

    document.getElementById("progressBar").style.width =
        percentage + "%";

    document.getElementById("progressLabel").textContent =
        `Phần ${currentStep + 1} / ${survey.sections.length}`;

    document.getElementById("progressPercent").textContent =
        percentage + "%";
}


/* ==============================================
   EVENTS
============================================== */

document.getElementById("nextBtn").addEventListener("click", () => {

    collectAnswers();

    if (!validateStep()) return;

    currentStep++;

    renderStep();
});

document.getElementById("prevBtn").addEventListener("click", () => {

    collectAnswers();

    currentStep--;

    renderStep();
});

document.getElementById("surveyForm").addEventListener(
    "submit",
    event => {

        event.preventDefault();

        collectAnswers();

        if (!validateStep()) return;

        submitSurvey();
    }
);


/* ==============================================
   INIT
============================================== */

function showSurveyError(message) {
    const error = document.getElementById("surveyError");
    error.textContent = message;
    error.classList.remove("hidden");
}

let surveySession = null;

function surveyRequest(path) {
    const base = new URL(
        document.body.dataset.surveyApiUrl,
        window.location.origin
    );
    base.pathname += path;
    return fetch(base);
}

async function surveyApi(path, options = {}) {
    const base = new URL(
        document.body.dataset.surveyApiUrl,
        window.location.origin
    );
    base.pathname += path;
    const response = await fetch(base, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(payload.detail || `Yêu cầu thất bại (${response.status}).`);
    }
    return payload;
}

async function submitSurvey() {
    const submitButton = document.getElementById("submitBtn");
    submitButton.disabled = true;

    try {
        if (document.body.dataset.surveyApiUrl && surveySession) {
            await surveyApi(
                `/sessions/${surveySession.session_id}/submit`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        answers,
                        source: "public_link"
                    })
                }
            );
        }
        else {
            throw new Error("Khảo sát hiện tại là bản xem trước.");
        }

        const form = document.getElementById("surveyForm");
        form.innerHTML = `
            <div class="rounded-2xl bg-emerald-50 p-8 text-center">
                <i class="bi bi-check-circle text-emerald-600 text-4xl"></i>
                <h2 class="mt-3 text-xl font-bold">Cảm ơn bạn đã hoàn thành khảo sát</h2>
                <p class="mt-2 text-sm text-slate-600">
                    Câu trả lời của bạn đã được lưu thành công.
                </p>
            </div>
        `;
    }
    catch (error) {
        console.error("Survey submission failed:", error);
        showSurveyError(
            error instanceof Error
                ? error.message
                : "Không thể gửi khảo sát."
        );
        submitButton.disabled = false;
    }
}

async function initSurvey() {
    const surveyUrl = document.body.dataset.surveyUrl;
    const surveyApiUrl = document.body.dataset.surveyApiUrl;

    try {
        if (surveyApiUrl) {
            const publicSurvey = await surveyApi("");
            survey = {
                title: publicSurvey.name,
                description: publicSurvey.description || publicSurvey.schema.description,
                sections: publicSurvey.schema.sections
            };
            document.body.dataset.surveyId = publicSurvey.code;
            surveySession = await surveyApi("/sessions", {
                method: "POST",
                body: JSON.stringify({source: "public_link"})
            });
        }
        else {
            if (!surveyUrl) {
                throw new Error("Không tìm thấy đường dẫn khảo sát.");
            }
            if (typeof marked === "undefined") {
                throw new Error("Không thể tải trình xử lý Markdown.");
            }
            const response = await fetch(surveyUrl);
            if (!response.ok) {
                throw new Error(`Không thể tải khảo sát (${response.status}).`);
            }
            survey = parseSurvey(await response.text());
        }

        if (!survey.title || survey.sections.length === 0) {
            throw new Error("Nội dung khảo sát không hợp lệ.");
        }

        document.getElementById("surveyTitle").textContent = survey.title;
        document.getElementById("surveyDescription").textContent =
            survey.description;
        renderStep();
    }
    catch (error) {
        console.error("Survey initialization failed:", error);
        showSurveyError(
            error instanceof Error
                ? error.message
                : "Không thể khởi tạo khảo sát."
        );
    }
}

initSurvey();

