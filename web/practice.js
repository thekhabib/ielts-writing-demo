const byId = (id) => document.getElementById(id);
const form = byId("practice");
const menu = byId("question-menu");
const answer = byId("answer");
const skip = byId("skip");
const submit = byId("submit");
const errorMessage = byId("error-message");
const results = byId("results");
let catalog = [];
let task = 1;
const evaluations = [];

function make(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function updateStepper(step) {
  for (let index = 1; index <= 3; index += 1) {
    const marker = byId(`step-${index}`);
    marker.removeAttribute("aria-current");
    if (index === step) marker.setAttribute("aria-current", "step");
  }
}

function showQuestion() {
  const question = catalog.find(({ id }) => id === menu.value);
  byId("category").textContent = question.category;
  byId("question-text").textContent = question.prompt;
  const chart = byId("chart");
  const link = byId("chart-link");
  link.hidden = !question.image;
  if (question.image) {
    link.href = `/media/${question.image}`;
    chart.src = link.href;
    chart.alt = question.title;
  } else {
    chart.removeAttribute("src");
  }
}

function countWords() {
  const words = answer.value.trim().match(/\S+/g)?.length ?? 0;
  byId("word-count").textContent = `${words} so‘z`;
  return words;
}

function showTask(number) {
  task = number;
  updateStepper(number);
  results.hidden = true;
  form.hidden = false;
  byId("task-label").textContent = `Task ${number}`;
  byId("word-target").textContent = `Tavsiya etilgan minimum: ${number === 1 ? 150 : 250} so‘z`;
  skip.hidden = number === 2 && evaluations.length === 0;
  answer.value = "";
  countWords();
  menu.replaceChildren(
    ...catalog.filter((question) => question.task_type === number).map((question) => {
      const option = make("option", question.title);
      option.value = question.id;
      return option;
    }),
  );
  showQuestion();
  errorMessage.hidden = true;
  menu.focus();
}

function addResult(evaluation, title) {
  const { task_type: type, band, assessment } = evaluation;
  const article = make("article", undefined, "result-card");
  const heading = make("div", undefined, "result-title");
  const score = make("div", band.toFixed(1), "band");
  score.append(make("small", "taxminiy band"));
  heading.append(make("h3", `Task ${type} · ${title}`), score);
  const grid = make("div", undefined, "criteria");
  const labels = {
    task: type === 1 ? "Task Achievement" : "Task Response",
    coherence: "Coherence and Cohesion",
    vocabulary: "Lexical Resource",
    grammar: "Grammatical Range and Accuracy",
  };
  for (const [key, label] of Object.entries(labels)) {
    const section = make("section", undefined, "criterion");
    const criteriaHeading = make("strong", label);
    criteriaHeading.append(make("span", assessment[key].band.toFixed(1)));
    section.append(criteriaHeading, make("p", assessment[key].feedback));
    grid.append(section);
  }
  article.append(heading, grid);
  if (assessment.corrections.length) {
    const list = make("ul");
    for (const correction of assessment.corrections) {
      const item = make("li");
      const example = make("strong", `${correction.original} → ${correction.revision}`, "correction");
      example.lang = "en";
      item.append(example, document.createTextNode(` · ${correction.reason}`));
      list.append(item);
    }
    article.append(make("h4", "Matndan tuzatishlar"), list);
  }
  if (assessment.next_steps.length) {
    const list = make("ol");
    for (const step of assessment.next_steps) list.append(make("li", step));
    article.append(make("h4", "Keyingi mashq uchun"), list);
  }
  byId("result-cards").append(article);
}

function showResults(final) {
  form.hidden = true;
  results.hidden = false;
  byId("next-actions").hidden = final;
  byId("restart").hidden = !final;
  if (final) updateStepper(3);
  byId("results-heading").focus();
}

menu.addEventListener("change", showQuestion);
answer.addEventListener("input", countWords);
skip.addEventListener("click", () => {
  if (task === 1) showTask(2);
  else showResults(true);
});
byId("next").addEventListener("click", () => showTask(2));

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!countWords()) {
    errorMessage.textContent = "Javob matnini yozing.";
    errorMessage.hidden = false;
    answer.focus();
    return;
  }
  const questionId = menu.value;
  const title = menu.selectedOptions[0].textContent;
  errorMessage.hidden = true;
  submit.disabled = skip.disabled = menu.disabled = true;
  answer.readOnly = true;
  byId("request-status").textContent = "Gemini baholayapti…";
  try {
    const response = await fetch("/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_id: questionId, answer: answer.value }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(typeof payload.detail === "string" ? payload.detail : "Baholashni yakunlab bo‘lmadi.");
    }
    evaluations.push(payload);
    addResult(payload, title);
    showResults(task === 2);
  } catch (error) {
    errorMessage.textContent = error instanceof Error && error.message !== "Failed to fetch"
      ? error.message
      : "Backend bilan aloqa uzildi. Qayta urinib ko‘ring.";
    errorMessage.hidden = false;
  } finally {
    submit.disabled = skip.disabled = menu.disabled = false;
    answer.readOnly = false;
    byId("request-status").textContent = "";
  }
});

try {
  const response = await fetch("/questions");
  if (!response.ok) throw new Error();
  catalog = await response.json();
  byId("load-status").hidden = true;
  showTask(1);
} catch {
  byId("load-status").textContent = "Savollarni yuklab bo‘lmadi. Sahifani yangilab ko‘ring.";
}
