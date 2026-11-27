const GROUP_SIZE = 10;
const MISSED_KEY = 'nh80.wago.missed.v1';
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
  return `<button type="button" class="btn wago-audio" data-speak="${escapeHTML(word.kanji)}">${label}</button>`;
}

function listRow(word) {
  const id = `wago-${escapeHTML(word.id)}`;
  const drop = word.pitch === '⓪'
    ? '平板型，无音调核'
    : `第 ${'⓪①②③④⑤⑥⑦⑧⑨⑩'.indexOf(word.pitch)} 拍后降调`;
  return `<li class="wago-word"><div class="wago-row">
    <button type="button" class="wago-flip" data-wago-action="flip" aria-expanded="false" aria-controls="${id}">
      <span lang="ja">${escapeHTML(word.kana)}</span><span class="wago-pitch" aria-label="${drop}">${word.pitch}</span>
    </button>${audioButton(word)}</div>
    <div class="wago-gloss" id="${id}" hidden>
      <strong lang="ja">${escapeHTML(word.kanji)}</strong>
      <span>${escapeHTML(word.zh)}</span><span lang="ko">${escapeHTML(word.ko)}</span>
      <p>${escapeHTML(word.hook)}</p>
    </div></li>`;
}

function optionLabel(word, context) {
  if (context) {
    return `<strong lang="ja">${escapeHTML(word.kanji)}</strong>
      <span class="wago-option-secondary" lang="ja">${escapeHTML(word.kana)}</span>`;
  }
  return `<strong>${escapeHTML(word.zh)}</strong><span class="wago-option-secondary" lang="ko">${escapeHTML(word.ko)}</span>`;
}

