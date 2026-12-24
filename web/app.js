"use strict";
const $ = (id) => document.getElementById(id);
let derivedFrom;
const translations = `Только просмотр. Создайте новый прогон|Тек оқу. Жаңа есеп жасаңыз|Read only. Create a new run
Проверено|Тексерілді|Verified
Допуск детали, мм|Бөлшек шегі, мм|Part tolerance, mm
Опрос остановлен. Сверьте операцию на сервере.|Сұрау тоқтатылды. Сервердегі операцияны тексеріңіз.|Polling paused. Check the operation on the server.
Повторить проверку по ID|ID арқылы қайта тексеру|Check again by ID
Отложено без опроса|Сұраусыз кейінге қалдырылды|Held without polling
Заменено операцией|Операциямен ауыстырылды|Replaced by operation
Ожидается ответ|Жауап күтілуде|Waiting for response
Проверить операцию|Операцияны тексеру|Check operation
Сервер|Сервер|Server
Нет связи|Байланыс жоқ|Offline
Изменения сохранены в черновике|Өзгерістер жобада сақталды|Changes saved in draft
Проверьте формулы. Прогон не записан|Формулаларды тексеріңіз. Есеп сақталмады|Check formulas. Run not recorded
Запросите доступ|Рұқсат сұраңыз|Request access
Проверьте данные|Деректерді тексеріңіз|Check input
Сравните версии|Нұсқаларды салыстырыңыз|Compare revisions
Проверьте источник|Дереккөзді тексеріңіз|Check the source
Повторите позже|Кейін қайталаңыз|Try again later
Точки|Нүктелер|Points
Назад|Артқа|Previous
Вперёд|Алға|Next
Ячейки|Ұяшықтар|Cells
Прогоны|Есептер|Runs
Черновик|Жоба|Draft
На проверке|Тексерілуде|In review
Утверждено|Бекітілді|Approved
Опубликовано|Жарияланды|Published
Отозвано|Қайтарып алынды|Withdrawn
В архиве|Мұрағатта|Archived
Принято|Қабылданды|Accepted
Отклонено|Қабылданбады|Rejected
Выпущено|Шығарылды|Released
Идентификатор|Идентификатор|Identifier
Разрыв связи|Байланыс үзілді|Broken link
Отделить копию|Көшірмені бөлу|Detach copy
Сопоставить|Сәйкестендіру|Map explicitly
Восстановить связь|Байланысты қалпына келтіру|Restore link
Закрепить|Бекіту|Pin
Отложить|Кейінге қалдыру|Defer
Отложенные команды|Кейінге қалдырылған пәрмендер|Held commands
Сохранить отдельно|Бөлек сақтау|Keep separate
Повторить|Қайталау|Retry
Отправить копию|Көшірме жіберу|Send a copy
Сохранить выбор|Таңдауды сақтау|Save choices
Требуется безразмерное число|Өлшемсіз сан қажет|Dimensionless number required
Нет конечного результата|Ақырлы нәтиже жоқ|No finite result
Ожидается матрица|Матрица қажет|Expected a matrix
Вырожденная матрица|Матрица ерекше|Singular matrix
Недопустимая степень|Дәреже жарамсыз|Invalid exponent
Недопустимая размерность|Өлшем жарамсыз|Invalid dimension
Неизвестная операция|Белгісіз амал|Unknown operation
Лимит вычислений|Есептеу шегі|Calculation limit
Размер от 1 до 32|Өлшемі 1 мен 32 аралығында|Size must be 1 to 32
Неверная матрица|Матрица қате|Invalid matrix
Нет смены знака|Таңба өзгермейді|No sign change
Исчерпан лимит итераций|Итерация шегі аяқталды|Iteration limit reached
Недопустимое выражение|Өрнек жарамсыз|Invalid expression
Длина выражения от 1 до 8192|Өрнек ұзындығы 1 мен 8192 аралығында|Expression length must be 1 to 8192
Недопустимый символ|Таңба жарамсыз|Invalid character
Слишком глубокое выражение|Кірістірілген өрнек тым күрделі|Expression nested too deeply
Неверная единица|Өлшем бірлігі қате|Invalid unit
Недопустимый масштаб|Масштаб жарамсыз|Invalid scale
Неизвестное имя или единица|Белгісіз атау немесе бірлік|Unknown name or unit
Ошибка аргумента или переполнение|Аргумент қате немесе шектен асу|Invalid argument or overflow
Неверный аргумент|Аргумент қате|Invalid argument
Синтаксис, строка|Синтаксис, жол|Syntax, line
столбец|баған|column
строка|жол|line
Отмена|Бас тарту|Cancel
Последний сохранённый ZIP|Соңғы сақталған ZIP|Last saved ZIP
Конфликт единиц|Өлшем бірліктері сәйкес емес|Incompatible units
Деление на ноль|Нөлге бөлу|Division by zero
Имя неверно или повторяется|Атау қате немесе қайталанады|Invalid or duplicate name
Цикл|Цикл|Cycle
Система несовместима|Жүйе үйлесімсіз|Inconsistent system
Бесконечно много решений|Шешімдер саны шексіз|Infinitely many solutions
Плохая обусловленность. Проверьте коэффициенты|Коэффициенттерді тексеріңіз|Ill-conditioned system. Check coefficients
Превышен допуск|Рұқсат шегінен асты|Tolerance exceeded
Потеря точности|Дәлдік жоғалды|Precision loss
Сравнение|Салыстыру|Compare
База|Негіз|Base
Мои изменения|Менің өзгерістерім|My changes
Сохранённая версия|Сақталған нұсқа|Saved version
Объединить|Біріктіру|Merge
Согласование|Келісу|Review
Ревизии|Нұсқалар|Revisions
Очередь|Кезек|Queue
Журнал|Журнал|Audit
Прогон JSON|Есеп JSON|Run JSON
Новая ревизия|Жаңа нұсқа|New revision
Причина|Себеп|Reason
submit|Тексеруге жіберу|Submit
approve|Мақұлдау|Approve
reject|Қабылдамау|Reject
publish|Жариялау|Publish
archive|Мұрағаттау|Archive
withdraw|Қайтарып алу|Withdraw
comment|Пікір|Comment
pin|Бекіту|Pin
adopt|Қабылдау|Adopt
defer|Кейінге қалдыру|Defer
Допущения|Болжамдар|Assumptions
Сохранить|Сақтау|Save
▶ Прогон|▶ Есептеу|▶ Run
Объекты|Нысандар|Objects
История|Тарих|History
Расчётный лист|Есеп парағы|Worksheet
Имя|Атау|Name
Формула|Формула|Expression
Вывод|Бірлік|Unit
Результат|Нәтиже|Result
＋ Ячейка|＋ Ұяшық|＋ Cell
Синтаксис|Синтаксис|Syntax
Ряд|Қатар|Series
Из прогонов|Есептерден|From runs
Разделитель|Бөлгіш|Delimiter
Пропуск|Бос мән|Missing
Свойства|Сипаттар|Properties
Знаков после запятой|Ондық таңбалар|Decimal places
Зависимости|Тәуелділіктер|Dependencies
Проект|Жоба|Project
Скачать ZIP|ZIP жүктеу|Download ZIP
Восстановить ZIP|ZIP қалпына келтіру|Restore ZIP
Закрыть|Жабу|Close
Проверить|Тексеру|Verify
В черновик|Жобаға көшіру|Use as draft
Удалить|Жою|Delete
Сохранено|Сақталды|Saved
Изменено|Өзгертілді|Modified
Ошибка|Қате|Error
Заменить лист?|Парақты ауыстыру керек пе?|Replace worksheet?
Совпадает|Сәйкес|Match
Принять|Қабылдау|Accept
Отклонить|Қабылдамау|Reject
Выберите длину в мм|мм ұзындығын таңдаңыз|Select a length in mm`;
const dict = new Map(
  translations.split("\n").map((s) => [s.split("|")[0], s.split("|")]),
);
const lang = localStorage.lang || "ru",
  t = (s) => dict.get(s)?.[["ru", "kk", "en"].indexOf(lang)] || s;
