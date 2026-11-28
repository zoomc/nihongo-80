const GROUP_SIZE = 10;
const MISSED_KEY = 'nh80.wago.missed.v1';
const DIRECTION_KEY = 'nh80.wago.direction';
const GROUP_KEY = 'nh80.wago.group';
const TIERS = [['核心破冰', 0, 30], ['生活工作', 30, 90], ['N2 突破', 90, 150]];
const HTML_ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const escapeHTML = value => value.replace(/[&<>"']/g, char => HTML_ENTITIES[char]);

function shuffle(items) {
  const result = [...items];
  for (let index = result.length - 1; index > 0; index -= 1) {
    const other = Math.floor(Math.random() * (index + 1));
    [result[index], result[other]] = [result[other], result[index]];
  }
  return result;
}

function audioButton(word, label = '发音') {
  return `<button type="button" class="btn wago-audio" data-speak="${escapeHTML(word.kana)}">${label}</button>`;
}

function formsTable(forms) {
  if (!forms?.length) return '';
  return `<table class="wago-forms" aria-label="常用变形">
    <thead><tr><th scope="col">韩语</th><th scope="col">日语</th><th scope="col">中文说明</th></tr></thead>
    <tbody>${forms.map(([ko, ja, zh]) => `<tr><td lang="ko">${escapeHTML(ko)}</td>
      <td lang="ja">${escapeHTML(ja)}</td><td>${escapeHTML(zh)}</td></tr>`).join('')}</tbody></table>`;
}

function contrastsList(contrasts) {
  if (!contrasts?.length) return '';
  return `<div class="wago-contrast"><strong>易混词</strong><ul>${contrasts.map(([ja, ko, note]) =>
    `<li><b lang="ja">${escapeHTML(ja)}</b> <span lang="ko">${escapeHTML(ko)}</span> · ${escapeHTML(note)}</li>`
  ).join('')}</ul></div>`;
}

function listRow(word, direction, shared) {
  const id = `wago-${escapeHTML(word.id)}`;
  const drop = word.pitch === '⓪'
    ? '平板型，无音调核'
    : `第 ${'⓪①②③④⑤⑥⑦⑧⑨⑩'.indexOf(word.pitch)} 拍后降调`;
  const pitch = word.pitch ? `<span class="wago-pitch" title="${drop}">${word.pitch}</span>` : '';
  const meaning = `<span lang="ko">${escapeHTML(word.ko)}</span><span class="wago-translation">${escapeHTML(word.zh)}</span>`;
  const cue = shared ? `<span lang="ko">${escapeHTML(word.ko)}</span>${pitch}`
    : direction === 'meaning' ? meaning : `<span lang="ja">${escapeHTML(word.kana)}</span>${pitch}`;
  return `<div class="wago-word"><div class="wago-row">
    <button type="button" class="wago-flip" data-wago-action="flip" aria-expanded="false" aria-controls="${id}">
      ${cue}
    </button>${direction === 'kana' ? audioButton(word) : ''}</div>
    <div class="wago-gloss" id="${id}" hidden>
      <div class="wago-word-heading"><strong lang="ja">${escapeHTML(word.kanji)}</strong>
        ${word.kanji !== word.kana ? `<span lang="ja">${escapeHTML(word.kana)}</span>` : ''}${pitch}
        ${word.verb ? `<span class="wago-translation">${escapeHTML(word.verb)}</span>` : ''}
        ${direction === 'meaning' ? audioButton(word) : ''}</div>
      ${direction === 'kana' ? `<div class="wago-meaning">${meaning}</div>` : ''}
      ${word.hook ? `<p>${escapeHTML(word.hook)}</p>` : ''}
      ${formsTable(word.forms)}${contrastsList(word.contrasts)}
    </div></div>`;
}

function listItems(words, direction) {
  if (direction === 'meaning') return words.map(word => `<li>${listRow(word, direction, false)}</li>`).join('');
  const byKana = new Map();
  for (const word of words) {
    if (!byKana.has(word.kana)) byKana.set(word.kana, []);
    byKana.get(word.kana).push(word);
  }
  return [...byKana].map(([kana, entries]) => {
    const shared = entries.length > 1;
    return `<li>${shared ? `<div class="wago-kana-group" lang="ja">${escapeHTML(kana)}</div>` : ''}
      ${entries.map(word => listRow(word, direction, shared)).join('')}</li>`;
  }).join('');
}

function optionLabel(word, context) {
  if (word.text) return `<strong lang="ja">${escapeHTML(word.text)}</strong>`;
  if (context) {
    return `<strong lang="ja">${escapeHTML(word.kanji)}</strong>
      <span class="wago-option-secondary" lang="ja">${escapeHTML(word.kana)}</span>`;
  }
  return `<strong lang="ko">${escapeHTML(word.ko)}</strong><span class="wago-option-secondary">${escapeHTML(word.zh)}</span>`;
}

export function mountWago(root, signal) {
  const {words, topics, readings, practice} = JSON.parse(root.querySelector('[data-wago-data]').textContent);
  const byId = new Map(words.map(word => [word.id, word]));
  const groups = Array.from({length: words.length / GROUP_SIZE}, (_, index) =>
    words.slice(index * GROUP_SIZE, (index + 1) * GROUP_SIZE));
  const view = root.querySelector('[data-wago-view]');
  const practiceById = new Map((practice || []).flat().map(question => [question.id, question]));
  const missed = new Set();
  try {
    for (const id of JSON.parse(localStorage.getItem(MISSED_KEY) || '[]')) {
      if (byId.has(id) || practiceById.has(id)
        || (readings && typeof id === 'string' && id.endsWith(':read') && byId.has(id.slice(0, -5)))) {
        missed.add(id);
      }
    }
  } catch {}

  let group = 0;
  let direction = 'meaning';
  try {
    const saved = Number(localStorage.getItem(GROUP_KEY));
    if (Number.isInteger(saved) && groups[saved]) group = saved;
    if (localStorage.getItem(DIRECTION_KEY) === 'kana') direction = 'kana';
  } catch {}
  let round = null;
  let advanceTimer;
  let answered = false;

  function focusHeading() {
    window.scrollTo(0, 0);
    view.querySelector('h2').focus({preventScroll: true});
  }

  function saveMissed() {
    try { localStorage.setItem(MISSED_KEY, JSON.stringify([...missed])); } catch {}
  }

  function retryButton(primary = false) {
    return missed.size ? `<button type="button" class="btn${primary ? ' primary' : ''}" data-wago-action="retry">错题重刷 · ${missed.size} 题</button>` : '';
  }

  function renderList(focus = false) {
    round = null;
    clearTimeout(advanceTimer);
    const [tier, start, end] = TIERS.find(([, first, last]) => group >= first && group < last);
    view.innerHTML = `
      <div class="wago-toolbar">
        <h2 tabindex="-1">10 词速刷</h2>
        <button type="button" class="btn" data-wago-action="direction">${direction === 'meaning' ? '切到假名提示' : '切到韩中提示'}</button>
      </div>
      <div class="wago-groups">
        <label><span>${tier}</span> <select data-wago-group aria-label="选择词组">
          ${topics.slice(start, end).map((topic, index) => `<option value="${start + index}"${start + index === group ? ' selected' : ''}>第 ${index + 1} 组 · ${escapeHTML(topic)}</option>`).join('')}
        </select></label>
        ${TIERS.filter(([, first]) => first < groups.length && first !== start).map(([name, first]) =>
          `<button type="button" class="btn" data-wago-action="group" data-group="${first}">${name}</button>`).join('')}
      </div>
      <ul class="wago-list">${listItems(groups[group], direction)}</ul>
      <div class="wago-actions">
        <button type="button" class="btn primary" data-wago-action="start">开始本组 10 题闪电测验</button>
        ${practice ? '<button type="button" class="btn" data-wago-action="practice">专项练习 · 12 题</button>' : ''}
        ${retryButton()}
      </div>
      <p class="wago-meta">东京式音调：数字标出哪一拍后下降，⓪ 是平板型。设备发音随语音而异。
        <a href="https://www.gavo.t.u-tokyo.ac.jp/ojad/">查 OJAD 音调与录音</a></p>`;
    if (focus) focusHeading();
  }

  function setExpanded(button, expanded) {
    button.setAttribute('aria-expanded', String(expanded));
    button.closest('.wago-word').querySelector('.wago-gloss').hidden = !expanded;
  }

  function selectGroup(index) {
    if (!groups[index] || index === group) return;
    group = index;
    try { localStorage.setItem(GROUP_KEY, String(group)); } catch {}
    renderList(true);
  }

  function textOptions(choices) {
    return choices.map((text, slot) => ({text, id: `form-${slot}`, correct: slot === 0}));
  }

  function flashQuestion(word) {
    const index = Number(word.id.slice(1)) - 1;
    const options = word.quiz_choices
      ? textOptions(word.quiz_choices)
      : [word, ...word.distractors.map(id => byId.get(id))]
        .map(option => ({...option, correct: option.id === word.id}));
    return {
      id: word.id,
      word,
      prompt: word.quiz_sentence,
      note: word.quiz_note,
      kind: word.quiz_sentence ? 'context' : [3, 7].includes(index % GROUP_SIZE) ? 'listen' : 'meaning',
      options,
    };
  }

  function readingQuestion(word) {
    return {id: `${word.id}:read`, word, kind: 'read',
      options: textOptions([word.kana, ...readings[word.kana]])};
  }

  function authoredQuestion(question) {
    return {...question, word: byId.get(question.word), options: textOptions(question.choices)};
  }

  function retryQuestion(id) {
    if (byId.has(id)) return flashQuestion(byId.get(id));
    if (practiceById.has(id)) return authoredQuestion(practiceById.get(id));
    return readingQuestion(byId.get(id.slice(0, -5)));
  }

  function startRound(mode) {
    const questions = mode === 'retry' ? [...missed].map(retryQuestion)
      : mode === 'practice' ? [...groups[group].map(readingQuestion), ...practice[group].map(authoredQuestion)]
      : groups[group].map(flashQuestion);
    if (!questions.length) return;
    for (const question of questions) question.options = shuffle(question.options);
    round = {questions: shuffle(questions), index: 0, correct: 0, mode};
    renderQuestion();
  }

  function renderQuestion() {
    const {word, kind, prompt: sentence, options} = round.questions[round.index];
    answered = false;
    const listening = kind === 'listen';
    const instruction = {
      context: '选出最合适的词', listen: '听发音，选中韩释义', meaning: '看假名，选中韩释义',
      read: '选出这个词的读法', grammar: '选出正确的活用或接续', related: '选出符合语境的表达',
    }[kind];
    const title = {retry: '错题重刷', practice: '专项练习', flash: '闪电测验'}[round.mode];
    const prompt = sentence
      ? `<p class="wago-sentence"${kind === 'context' ? ' lang="ja"' : ''}>${escapeHTML(sentence)}</p>`
      : kind === 'read'
        ? `<div class="wago-prompt">
            ${word.kanji !== word.kana ? `<strong class="wago-kana" lang="ja">${escapeHTML(word.kanji)}</strong>` : ''}
            <span lang="ko">${escapeHTML(word.ko)}</span><span class="wago-translation">${escapeHTML(word.zh)}</span>
          </div>`
      : `<div class="wago-prompt">
          <strong lang="ja" class="wago-kana" data-wago-kana${listening ? ' hidden' : ''}>${escapeHTML(word.kana)}</strong>
          ${audioButton(word, listening ? '听发音' : '发音')}
          ${listening ? '<button type="button" class="btn" data-wago-action="show-kana">显示假名</button>' : ''}
        </div>`;

    view.innerHTML = `
      <div class="wago-toolbar">
        <h2 tabindex="-1">${title} · ${round.index + 1} / ${round.questions.length}</h2>
        <button type="button" class="btn" data-wago-action="back">返回词表</button>
      </div>
      <p class="wago-instruction">${instruction}</p>${prompt}
      <div class="wago-options" role="group" aria-label="选项">
        ${options.map(option => `<button type="button" class="btn wago-option" data-wago-action="answer"
          data-word="${escapeHTML(option.id)}" data-correct="${option.correct}">${optionLabel(option, kind === 'context')}</button>`).join('')}
      </div>
      <div class="wago-feedback" role="status" aria-live="polite"></div>
      <button type="button" class="btn primary wago-next" data-wago-action="next" hidden>下一题</button>`;
    focusHeading();
  }

  function submitAnswer(button) {
    if (answered) return;
    answered = true;
    const {id, word, kind, note} = round.questions[round.index];
    const correct = button.dataset.correct === 'true';
    for (const option of view.querySelectorAll('.wago-option')) {
      option.setAttribute('aria-disabled', 'true');
      if (option.dataset.correct === 'true') {
        option.classList.add('is-correct');
        option.insertAdjacentHTML('beforeend', '<span class="wago-answer-state">正确</span>');
      }
    }
    if (correct) {
      round.correct += 1;
      missed.delete(id);
      advanceTimer = setTimeout(nextQuestion, 400);
    } else {
      missed.add(id);
      button.classList.add('is-wrong');
      button.insertAdjacentHTML('beforeend', '<span class="wago-answer-state">选错</span>');
      view.querySelector('.wago-feedback').innerHTML = `
        <strong lang="ja">${escapeHTML(word.kanji)}</strong> <span lang="ja">${escapeHTML(word.kana)}</span>
        ${kind === 'read' ? audioButton(word) : ''}
        <p>${escapeHTML(note || word.hook || `${word.ko} · ${word.zh}`)}</p>`;
      const next = view.querySelector('.wago-next');
      if (round.index + 1 === round.questions.length) next.textContent = '查看结果';
      next.hidden = false;
    }
    saveMissed();
  }

  function nextQuestion() {
    round.index += 1;
    if (round.index < round.questions.length) {
      renderQuestion();
      return;
    }
    view.innerHTML = `
      <h2 tabindex="-1">${round.mode === 'retry' ? '本轮重刷结束' : '本组完成'}</h2>
      <p class="wago-result">答对 ${round.correct} / ${round.questions.length} 题</p>
      <div class="wago-actions">
        ${retryButton(true)}
        ${round.mode === 'flash' && practice ? '<button type="button" class="btn" data-wago-action="practice">专项练习 · 12 题</button>' : ''}
        <button type="button" class="btn${missed.size ? '' : ' primary'}" data-wago-action="next-group">${group + 1 < groups.length ? '下一组 10 词' : '回到第 1 组'}</button>
        <button type="button" class="btn" data-wago-action="back">返回本组词表</button>
      </div>`;
    focusHeading();
  }

  view.removeAttribute('role');
  renderList();
  view.addEventListener('change', event => {
    if (event.target.matches('[data-wago-group]')) selectGroup(Number(event.target.value));
  }, {signal});
  view.addEventListener('click', event => {
    const button = event.target.closest('[data-wago-action]');
    if (!button) return;
    switch (button.dataset.wagoAction) {
      case 'flip':
        setExpanded(button, button.getAttribute('aria-expanded') !== 'true');
        break;
      case 'direction': {
        direction = direction === 'meaning' ? 'kana' : 'meaning';
        try { localStorage.setItem(DIRECTION_KEY, direction); } catch {}
        renderList();
        view.querySelector('[data-wago-action="direction"]').focus();
        break;
      }
      case 'show-kana':
        view.querySelector('[data-wago-kana]').hidden = false;
        button.hidden = true;
        view.querySelector('.wago-audio').focus({preventScroll: true});
        break;
      case 'group':
        selectGroup(Number(button.dataset.group));
        break;
      case 'start':
        startRound('flash');
        break;
      case 'practice':
        startRound('practice');
        break;
      case 'retry':
        startRound('retry');
        break;
      case 'answer':
        submitAnswer(button);
        break;
      case 'next':
        nextQuestion();
        break;
      case 'next-group':
        if (groups.length === 1) renderList(true);
        else selectGroup((group + 1) % groups.length);
        break;
      case 'back':
        renderList(true);
        break;
    }
  }, {signal});
  signal.addEventListener('abort', () => clearTimeout(advanceTimer), {once: true});
}
