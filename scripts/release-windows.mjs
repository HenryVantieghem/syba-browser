#!/usr/bin/env node
// Sign the update feed installed Windows copies read, for the installer the "Windows release" workflow put on the release.
// Usage: node scripts/release-windows.mjs <branded ardia checkout> <folder with that run's windows.json> <update key .pem>
// Writes windows-update-stable.feed and windows-update-nightly.feed (the same offer) into that folder.
import { readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [tree, folder, key] = process.argv.slice(2).map((path) => resolve(path));
if (!key) throw new Error("usage: release-windows.mjs <checkout> <folder> <update key>");
const ardia = (path) => import(pathToFileURL(join(tree, "scripts", path)));
const { signWindowsManifest, windowsEnvelope } = await ardia("windows/sign-update.mjs");
const { checkWindowsFeed } = await ardia("release/windows-feed-check.mjs");

const { updates } = JSON.parse(readFileSync(new URL("../brand/brand.json", import.meta.url)));
const publicKey = readFileSync(join(tree, "scripts/windows/windows-update.pem"));
const { version, build, sha256, bytes } = JSON.parse(readFileSync(join(folder, "windows.json")));
const name = `SYBA-Browser-${version}-windows-x64-setup.exe`;
const manifest = Buffer.from(`${JSON.stringify({ version, build, x64: { url: updates + name, sha256, bytes } })}\n`);
const feed = windowsEnvelope(manifest, signWindowsManifest(manifest, readFileSync(key), publicKey));
checkWindowsFeed(feed, { publicKey, channel: "stable", publishedUnder: updates });
for (const channel of ["stable", "nightly"]) writeFileSync(join(folder, `windows-update-${channel}.feed`), feed);
console.log(`${name}: ${version} (${build}), ${Math.round(bytes / 1e6)} MB, ${sha256}`);
