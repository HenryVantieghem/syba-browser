// The lists that ship inside SYBA Browser, kept as dynamic rules in the person's profile.
// Chrome would compile rules named in the manifest into the extension's own folder. Here that folder is part of the
// app: on a Mac one added file breaks its signature, and on Windows the engine never loads them for a built-in extension.
const FILE = 'rules/built-in.json';
const STATE = 'sybaBuiltInLists';
let queue = Promise.resolve();

async function settle(on) {
  const dnr = chrome.declarativeNetRequest;
  const saved = (await chrome.storage.local.get(STATE))[STATE] || {};
  const wanted = on ?? saved.on ?? true;
  const { stamp, always, stop } = await (await fetch(chrome.runtime.getURL(FILE))).json();
  const ids = [...always, ...stop].map((rule) => rule.id);
  // One update puts in all of them or none, so the first rule stands for the rest.
  const there = (await dnr.getDynamicRules({ ruleIds: [ids[0]] })).length === 1;
  if (there && saved.stamp === stamp && saved.on === wanted) return;
  const old = (await dnr.getDynamicRules()).map((rule) => rule.id).filter((id) => id >= ids[0]);
  await dnr.updateDynamicRules({ removeRuleIds: old, addRules: wanted ? [...always, ...stop] : always });
  await chrome.storage.local.set({ [STATE]: { stamp, on: wanted } });
}

/** Puts the lists in place. `on` turns the stop list on or off; without it the last choice stays. */
export function settleBuiltInLists(on) {
  queue = queue.catch(() => {}).then(() => settle(on));
  return queue;
}
