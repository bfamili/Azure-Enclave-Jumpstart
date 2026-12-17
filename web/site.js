const courseToggle = document.getElementById("course-toggle");
const courseLinks = document.getElementById("course-links");
const showCurrentChapter = () => {
  const current = courseLinks.querySelector('[aria-current="page"]');
  if (current && courseLinks.clientHeight && (current.offsetTop < courseLinks.scrollTop ||
      current.offsetTop + current.offsetHeight > courseLinks.scrollTop + courseLinks.clientHeight)) {
    courseLinks.scrollTop = current.offsetTop - courseLinks.clientHeight / 2;
  }
};
courseToggle.hidden = false;
courseToggle.addEventListener("click", () => {
  const expand = courseToggle.getAttribute("aria-expanded") !== "true";
  courseToggle.setAttribute("aria-expanded", String(expand));
  if (expand) showCurrentChapter();
});
window.matchMedia("(min-width: 1001px)").addEventListener("change", showCurrentChapter);
showCurrentChapter();

const themeButton = document.getElementById("theme-toggle");
const updateThemeButton = () => {
  const dark = document.documentElement.dataset.theme === "dark";
  themeButton.textContent = dark ? "Light" : "Dark";
  themeButton.setAttribute("aria-label", `Switch to ${dark ? "light" : "dark"} theme`);
};
themeButton.hidden = false;
updateThemeButton();
themeButton.addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("enclave-theme", theme); } catch { /* Offline storage may be unavailable. */ }
  updateThemeButton();
});

document.querySelectorAll("pre").forEach((pre) => {
  const code = pre.querySelector("code");
  if (!code) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "copy";
  button.textContent = "Copy example";
  button.setAttribute("aria-label", "Copy code example");
  pre.prepend(button);
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      button.textContent = "Selected: Ctrl+C";
    }
    window.setTimeout(() => { button.textContent = "Copy example"; }, 2500);
  });
});

