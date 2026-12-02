import { dailyQueue, Rating, reviewCard, studyDay } from './wago_review.mjs';

const GROUP_SIZE = 30;
const TOPIC_SIZE = 10;
const groupRange = (first, end) => Array.from({length: end - first}, (_, i) => first + i);
// Keep the original storage indices when changing the study order.
const TIERS = [
  ['高频会话', [50, 51]],
  ['核心破冰', groupRange(0, 10)],
  ['生活工作', [...groupRange(10, 12), ...groupRange(13, 30)]],
  ['软件与交接', [12]],
  ['N2 突破', groupRange(30, 50)],
];
const STUDY_ORDER = TIERS.flatMap(([, indices]) => indices);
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

function relatedList(sets) {
  if (!sets?.length) return '';
  return `<div class="wago-related"><strong>关联词</strong>${sets.map(([entries, note]) =>
    `<div class="wago-related-set"><p>${escapeHTML(note)}</p><ul>${entries.map(([ja, kana, ko]) =>
      `<li><b lang="ja">${escapeHTML(ja)}</b> ${ja === kana ? '' : `<span lang="ja">（${escapeHTML(kana)}）</span>`}
        <span lang="ko">${escapeHTML(ko)}</span></li>`).join('')}</ul></div>`
  ).join('')}</div>`;
}

function homophoneList(word) {
  if (!word.homophones) return '';
  return `<div class="wago-contrast"><strong>同音辨析</strong>
    <p>本词常见搭配 <b lang="ja">${escapeHTML(word.homophone)}</b></p>
    <ul>${word.homophones.map(([ja, ko, context]) => `<li><b lang="ja">${escapeHTML(ja)}</b>
      <span lang="ko">${escapeHTML(ko)}</span><div lang="ja">${escapeHTML(context)}</div></li>`).join('')}</ul></div>`;
}

function usageBox(word) {
  if (!word.usage) return '';
  const [phrase, note] = word.usage;
  return `<div class="wago-usage"><strong>常见搭配</strong>
    <p lang="ja">${escapeHTML(phrase)}</p>
    ${note ? `<p>${escapeHTML(note)}</p>` : ''}</div>`;
}

