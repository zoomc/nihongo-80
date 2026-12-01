(function () {
  'use strict';
  const route = /^\/(?:index\.html|(?:day|practice)-(?:00[1-9]|0[12]\d|030)\.html|practice-(?:f0[1-5]|t(?:0[1-9]|1[01]))\.html|(?:resources|listening|library|n2)\.html|review(?:-practice|-mistakes)?\.html|software-terms\.html|word-forms\.html|wago\.html)?$/;
  const main = () => document.querySelector('main');
  let active;
  let request;
  let studyScript;
  let wagoScript;
  let displayed = new URL(location.href);

  function home(root, signal) {
    const resume = root.querySelector('#resume');
    if (!resume) return;
    const dayLabel = day => 'Day ' + String(day).padStart(3, '0');
    const next = NHCourse.next();
    const last = NHCourse.last();
    resume.hidden = !next;
    root.querySelector('#courseDone').hidden = !!next;
    if (next) {
      resume.href = '/day-' + dayLabel(next).slice(4) + '.html';
      resume.textContent = (next === 1 ? '开始 ' : '开始下一课 · ') + dayLabel(next);
    }
    const previous = root.querySelector('#previousLesson');
    previous.hidden = !last;
    if (!previous.hidden) {
      previous.href = '/day-' + dayLabel(last).slice(4) + '.html';
      previous.textContent = (NHCourse.done(last) ? '回看 ' : '继续 ') + dayLabel(last);
    }
    root.querySelectorAll('.home-weeks details').forEach(group => {
      const day = next || last || 30;
      group.open = window.matchMedia("(min-width: 900px)").matches || (day >= Number(group.dataset.start) && day <= Number(group.dataset.end));
    });

  }

  function mount() {
    active?.abort();
    active = new AbortController();
    const {signal} = active;
    const root = main();
    const day = Number(document.body.dataset.day) || 0;
    const path = location.pathname;
    const current = path.startsWith('/review') ? 'review' : path === '/wago.html' ? 'wago'
      : path === '/software-terms.html' || path.startsWith('/practice-t') ? 'terms' : 'course';
    document.querySelectorAll('.app-nav [data-tab]').forEach(link => {
      if (link.dataset.tab === current) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    if (day) NHCourse.open(day);
    home(root, signal);
    // Keep the paired learning/practice view available after the lesson is opened online.
    const companion = root.querySelector('.daily-learn .practice-entry, .daily-practice .back-link a');
    if (companion && navigator.serviceWorker?.controller && navigator.onLine) fetch(companion.href, {signal}).catch(() => {});
    window.mountLesson(root, day, window.__PAGE__ || {}, signal);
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
    function showExtraStep(section, index, focus = false) {
      const questions = [...section.querySelectorAll('[data-extra-question]')];
      section.dataset.position = index;
      const question = questions[index];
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
        showExtraStep(section, first < 0 ? questions.length : first);
      }
    }
    restoreExtra();
    restoreExtraSteps();
    window.addEventListener('nh80-learning-change', event => {
      if (event.detail.type !== 'remote') return;
      if (event.detail.keys.some(key => key.startsWith('extra:'))) {
        restoreExtra();
        restoreExtraSteps();
      }
    }, {signal});
    root.addEventListener('click', event => {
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
      showExtraStep(section, Number(section.dataset.position));
    }, {signal});
    const wago = root.querySelector('[data-wago]');
    if (wago) {
      wagoScript ||= import('/assets/wago.js').catch(error => { wagoScript = null; throw error; });
      wagoScript.then(module => {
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
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
    if (focus) (target || main().querySelector('h1'))?.focus({preventScroll:true});
  }

  async function navigate(url, historyMode, focus = true) {
    request?.abort();
    request = null;
    const status = document.getElementById('appStatus');
    if (url.pathname === displayed.pathname) {
      status.textContent = '';
      if (historyMode === 'push' && url.href !== location.href) history.pushState(null, '', url);
      displayed = url;
      position(url, focus);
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

  window.addEventListener('nh80-cloud-change', () => {
    if (main().querySelector('#resume')) mount();
  });
  function resume() {
    const last = NHCourse.last();
    if (main().querySelector('#resume') && last && !NHCourse.done(last)) {
      const url = new URL('/day-' + String(last).padStart(3, '0') + '.html', location.origin);
      navigate(url, 'replace', false);
    }
  }
  const initial = displayed.pathname;
  window.NHSync.start().finally(() => {
    if (!request && displayed.pathname === initial) resume();
  });
})();
