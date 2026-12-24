// node tests/test_bell.mjs
import assert from "node:assert";
import { readFileSync } from "node:fs";
const { ring } = await import("data:text/javascript," + encodeURIComponent(readFileSync(new URL("../automation/bell.js", import.meta.url), "utf8")));
const env = { TELEGRAM_BOT_TOKEN: "T", TELEGRAM_CHAT_ID: "42", GITHUB_TOKEN: "G" };
const press = (chat) => ({ update_id: 1, callback_query: { id: "q", data: "publish:02:1", message: { chat: { id: chat } } } });
async function run(updates, runs, minute, status = 200) {
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    calls.push([url.split("/").pop(), init.body]);
    if (url.includes("getUpdates")) return Response.json(updates);
    if (url.includes("answerCallbackQuery")) return Response.json({ ok: true });
    if (url.includes("dispatches")) return new Response(null, { status: 204 });
    return Response.json({ workflow_runs: runs }, { status });
  };
  return { said: await ring(env, minute), names: calls.map((c) => c[0]), calls };
}
const ok = (result) => ({ ok: true, result });
const idle = [{ status: "completed" }];
let r = await run(ok([press(42)]), idle, 5);
assert.deepEqual(r.names, ["getUpdates", "answerCallbackQuery", "runs?per_page=5", "dispatches"]);
assert(!r.calls[0][1].includes("offset")); // must not swallow messages
assert.equal((await run(ok([press(42)]), [{ status: "in_progress" }], 5)).said, "already running");
assert.equal((await run(ok([press(666)]), idle, 5)).said, "quiet"); // strangers
assert.equal((await run({ ok: false, error_code: 409 }, idle, 5)).said, "quiet"); // tick is reading
r = await run(ok([]), [{ status: "in_progress" }], 30); // posting time: starts before listening, whatever is running
assert.deepEqual(r.names, ["runs?per_page=5", "dispatches", "getUpdates"]);
await assert.rejects(run(ok([press(42)]), idle, 5, 401), /refused the token/);
console.log("bell ok");
