// The bell: a free Cloudflare Worker, woken every minute (cron "* * * * *").
// It waits for a button or a message on Telegram, answers at once, and starts the `tick` workflow, which does the work.
// It never reads more than it needs and stores nothing. The secrets live only in Cloudflare:
// TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, GITHUB_TOKEN (fine-grained, this repo only, "Actions: read and write").
const REPO = "ebceo/evenform-machine";
const WAIT = 50; // seconds of listening per minute

async function telegram(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  return r.json();
}

function github(env, path, init = {}) {
  return fetch(`https://api.github.com/repos/${REPO}/actions/workflows/tick.yml/${path}`, {
    ...init,
    headers: { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "bell" },
  });
}

async function startTick(env, always = false) {
  const r = await github(env, "runs?per_page=5");
  if (!r.ok) throw new Error(`GitHub refused the token: ${r.status}`);
  const { workflow_runs: runs } = await r.json();
  if (!always && runs.some((x) => x.status !== "completed")) return "already running";
  const go = await github(env, "dispatches", { method: "POST", body: JSON.stringify({ ref: "main" }) });
  if (!go.ok) throw new Error(`GitHub did not start the run: ${go.status}`);
  return "started";
}

export async function ring(env, minute) {
  // At :00, :15, :30 and :45 first, so posts leave on the minute and a failed try is repeated.
  if (minute % 15 === 0) await startTick(env, true).catch((e) => console.log(String(e)));
  // No offset: the messages stay on Telegram until `tick` has read and saved them.
  const got = await telegram(env, "getUpdates", { timeout: WAIT, allowed_updates: ["message", "callback_query"] });
  const mine = (got.ok ? got.result : []).filter((u) => {
    const chat = (u.callback_query?.message ?? u.message)?.chat?.id;
    return String(chat) === String(env.TELEGRAM_CHAT_ID);
  });
  for (const u of mine.slice(-5)) {
    if (u.callback_query) {
      await telegram(env, "answerCallbackQuery", { callback_query_id: u.callback_query.id, text: "Got it. Confirmation in about a minute." });
    }
  }
  if (mine.length) return startTick(env);
  return "quiet";
}

export default {
  async scheduled(event, env) {
    console.log(await ring(env, new Date(event.scheduledTime).getUTCMinutes()));
  },
};
