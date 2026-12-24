// E05 file bridge for the top view of the OpenSolid demo plate.
const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path");
const { pathToFileURL } = require("node:url");
async function main() {
  const [, , root, input = "qa/E05.json", out = "qa"] = process.argv;
  const load = (name) =>
    import(pathToFileURL(path.resolve(root, "web/js", name + ".js")).href);
  const { Doc } = await load("core/doc"),
    E = await load("core/entities"),
    { exportDxf, importDxf } = await load("io/dxf");
  const { views, confirmed } = JSON.parse(fs.readFileSync(input));
  let doc = new Doc(),
    support,
    width;
  for (const [i, p] of views.entries()) {
    const {
      views: [face],
      edgeRefs: [edge],
      scale,
      staleDimensionsCount,
    } = p.payload;
    assert.deepEqual(
      [
        p.routeId,
        p.target,
        p.source.artifactId,
        p.source.rev,
        scale,
        face.unit,
        face.name,
        staleDimensionsCount,
        edge.status,
      ],
      [
        "X33",
        "OpenCad",
        confirmed.artifactId,
        2 + i,
        1,
        "mm",
        "top",
        i,
        i ? "DELETED" : "CURRENT",
      ],
    );
    const loops = [face.outerLoop, ...face.innerLoops].map((loop) =>
      loop.map(({ x, y }) => [x, y]),
    );
    const segments = loops.flatMap((v) =>
      v.map((a, k) => [a, v[(k + 1) % v.length]]),
    );
    // In this fixture the face coordinates are relative to the plate centre.
    const matches = segments.filter(([a, b]) =>
      a.every((x, k) => (x + b[k]) / 2 + [60, 25][k] === edge.midpoint[k]),
    );
    assert.equal(matches.length, 1 - i);
    doc.run("E05", () => {
      for (const e of [...doc.ents.values()])
        if (e.type === "pline") doc.del(e.id);
      for (const v of loops) doc.add({ type: "pline", v, closed: true });
      if (!i) {
        const dim = (p1, p2, pos) =>
          doc.add({
            type: "dim",
            kind: "ali",
            p1,
            p2,
            pos,
            rot: 0,
            s: 1,
            style: "СПДС",
          }).id;
        width = dim(...segments[0], [0, -36]);
        support = dim(...matches[0], [2, 0]);
      } else {
        assert.equal(doc.props.edge, edge.canonical);
        doc.set({ ...doc.ents.get(support), txt: "УСТАРЕЛ", color: "#bf2525" });
      }
      doc.meta("props", {
        ...doc.props,
        edge: edge.canonical,
        dimension: support,
        status: edge.status,
        source: p.source.artifactId,
        sourceRev: p.source.rev,
        transfer: p.transferId,
      });
    });
    const file = path.join(out, "E05-r" + p.source.rev);
    fs.writeFileSync(file + ".ocad", JSON.stringify(doc, null, 2));
    doc = new Doc(JSON.parse(fs.readFileSync(file + ".ocad")));
    assert.equal(E.dimValue(doc.ents.get(width)), 120);
    assert.equal(E.dimValue(doc.ents.get(support)), edge.lengthMm);
    assert.equal(
      E.dimText(doc.ents.get(support), doc.dimStyles["СПДС"]),
      i ? "УСТАРЕЛ" : "10",
    );
    assert.equal(doc.props.status, edge.status);
    fs.writeFileSync(file + ".dxf", exportDxf(doc));
    const round = new Doc(
      importDxf(fs.readFileSync(file + ".dxf", "utf8")).data,
    );
    for (const d of [doc, round]) {
      const areas = [...d.ents.values()]
        .filter((e) => e.type === "pline" && e.closed)
        .map((e) => Math.abs(E.entArea(e, d)))
        .sort((a, b) => b - a);
      assert.deepEqual(areas, i ? [6000, 100] : [6000, 100, 100]);
    }
    console.log(p.transferId, file, edge.canonical, edge.status);
  }
  assert.equal(views.length, 2);
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