$("locale").value = document.documentElement.lang = lang;
$("locale").onchange = async () => {
  await save();
  localStorage.lang = $("locale").value;
  location.reload();
};
for (const e of document.querySelectorAll("button,h1,h2,h3,label,summary,th")) {
  const n = e.firstChild;
  if (n?.nodeType === 3) n.nodeValue = t(n.nodeValue.trim()) + " ";
}
let dirty = false,
  baseCells,
  state,
  index = 0,
  results = [],
  timer,
  queue = Promise.resolve(),
  edit = 0,
  run;
function el(parent, tag, text, fn) {
  const e = document.createElement(tag);
  e.textContent = text;
  if (fn) e.onclick = fn;
  parent.append(e);
  return e;
}
function status(s) {
  $("status").textContent = t(s);
}
window.onunhandledrejection = (e) => {
  const problem=e.reason.problem;
  const action=({INVALID_RUN:"Проверьте формулы. Прогон не записан",DENIED:"Запросите доступ",BASE_CHANGED:"Сравните версии",SOURCE:"Проверьте источник",SOURCE_UNVERIFIED:"Проверьте источник",OFFLINE:"Нет связи",LIMIT:"Повторите позже"})[e.reason.message];
  const msg = t("Ошибка") + " · " + (problem?t(action||"Проверьте данные"):e.reason.message);
  $("status").title=problem?[problem.code,problem.traceId].join(" · "):"";
  if (e.reason.message === "STORAGE" && !$("emergency")) {
    const button = el(
      $("backup").parentElement,
      "button",
      t("Последний сохранённый ZIP"),
      async () => download(await api("/backup"), "last.zip"),
    );
    button.id = "emergency";
  }
  if ($("versions").open) $("verror").textContent = msg;
  if ($("detail").open) $("message").textContent = msg;
  status(msg);
};
async function api(path, data, blob = false, extra = {}) {
  const r = await fetch(
    path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": blob ? "application/zip" : "application/json",
            ...(path.startsWith("/v1/")
              ? {}
              : { "If-Match": state?.version || "" }),
            ...extra,
          },
          body: blob ? data : JSON.stringify(data),
        },
  );
  if (!r.ok) {
    const err = await r.json();
    if (err.code === "BASE_CHANGED" && !err.conflict) await compareDraft();
    if (err.conflict)
      el($("vbody"), "pre", JSON.stringify(err.conflict, null, 2));
    throw Object.assign(Error(err.code),{problem:err});
  }
  return path === "/backup" ? r.blob() : r.json();
}
function download(data, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(data instanceof Blob ? data : new Blob([data]));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function save(record = false) {
  clearTimeout(timer);
  const id = edit,
    body = structuredClone({ cells: state.cells, precision: state.precision, derivedFrom });
  const job = queue.then(async () => {
    const r = await api(record ? "/run" : "/save", body);
    state.version = r.version;
    baseCells = body.cells;
    if (r.run) {
      derivedFrom = undefined;
      state.runs.push(r.run);
      historyList();
    }
    if (id === edit) {
      dirty = false;
      results = r.results;
      show();
      status("Сохранено");
    }
  });
  queue = job.catch(() => {});
  return job;
}
function changed() {
  dirty = true;
  edit++;
  status("Изменено");
  results = [];
  $("axes").replaceChildren();
  $("points").replaceChildren();
  $("plot").getContext("2d").clearRect(0,0,1120,360);
  show();
  clearTimeout(timer);
  timer = setTimeout(() => {
    save();
  }, 350);
}
const dictKeysStart = [...dict.keys()].indexOf("Требуется безразмерное число");
const dictKeysEnd = [...dict.keys()].indexOf("Сравнение");
function diagnostic(error) {
  let result = error || "";
  for (const key of [...dict.keys()].slice(dictKeysStart, dictKeysEnd))
    result = result.replaceAll(key, t(key));
  return result;
}
window.addEventListener("beforeunload", (event) => {
  if (dirty) {
    event.preventDefault();
    event.returnValue = true;
  }
});
function format(r, d = state.precision) {
  if (!r) return "…";
  if (r.status !== "ok") return "⚠ " + diagnostic(r.error);
  const f = (v) =>
    Array.isArray(v)
      ? "[" + v.map(f).join("; ") + "]"
      : v.toLocaleString(lang, {
          maximumFractionDigits: d,
          useGrouping: false,
        });
  return (
    f(r.value) +
    " " +
    (r.unit || "") +
    (r.residual != null
      ? " · ε " +
        r.residual +
        (r.iterations != null ? " · n " + r.iterations : "")
      : "")
  );
}
function show() {
  $("objects").replaceChildren();
  $("graph").replaceChildren();
  state.cells.forEach((c, i) => {
    const r = results[i],
      out = $("rows").rows[i].cells[3];
    out.textContent = format(r);
    out.className = r?.status === "error" ? "error" : "";
    const b = el($("objects"), "button", c.name || "#" + (i + 1), () =>
      $("rows").rows[i].cells[1].firstChild.focus(),
    );
    if (i === index) b.className = "active";
    if (r?.deps?.length)
      el($("graph"), "div", c.name + " ← " + r.deps.join(", "));
  });
  $("selected").textContent = state.cells[index]?.name || "—";
  const src = state.cells[index]?.source;
  if (src)
    $("selected").textContent +=
      " · " + src.app + " " + src.artifactId + " #" + src.rev;
  const area = $("linkActions");
  area.replaceChildren();
  const current = state.cells[index];
  if (current?.externalId) {
    el(
      area,
      "p",
      (current.link === "broken" ? "⚠ " + t("Разрыв связи") : current.link) +
        " · " +
        current.externalId +
        " · " +
        current.material,
    );
    for (const [action, label] of [
      ["broken", "Разрыв связи"],
      ["detach", "Отделить копию"],
      ["pin", "Закрепить"],
    ]) {
      el(area, "button", t(label), () => linkCommand(action, current.objectId));
    }
  }
  $("diag").textContent = diagnostic(results[index]?.error);
  $("add").disabled = state.cells.length >= 1000;
  $("run").disabled = !results.length || results.some((r) => r.status !== "ok");
}
function render() {
  for (const c of state.cells) c.objectId ??= crypto.randomUUID();
  $("digits").value = state.precision;
  $("rows").replaceChildren();
  state.cells.forEach((c, i) => {
    const row = $("rows").insertRow();
    ["name", "expr", "unit"].forEach((k, j) => {
      const input = el(row.insertCell(), "input", "");
      input.value = c[k];
      input.readOnly = !!c.externalId && k === "expr";
      input.maxLength = [64, 8192, 32][j];
      input.setAttribute(
        "aria-label",
        t(["Имя", "Формула", "Вывод"][j]) + " " + (i + 1),
      );
      input.onfocus = () => {
        index = i;
        show();
      };
      input.oninput = () => {
        c[k] = input.value;
        changed();
      };
    });
    row.insertCell();
    el(row.insertCell(), "button", "×", () => {
      state.cells.splice(i, 1);
      index = 0;
      render();
      changed();
    }).setAttribute("aria-label", t("Удалить") + " " + (i + 1));
  });
  historyList();
}
function historyList() {
  $("history").replaceChildren();
  for (const r of state.runs.slice().reverse())
    el(
      $("history"),
      "button",
      "#" +
        r.expressionRev + (r.verification==="quarantined" ? " ⚠ "+t("Только просмотр. Создайте новый прогон") : "") +
        " · " +
        new Date(r.date).toLocaleString(lang, {
          timeZone: "Asia/Almaty",
          dateStyle: "short",
          timeStyle: "medium",
        }),
      () => openRun(r),
    );
}
$("add").onclick = () => {
  state.cells.push({ name: "", expr: "", unit: "" });
  render();
  changed();
  $("rows").lastChild.cells[0].firstChild.focus();
};
$("digits").onchange = () => {
  state.precision = Math.max(0, Math.min(12, Math.trunc(+$("digits").value)));
  for (const c of state.cells) c.objectId ??= crypto.randomUUID();
  $("digits").value = state.precision;
  changed();
};
$("save").onclick = () => save();
$("run").onclick = () => save(true);
$("backup").onclick = async () => {
  await save();
  download(await api("/backup"), "OpenMath.zip");
};
$("restore").onchange = async (e) => {
  if (!e.target.files[0]) return;
  const preview=await api("/inspect",e.target.files[0],true);
  if (confirm(t("Ячейки")+" "+preview.cells+" · "+t("Прогоны")+" "+preview.runs+" · "+preview.bytes+" B\n"+t("Заменить лист?"))) {
    await save();
    const id = crypto.randomUUID(),
      url = "/jobs/" + id;
    $("fraction").removeAttribute("value");
    $("loading").showModal();
    let cancel = false;
    $("loading").oncancel = (e) => {
      e.preventDefault();
      cancel = true;
    };
    $("cancel").onclick = () => {
      cancel = true;
    };
    const poll = setInterval(async () => {
      try {
        $("fraction").value = (
          await api(url, cancel ? {} : undefined)
        ).progress;
      } catch {}
    }, 400);
    try {
      await api("/restore", e.target.files[0], true, { "X-Job": id });
      location.reload();
    } finally {
      clearInterval(poll);
      $("loading").close();
      e.target.value = "";
    }
  }
};
function openRun(r) {
  run = r;
  $("report").replaceChildren();
  $("message").replaceChildren();
  const blocked = r.verification==="quarantined";
  el($("report"),"strong",blocked?t("Только просмотр. Создайте новый прогон"):r.verification==="verified"?t("Проверено"):"");
  el($("report"), "h2", "OpenMath / #" + r.expressionRev);
  el(
    $("report"),
    "small",
    r.runId + " · " + r.engineVersion + " · ε " + r.tolerance,
  );
  r.cells.forEach((c, i) => {
    el(
      $("report"),
      "pre",
      c.name +
        " = " +
        c.expr +
        " → " +
        format(r.results[i], r.precision) +
        "\n" +
        JSON.stringify(r.results[i]),
    );
  });
  $("offer").disabled =
    !state.runs.some((x) => x.runId === r.runId) ||
    !["mm", "мм","cm","см","m","м"].includes(r.cells[index]?.unit) ||
    JSON.stringify(state.cells, ["name", "expr", "unit"]) !==
      JSON.stringify(r.cells, ["name", "expr", "unit"]);
  $("offer").textContent = (r.cells[index]?.name || "") + " → OpenSolid";
  for (const key of ["electric", "bi", "sheet"])
    $(key).disabled =
      !r.cells[index] ||
      r.runId !== state.runs.find((x) => x.runId === r.runId)?.runId ||
      JSON.stringify(state.cells, ["name", "expr", "unit"]) !==
        JSON.stringify(r.cells, ["name", "expr", "unit"]);
  for(const key of ["json","svg","pdf"]) $(key).disabled=blocked;
  if(blocked) for(const key of ["offer","electric","bi","sheet"]) $(key).disabled=true;
  $("detail").showModal();
}
$("repeat").onclick = async () => {
  $("message").textContent = t(
    (await api("/replay", run)).match ? "Совпадает" : "Ошибка",
  );
};
$("copy").onclick = () => {
  if (confirm(t("Заменить лист?"))) {
    derivedFrom=run.runId;
    state.cells = structuredClone(run.cells);
    state.precision = run.precision;
    index = 0;
    render();
    changed();
    $("detail").close();
  }
};
$("json").onclick = () =>
  download(JSON.stringify(run, null, 2), run.runId + ".json");
$("pdf").onclick = () => window.print();
$("svg").onclick = () => {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const lines = $("report").innerText.split("\n");
  s.setAttribute("width", Math.max(...lines.map((l) => l.length)) * 12 + 50);
  s.setAttribute("height", lines.length * 24 + 40);
  lines.forEach((l, i) => {
    const n = document.createElementNS(s.namespaceURI, "text");
    n.setAttribute("x", 18);
    n.setAttribute("y", 24 + i * 24);
    n.textContent = l;
    s.append(n);
  });
  download(new XMLSerializer().serializeToString(s), run.runId + ".svg");
};
$("offer").onclick = async () => {
  const factor=({m:1000,"м":1000,cm:10,"см":10,mm:1,"мм":1})[run.results[index].unit];
  const packet = {
    schemaVersion: 1,
    eventId: crypto.randomUUID(),
    operationId: crypto.randomUUID(),
    projectId: "local",
    source: { app: "OpenMath", artifactId: "sheet", rev: run.expressionRev },
    target: "OpenSolid",
    kind: "ParameterSet",
    occurredAt: new Date().toISOString(),
    payload: {
      objectId: "length",
      index,
      runId: run.runId,
      value: run.results[index].value,
      unit: ({1:"mm",10:"cm",1000:"m"})[factor],
      tolerance: Number($("physical").value)/factor,
    },
  };
  const p = await api("/v1/transfers", packet),
    m = $("message");
  m.textContent =
    "OpenSolid (test) · length " + p.oldValue + " → " + p.newValue + " mm · ";
  el(m, "button", "JSON", () =>
    download(JSON.stringify(p.packet, null, 2), "ParameterSet.json"),
  );
  for (const [action, label] of [
    ["reject", "Отклонить"],
    ["accept", "Принять"],
  ]) {
    el(m, "button", t(label), async () => {
      const r = await api("/v1/transfers/" + p.id + "/" + action, {
        operationId: crypto.randomUUID(),
      });
      m.textContent = stateLabel(r.status) + " · " + r.value + " mm";
    });
  }
};
function plot(points, x, y) {
  const region=$("points");
  region.replaceChildren();
  const table=el(region,"table","");
  el(table,"caption",t("Точки"));
  const header=table.createTHead().insertRow();
  for (const name of [x,y]) el(header,"th",name);
  const rows=table.createTBody();
  let offset=0;
  const prev=el(region,"button",t("Назад"),()=>page(-50));
  const next=el(region,"button",t("Вперёд"),()=>page(50));
  function page(step){
    offset+=step;
    rows.replaceChildren();
    for(const [a,b] of points.slice(offset,offset+50)){
      const row=rows.insertRow();
      row.tabIndex=0;
      row.insertCell().textContent=a;
      row.insertCell().textContent=b??"—";
    }
    prev.disabled=offset===0;
    next.disabled=offset+50>=points.length;
  }
  page(0);
  const canvas = $("plot"),
    ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, 1120, 360);
  let a = Infinity,
    b = -Infinity,
    c = Infinity,
    d = -Infinity;
  for (const [u, v] of points) {
    if (!Number.isFinite(u) || (v !== null && !Number.isFinite(v)))
      throw Error("CSV");
    a = Math.min(a, u);
    b = Math.max(b, u);
    if (v !== null) {
      c = Math.min(c, v);
      d = Math.max(d, v);
    }
  }
  if (!isFinite(c)) throw Error("∅");
  ctx.strokeStyle = "#c8d7df";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let i = 0; i <= 4; i++) {
    ctx.moveTo(30, 30 + i * 75);
    ctx.lineTo(1090, 30 + i * 75);
  }
  ctx.stroke();
  ctx.beginPath();
  ctx.strokeStyle = ctx.fillStyle = "#00765e";
  ctx.lineWidth = 3;
  let pen = false,
    lastIsolated = false,
    last;
  for (const [u, v] of points) {
    if (v === null) {
      if (lastIsolated) ctx.fillRect(...last, 8, 8);
      pen = lastIsolated = false;
      continue;
    }
    const px = 30 + ((u - a) / (b - a || 1)) * 1060,
      py = 330 - ((v - c) / (d - c || 1)) * 300;
    if (pen) ctx.lineTo(px, py);
    else ctx.moveTo(px, py);
    last = [px - 4, py - 4];
    lastIsolated = !pen;
    if (points.length < 500) ctx.fillRect(...last, 8, 8);
    pen = true;
  }
  if (lastIsolated) ctx.fillRect(...last, 8, 8);
  ctx.stroke();
  $("axes").textContent =
    x +
    " [" +
    a +
    " … " +
    b +
    "] · " +
    y +
    " [" +
    c +
    " … " +
    d +
    "] · n = " +
    points.length;
}
$("series").onclick = () => {
  const name = state.cells[index]?.name,
    unit = results[index]?.unit;
  plot(
    state.runs.map((r) => {
      const v = r.results[r.cells.findIndex((c) => c.objectId && c.objectId === state.cells[index]?.objectId)];
      return [
        r.expressionRev,
        r.verification!=="quarantined" && v?.unit === unit && typeof v.value === "number" ? v.value : null,
      ];
    }),
    "#",
    name + " " + unit,
  );
};
$("csv").onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  if (file.size > 8000000) throw Error("8 MB");
  const data = await api("/csv", {
    text: await file.text(),
    delimiter: $("sep").value,
    gap: $("gap").value,
  });
  plot(data.points, ...data.labels);
};
async function start() {
  state = await api("/state");
  baseCells = structuredClone(state.cells);
  render();
  show();
  const id = edit;
  const output = state.cells.length
    ? await api("/calculate", { cells: state.cells })
    : [];
  if (id === edit) {
    results = output;
    show();
    status("Сохранено");
  }
}
start();

