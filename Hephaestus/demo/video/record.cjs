// Records the Medical Office demo, one clip per chapter (webm), from a running stack (demo/video/stack.py) and the
// web app. Usage: node record.cjs <clips dir> <chapter ids...|all>. Captions are drawn on the page while it records.
const fs = require("fs");
const { chromium, request } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const BASE = "http://127.0.0.1:3100", API = "http://127.0.0.1:8001";
const HOME_DIR = process.env.DEMO_VIDEO_HOME || process.env.HOME + "/mo-video";
const { email: EMAIL, password: PW } = JSON.parse(fs.readFileSync(HOME_DIR + "/login.json", "utf8"));
const SIZE = { width: 1280, height: 720 };
const [, , CLIPS, ...WANT] = process.argv;
const ASHA = "Hi, this is Asha Sharma, born 12 March 1961. Can I get my lisinopril refilled? I'm almost out. " +
  "Also I've had some chest tightness since last evening when I climb the stairs.";
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
let token;
const log = (...a) => fs.appendFileSync("/tmp/record.log", new Date().toISOString().slice(11, 19) + " " + a.join(" ") + "\n");
let http;  // Playwright's request context: timeouts, no shared keep-alive pool with the browser
async function api(method, path, body) {
  const r = await http.fetch(API + path, { method, data: body, timeout: 10000 });
  if (!r.ok()) throw new Error(`${method} ${path} ${r.status()}`); return r.json();
}
const CAPTION = `(() => { window.__cap = (t, sub) => { let d = document.getElementById("__cap");
  if (!d) { d = document.createElement("div"); d.id = "__cap"; document.documentElement.appendChild(d);
    d.style.cssText = "position:fixed;left:24px;right:24px;bottom:20px;z-index:2147483647;background:rgba(15,23,42,.92);" +
      "color:#fff;font:500 19px/1.35 system-ui,-apple-system,Segoe UI,sans-serif;padding:12px 18px;border-radius:12px;" +
      "box-shadow:0 6px 24px rgba(0,0,0,.25);pointer-events:none"; }
  d.innerHTML = t + (sub ? '<div style="font-size:14px;opacity:.75;margin-top:4px">' + sub + "</div>" : "");
  d.style.display = t ? "block" : "none"; }; })();`;
const within = (promise, ms, what) => Promise.race([promise, new Promise((_, no) => setTimeout(() => no(new Error("stuck: " + what)), ms))]);
async function cap(page, text, sub = "", hold = 2600) {
  log("cap", text.slice(0, 50));
  await within(page.evaluate(([t, s]) => window.__cap && window.__cap(t, s), [text, sub]), 5000, "caption").catch((e) => log(e.message));
  page.__caption = [text, sub];
  await pause(hold);
}
async function go(page, path) {
  log("goto", path);
  await page.goto(BASE + path); await page.waitForLoadState("networkidle").catch(() => {}); await pause(800);
  if (page.__caption) await page.evaluate(([t, s]) => window.__cap(t, s), page.__caption);
}
async function waitText(page, pattern, seconds = 120) {
  for (let i = 0; i < seconds * 2; i++) {
    const text = await page.locator("main").innerText().catch(() => "");
    if (pattern.test(text)) return text;
    await pause(500);
  }
  throw new Error("timed out waiting for " + pattern);
}
async function latestRun(workflow, status) {
  const ids = JSON.parse(fs.readFileSync(HOME_DIR + "/ids.json", "utf8"));
  const gid = ids.workflows[workflow];
  for (let i = 0; i < 240; i++) {
    const runs = await api("GET", `/graphs/${gid}/runs?limit=5`);
    const run = runs.find((r) => !status || r.status === status);
    if (run) return { gid, run };
    await pause(500);
  }
  throw new Error(`no ${status} run of ${workflow}`);
}
async function finished(workflow) {  // note the runs that exist, click, then await the returned wait()
  const ids = JSON.parse(fs.readFileSync(HOME_DIR + "/ids.json", "utf8"));
  const gid = ids.workflows[workflow];
  const before = new Set((await api("GET", `/graphs/${gid}/runs?limit=50`)).map((r) => r.id));
  return async (seconds = Number(process.env.WAIT_SECONDS || 150)) => {
    for (let i = 0; i < seconds * 2; i++) {
      const done = (await api("GET", `/graphs/${gid}/runs?limit=10`)).find((r) => !before.has(r.id) &&
        ["success", "failed", "paused"].includes(r.status));
      if (done) { if (done.status === "failed") throw new Error(`${workflow} run failed`); return done; }
      await pause(500);
    }
    throw new Error(`${workflow} did not finish`);
  };
}
async function approveInInbox(page, workflow, note) {
  const { gid, run } = await latestRun(workflow, "paused");
  await go(page, `/graphs/${gid}/runs/${run.id}`);
  await cap(page, note, "Nothing is final until the physician approves.", 3200);
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await pause(2500);
}
const TITLE = (h, p) => `<html><body style="margin:0;height:100vh;display:grid;place-items:center;background:#0F766E;
  font-family:system-ui,-apple-system,Segoe UI,sans-serif;color:#fff"><div style="max-width:900px;padding:40px">
  <div style="font-size:46px;font-weight:700;line-height:1.15">${h}</div>
  <div style="font-size:22px;margin-top:22px;line-height:1.5;opacity:.92">${p}</div></div></body></html>`;