function listRow(word, direction, shared) {
  const id = `wago-${escapeHTML(word.id)}`;
  const drop = word.pitch.split('・').map(mark => mark === '⓪'
    ? '平板型，无音调核'
    : `第 ${'⓪①②③④⑤⑥⑦⑧⑨⑩'.indexOf(mark)} 拍后降调`).join('；');
  const pitch = word.pitch ? `<span class="wago-pitch" title="${drop}">${word.pitch}</span>` : '';
  const meaning = `<span lang="ko">${escapeHTML(word.ko)}</span><span class="wago-translation">${escapeHTML(word.zh)}</span>`;
  const cue = shared ? `<span lang="ko">${escapeHTML(word.ko)}</span>${pitch}`
    : direction === 'meaning' ? meaning : `<span lang="ja">${escapeHTML(word.kana)}</span>${pitch}`;
  return `<div class="wago-word" id="word-${escapeHTML(word.id)}"><div class="wago-row">
    <button type="button" class="wago-flip" data-wago-action="flip" aria-expanded="false" aria-controls="${id}">
      ${cue}
    </button>${direction === 'kana' ? audioButton(word) : ''}</div>
    <div class="wago-gloss" id="${id}" hidden>
      <div class="wago-word-heading"><strong class="wago-writing" lang="ja">${escapeHTML(word.kanji)}</strong>
        ${word.kanji !== word.kana ? `<span class="wago-reading" lang="ja">${escapeHTML(word.kana)}</span>` : ''}${pitch}
        ${word.verb ? `<span class="wago-verb">${escapeHTML(word.verb)}</span>` : ''}
        ${direction === 'meaning' ? audioButton(word) : ''}</div>
      ${direction === 'kana' ? `<div class="wago-meaning">${meaning}</div>` : ''}
      ${word.hook ? `<p class="wago-note">${escapeHTML(word.hook)}</p>` : ''}
      ${usageBox(word)}${formsTable(word.forms)}${homophoneList(word)}${contrastsList(word.contrasts)}${relatedList(word.related)}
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
  const groups = Array.from({length: words.length / GROUP_SIZE}, (_, i) => words.slice(i * GROUP_SIZE, (i + 1) * GROUP_SIZE));
  const themes = groups.map((_, i) => topics.slice(i * 3, i * 3 + 3));
  const practiceById = new Map(practice.flat().map(question => [question.id, question]));
  const storage = window.NHLearning;
  const view = root.querySelector('[data-wago-view]');
  const storedGroup = () => groups[storage.get('wago:group')] ? storage.get('wago:group') : STUDY_ORDER[0];
  const daily = root.hasAttribute('data-wago-daily');
  const roundKey = (retry, quick) => retry ? 'wago:retry' : (quick ? 'wago:quick:' : 'wago:round:') + group;
  const savedRound = () => storage.get(roundKey(false, false));
  const record = hash => window.NHResume?.record(hash);
  const modeAnchor = (retry, quick) => retry ? '#retry-round' : (quick ? '#quick-round-' : '#group-round-') + group;
  const done = i => Number(storage.get('wago:done:' + i)) || 0;
  const missed = () => storage.entries('wago:miss:').filter(([id, wrong]) => wrong === true && question(id)).map(([id]) => id);
  let group = storedGroup();
  let direction = storage.get('wago:direction') === 'kana' ? 'kana' : 'meaning';
  let interacted = false;
  let round = null;
  let advanceTimer;
  let answered = false;
  let currentDay;
  const ordered = STUDY_ORDER.flatMap(i => groups[i].map(word => ({id: word.id, group: i})));
  const cardKey = id => 'drill:card:' + id;
  const dayKey = day => 'drill:day:' + day;
  const planFor = day => dailyQueue(ordered, new Set(STUDY_ORDER.filter(i => done(i))),
    new Map(storage.entries('drill:card:')), new Set(missed().map(id => question(id).word.id)), day);

  function renderDaily(focus = false) {
    round = null;
    clearTimeout(advanceTimer);
    const day = studyDay();
    const saved = storage.get(dayKey(day));
    const plan = saved || planFor(day);
    const count = plan.regular.length + plan.extra.length;
    const answered = saved?.answers.length || 0;
    view.innerHTML = `<section class="card daily-queue">
      <div class="wago-toolbar"><h2 tabindex="-1">今日队列</h2>
        <time>${new Date(day * 86400000).toISOString().slice(0,10)} · 日本时间</time></div>
      <dl><div><dt>常规练习</dt><dd>${plan.regular.length} / 50</dd></div>
          <div><dt>到期补考</dt><dd>${plan.extra.length} / 15</dd></div></dl>
      ${plan.carry ? `<p class="small">另有 ${plan.carry} 个到期错词顺延。</p>` : ''}
      ${saved ? `<p>已作答 ${answered} / ${count}，答对 ${saved.answers.filter(g => g > 1).length} 题</p>` : ''}
      ${answered < count ? `<button class="btn primary" type="button" data-wago-action="daily">${answered ? '继续今日练习' : '开始今日练习'}</button>`
        : `<p>${count ? '今天的练习已完成。' : '今天没有符合间隔要求的词。'}</p>`}
    </section>`;
    if (focus) focusHeading();
  }

  function dailyId(id, day) {
    const word = byId.get(id);
    const variants = [id + ':read', id + ':cue', id];
    if (word.homophone_prompt) variants.push(id + ':same');
    return variants[(day + Number(id.slice(1))) % variants.length];
  }

  async function startDaily(button, resume = false) {
    // Pull an existing plan before starting on a second bound device.
    if (button) button.disabled = true;
    if (!resume && navigator.onLine) {
      let timer;
      try {
        await Promise.race([window.NHSync.start(), new Promise(resolve => { timer = setTimeout(resolve, 1500); })]);
      } finally { clearTimeout(timer); }
    }
    if (signal.aborted) return;
    currentDay = studyDay();
    const stored = storage.get(dayKey(currentDay));
    const plan = stored || {...planFor(currentDay), answers: []};
    const ids = [...plan.regular, ...plan.extra];
    if ((resume && !stored) || !ids.length || plan.answers.length >= ids.length) return renderDaily();
    if (!stored) storage.put(dayKey(currentDay), plan);
    if (!resume) record('#daily-round');
    const questions = ids.map(id => question(dailyId(id, currentDay)));
    for (const q of questions) q.options = shuffle(q.options);
    round = {daily: true, plan, questions, index: plan.answers.length, correct: plan.answers.filter(g => g > 1).length};
    renderQuestion();
  }

  function remember(word, grade, day = studyDay()) {
    const key = cardKey(word.id);
    const before = storage.get(key);
    const after = reviewCard(before, day, grade);
    return before !== after ? [key, after] : null;
  }

  function focusHeading() {
    window.scrollTo(0, 0);
    view.querySelector('h2')?.focus({preventScroll: true});
  }

  function directory() {
    return `<details class="wago-directory" data-wago-directory><summary>${words.length} 词目录 <span>${groups.length} 组</span></summary>
      <nav class="wago-directory-nav" aria-label="目录阶段跳转">
        ${TIERS.map(([name, [first]]) => `<a href="#wago-stage-${first}">${name}</a>`).join('')}
      </nav>
      ${TIERS.map(([name, indices]) => `<section id="wago-stage-${indices[0]}"><h3>${name}<span>${indices.length * GROUP_SIZE} 词</span></h3>
        <ol start="${STUDY_ORDER.indexOf(indices[0]) + 1}">${indices.map(index => {
          const names = themes[index];
          return `<li><button type="button" data-wago-action="group" data-group="${index}" ${index === group ? 'aria-current="true"' : ''}>
            <span class="wago-directory-number">${String(STUDY_ORDER.indexOf(index) + 1).padStart(2, '0')}</span>
            <span class="wago-directory-name">${names.map(escapeHTML).join(' · ')}</span>
            ${done(index) ? '<small>已练</small>' : ''}</button></li>`;
        }).join('')}</ol></section>`).join('')}</details>`;
  }

  function retryButton() {
    const count = missed().length;
    return count ? `<button type="button" class="btn" data-wago-action="retry">错题重练 · ${count} 题</button>` : '';
  }

  function renderList(focus = false) {
    if (daily) return renderDaily(focus);
    round = null;
    clearTimeout(advanceTimer);
    const [tier] = TIERS.find(([, indices]) => indices.includes(group));
    const position = STUDY_ORDER.indexOf(group);
    const saved = savedRound();
    const pending = saved?.ids && saved.index < saved.ids.length;
    view.innerHTML = `${directory()}
      <div class="wago-group-intro">
        <p class="wago-stage">${tier} · 第 ${position + 1} / ${groups.length} 组</p>
        <h2 tabindex="-1">${escapeHTML(themes[group][0])}</h2>
        <p class="wago-topic-line">${themes[group].slice(1).map(escapeHTML).join(' · ')}</p>
        <div class="wago-toolbar">
          <span>第 ${position * GROUP_SIZE + 1}–${(position + 1) * GROUP_SIZE} 词</span>
          <button type="button" class="btn" data-wago-action="direction">${direction === 'meaning' ? '切到假名提示' : '切到韩中提示'}</button>
        </div>
      </div>
      <div class="wago-actions wago-entries">
        <a class="btn primary" href="/wago-review.html">每日复习</a>
        <button type="button" class="btn" data-wago-action="quick">10 题快测</button>
        ${retryButton()}
      </div>
      <ul class="wago-list">${listItems(groups[group], direction)}</ul>
      <div class="wago-actions">
        <button type="button" class="btn primary" data-wago-action="start">${pending ? `继续练习 · ${saved.index + 1} / ${saved.ids.length}` : `开始练习 · ${roundIds().length} 题`}</button>
      </div>
      <nav class="wago-pager" aria-label="相邻词组">
        <button type="button" class="btn" data-wago-action="group" data-group="${STUDY_ORDER[position - 1] ?? -1}" ${position === 0 ? 'disabled' : ''}>上一组</button>
        <button type="button" class="btn" data-wago-action="group" data-group="${STUDY_ORDER[position + 1] ?? -1}" ${position === groups.length - 1 ? 'disabled' : ''}>下一组</button>
      </nav>
      <p class="wago-meta">数字标出东京式音调在哪一拍后下降，⓪ 为平板型，并列数字表示读法有不同音调。
        <a href="https://www.gavo.t.u-tokyo.ac.jp/ojad/">查音调与录音</a></p>`;
    if (focus) focusHeading();
  }

  function selectGroup(index) {
    if (!groups[index]) return;
    if (/^#wago-stage-/.test(location.hash)) history.replaceState(history.state, '', location.pathname + location.search);
    group = index;
    storage.put('wago:group', group);
    record('');
    renderList(true);
  }

  function textOptions(choices) {
    return choices.map((text, i) => ({text, id: `form-${i}`, correct: i === 0}));
  }

  function question(id) {
    const authored = practiceById.get(id);
    if (authored) return {...authored, word: byId.get(authored.word), options: textOptions(authored.choices)};
    const [wordId, type] = id.split(':');
    const word = byId.get(wordId);
    if (!word) return null;
    if (type === 'same' && word.homophone_prompt) {
      return {id, word, kind: 'same', prompt: word.homophone_prompt, note: word.homophone,
        options: textOptions([word.kanji, ...word.homophones.map(([ja]) => ja)])};
    }
    if (type === 'cue') return {id, word, kind: 'cue', options: textOptions([word.kana, ...readings[word.kana]])};
    if (type === 'read') return {id, word, kind: 'read', options: textOptions([word.kana, ...readings[word.kana]])};
    const index = (Number(word.id.slice(1)) - 1) % TOPIC_SIZE;
    return {
      id, word, prompt: word.quiz_sentence, note: word.quiz_note,
      kind: word.quiz_sentence ? 'context' : [3, 7].includes(index) ? 'listen' : 'meaning',
      options: word.quiz_choices ? textOptions(word.quiz_choices) : [word, ...word.distractors.map(key => byId.get(key))]
        .map(option => ({...option, correct: option.id === word.id})),
    };
  }

  function saveRound(index = round.index) {
    if (round.daily) return;
    storage.put(roundKey(round.retry, round.quick), {
      ids: round.questions.map(q => q.id), index, correct: round.correct, wrong: round.wrong,
    });
  }

  function roundIds() {
    const wordQuestions = groups[group].flatMap(word => word.homophone_prompt
      ? [word.id, word.id + ':read', word.id + ':same']
      : [word.id, word.id + ':read']);
    const groupQuestions = practice.slice(group * 3, group * 3 + 3).flat().map(q => q.id);
    return [...wordQuestions, ...groupQuestions];
  }

  function start(retry = false, quick = false, resumeOnly = false) {
    const saved = storage.get(roundKey(retry, quick));
    const expected = roundIds();
    const resume = Array.isArray(saved?.ids) &&
      (quick ? saved.ids.length === 10 : retry ? saved.ids.length > 0 && saved.ids.length <= 100
        : saved.ids.length === 36 || (saved.ids.length >= 66 && saved.ids.length <= expected.length)) &&
      new Set(saved.ids).size === saved.ids.length &&
      Number.isInteger(saved.index) && saved.index >= 0 && saved.index < saved.ids.length &&
      saved.ids.every(id => typeof id === 'string' && (quick || retry ? question(id) : expected.includes(id)));
    if (resumeOnly && !resume) return;
    let ids = resume ? saved.ids : retry ? missed().slice(0, 100) : shuffle(expected);
    if (quick && !resume) {
      const authored = shuffle(practice.slice(group * 3, group * 3 + 3).flat()).slice(0, 3);
      const seen = new Set(authored.map(q => q.word));
      const words = shuffle(groups[group].filter(word => !seen.has(word.id))).slice(0, 10 - seen.size);
      ids = shuffle([...new Map(authored.map(q => [q.word, q.id])).values(),
        ...words.map((word, index) => index % 3 ? word.id + ':cue' : word.id)]);
    }
    if (!ids.length) return;
    const questions = ids.map(question);
    for (const q of questions) q.options = shuffle(q.options);
    round = {questions, retry, quick, index: resume ? saved.index : 0,
      correct: resume ? saved.correct : 0, wrong: resume ? saved.wrong : null};
    if (!resumeOnly) {
      saveRound();
      record(modeAnchor(retry, quick));
    }
    renderQuestion();
  }

  function renderQuestion() {
    const {word, kind, prompt: sentence, options} = round.questions[round.index];
    answered = false;
    const listening = kind === 'listen';
    const instruction = {
      context: '选出最合适的词', listen: '听发音，选中韩释义', meaning: '看假名，选中韩释义',
      read: '选出这个词的读法', cue: '根据韩中释义选日语', same: '按场景选出同音词', grammar: '选出正确的活用或接续', related: '选出符合语境的表达',
    }[kind];
    const prompt = sentence
      ? `<p class="wago-sentence" ${kind === 'context' || kind === 'same' ? 'lang="ja"' : ''}>${escapeHTML(sentence)}</p>`
      : kind === 'read' || kind === 'cue'
        ? `<div class="wago-prompt">
            ${kind === 'read' && word.kanji !== word.kana ? `<strong class="wago-kana" lang="ja">${escapeHTML(word.kanji)}</strong>` : ''}
            <span lang="ko">${escapeHTML(word.ko)}</span><span class="wago-translation">${escapeHTML(word.zh)}</span>
          </div>`
        : `<div class="wago-prompt">
          <strong lang="ja" class="wago-kana" data-wago-kana ${listening ? 'hidden' : ''}>${escapeHTML(word.kana)}</strong>
          ${audioButton(word, listening ? '听发音' : '发音')}
          ${listening ? '<button type="button" class="btn" data-wago-action="show-kana">显示假名</button>' : ''}
        </div>`;

    view.innerHTML = `<div class="wago-toolbar">
      <h2 tabindex="-1">${round.daily ? (round.index < round.plan.regular.length ? '常规练习' : '到期补考') : round.quick ? '10 题快测' : round.retry ? '错题重练' : '本组练习'} · ${round.index + 1} / ${round.questions.length}</h2>
      <button type="button" class="btn" data-wago-action="back">${daily ? '返回今日队列' : '返回词表'}</button>
    </div>
    <progress class="wago-quiz-progress" max="${round.questions.length}" value="${round.index}" aria-label="本轮答题进度"></progress>
    <p class="wago-instruction">${instruction}</p>${prompt}
    <div class="wago-options" role="group" aria-label="选项">
      ${options.map(option => `<button type="button" class="btn wago-option" data-wago-action="answer"
        data-word="${escapeHTML(option.id)}" data-correct="${option.correct}">${optionLabel(option, kind === 'context')}</button>`).join('')}
    </div>
    <div class="wago-feedback" role="status" aria-live="polite"></div>
    ${round.daily || round.quick ? '<button type="button" class="btn wago-forgot" data-wago-action="forgot">忘了</button>' : ''}
    <button type="button" class="btn primary wago-next" data-wago-action="next" hidden>下一题</button>`;
    if (round.wrong) {
      const previous = [...view.querySelectorAll('.wago-option')].find(button => button.dataset.word === round.wrong);
      if (previous) showAnswer(previous, false);
    }
    focusHeading();
  }

  function showAnswer(button, correct) {
    answered = true;
    const forgot = view.querySelector('.wago-forgot');
    if (forgot) forgot.hidden = true;
    const {word, kind, note} = round.questions[round.index];
    for (const option of view.querySelectorAll('.wago-option')) {
      option.setAttribute('aria-disabled', 'true');
      if (option.dataset.correct === 'true') {
        option.classList.add('is-correct');
        option.insertAdjacentHTML('beforeend', '<span class="wago-answer-state">正确</span>');
      }
    }
    if (correct) return;
    button?.classList.add('is-wrong');
    button?.insertAdjacentHTML('beforeend', '<span class="wago-answer-state">选错</span>');
    view.querySelector('.wago-feedback').innerHTML = `
      <strong lang="ja">${escapeHTML(word.kanji)}</strong> <span lang="ja">${escapeHTML(word.kana)}</span>
      ${kind === 'read' ? audioButton(word) : ''}
      <p>${escapeHTML(note || word.hook || word.homophone || `${word.ko} · ${word.zh}`)}</p>`;
    const next = view.querySelector('.wago-next');
    if (round.index + 1 === round.questions.length) next.textContent = '查看结果';
    next.hidden = false;
  }

  function submit(button) {
    if (answered) return;
    if (!round.daily) {
      const latest = storage.get(roundKey(round.retry, round.quick));
      if (!latest || latest.index !== round.index || latest.ids.join() !== round.questions.map(q => q.id).join()) {
        const {retry, quick} = round;
        renderList();
        start(retry, quick, true);
        return;
      }
    }
    record(round.daily ? '#daily-round' : modeAnchor(round.retry, round.quick));
    const {id, word} = round.questions[round.index];
    const correct = button?.dataset.correct === 'true';
    const grade = correct ? Rating.Good : Rating.Again;
    const changes = [];
    if (round.daily) {
      if (studyDay() !== currentDay) return renderDaily(true);
      const latest = storage.get(dayKey(currentDay));
      if (latest?.answers.length !== round.index || latest.regular.join() !== round.plan.regular.join() ||
          latest.extra.join() !== round.plan.extra.join()) {
        return renderDaily(true);
      }
      changes.push([dayKey(currentDay), {...latest, answers: [...latest.answers, grade]}]);
    } else changes.push(['wago:miss:' + id, !correct]);
    if (round.daily || round.quick || !correct) {
      const update = remember(word, grade, round.daily ? currentDay : studyDay());
      if (update) changes.push(update);
    }
    storage.putMany(changes);
    showAnswer(button, correct);
    if (correct) {
      round.correct++;
      if (round.index + 1 < round.questions.length) saveRound(round.index + 1);
      else finishPractice();
      advanceTimer = setTimeout(next, 400);
    } else {
      round.wrong = button?.dataset.word;
      saveRound();
    }
  }

  function finishPractice() {
    if (round.daily || round.finished) return;
    round.finished = true;
    const changes = [[roundKey(round.retry, round.quick), null]];
    if (!round.retry && !round.quick) changes.push(['wago:done:' + group, done(group) + 1]);
    storage.putMany(changes);
    record('');

  }

  function next() {
    round.index++;
    round.wrong = null;
    if (round.index < round.questions.length) {
      saveRound();
      renderQuestion();
      return;
    }
    if (round.daily) { record(''); return renderDaily(true); }
    finishPractice();
    const nextGroup = STUDY_ORDER[STUDY_ORDER.indexOf(group) + 1];
    view.innerHTML = `<h2 tabindex="-1">${round.quick ? '快测完成' : round.retry ? '错题重练结束' : '本组练习完成'}</h2>
      <p class="wago-result">答对 ${round.correct} / ${round.questions.length} 题</p>
      <div class="wago-actions">
        ${!round.quick && nextGroup !== undefined ? `<button type="button" class="btn primary" data-wago-action="group" data-group="${nextGroup}">下一组</button>` : ''}
        ${retryButton()}
        <button type="button" class="btn" data-wago-action="back">返回词表</button>
      </div>`;
    focusHeading();
  }

  function restoreView() {
    if (round) return;
    const hash = location.hash;
    if (daily && hash === '#daily-round') startDaily(null, true).catch(() => renderDaily());
    if (!daily) {
      const word = /^#word-(W[0-9]{3,4})$/.exec(hash)?.[1];
      if (word) {
        const index = groups.findIndex(set => set.some(card => card.id === word));
        if (index >= 0 && index !== group) { group = index; renderList(); }
        const row = document.getElementById('word-' + word);
        if (row) {
          row.querySelector('.wago-flip').setAttribute('aria-expanded', 'true');
          row.querySelector('.wago-gloss').hidden = false;
          row.scrollIntoView();
        }
      }
      const savedGroup = /^#(group|quick)-round-(\d{1,2})$/.exec(hash);
      if (savedGroup && groups[Number(savedGroup[2])]) {
        group = Number(savedGroup[2]);
        renderList();
        start(false, savedGroup[1] === 'quick', true);
      }
      if (hash === '#retry-round') start(true, false, true);
    }
  }

  view.removeAttribute('role');
  renderList();
  restoreView();
  window.addEventListener('nh80-learning-change', event => {
    if (event.detail.type !== 'remote' || round) return;
    if (daily) {
      if (!view.querySelector('[data-wago-action="daily"]:disabled') && event.detail.keys.some(key => key.startsWith('drill:'))) { renderDaily(); restoreView(); }
      return;
    }
    if (interacted || !event.detail.keys.some(key => key.startsWith('wago:'))) return;
    group = storedGroup();
    direction = storage.get('wago:direction') === 'kana' ? 'kana' : 'meaning';
    renderList();
    restoreView();
  }, {signal});
  view.addEventListener('click', event => {
    if (event.target.closest('[data-wago-directory] summary')) interacted = true;
    const button = event.target.closest('[data-wago-action]');
    if (!button) return;
    interacted = true;
    switch (button.dataset.wagoAction) {
      case 'flip': {
        const wasOpen = button.getAttribute('aria-expanded') === 'true';
        button.setAttribute('aria-expanded', String(!wasOpen));
        const row = button.closest('.wago-word');
        row.querySelector('.wago-gloss').hidden = wasOpen;
        record(wasOpen ? '' : '#' + row.id);
        break;
      }
      case 'direction':
        record('');
        direction = direction === 'meaning' ? 'kana' : 'meaning';
        storage.put('wago:direction', direction);
        renderList();
        view.querySelector('[data-wago-action="direction"]').focus();
        break;
      case 'show-kana':
        view.querySelector('[data-wago-kana]').hidden = false;
        button.hidden = true;
        view.querySelector('.wago-audio').focus({preventScroll: true});
        break;
      case 'group': selectGroup(Number(button.dataset.group)); break;
      case 'start': start(); break;
      case 'quick': start(false, true); break;
      case 'daily': startDaily(button).catch(() => renderDaily(true)); break;
      case 'forgot': submit(null); break;
      case 'retry': start(true); break;
      case 'answer': submit(button); break;
      case 'next': next(); break;
      case 'back': record(''); renderList(true); break;
    }
  }, {signal});
  signal.addEventListener('abort', () => clearTimeout(advanceTimer), {once: true});
}