const actions = {
  draft: ["submit", "adopt"],
  review: ["approve", "reject"],
  approved: ["publish"],
  published: ["withdraw", "archive"],
  withdrawn: ["archive"],
  archived: [],
};
const stateLabel = (code) => t(({
  draft: "Черновик", review: "На проверке", approved: "Утверждено",
  published: "Опубликовано", withdrawn: "Отозвано", archived: "В архиве",
  accepted: "Принято", rejected: "Отклонено", released: "Выпущено",
})[code] ?? code);
const actionLabel = (code) => lang === "ru" ? actionNames[code] ?? code : t(code);
const actionNames = {
  submit: "На проверку",
  approve: "Утвердить",
  reject: "Отклонить",
  publish: "Опубликовать",
  archive: "В архив",
  withdraw: "Отозвать",
  comment: "Замечание",
  pin: "Закрепить",
  adopt: "Принять в черновик",
  defer: "Отложить",
};
function panel(title) {
  $("vtitle").textContent = t(title);
  $("vbody").replaceChildren();
  $("verror").textContent = "";
  if (!$("versions").open) $("versions").showModal();
  return $("vbody");
}
const artifact = "/v1/artifacts/sheet/";
async function review(n = "latest") {
  const v = panel("Ревизии");
  const r = await api(artifact + n);
  const bar = el(v, "div", "");
  bar.className = "tools";
  if (r.rev > 1)
    el(bar, "button", "← #" + (r.rev - 1), () => review(r.rev - 1));
  if (n !== "latest") el(bar, "button", "→", () => review());
  if (n === "latest")
    el(bar, "button", t("Новая ревизия"), async () => {
      await save();
      await api(
        artifact + "revisions",
        { cells: state.cells, precision: state.precision },
        false,
        { "If-Match": String(r.rev), "Idempotency-Key": crypto.randomUUID() },
      );
      await review();
    });
  if (!r.rev) return;
  el(v, "h3", "#" + r.rev + " · " + stateLabel(r.status) + (r.stale ? " ⚠" : ""));
  for (const x of r.impact)
    el(
      v,
      "div",
      x.name +
        " · " +
        (x.before ?? "—") +
        " " +
        (x.oldUnit || "") +
        " → " +
        (x.after ?? "—") +
        " " +
        (x.unit || "") +
        " · " +
        x.reason.map(key => {
          if (x.reasonType === "dependency") return key;
          const labels = { objectId: "Идентификатор", name: "Имя", expr: "Формула", unit: "Вывод", result: "Результат" };
          return Object.hasOwn(labels, key) ? t(labels[key]) : key;
        }).join(", ") +
        " " +
        diagnostic(x.error),
    );
  el(
    v,
    "pre",
    r.body.cells
      .map((c) => c.name + " = " + c.expr + " · " + c.unit)
      .join("\n"),
  );
  for (const x of r.history)
    el(
      v,
      "div",
      x.at + " UTC · " + x.actor + " · " + actionLabel(x.action) + " " + x.reason,
    );
  const reason = el(el(v, "label", t("Причина") + " "), "input", "");
  const buttons = el(v, "div", "");
  buttons.className = "tools";
  for (const a of [...actions[r.status], "comment", "pin", "defer"])
    el(buttons, "button", actionLabel(a), async () => {
      if (a === "adopt" && !confirm(t("Заменить лист?"))) return;
      await api(artifact + r.rev + "/" + a, {
        operationId: crypto.randomUUID(),
        reason: reason.value,
      });
      if (a === "adopt") {
        state.cells = r.body.cells;
        state.precision = r.body.precision;
        index = 0;
        render();
        changed();
        await save();
      }
      await review(n);
    });
}
$("review").onclick = () => review();
for (const [key, title, path] of [
  ["outbox", "Очередь", "queue"],
  ["audit", "Журнал", "audit"],
]) {
  $(key).onclick = async () => {
    const v = panel(title),
      data = await api("/v1/" + path);
    el(v, "button", "JSON", () =>
      download(JSON.stringify(data, null, 2), path + ".json"),
    );
    if (!data.items.length) el(v, "p", "0");
    if (path === "queue")
      el(v, "button", t("Отложенные команды"), async () => {
        const held = await api("/v1/held");
        for(const entry of held.items){
          el(v,"p",entry.operationId+" · "+(entry.replacement?t("Заменено операцией")+" "+entry.replacement:t("Отложено без опроса")));
          el(v,"pre",JSON.stringify(entry,null,2));
        }
        if(!held.items.length)el(v,"p","0");
      });
    for (const item of data.items) {
      el(v, "pre", JSON.stringify(item, null, 2));
      if (path !== "queue") continue;
      if(item.status==="waiting")el(v,"p",t("Ожидается ответ"));
      const send = async (action, fields = {}) => {
        const reply = await api("/v1/queue/" + item.operationId, {
          action,
          ...fields,
        });
        await $("outbox").onclick();
        el(v, "pre", JSON.stringify(reply, null, 2));
        if(reply.replacement){
          const display=el(v,"p",t("Ожидается ответ"));
          el(v,"button",t("Проверить операцию"),async()=>{
            const current=await api("/v1/operations/"+reply.replacement);
            display.textContent=current.status==="pending"?t("Ожидается ответ"):JSON.stringify(current);
          });
        }
      };
      if(item.status==="reconcile"){
        el(v,"p",t("Опрос остановлен. Сверьте операцию на сервере.")+" "+item.operationId);
        el(v,"button",t("Повторить проверку по ID"),()=>send("recheck"));
      }
      if (["denied", "retry", "invalid"].includes(item.status))
        el(v, "button", t("Повторить"), () => send("retry"));
      if (["review_required","invalid","conflict"].includes(item.status))
        el(v, "button", t("Сохранить отдельно"), () => send("hold"));
      const d = item.detail;
      if (item.status !== "conflict" || !d?.local?.cells) continue;
      const serverRev = d.serverRev;
      el(v, "button", t("Отправить копию"), () => send("copy", { serverRev }));
      const fields = [];
      const byId = (cells) =>
        new Map(cells.map((c) => [c.objectId || c.name, c]));
      const local = byId(d.local.cells),
        remote = byId(d.server.cells || []);
      for (const name of new Set([...local.keys(), ...remote.keys()])) {
        const label = el(v, "label", name + " ");
        const select = el(label, "select", "");
        el(select, "option", "—");
        for (const [key, source] of [
          ["Мои изменения", local],
          ["Сохранённая версия", remote],
        ]) {
          const cell = source.get(name);
          el(
            select,
            "option",
            t(key) +
              " · " +
              (cell ? cell.expr + " " + cell.unit : t("Удалить")),
          );
        }
        fields.push({ name, select });
        el(v, "br", "");
      }
      el(v, "button", t("Объединить"), () => {
        const cells = [];
        for (const { name, select } of fields) {
          if (!select.selectedIndex) {
            select.focus();
            return;
          }
          const c = (select.selectedIndex === 1 ? local : remote).get(name);
          if (c) cells.push(c);
        }
        return send("merge", { serverRev, cells });
      });
    }
  };
}
async function fileJSON(input) {
  const f = input.files[0];
  if (!f || f.size > 8000000) throw Error("8 MB");
  return JSON.parse(await f.text());
}
$("runfile").onchange = async (e) => {
  const r = await fileJSON(e.target);
  if (!(await api("/replay", r)).match) throw Error("JSON");
  openRun(r);
};
async function linkCommand(action, localId, eventId) {
  const reason = ["pin", "map", "broken", "detach"].includes(action)
    ? prompt(t("Причина"))
    : "";
  if (reason === null) return;
  await save();
  const data = await api("/links", { action, localId, eventId, reason });
  state.cells = data.cells;
  state.version = data.version;
  baseCells = structuredClone(data.cells);
  $("bodyinfo").replaceChildren();
  render();
  changed();
  await save();
}
$("bodyfile").onchange = async (e) => {
  const b = await fileJSON(e.target);
  e.target.value = "";
  if (b.kind !== "BodyMetrics") throw Error("BodyMetrics");
  const r = await api("/v1/transfers", b),
    snap = r.snapshot;
  const box = $("bodyinfo");
  box.textContent =
    b.source.artifactId +
    " #" +
    b.source.rev +
    " · " +
    snap.material +
    " · " +
    snap.objectId;
  const linked = state.cells.find(
    (c) =>
      c.externalId === snap.objectId &&
      c.source?.artifactId === b.source.artifactId,
  );
  const selected = state.cells[index];
  for (const k of ["area", "volume"]) {
    const old = state.cells.find(
      (c) =>
        c.metric === k &&
        c.externalId === snap.objectId &&
        c.source?.artifactId === b.source.artifactId,
    );
    el(
      box,
      "div",
      k + " " + (old?.expr || "—") + " → " + snap[k].value + " " + snap[k].unit,
    );
  }
  el(
    box,
    "button",
    t(linked?.link === "broken" ? "Восстановить связь" : "Принять"),
    () =>
      linkCommand(
        linked?.link === "broken" ? "restore" : "adopt",
        linked?.objectId,
        r.id,
      ),
  );
  if (linked)
    el(box, "button", t("Отложить"), () =>
      linkCommand("defer", linked.objectId, r.id),
    );
  else if (selected?.externalId)
    el(box, "button", t("Сопоставить"), () =>
      linkCommand("map", selected.objectId, r.id),
    );
};
for (const [key, target, kind] of [
  ["electric", "OpenElectric", "DesignValues"],
  ["bi", "OpenBI", "ResultSeries"],
  ["sheet", "OpenPDF", "CalcSheet"],
]) {
  $(key).onclick = async () => {
    const payload = { runId: run.runId, index };
    if (key === "sheet") {
      payload.assumptions = prompt(t("Допущения"));
      if (!payload.assumptions) return;
    }
    const p = await api("/v1/transfers", {
      schemaVersion: 1,
      eventId: crypto.randomUUID(),
      operationId: crypto.randomUUID(),
      projectId: "local",
      source: { app: "OpenMath", artifactId: "sheet", rev: run.expressionRev },
      target,
      kind,
      occurredAt: new Date().toISOString(),
      payload,
    });
    $("message").textContent = target + " · " + stateLabel(p.status) + " · " + p.id;
    download(JSON.stringify(p.packet, null, 2), kind + ".json");
  };
}

