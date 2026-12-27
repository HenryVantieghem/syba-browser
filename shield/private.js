// Runs first in every part of the protection. In a private window the protection works from the same settings and
// lists, but keeps what it learns in memory and acts signed out, so a private visit is never saved or reported.
if (globalThis.chrome?.extension?.inIncognitoContext) {
  const { local, session } = chrome.storage;
  const saved = local.get.bind(local);
  const HELD = 'private-window';
  const held = async () => ({ session: null, ...(await session.get(HELD))[HELD] });
  let turn = Promise.resolve();
  const change = (edit) => (turn = turn.catch(() => {}).then(async () => {
    const now = await held();
    edit(now);
    await session.set({ [HELD]: now });
  }));
  const answer = (promise, done) => (done ? void promise.then(done, () => done()) : promise);
  const read = async (keys) => {
    const both = { ...(await saved(null)), ...(await held()) };
    const all = Object.fromEntries(Object.entries(both).filter(([, value]) => value !== null));
    if (keys === null || keys === undefined) return all; // a null marks what was removed in this window
    const names = typeof keys === 'string' ? [keys] : Array.isArray(keys) ? keys : Object.keys(keys);
    const defaults = typeof keys === 'object' && !Array.isArray(keys) ? keys : {};
    const found = names.map((name) => [name, all[name] ?? defaults[name]]);
    return Object.fromEntries(found.filter(([, value]) => value !== undefined));
  };
  local.get = (keys, done) => (typeof keys === 'function' ? answer(read(null), keys) : answer(read(keys), done));
  local.set = (items, done) => answer(change((now) => Object.assign(now, items)), done);
  local.remove = (keys, done) => answer(change((now) => { for (const key of [keys].flat()) now[key] = null; }), done);
  local.clear = (done) => answer(session.remove(HELD), done);

  // The big lists are already in place. A site stopped here is stopped until the browser closes, and not written down.
  const rules = chrome.declarativeNetRequest;
  if (rules) {
    rules.updateDynamicRules = async ({ addRules = [] } = {}) => {
      if (!addRules.length || addRules.length > 50) return;
      await rules.updateSessionRules({ removeRuleIds: addRules.map((rule) => rule.id), addRules });
    };
  }
}
