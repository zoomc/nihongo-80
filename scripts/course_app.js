(function () {
  'use strict';
  const route = /^\/(?:index\.html|(?:day|practice)-(?:00[1-9]|0[12]\d|030)\.html|practice-(?:f0[1-5]|t(?:0[1-9]|1[01]))\.html|(?:resources|listening|library|n2|n3-mock)\.html|review(?:-practice|-mistakes)?\.html|software-terms\.html|word-forms\.html|wago(?:-review)?\.html)?$/;
  const main = () => document.querySelector('main');
  let active;
  let request;
  let studyScript;
  let wagoScript;
  let displayed = new URL(location.href);

  const homePath = path => path === '/' || path === '/index.html';
  const safeAnchor = /^#[A-Za-z][A-Za-z0-9_-]{0,79}$/;

  function recordPosition(hash = location.hash) {
    if (!homePath(location.pathname) && route.test(location.pathname)) {
      NHLearning.touch('resume', location.pathname + (safeAnchor.test(hash) ? hash : ''));
    }
  }
  window.NHResume = {
    record: recordPosition,
    complete(day) {
      const next = NHCourse.next();
      if (location.pathname === '/practice-' + String(day).padStart(3, '0') + '.html') {
        NHLearning.touch('resume', next ? '/day-' + String(next).padStart(3, '0') + '.html' : '/review.html');
      }
    }
  };

  function continueTarget() {
    const saved = NHLearning.get('resume');
    const [path, hash, excess] = typeof saved === 'string' ? saved.split('#') : [];
    if (!excess && path && route.test(path) && !homePath(path) && (!hash || safeAnchor.test('#' + hash))) return saved;
    const last = NHCourse.last();
    const day = (last && !NHCourse.done(last) && last) || NHCourse.next();
    return day ? '/day-' + String(day).padStart(3, '0') + '.html' : '/review.html';
  }

  function home(root, signal) {
    const button = root.querySelector('#resume');
    if (!button) return;
    button.href = continueTarget();
    button.addEventListener('click', async event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (button.getAttribute('aria-busy') === 'true') return;
      button.setAttribute('aria-busy', 'true');
      button.textContent = '正在获取进度…';
      try {
        await NHSync.start();
        if (!signal.aborted) await navigate(new URL(continueTarget(), location.origin), 'push', true, false);
      } finally {
        button.removeAttribute('aria-busy');
        button.textContent = '继续';
      }
    }, {signal});
    const day = NHCourse.next() || NHCourse.last() || 1;
    root.querySelectorAll('.home-weeks details').forEach(group => {
      group.open = window.matchMedia("(min-width: 900px)").matches ||
        (day >= Number(group.dataset.start) && day <= Number(group.dataset.end));
    });
  }

  function mount() {
    active?.abort();
    active = new AbortController();
    const {signal} = active;
    const root = main();
    const day = Number(document.body.dataset.day) || 0;
    const path = location.pathname;
    const anchor = location.hash.slice(1);
    const revealAnchor = () => {
      const target = document.getElementById(location.hash.slice(1));
      if (target instanceof HTMLDetailsElement) target.open = true;
    };
    if (anchor) revealAnchor();
    window.addEventListener('hashchange', () => {
      revealAnchor();
      if (safeAnchor.test(location.hash) && document.getElementById(location.hash.slice(1))) recordPosition();
    }, {signal});
    const current = path.startsWith('/review') ? 'review' : path.startsWith('/wago') ? 'wago'
      : path === '/software-terms.html' || path.startsWith('/practice-t') ? 'terms' : 'course';
    document.querySelectorAll('.app-nav [data-tab]').forEach(link => {
      if (link.dataset.tab === current) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    home(root, signal);
    // Keep the paired learning/practice view available after the lesson is opened online.
    const companion = root.querySelector('.daily-learn .practice-entry, .daily-practice .back-link a');
    if (companion && navigator.serviceWorker?.controller && navigator.onLine) fetch(companion.href, {signal}).catch(() => {});
    window.mountLesson(root, day, window.__PAGE__ || {}, signal);
    const kanaToggle = root.querySelector('[data-kana-toggle]');
    function syncStudyControls() {
      if (kanaToggle) {
        const hidden = window.NHLearning.get('terms:kana') === true;
        kanaToggle.textContent = hidden ? '显示假名' : '隐藏假名';
        kanaToggle.setAttribute('aria-pressed', String(hidden));
        for (const kana of root.querySelectorAll('[data-term-kana]')) kana.hidden = hidden;
      }
      for (const button of root.querySelectorAll('[data-scene-save]')) {
        const saved = window.NHLearning.get('scene:' + button.dataset.sceneSave) === true;
        button.textContent = saved ? '已加入复习' : '加入复习';
        button.setAttribute('aria-pressed', String(saved));
      }
    }
    const reviewCross = root.querySelector('#reviewCross');
    const reviewSource = reviewCross ? JSON.parse(root.querySelector('#reviewSourceData').textContent) : null;
    function renderCrossReview() {
      if (!reviewCross) return;
      const store = window.NHLearning;
      const wrongWords = new Set(store.entries('drill:card:').filter(([, card]) => card?.missed).map(([id]) => id));
      const hash = text => {
        let h = 2166136261;
        for (const c of text.normalize('NFKC').replace(/\s+/g, '')) h = Math.imul(h ^ c.codePointAt(0), 16777619) >>> 0;
        return h.toString(16);
      };
      const extras = store.entries('extra:').flatMap(([key, choice]) => {
        const row = reviewSource.extras[key];
        return row && typeof choice === 'string' && hash(choice) !== row[2] ? [row] : [];
      });
      const sentences = store.entries('scene:').flatMap(([key, saved]) => saved && reviewSource.sentences[key] ? [reviewSource.sentences[key]] : []);
      const link = (url, text) => Object.assign(document.createElement('a'), {href: '/' + url, textContent: text});
      reviewCross.replaceChildren(link('wago-review.html', `和语每日复习 · ${wrongWords.size} 个待补考词`),
        link('wago.html', '和语分组错题重练'));
      for (const [title, rows] of [['专题错题', extras], ['收藏句子', sentences]]) {
        const group = document.createElement('details');
        const heading = Object.assign(document.createElement('summary'), {textContent: `${title}（${rows.length}）`});
        const list = document.createElement('ul');
        for (const [url, text] of rows) {
          const item = document.createElement('li');
          item.append(link(url, text));
          list.append(item);
        }
        group.append(heading, list);
        reviewCross.append(group);
      }
    }
    syncStudyControls();
    renderCrossReview();
    function showExtraAnswer(question, choice) {
      const feedback = question.querySelector('[data-extra-feedback]');
      const answer = question.querySelector('[data-extra-answer="true"]');
      const correct = choice === answer;
      for (const option of question.querySelectorAll('button[data-extra-answer]')) {
        if (choice) option.setAttribute('aria-disabled', 'true');
        else option.removeAttribute('aria-disabled');
        option.classList.toggle('wrong', Boolean(choice) && option === choice && !correct);
        option.classList.toggle('correct', Boolean(choice) && option === answer);
      }
      feedback.querySelector('strong').textContent = correct ? '答对了。' : '正确选项为「' + answer.textContent + '」';
      feedback.classList.toggle('ok', correct);
      feedback.classList.toggle('bad', !correct);
      feedback.hidden = !choice;
      question.querySelector('[data-extra-redo]').hidden = !choice || correct;
    }
    function restoreExtra() {
      for (const question of root.querySelectorAll('[data-extra-question]')) {
        const saved = window.NHLearning.get('extra:' + question.dataset.extraQuestion);
        const choice = [...question.querySelectorAll('[data-extra-answer]')].find(option => option.textContent === saved);
        showExtraAnswer(question, choice);
      }
      for (const section of root.querySelectorAll('.extra-practice')) {
        const reset = section.querySelector('[data-extra-reset]');
        if (reset) reset.hidden = !section.querySelector('[data-extra-feedback]:not([hidden])');
      }
    }
    function markExtra(section, index) {
      NHLearning.put('extra-pos:' + section.dataset.extraKey, index);
      const live = section.closest('#live-response');
      recordPosition(live ? '#live-response' : '');
    }
    function showExtraStep(section, index, focus = false, save = focus) {
      const questions = [...section.querySelectorAll('[data-extra-question]')];
      section.dataset.position = index;
      const question = questions[index];
      if (save) markExtra(section, index);
      questions.forEach(q => { q.hidden = q !== question; });
      section.querySelector('[data-extra-position]').textContent = question
        ? `第 ${index + 1} / ${questions.length} 题` : '本组练习完成';
      section.querySelector('[data-extra-prev]').disabled = index === 0;
      const next = section.querySelector('[data-extra-next]');
      next.hidden = !question;
      next.disabled = !question || question.querySelector('[data-extra-feedback]').hidden;
      next.textContent = index === questions.length - 1 ? '查看结果' : '下一题';
      if (focus) question?.querySelector('p').focus({preventScroll: true});
    }
    function restoreExtraSteps() {
      for (const section of root.querySelectorAll('.extra-practice')) {
        const questions = [...section.querySelectorAll('[data-extra-question]')];
        const first = questions.findIndex(q => q.querySelector('[data-extra-feedback]').hidden);
        const limit = first < 0 ? questions.length : first;
        const saved = NHLearning.get('extra-pos:' + section.dataset.extraKey);
        showExtraStep(section, Number.isInteger(saved) ? Math.min(saved, limit) : limit);
      }
    }
    function revealExtraAnchor() {
      const target = document.getElementById(location.hash.slice(1))?.closest('[data-extra-question]');
      if (!target) return;
      const section = target.closest('.extra-practice');
      const panel = section.closest('details');
      if (panel) panel.open = true;
      showExtraStep(section, [...section.querySelectorAll('[data-extra-question]')].indexOf(target));
      target.scrollIntoView();
    }
    restoreExtra();
    restoreExtraSteps();
    revealExtraAnchor();
    window.addEventListener('hashchange', revealExtraAnchor, {signal});
    window.addEventListener('nh80-learning-change', event => {
      if (event.detail.type !== 'remote') return;
      syncStudyControls();
      renderCrossReview();
      if (event.detail.keys.some(key => key.startsWith('extra:') || key.startsWith('extra-pos:'))) {
        restoreExtra();
        restoreExtraSteps();
        revealExtraAnchor();
      }
    }, {signal});
    root.addEventListener('click', event => {
      const control = event.target.closest('button, summary, label, [data-role]');
      const scoped = event.composedPath().some(node =>
        node instanceof Element && node.matches('[data-wago], .extra-practice'));
      if (control && !scoped) {
        const anchor = control.closest('[id^="scene-"], [id^="grammar-"], [id^="forms-"], [id^="terms-"], [id^="focus-"]');
        recordPosition(anchor ? '#' + anchor.id : '');
        if (day) NHCourse.open(day);
      }
      if (event.target.closest('[data-kana-toggle]')) {
        window.NHLearning.put('terms:kana', window.NHLearning.get('terms:kana') !== true);
        syncStudyControls();
        return;
      }
      const save = event.target.closest('[data-scene-save]');
      if (save) {
        const key = 'scene:' + save.dataset.sceneSave;
        window.NHLearning.put(key, window.NHLearning.get(key) !== true);
        syncStudyControls();
        return;
      }
      const redo = event.target.closest('[data-extra-redo]');
      if (redo) {
        const question = redo.closest('[data-extra-question]');
        window.NHLearning.put('extra:' + question.dataset.extraQuestion, null);
        showExtraAnswer(question, null);
        const section = question.closest('.extra-practice');
        showExtraStep(section, Number(section.dataset.position), true);
        return;
      }
      const step = event.target.closest('[data-extra-prev], [data-extra-next]');
      if (step) {
        const section = step.closest('.extra-practice');
        showExtraStep(section, Number(section.dataset.position) + (step.hasAttribute('data-extra-prev') ? -1 : 1), true);
        return;
      }
      const reset = event.target.closest('[data-extra-reset]');
      if (reset) {
        const section = reset.closest('.extra-practice');
        for (const question of section.querySelectorAll('[data-extra-question]')) {
          const key = 'extra:' + question.dataset.extraQuestion;
          if (window.NHLearning.get(key)) window.NHLearning.put(key, null);
          showExtraAnswer(question, null);
        }
        reset.hidden = true;
        showExtraStep(section, 0, true);
        return;
      }
      const choice = event.target.closest('button[data-extra-answer]');
      if (!choice || choice.getAttribute('aria-disabled') === 'true') return;
      const question = choice.closest('[data-extra-question]');
      window.NHLearning.put('extra:' + question.dataset.extraQuestion, choice.textContent);
      showExtraAnswer(question, choice);
      const resetButton = question.closest('.extra-practice')?.querySelector('[data-extra-reset]');
      if (resetButton) resetButton.hidden = false;
      const section = question.closest('.extra-practice');
      const index = Number(section.dataset.position);
      markExtra(section, index);
      showExtraStep(section, index);
      if (section.hasAttribute('data-quick') && choice.dataset.extraAnswer === 'true') {
        setTimeout(() => {
          if (!signal.aborted && Number(section.dataset.position) === index &&
              !question.querySelector('[data-extra-feedback]').hidden) showExtraStep(section, index + 1, true);
        }, 400);
      }
    }, {signal});
    const wago = root.querySelector('[data-wago]');
    if (wago) {
      wagoScript ||= import('/assets/wago.js').catch(error => { wagoScript = null; throw error; });
      wagoScript.then(async module => {
        if (wago.hasAttribute('data-wago-daily')) {
          const response = await fetch('/wago.html', {signal});
          if (!response.ok) throw Error('词库无法加载');
          const source = new DOMParser().parseFromString(await response.text(), 'text/html');
          const data = source.querySelector('[data-wago-data]');
          if (!data) throw Error('词库不存在');
          wago.append(data);
        }
        if (!signal.aborted) module.mountWago(wago, signal);
      }).catch(() => {
        if (!signal.aborted) wago.querySelector('[data-wago-view]').textContent = '暂时无法加载，请联网后刷新。';
      });
    }
    if (current === 'review') {
      studyScript ||= import('/assets/study.js').catch(error => { studyScript = null; throw error; });
      studyScript.then(() => {
        if (!signal.aborted) window.mountStudy();
      }).catch(() => {
        const review = root.querySelector('#scheduledReview p, #wrongDeck p, #dueReviewCount');
        if (!signal.aborted && review) review.textContent = '暂时无法加载复习，请联网后重新打开。';
      });
    }
  }

  function position(url, focus) {
    const target = url.hash && document.getElementById(url.hash.slice(1));
    if (target instanceof HTMLDetailsElement) target.open = true;
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
    if (focus) (target || main().querySelector('h1'))?.focus({preventScroll:true});
  }

  async function navigate(url, historyMode, focus = true, record = historyMode === 'push') {
    request?.abort();
    request = null;
    const status = document.getElementById('appStatus');
    if (url.pathname === displayed.pathname) {
      status.textContent = '';
      if (historyMode === 'push' && url.href !== location.href) history.pushState(null, '', url);
      displayed = url;
      position(url, focus);
      if (record) recordPosition();
      return;
    }
    const controller = new AbortController();
    request = controller;
    status.textContent = '正在打开…';
    try {
      const response = await fetch(url.pathname, {signal:controller.signal});
      if (!response.ok) throw Error('页面不可用');
      const next = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (window.NHVersion.checkPage(next)) return;
      const content = next.querySelector('main');
      if (!content) throw Error('页面内容不可用');
      const meta = next.querySelector('#lessonMeta');
      const page = meta ? JSON.parse(meta.textContent) : {};
      if (controller.signal.aborted) return;
      const day = next.body.dataset.day || '0';
      if (historyMode === 'push') history.pushState(null, '', url);
      if (historyMode === 'replace') history.replaceState(null, '', url);
      displayed = url;
      document.title = next.title;
      document.body.dataset.day = day;
      window.__PAGE__ = page;
      main().replaceWith(content);
      mount();
      position(url, focus);
      if (record) {
        if (Number(day)) NHCourse.open(Number(day));
        recordPosition();
      }
    } catch {
      if (!controller.signal.aborted) {
        status.textContent = '暂时打不开该页面，请联网后重试。';
        if (historyMode === 'pop') history.replaceState(null, '', displayed);
      }
    } finally {
      if (!controller.signal.aborted && status.textContent === '正在打开…') status.textContent = '';
    }
  }

  document.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey || link.target || link.hasAttribute('download')) return;
    const url = new URL(link.href);
    if (new URLSearchParams(url.hash.slice(1)).has('s') || url.origin !== location.origin || !route.test(url.pathname) || (url.hash && url.pathname === location.pathname)) return;
    event.preventDefault();
    navigate(url, 'push');
  });
  window.addEventListener('popstate', () => navigate(new URL(location.href), 'pop'));
  if ('serviceWorker' in navigator) {
    if (!navigator.serviceWorker.controller) {
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        if (document.body.dataset.day !== '0') fetch(location.pathname).catch(() => {});
      }, {once:true});
    }
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }

  const meta = document.querySelector('#lessonMeta');
  if (meta) window.__PAGE__ = JSON.parse(meta.textContent);
  mount();

  function refreshContinue() {
    const button = main().querySelector('#resume');
    if (button) button.href = continueTarget();
  }
  window.addEventListener('nh80-cloud-change', refreshContinue);
  window.addEventListener('nh80-learning-change', event => {
    if (event.detail.keys.includes('resume')) refreshContinue();
  });
  NHSync.start();
})();