async function compareDraft() {
  const remote = await api("/state");
  const v = panel("Сравнение");
  const mine = structuredClone(state.cells);
  const fields = [];
  for (const [title, cells] of [
    ["База", baseCells],
    ["Мои изменения", mine],
    ["Сохранённая версия", remote.cells],
  ]) {
    el(v, "h3", t(title));
    el(
      v,
      "pre",
      cells.map((c) => c.name + " = " + c.expr + " " + c.unit).join("\n"),
    );
  }
  const n = Math.max(mine.length, remote.cells.length);
  for (let i = 0; i < n; i++) {
    const a = mine[i],
      b = remote.cells[i];
    if (JSON.stringify(a) === JSON.stringify(b)) continue;
    const label = el(v, "label", "#" + (i + 1) + " ");
    const choice = el(label, "select", "");
    for (const title of ["—", "Мои изменения", "Сохранённая версия"])
      el(choice, "option", t(title));
    fields.push({ i, choice });
    el(v, "br", "");
  }
  el(v, "button", "JSON", () =>
    download(
      JSON.stringify({ baseCells, mine, remote: remote.cells }, null, 2),
      "conflict.json",
    ),
  );
  el(v, "button", t("Объединить"), async () => {
    const merged = mine.slice();
    for (const { i, choice } of fields) {
      if (!choice.selectedIndex) {
        choice.focus();
        return;
      }
      if (choice.selectedIndex === 2) merged[i] = remote.cells[i];
    }
    if (!confirm(t("Заменить лист?"))) return;
    const digits = state.precision;
    state = { ...remote, precision: digits, cells: merged.filter(Boolean) };
    baseCells = structuredClone(remote.cells);
    index = 0;
    render();
    changed();
    $("versions").close();
    await save();
  });
}

async function remoteNotice(){
  const button=$("remote");
  try{
    const head=await api("/remote/head");
    if(!head.enabled)return;
    button.hidden=false;
    button.textContent=t("Сервер")+" #"+head.rev+" "+(head.status?stateLabel(head.status):"");
  } catch{
    button.hidden=false;
    button.textContent=t("Нет связи");
  }
  setTimeout(remoteNotice,30000);
}
$("remote").onclick=async()=>{
  const revision=await api("/remote/sheet");
  if(!revision.rev)return;
  const opened=edit;
  const v=panel("Сервер");
  el(v,"pre","#"+revision.rev+" · "+stateLabel(revision.status)+"\n"+revision.body.cells.map(c=>c.name+" = "+c.expr+" "+c.unit).join("\n"));
  el(v,"button",t("В черновик"),async()=>{
    if(edit!==opened||!confirm(t("Заменить лист?")))return;
    await save();
    if(edit!==opened)return;
    state.cells=structuredClone(revision.body.cells);
    derivedFrom=undefined;
    index=0;
    render();
    changed();
    $("versions").close();
    await save();
  });
};
remoteNotice();