export function mountWago(root, signal) {
  const words = JSON.parse(root.querySelector('[data-wago-data]').textContent);
  const byId = new Map(words.map(word => [word.id, word]));
  const bySpelling = new Map(words.map(word => [word.kanji, word]));
  const groups = Array.from({length: words.length / GROUP_SIZE}, (_, index) =>
    words.slice(index * GROUP_SIZE, (index + 1) * GROUP_SIZE));
  const view = root.querySelector('[data-wago-view]');
  const missed = new Set();
  try {
    for (const id of JSON.parse(localStorage.getItem(MISSED_KEY) || '[]')) {
      if (byId.has(id)) missed.add(id);
    }
  } catch {}

  let group = 0;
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
    return missed.size ? `<button type="button" class="btn${primary ? ' primary' : ''}" data-wago-action="retry">错词重刷 · ${missed.size} 词</button>` : '';
  }

  function renderList(focus = false) {
    round = null;
    clearTimeout(advanceTimer);
    view.innerHTML = `
      <div class="wago-toolbar">
        <h2 tabindex="-1">10 词速刷</h2>
        <button type="button" class="btn" data-wago-action="flip-all" aria-pressed="false">全部翻开</button>
      </div>
      <div class="wago-groups" role="group" aria-label="选择词组">
        ${groups.map((_, index) => `<button type="button" class="btn" data-wago-action="group"
          data-group="${index}" aria-pressed="${index === group}">第 ${index + 1} 组</button>`).join('')}
      </div>
      <ul class="wago-list">${groups[group].map(listRow).join('')}</ul>
      <div class="wago-actions">
        <button type="button" class="btn primary" data-wago-action="start">开始本组 10 题闪电测验</button>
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

  function syncToggle() {
    const allOpen = [...view.querySelectorAll('.wago-flip')].every(button => button.getAttribute('aria-expanded') === 'true');
    const toggle = view.querySelector('[data-wago-action="flip-all"]');
    toggle.setAttribute('aria-pressed', String(allOpen));
    toggle.textContent = allOpen ? '全部收起' : '全部翻开';
  }

  function startRound(retry) {
    const targets = retry ? [...missed].map(id => byId.get(id)) : groups[group];
    if (!targets.length) return;
    const questions = targets.map(word => {
      const index = words.indexOf(word) % GROUP_SIZE;
      return {
        word,
        context: index < 3,
        listening: index === 3 || index === 7,
        options: shuffle([word, ...word.distractors.map(spelling => bySpelling.get(spelling))]),
      };
    });
    round = {questions: shuffle(questions), index: 0, correct: 0, retry};
    renderQuestion();
  }

  function renderQuestion() {
    const {word, context, listening, options} = round.questions[round.index];
    answered = false;
    const instruction = context ? '选出最合适的词' : listening ? '听发音，选中韩释义' : '看假名，选中韩释义';
    const prompt = context
      ? `<p class="wago-sentence" lang="ja">${escapeHTML(word.quiz_sentence)}</p>`
      : `<div class="wago-prompt">
          <strong lang="ja" class="wago-kana" data-wago-kana${listening ? ' hidden' : ''}>${escapeHTML(word.kana)}</strong>
          ${audioButton(word, listening ? '听发音' : '发音')}
          ${listening ? '<button type="button" class="btn" data-wago-action="show-kana">显示假名</button>' : ''}
        </div>`;

    view.innerHTML = `
      <div class="wago-toolbar">
        <h2 tabindex="-1">${round.retry ? '错词重刷' : '闪电测验'} · ${round.index + 1} / ${round.questions.length}</h2>
        <button type="button" class="btn" data-wago-action="back">返回词表</button>
      </div>
      <p class="wago-instruction">${instruction}</p>${prompt}
      <div class="wago-options" role="group" aria-label="选项">
        ${options.map(option => `<button type="button" class="btn wago-option" data-wago-action="answer"
          data-word="${escapeHTML(option.id)}">${optionLabel(option, context)}</button>`).join('')}
      </div>
      <div class="wago-feedback" role="status" aria-live="polite"></div>
      <button type="button" class="btn primary wago-next" data-wago-action="next" hidden>下一题</button>`;
    focusHeading();
  }

  function submitAnswer(button) {
    if (answered) return;
    answered = true;
    const {word} = round.questions[round.index];
    const correct = button.dataset.word === word.id;
    for (const option of view.querySelectorAll('.wago-option')) {
      option.setAttribute('aria-disabled', 'true');
      if (option.dataset.word === word.id) {
        option.classList.add('is-correct');
        option.insertAdjacentHTML('beforeend', '<span class="wago-answer-state">正确</span>');
      }
    }
    if (correct) {
      round.correct += 1;
      missed.delete(word.id);
      advanceTimer = setTimeout(nextQuestion, 400);
    } else {
      missed.add(word.id);
      button.classList.add('is-wrong');
      button.insertAdjacentHTML('beforeend', '<span class="wago-answer-state">选错</span>');
      view.querySelector('.wago-feedback').innerHTML = `
        <strong lang="ja">${escapeHTML(word.kanji)}</strong> <span lang="ja">${escapeHTML(word.kana)}</span>
        <p>${escapeHTML(word.hook)}</p>`;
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
      <h2 tabindex="-1">${round.retry ? '本轮重刷结束' : `第 ${group + 1} 组完成`}</h2>
      <p class="wago-result">答对 ${round.correct} / ${round.questions.length} 题</p>
      <div class="wago-actions">
        ${retryButton(true)}
        <button type="button" class="btn${missed.size ? '' : ' primary'}" data-wago-action="next-group">${group + 1 < groups.length ? '下一组 10 词' : '回到第 1 组'}</button>
        <button type="button" class="btn" data-wago-action="back">返回本组词表</button>
      </div>`;
    focusHeading();
  }

  view.removeAttribute('role');
  renderList();
  view.addEventListener('click', event => {
    const button = event.target.closest('[data-wago-action]');
    if (!button) return;
    switch (button.dataset.wagoAction) {
      case 'flip':
        setExpanded(button, button.getAttribute('aria-expanded') !== 'true');
        syncToggle();
        break;
      case 'flip-all': {
        const expanded = button.getAttribute('aria-pressed') !== 'true';
        for (const item of view.querySelectorAll('.wago-flip')) setExpanded(item, expanded);
        syncToggle();
        break;
      }
      case 'show-kana':
        view.querySelector('[data-wago-kana]').hidden = false;
        button.hidden = true;
        view.querySelector('.wago-audio').focus({preventScroll: true});
        break;
      case 'group':
        if (group === Number(button.dataset.group)) break;
        group = Number(button.dataset.group);
        renderList(true);
        break;
      case 'start':
        startRound(false);
        break;
      case 'retry':
        startRound(true);
        break;
      case 'answer':
        submitAnswer(button);
        break;
      case 'next':
        nextQuestion();
        break;
      case 'next-group':
        group = (group + 1) % groups.length;
        renderList(true);
        break;
      case 'back':
        renderList(true);
        break;
    }
  }, {signal});
  signal.addEventListener('abort', () => clearTimeout(advanceTimer), {once: true});
}
