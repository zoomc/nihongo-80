import { createEmptyCard, fsrs, Rating } from './fsrs.mjs';

const DAY_MS = 86_400_000;
const JAPAN_HOURS = 9 * 3_600_000;
const scheduler = fsrs({
  request_retention: 0.9,
  enable_short_term: false,
  enable_fuzz: false,
  maximum_interval: 365,
});

export function studyDay(now = Date.now()) {
  return Math.floor((now + JAPAN_HOURS) / DAY_MS);
}

export function reviewCard(record, day, grade) {
  // Use a calendar day for all grades so device locale and time of day do not
  // alter the elapsed-day input. Avoid treating a same-day retry as new recall.
  if (record?.day > day || (record?.day === day && (record.missed || grade !== Rating.Again)) || (record?.missed && grade !== Rating.Again && record.due > day)) {
    return record;
  }
  const when = new Date(day * DAY_MS);
  const result = scheduler.next(record?.card || createEmptyCard(when), when, grade).card;
  const missed = grade === Rating.Again;
  const due = Math.max(day + (missed ? 2 : 1), Math.floor(result.due.getTime() / DAY_MS));
  return { day, due, missed, card: JSON.parse(JSON.stringify(result)) };
}

function recall(record, day) {
  return record?.card ? scheduler.get_retrievability(record.card, new Date(day * DAY_MS), false) : 0;
}

export function dailyQueue(ordered, seenGroups, cards, legacy, day) {
  const normal = [];
  const overdue = [];
  const unseen = [];
  const early = [];
  for (const [index, word] of ordered.entries()) {
    const record = cards.get(word.id);
    if (!record && legacy.has(word.id)) overdue.push({ word, risk: 0, due: day });
    else if (!record) unseen.push({ word, index, learned: seenGroups.has(word.group) });
    else if (record.day >= day) continue;
    else if (record.due <= day) {
      (record.missed ? overdue : normal).push({word, risk: recall(record, day), due: record.due});
    } else if (!record.missed) early.push({word, day: record.day, due: record.due});
  }
  const urgent = (a, b) => a.risk - b.risk || a.due - b.due;
  normal.sort(urgent);
  overdue.sort(urgent);
  unseen.sort((a, b) => Number(b.learned) - Number(a.learned) || a.index - b.index);
  early.sort((a, b) => a.day - b.day || a.due - b.due);
  // Keep room for other vocabulary while recall history is still sparse.
  // Once the unseen pool is exhausted, overdue normal cards get all 50 slots.
  const unseenSlots = Math.min(15, unseen.length);
  const regular = [...normal.slice(0, 50 - unseenSlots), ...unseen,
    ...normal.slice(50 - unseenSlots), ...early].slice(0, 50);
  const extra = overdue.slice(0, 15);
  return { regular: regular.map(row => row.word.id), extra: extra.map(row => row.word.id), carry: overdue.length - extra.length };
}

export { Rating };
