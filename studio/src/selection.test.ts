import test from "node:test";
import assert from "node:assert/strict";
import { resolve } from "./selection.ts";
const row = {
  source: "axon2",
  batch: "annual",
  view: "online",
  slot: "1445",
  day: "20261218",
  pools: ["both10", "all"],
  emas: [0, 40],
  tops: [5, 20],
  version: "online",
};
test("do not substitute yesterday for an absent comparison", () => {
  const s = resolve([row, { ...row, view: "comparison", day: "20261217" }], {
    view: "comparison",
    day: "20261218",
  });
  assert.equal(s.item, undefined);
  assert.equal(s.ema, 40);
});
test("preserve a valid zero EMA and explicit TopN", () => {
  const s = resolve([row], { view: "online", ema: "0", top: "5" });
  assert.equal(s.ema, 0);
  assert.equal(s.top, 5);
});

test("slots belong to a single model", () => {
  const x = {
    ...row,
    source: "axonx",
    batch: "a158",
    slot: "1500",
    view: "backtest",
    emas: [null],
  };
  const s = resolve([row, x], { view: "backtest" });
  assert.equal(s.model, "axonx/a158");
  assert.deepEqual(s.slots, ["1500"]);
  assert.equal(s.ema, null);
});
