(function () {
  'use strict';
  const prefix = 'nh80.learning.v1.';
  const lessons = 'nh80.c30.state.';
  const reviewKey = 'nh80.review.v1';
  const eventName = 'nh80-learning-change';
  const device = Array.from(crypto.getRandomValues(new Uint8Array(8)), byte => byte.toString(16).padStart(2, '0')).join('');
  const cardId = /^[VGK]\d{4}$/;
  const questionId = /^C30-\d{3}-(?:G\d{4}(?:-[12])?|S\d{2})$/;
  const missedId = /^(?:W\d{3,4}(?::(?:read|same|cue))?|[CLNS]\d{2}:(?:grammar|related))$/;
  const cache = new Map();
  let revision = 0;
  let seeded = false;

  function read(key, fallback = null) {
    try { return JSON.parse(localStorage.getItem(key)) ?? fallback; }
    catch { return fallback; }
  }
  function stored(key) {
    const disk = read(prefix + key);
    const memory = cache.get(key);
    if (disk && (!memory || disk.stamp >= memory.stamp)) return disk;
    return memory;
  }
  function save(key, record) {
    const data = JSON.stringify(record);
    try { localStorage.setItem(prefix + key, data); } catch {}
    cache.set(key, record);
  }
  function entries(namespace = '') {
    const keys = new Set(cache.keys());
    try { for (const key of Object.keys(localStorage)) if (key.startsWith(prefix)) keys.add(key.slice(prefix.length)); }
    catch {}
    return [...keys].filter(key => key.startsWith(namespace)).map(key => [key, stored(key)]).filter(([, record]) => record);
  }
  function notify(type, keys) {
    if (keys.length) window.dispatchEvent(new CustomEvent(eventName, {detail: {type, keys}}));
  }
  function putMany(changes, refresh = false) {
    const keys = [];
    for (const [key, value] of changes) {
      const old = stored(key);
      if (!refresh && old && JSON.stringify(old.value) === JSON.stringify(value)) continue;
      const timestamp = Math.max(Date.now(), Number(old?.stamp.slice(0, 13) || 0) + 1);
      save(key, {stamp: `${String(timestamp).padStart(13, '0')}-${device}`, value, pending: true});
      keys.push(key);
    }
    notify('local', keys);
  }
  function seed(key, value) {
    if (value !== undefined && !stored(key)) save(key, {stamp: `0000000000000-${device}`, value, pending: true});
  }
  function seedLegacy() {
    if (seeded) return;
    seeded = true;
    for (let day = 1; day <= 30; day++) {
      const lesson = read(lessons + day, {});
      for (const [id, answer] of Object.entries(lesson.results || {})) {
        if (questionId.test(id)) seed(`lesson:${day}:q:${id}`, answer);
      }
      if (lesson.retry) seed(`lesson:${day}:retry`, lesson.retry);
      if (Object.keys(lesson.ratings || {}).length) seed(`lesson:${day}:ratings`, lesson.ratings);
    }
    for (const [id, value] of Object.entries(read(reviewKey, {}))) if (cardId.test(id)) seed('review:' + id, value);
    try {
      const mode = localStorage.getItem('nh80.c30.mask.grammar');
      if (mode === 'ja' || mode === 'zh') seed('mask:grammar', mode);
    } catch {}
    const study = read('nh80.v9.study.snapshot', {});
    const ratings = read('nh80.v9.latest', {});
    for (const row of study.ratings || []) if (cardId.test(row.kid)) seed('rating:' + row.kid, {...row, rating: ratings[row.kid] || row.rating});
    for (const [kid, rating] of Object.entries(ratings)) if (cardId.test(kid)) seed('rating:' + kid, {kid, rating});
    for (const row of study.questions || []) if (/^[A-Za-z0-9_-]{1,80}$/.test(row.qid)) seed('replay:' + row.qid, row);
    const missed = read('nh80.wago.missed.v1', []);
    if (Array.isArray(missed)) for (const id of missed) if (missedId.test(id)) seed('wago:miss:' + id, true);
    const oldGroup = read('nh80.wago.group');
    if (Number.isInteger(oldGroup) && oldGroup >= 0 && oldGroup < 150) seed('wago:group', Math.floor(oldGroup / 3));
    try { if (localStorage.getItem('nh80.wago.direction') === 'kana') seed('wago:direction', 'kana'); } catch {}
  }
  function saveMirror(key, data) {
    try { localStorage.setItem(key, JSON.stringify(data)); } catch {}
  }
  function mirror(changes) {
    const updatedLessons = new Map();
    let reviews;
    for (const [key, value] of changes) {
      const [kind, id, part, qid] = key.split(':');
      if (kind === 'review') {
        reviews ||= read(reviewKey, {});
        reviews[id] = value;
      } else if (kind === 'lesson') {
        if (!updatedLessons.has(id)) updatedLessons.set(id, read(lessons + id, {results: {}, ratings: {}, retry: null}));
        const lesson = updatedLessons.get(id);
        if (part === 'q') (lesson.results ||= {})[qid] = value;
        else if (part === 'retry' || part === 'ratings') lesson[part] = value;
      }
    }
    if (reviews) saveMirror(reviewKey, reviews);
    for (const [day, lesson] of updatedLessons) saveMirror(lessons + day, lesson);
  }
  async function exchange(call, owner) {
    seedLegacy();
    const pending = entries().filter(([, record]) => record.pending);
    for (let offset = 0; offset < pending.length;) {
      const items = [];
      let size = 0;
      while (offset < pending.length && items.length < 32) {
        const [key, {stamp, value}] = pending[offset];
        const item = {key, stamp, value};
        const bytes = new TextEncoder().encode(JSON.stringify(item)).length + 1;
        if (items.length && size + bytes > 60000) break;
        size += bytes;
        items.push(item);
        offset++;
      }
      const reply = await call('learning', {account: owner, items});
      if (reply.account !== owner) throw Error('different_account');
      for (const {key, stamp, value} of items) {
        if (stored(key)?.stamp === stamp) save(key, {stamp, value, pending: false});
      }
    }
    const cloud = await call('learning?since=' + revision);
    if (cloud.account !== owner) throw Error('different_account');
    const changes = [];
    for (const {key, stamp, value} of cloud.items) {
      const old = stored(key);
      if (old && old.stamp >= stamp) continue;
      save(key, {stamp, value, pending: false});
      changes.push([key, value]);
    }
    mirror(changes);
    revision = cloud.revision;
    notify('remote', changes.map(([key]) => key));
  }
  function lesson(day, state) {
    const key = `lesson:${day}:`;
    const latest = Object.entries(state.results).filter(([id]) => questionId.test(id))
      .map(([id, answer]) => [key + 'q:' + id, answer]);
    if (state.retry || stored(key + 'retry')) latest.push([key + 'retry', state.retry]);
    if (Object.keys(state.ratings).length) latest.push([key + 'ratings', state.ratings]);
    putMany(latest);
  }

  window.addEventListener('storage', event => {
    if (!event.key?.startsWith(prefix)) return;
    const key = event.key.slice(prefix.length);
    const record = stored(key);
    if (record) { mirror([[key, record.value]]); notify('remote', [key]); }
  });
  seedLegacy();
  window.NHLearning = {
    get: key => stored(key)?.value,
    put: (key, value) => putMany([[key, value]]),
    touch: (key, value) => putMany([[key, value]], true),
    entries: namespace => entries(namespace).map(([key, record]) => [key.slice(namespace.length), record.value]),
    lesson, exchange, putMany,
  };
})();
