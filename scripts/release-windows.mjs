#!/usr/bin/env node
// Sign the update feed installed Windows copies read, for the installer the Windows workflow made.
// Usage: node scripts/release-windows.mjs <branded ardia checkout> <folder with the workflow's files> <update key .pem>
// Writes windows-update-stable.feed and windows-update-nightly.feed (the same offer) into that folder.
import { createHash } from "node:crypto";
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
const { version, build } = JSON.parse(readFileSync(join(folder, "Ardia.build.json")));
const name = `SYBA-Browser-${version}-windows-x64-setup.exe`;
const installer = readFileSync(join(folder, name));
const sha256 = createHash("sha256").update(installer).digest("hex");
const manifest = Buffer.from(`${JSON.stringify({ version, build, x64: { url: updates + name, sha256, bytes: installer.length } })}\n`);
const feed = windowsEnvelope(manifest, signWindowsManifest(manifest, readFileSync(key), publicKey));
checkWindowsFeed(feed, { publicKey, channel: "stable", publishedUnder: updates });
for (const channel of ["stable", "nightly"]) writeFileSync(join(folder, `windows-update-${channel}.feed`), feed);
console.log(`${name}: ${version} (${build}), ${Math.round(installer.length / 1e6)} MB, ${sha256}`);