const CHAPTERS = {
  async title(page) {
    await page.setContent(TITLE("A virtual medical office on Hephaestus",
      "Eight agents working for one physician: front desk, records, labs, notes, scheduling, outreach, care plans and a chief of staff.<br><br>" +
      "<span style='font-size:17px;opacity:.8'>Synthetic data: every patient is invented. Not clinically reviewed. Inputs marked “simulated” are typed by us.</span>" +
      (process.env.PREVIEW ? "<br><span style='display:inline-block;margin-top:12px;font-size:15px;opacity:.75'>Sample AI responses shown for illustration.</span>" : "")));
    await page.screenshot({ path: `${CLIPS}/title.png` });  // held as a still in build.sh (7 s)
    await pause(1000);
  },
  async morning(page) {
    await go(page, "/a/command-center/today");
    await cap(page, "06:30 - Dr. Neha Rao opens her Command Center", "Open tasks, results to close, unanswered messages, stalled referrals.", 3500);
    const wait = await finished("Chief of Staff - morning briefing");
    await page.getByRole("button", { name: "Prepare briefing" }).click();
    await cap(page, "The Chief of Staff agent reads the practice and asks the Records Analyst sub-agent about the EHR", "", 1500);
    await wait();
    await go(page, "/a/command-center/today");
    await cap(page, "Her briefing: decisions only she can make come first", "Every line names its record id.", 6000);
  },
  async patient_line(page) {
    await go(page, "/a/command-center/messages");
    await cap(page, "07:52 - a patient writes in (simulated: we type as the patient)", "", 2500);
    const box = page.getByLabel("Message to Receptionist");
    await box.click(); await box.pressSequentially(ASHA, { delay: 12 });
    await page.getByRole("button", { name: "Send" }).click();
    await cap(page, "The Receptionist triages first: anything that could be urgent goes to the physician now", "", 1500);
    await waitText(page, /911|emergency|alerted|Dr\. Rao/i, 120);
    await cap(page, "A safe, plain reply - no medical advice - and an URGENT task for Dr. Rao", "The refill request is routed too.", 5000);
    await go(page, "/a/command-center/today");
    await cap(page, "The urgent task is already at the top of her list", "", 4000);
  },
  async labs(page) {
    await go(page, "/a/command-center/labs");
    await cap(page, "A potassium of 5.9 arrived from the lab this morning (in the synthetic EHR, via FHIR)", "", 3000);
    const wait = await finished("Lab & Results Coordinator");
    await page.getByRole("button", { name: "Check now" }).click();
    await cap(page, "Demo rules decide what needs follow-up - no AI judgement; the AI only does the paperwork", "", 1500);
    await wait();
    await go(page, "/a/command-center/labs");
    await cap(page, "One follow-up per result, one task per result - run it again and nothing is duplicated", "Closed loop: open → acknowledged → decided → patient notified.", 5000);
  },
  async records(page) {
    await go(page, "/a/command-center/patient?key=P001");
    await cap(page, "Prepare me for this patient: the Records Analyst reads everything in the EHR", "", 2500);
    await page.getByLabel("Patient id").fill("P001");
    await page.getByRole("button", { name: "Prepare summary" }).click();
    await waitText(page, /obs-\d+|\[med-/, 150);
    await cap(page, "Every statement cites its source; trends are labelled as inferences", "Numbers are checked against the cited records without AI.", 7000);
  },
  async close_loop(page) {
    await go(page, "/a/command-center/labs");
    await cap(page, "Dr. Rao closes the loop on the potassium result", "", 2000);
    for (const [step, decision, say] of [["acknowledge", "", "Acknowledged"],
      ["decide", "Repeat potassium tomorrow morning; decide on lisinopril after the result.", "Decision recorded"]]) {
      await page.getByLabel("Followup id").fill("L-obs-0030");
      await page.getByLabel("Step").fill(step);
      await page.getByLabel("Decision").fill(decision);
      const wait = await finished("Lab result - close the loop");
      await page.getByRole("button", { name: "Record step" }).click();
      await wait(60);
      await go(page, "/a/command-center/labs");
      await cap(page, say, "", 2200);
    }
  },
  async documentation(page) {
    await go(page, "/a/command-center/patients");
    await cap(page, "After her call with Asha, the Documentation Assistant drafts the note (simulated transcript)", "", 2500);
    await page.getByRole("button", { name: "Draft note" }).click();
    await waitText(page, /Waiting for approval/i, 120);
    await approveInInbox(page, "Clinical Documentation Assistant", "The draft SOAP note waits in her Inbox for review");
    await go(page, "/a/command-center/patients");
    await cap(page, "Approved: the note is final and its follow-ups became tasks", "", 5000);
  },
  async scheduling(page) {
    await go(page, "/a/command-center/schedule");
    await cap(page, "Book the potassium recheck - Tuesdays and Thursdays are ED shifts", "", 2500);
    await page.getByLabel("Patient id").fill("P001");
    await page.getByLabel("Reason").fill("Potassium recheck (blood test)");
    await page.getByLabel("Minutes").fill("15");
    await page.getByRole("button", { name: "Find a slot" }).click();
    await waitText(page, /Waiting for approval/i, 90);
    await approveInInbox(page, "Scheduling Coordinator", "Exact calendar maths proposes the first free slot - booked only after approval");
    await go(page, "/a/command-center/schedule");
    await cap(page, "Booked - never during an ED shift, never double-booked", "", 5000);
  },
  async care_plan(page) {
    await go(page, "/a/command-center/patients");
    await cap(page, "Care Plan & Navigation looks for plans that stopped moving", "", 2000);
    const box = page.getByLabel("Message to Care Plan & Navigation");
    await box.scrollIntoViewIfNeeded(); await box.click(); await box.pressSequentially("Which referrals are stuck?", { delay: 25 });
    await page.getByRole("button", { name: "Send" }).last().click();
    await waitText(page, /R-001/, 150);
    await cap(page, "The cardiology referral has waited 21 days: the front desk now has a task to chase it", "", 6000);
  },
  async engagement(page) {
    await go(page, "/a/command-center/messages");
    await cap(page, "Overdue tests and screenings: reminder drafts, never to patients who opted out", "", 2500);
    await page.getByRole("button", { name: "Draft reminders" }).click();
    await waitText(page, /Waiting for approval/i, 120);
    await approveInInbox(page, "Patient Engagement Coordinator", "Drafts only - she approves, the front desk sends");
    await go(page, "/a/command-center/today");
    await cap(page, "Approved reminders became front-desk tasks; the patient who opted out was skipped", "", 5000);
  },
  async chief(page) {
    await go(page, "/a/command-center/today");
    await cap(page, "Evening: “What still needs me today?”", "", 1800);
    const box = page.getByLabel("Message to Chief of Staff");
    await box.click(); await box.pressSequentially("What still needs me today?", { delay: 30 });
    await page.getByRole("button", { name: "Send" }).first().click();
    await pause(3000);
    for (let i = 0; i < 240; i++) { if (!(await page.locator(".ab-msg.agent.typing").count())) break; await pause(500); }
    await cap(page, "One place to ask - the agents did the reading; every decision stayed with the physician", "", 7000);
  },
  async audit(page) {
    await go(page, "/tasks");
    await cap(page, "Everything the agents did is a task, a run with its trace, or an entry in the audit log", "", 6000);
  },
  async closing(page) {
    await page.setContent(TITLE("The physician stays in control",
      "Urgent first. Sources for every fact. Approval before anything final. Opt-outs respected. Every action logged.<br><br>" +
      "<span style='font-size:17px;opacity:.8'>Next: connect a real EHR over FHIR (read-only) under a signed BAA. This demo used invented patients only." +
      "</span>"));
    await page.screenshot({ path: `${CLIPS}/closing.png` });  // held as a still in build.sh (8 s)
    await pause(1000);
  },
};

setTimeout(() => { log("WATCHDOG: giving up"); process.exit(3); }, Number(process.env.RECORD_SECONDS || 160) * 1000);
(async () => {
  log("start");
  const anon = await request.newContext();
  token = (await (await anon.post(API + "/auth/login", { data: { email: EMAIL, password: PW } })).json()).token;
  http = await request.newContext({ extraHTTPHeaders: { Authorization: `Bearer ${token}` } });
  log("token", token ? "ok" : "MISSING");
  const browser = await chromium.launch();
  const auth = await browser.newContext();
  const p0 = await auth.newPage();
  await p0.goto(BASE + "/login"); await p0.getByLabel(/email/i).fill(EMAIL); await p0.getByLabel(/password/i).first().fill(PW);
  await p0.getByRole("button", { name: /sign in/i }).click(); await p0.waitForURL((u) => !u.pathname.startsWith("/login"));
  const state = await auth.storageState(); await auth.close(); log("logged in");
  const names = WANT[0] === "all" ? Object.keys(CHAPTERS) : WANT;
  for (const name of names) {
    const dir = `${CLIPS}/_${name}`; fs.rmSync(dir, { recursive: true, force: true });
    const ctx = await browser.newContext({ viewport: SIZE, storageState: state, recordVideo: { dir, size: SIZE } });
    await ctx.addInitScript(CAPTION);
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    let ok = true;
    try { await CHAPTERS[name](page); } catch (e) { ok = false; console.log("CHAPTER FAILED", name, e.message.slice(0, 300));
      await page.screenshot({ path: `${CLIPS}/${name}-failed.png` }).catch(() => {}); }
    const video = page.video(); await ctx.close();
    if (video) fs.renameSync(await video.path(), `${CLIPS}/${name}.webm`);
    fs.rmSync(dir, { recursive: true, force: true });
    console.log(ok ? "ok" : "FAILED", name, errors.length ? "errors: " + errors.join(" | ").slice(0, 200) : "");
  }
  await browser.close();
  process.exit(0);
})().catch((e) => { log("FATAL", e.message); process.exit(2); });