const searchRoot = document.querySelector(".search");
const search = document.getElementById("site-search");
const panel = document.getElementById("search-panel");
const results = document.getElementById("search-results");
const status = document.getElementById("search-status");
const summary = document.getElementById("search-summary");
const closeSearch = () => {
  panel.hidden = true;
  search.setAttribute("aria-expanded", "false");
};
const updateSearch = () => {
  const query = search.value.trim().toLowerCase();
  results.replaceChildren();
  if (!query) {
    closeSearch();
    status.textContent = "Search stays in your browser. No queries are sent anywhere.";
    return;
  }
  const words = query.split(/\s+/);
  const matches = (window.SEARCH_INDEX || []).map((entry) => {
    const title = entry.title.toLowerCase();
    const chapter = entry.chapter.toLowerCase();
    const text = `${title} ${chapter} ${entry.text}`.toLowerCase();
    const score = (title.includes(query) ? 40 : 0) + words.reduce(
      (sum, word) => sum + (title.includes(word) ? 12 : 0) + (chapter.includes(word) ? 5 : 0), 0);
    return { entry, score, matches: words.every((word) => text.includes(word)) };
  }).filter((match) => match.matches).sort((a, b) => b.score - a.score);
  for (const { entry } of matches.slice(0, 10)) {
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = entry.url;
    const title = document.createElement("span");
    title.className = "search-title";
    title.textContent = entry.title;
    const metadata = document.createElement("span");
    metadata.className = "search-meta";
    metadata.textContent = `${entry.group} / ${entry.chapter}`;
    const excerpt = document.createElement("span");
    excerpt.className = "search-excerpt";
    const start = Math.max(0, entry.text.toLowerCase().indexOf(words[0]) - 36);
    excerpt.textContent = `${start ? "..." : ""}${entry.text.slice(start, start + 140)}${entry.text.length > start + 140 ? "..." : ""}`;
    link.append(title, metadata, excerpt);
    li.append(link);
    results.append(li);
  }
  results.hidden = matches.length === 0;
  panel.hidden = false;
  search.setAttribute("aria-expanded", "true");
  status.textContent = matches.length
    ? `${matches.length} matching sections${matches.length > 10 ? "; first 10 shown" : ""}.`
    : "No matching sections. Try fewer words or browse the topic library.";
  summary.textContent = status.textContent;
};
search.addEventListener("input", updateSearch);
search.addEventListener("focus", updateSearch);
searchRoot.addEventListener("focusout", (event) => {
  if (!searchRoot.contains(event.relatedTarget)) closeSearch();
});
document.addEventListener("pointerdown", (event) => {
  if (!searchRoot.contains(event.target)) closeSearch();
});
searchRoot.addEventListener("keydown", (event) => {
  const links = [...results.querySelectorAll("a")];
  if (event.key === "Escape") {
    event.preventDefault();
    search.focus();
    closeSearch();
  } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    if (panel.hidden) updateSearch();
    const index = links.indexOf(document.activeElement);
    const next = index + (event.key === "ArrowDown" ? 1 : -1);
    if (next < 0) search.focus();
    else if (links.length) links[Math.min(next, links.length - 1)].focus();
  } else if (event.key === "Enter" && event.target === search && !panel.hidden && links.length) {
    event.preventDefault();
    links[0].click();
  }
});
document.addEventListener("keydown", (event) => {
  const editing = event.target instanceof Element && event.target.closest("input, textarea, select, [contenteditable]");
  if (((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") ||
      (!editing && !event.ctrlKey && !event.metaKey && !event.altKey && event.key === "/")) {
    event.preventDefault();
    search.focus();
    search.select();
    updateSearch();
  }
});
updateSearch();

const topicFilter = document.getElementById("topic-filter");
if (topicFilter) {
  const buttons = [...document.querySelectorAll("[data-topic-filter]")];
  const cards = [...document.querySelectorAll(".topic-card")];
  const requested = new URLSearchParams(location.search).get("group");
  let group = buttons.some((button) => button.dataset.topicFilter === requested) ? requested : "all";
  const updateTopics = () => {
    const words = topicFilter.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    buttons.forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.topicFilter === group)));
    let count = 0;
    cards.forEach((card) => {
      card.hidden = (group !== "all" && card.dataset.topicGroup !== group) ||
        !words.every((word) => card.dataset.topicSearch.includes(word));
      if (!card.hidden) count++;
    });
    document.getElementById("topic-count").textContent = `${count} of ${cards.length} topics`;
    document.getElementById("topic-empty").hidden = count !== 0;
  };
  buttons.forEach((button) => button.addEventListener("click", () => {
    group = button.dataset.topicFilter;
    updateTopics();
  }));
  topicFilter.addEventListener("input", updateTopics);
  document.getElementById("clear-topics").addEventListener("click", () => {
    group = "all";
    topicFilter.value = "";
    updateTopics();
    topicFilter.focus();
  });
  updateTopics();
}

document.querySelectorAll("#network-scenarios table, #tutorial-map table, #exercise-map table, #research-evidence table").forEach((table) => {
  const headings = [...table.tHead.rows[0].cells].map((cell) => cell.textContent);
  for (const row of table.tBodies[0].rows) {
    for (const cell of row.cells) cell.dataset.label = headings[cell.cellIndex];
  }
  table.classList.add("workshop-table");
});

const sections = [...document.querySelectorAll(".lesson-content > section")];
const sectionLinks = [...document.querySelectorAll(".toc a")];
const progress = document.getElementById("reading-progress");
let readingFrame = false;
const updateReading = () => {
  readingFrame = false;
  const offset = Math.max(document.querySelector(".topbar").getBoundingClientRect().bottom + 32,
    parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) + 1);
  const current = sections.filter((section) => section.getBoundingClientRect().top <= offset).at(-1) || sections[0];
  sectionLinks.forEach((link) => {
    if (link.hash === `#${current?.id}`) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  });
  if (progress && sections.length) {
    const top = sections[0].getBoundingClientRect().top;
    const bottom = sections.at(-1).getBoundingClientRect().bottom;
    const percent = Math.round(Math.max(0, Math.min(100, (offset - top) / Math.max(1, bottom - top - innerHeight + offset) * 100)));
    progress.value = percent;
    progress.textContent = `${percent}%`;
  }
};
const scheduleReading = () => {
  if (!readingFrame) { readingFrame = true; requestAnimationFrame(updateReading); }
};
window.addEventListener("scroll", scheduleReading, { passive: true });
window.addEventListener("resize", scheduleReading);
window.addEventListener("load", scheduleReading);
updateReading();
