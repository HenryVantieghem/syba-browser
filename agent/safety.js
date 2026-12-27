/** What SYBA Browser protects on this Mac right now, read from the app and its own settings file. */
function readJson(path) {
  const text = $.NSString.stringWithContentsOfFileEncodingError(path, $.NSUTF8StringEncoding, null);
  try {
    return text.isNil() ? null : JSON.parse(text.js);
  } catch {
    return null;
  }
}

function safety() {
  const info = $.NSDictionary.dictionaryWithContentsOfFile(`${APP}/Contents/Info.plist`);
  if (info.isNil()) return { installed: false };
  const data = environment("ARDIA_DATA_DIR") || `${$.NSHomeDirectory().js}/Library/Application Support/io.syba.browser`;
  const settings = readJson(`${data}/session.json`)?.settings ?? {};
  return {
    installed: true,
    version: info.objectForKey("CFBundleShortVersionString").js,
    knownScamSites: knownScams().size,
    agentsKeptOffSensitiveSites: settings.sybaAgentGuard ?? true,
    programsMayControlTabs: settings.cliControl ?? false,
    watchesWholeMac: settings.sybaWatch ?? false,
  };
}

function safetyLines(state) {
  if (!state.installed) return ["SYBA Browser isn't in Applications. Get it at https://sybainsurance.com/browser"];
  const on = (value) => (value ? "on" : "off");
  return [
    `SYBA Browser ${state.version}`,
    `  Scam sites it stops: ${state.knownScamSites.toLocaleString("en-US")}, plus live checks of each page`,
    `  Keep AI agents away from sensitive sites: ${on(state.agentsKeptOffSensitiveSites)}`,
    `  Programs may control your tabs: ${on(state.programsMayControlTabs)}`,
    `  Watch this whole Mac: ${on(state.watchesWholeMac)}`,
    "Change these in Settings › General › Protection and Settings › Plugins.",
  ];
}
