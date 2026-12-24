const { registerHooks } = require("node:module");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const base = path.resolve(process.argv[2] || "../OpenElectric");
registerHooks({
  resolve(specifier, context, next) {
    if (
      specifier.startsWith("./") &&
      !path.extname(specifier) &&
      context.parentURL.endsWith(".ts")
    )
      specifier += ".ts";
    return next(specifier, context);
  },
});
(async () => {
  const load = (name) =>
    import(pathToFileURL(path.join(base, "src/core", name + ".ts")).href);
  const { previewInbound, decideInbound } = await load("exchange");
  const { newDoc } = await load("ops");
  const packet = JSON.parse(fs.readFileSync("qa/DesignValues.json"));
  const doc = newDoc("X28", packet.projectId);
  const p = previewInbound(doc, packet);
  assert.equal(p.values[0].value, 120);
  assert.equal(p.values[0].unit, "W");
  assert.equal(doc.designValues.length, 0);
  const applied = decideInbound(doc, packet, "accept");
  assert.equal(applied.designValues[0].value, 120);
  assert.equal(decideInbound(applied, packet, "accept"), applied);
  const {writePackage,readPackage}=await load("package");
  async function reopen(snapshot) {
    return (await readPackage(await writePackage({doc:snapshot,rev:1,owner:"test",releases:[]}))).doc;
  }
  assert.deepEqual((await reopen(applied)).designValues,applied.designValues);
  const postponed=decideInbound(doc,packet,"postpone");
  assert.equal((await reopen(postponed)).designValues.length,0);
  const wrong = structuredClone(packet);
  wrong.payload.values[0].unit = "V";
  assert.throws(
    () => previewInbound(doc, wrong),
    (e) => e.code === "UNIT_MISMATCH",
  );
  assert.throws(
    () =>
      previewInbound(applied, {
        ...packet,
        source: { ...packet.source, rev: 1 },
      }),
    (e) => e.code === "LATE_REVISION",
  );
  assert.throws(
    () => previewInbound(doc, { ...packet, schemaVersion: 8 }),
    (e) => e.code === "PROFILE_UNKNOWN",
  );
  console.log(
    "OK X28",
    packet.eventId,
    applied.designValues,
    JSON.parse(fs.readFileSync(path.join(base, "package.json"))).version,
  );
})();
