/**
 * Plain-language help shown in the editor and run pages.
 * Rule: everyday words, short sentences, one real example, and where the block goes.
 */

export type NodeHelp = {
  /** one short line under the name in the list of blocks */
  short: string;
  /** what it does, in simple words */
  what: string;
  /** one real-life example */
  example: string;
  /** where to put it in the workflow */
  where: string;
};

export const NODE_HELP: Record<string, NodeHelp> = {
  // ---------------------------------------------------------------- how a workflow starts
  start: {
    short: "Where your workflow begins.",
    what: "Every workflow begins here. It takes the information you give when you press Run and passes it to the next block.",
    example: "You press Run and type {\"name\": \"Ada\"} - the next block can then greet Ada by name.",
    where: "Always the very first block. A workflow can have only one starting block.",
  },
  manual_trigger: {
    short: "Starts when you press the Run button.",
    what: "The workflow starts only when you (or a teammate) press Run. Good for testing and for jobs you do by hand.",
    example: "A \"Write this week's newsletter\" workflow you run yourself every Friday.",
    where: "First block. Use it instead of Start when the workflow is always started by hand.",
  },
  webhook_trigger: {
    short: "Starts when another app sends it a message.",
    what: "Gives your workflow its own web address. When another website or app sends data to that address, the workflow starts with that data.",
    example: "Your online shop sends every new order here, and the workflow emails the customer a thank-you note.",
    where: "First block. After you Publish, copy its address into the other app's settings.",
  },
  schedule_trigger: {
    short: "Starts by itself on a timetable.",
    what: "Runs the workflow automatically again and again - for example every hour or every morning - without anyone pressing a button.",
    example: "Every morning at 8, check yesterday's sales and post a short summary to your team chat.",
    where: "First block. Set how often it should run (e.g. every 3600 seconds = every hour), then Publish.",
  },
  chat_trigger: {
    short: "Starts each time someone sends a chat message.",
    what: "Turns your workflow into a chatbot. Each message a person types starts the workflow, and the answer goes back to them.",
    example: "A help-desk bot on your website that answers \"Where is my order?\"",
    where: "First block. Usually followed by an AI Agent block with memory turned on, so it remembers the chat.",
  },
  end: {
    short: "Where your workflow finishes.",
    what: "Marks the finish line. Whatever reaches this block becomes the final result of the run.",
    example: "After the AI writes an answer, the End block holds that answer so you can see it in the run page.",
    where: "Last block. You can have more than one (one for each path after an IF block).",
  },

  // ---------------------------------------------------------------- AI
  llm: {
    short: "Ask an AI one question and get one answer.",
    what: "Sends your question or instruction to an AI model and gives back its reply. It answers once - it does not use tools.",
    example: "Turn a long customer email into a two-line summary for your support team.",
    where: "Anywhere in the middle, after the block that gives it the text to work on.",
  },
  agent: {
    short: "An AI helper that can use tools to finish a task.",
    what: "An AI that thinks step by step and can use tools you give it (look up the weather, call a website, even ask another AI helper) until the job is done.",
    example: "A travel helper that checks the weather tool, then tells the customer whether to pack an umbrella.",
    where: "In the middle. Give it tools in its settings. Turn on memory if it should remember earlier chat messages.",
  },

  // ---------------------------------------------------------------- deciding and waiting
  if: {
    short: "Choose between two paths: yes or no.",
    what: "Checks a question and sends the work down one of two paths: \"true\" (yes) or \"false\" (no).",
    example: "Is the order over $100? Yes → send a VIP thank-you gift. No → send a normal thank-you email.",
    where: "In the middle. Connect the \"true\" dot to what should happen on yes, and \"false\" to what happens on no.",
  },
  switch: {
    short: "Choose between many paths.",
    what: "Like IF, but with more than two choices. It checks each case in order and follows the first one that matches; if none match it uses \"default\".",
    example: "Send the message to Sales, Support or Billing depending on what the customer asked about.",
    where: "In the middle. Each case gets its own dot on the right - connect each dot to the right team's path.",
  },
  merge: {
    short: "Bring paths back together.",
    what: "Waits for different paths to finish and joins their results into one, so the workflow can continue as one line again.",
    example: "Look up a customer in two places at the same time, then combine both answers into one profile.",
    where: "After two or more paths that should meet again (for example after an IF, or after jobs that run side by side).",
  },
  wait: {
    short: "Pause for a while before continuing.",
    what: "Holds the workflow for the time you choose, then carries on. Nothing is lost while it waits.",
    example: "Wait 2 days after someone signs up, then send them a \"How is it going?\" email.",
    where: "Between the two steps that should have a gap in time.",
  },
  approval: {
    short: "Pause until a person says yes or no.",
    what: "Stops and waits for a human to check things. On the run page someone presses Approve or Reject, and the workflow follows that answer.",
    example: "Before the AI's reply is sent to an important customer, a manager reads it and approves it.",
    where: "Right before any risky step. Connect \"approved\" to what should happen on yes and \"rejected\" to what happens on no.",
  },

  // ---------------------------------------------------------------- data and other apps
  template: {
    short: "Write text that fills in details for you.",
    what: "Builds a piece of text with blanks that are filled in automatically, like a mail-merge letter.",
    example: "\"Hi {{ input.name }}, your order #{{ input.order }} has shipped!\"",
    where: "Anywhere you need a ready-made message, usually just before sending it or showing it.",
  },
  set: {
    short: "Add or change pieces of information.",
    what: "Creates a small set of named values (like a form you fill in) that later blocks can use.",
    example: "Mark every order as {\"priority\": \"high\"} before passing it on to the next step.",
    where: "In the middle, when you want to tidy up, add or rename information before the next block.",
  },
  http: {
    short: "Talk to another website or app.",
    what: "Fetches information from, or sends information to, another online service using its web address.",
    example: "Ask a weather website for today's weather in the customer's city.",
    where: "In the middle, whenever your workflow needs something from the internet. Pick a saved credential if the service needs a key.",
  },
  noop: {
    short: "Does nothing - a placeholder.",
    what: "Passes everything straight through without changing it. Handy while you are still planning a workflow.",
    example: "Put it where a \"send to accounting\" step will go later, so the rest of the workflow already works.",
    where: "Anywhere, as a stand-in for a step you will build later.",
  },
};

// ---- everyday data building blocks (exact - same input, same answer; no AI) ----
Object.assign(NODE_HELP, {
  schedule: {
    short: "Find free time slots or plan bookings - no double-booking.",
    what: "Exact calendar maths (no AI). 'Find free slots' looks at existing bookings, working hours (default Mon-Sat 9:00-18:00), lunch breaks, holidays and gaps between bookings, and lists free times per person. 'Plan bookings' fits a list of requests (length, earliest start, deadline) without overlaps and says what could not fit. It only proposes - nothing is booked until someone approves.",
    example: "Offer a customer the next three free slots with an advisor; plan today's 15 technician visits across 3 technicians; book patient appointments.",
    where: "After the block that fetches existing bookings. Then Draft messages (offer the times) or Approval before booking.",
  },
  consent: {
    short: "Only contact people who agreed - and record opt-outs like STOP.",
    what: "'Check' splits a list into who may be contacted on a channel and who may not, with the reason: service messages (reminders, order updates) are allowed unless the person opted out; marketing needs recorded consent. 'Record' saves opt-outs or consents; 'Record replies' finds STOP / UNSUBSCRIBE / START replies in incoming messages and saves them (longer messages are left for a person). The list never stores raw emails or phone numbers. Draft messages can run the same check by itself (Check consent on column).",
    example: "Before an offer campaign: keep only customers who consented to WhatsApp marketing. After sending reminders: record every STOP reply.",
    where: "Before Draft messages or any block that sends; after a trigger that receives replies.",
  },
  summarise: {
    short: "A summary where every statement cites its source records - checked.",
    what: "The AI summarises records you give it (rows, documents, health records, tickets, contracts) for a purpose you describe. Each statement lists the records it comes from and is marked as a fact or the AI's inference (with a reason). Hephaestus then checks every statement without AI: the cited records must exist and numbers in the statement must appear in them. Statements that fail are flagged, so nothing unverified passes as fact. Gaps and records that disagree are listed too.",
    example: "Customer's payment history before a credit decision; a patient's history before a visit; a supplier's quality record before renewal; a long ticket thread for a manager.",
    where: "After Company database, Health records, Read document or any block that returns records. Then Draft messages, Create task or an approval.",
  },
  update_records: {
    short: "Change records in your own database - after a person approves.",
    what: "Updates or adds records in a company database: only the tables and columns an owner listed as writable, only with a separate write login, never deletes. 'Preview' shows current vs new value for each record and changes nothing. After a Human Approval block, 'Apply' re-checks that the records did not change since the preview, then writes everything in one go (all or nothing). Every change is kept in the change history with its before and after values; a retried step never writes twice.",
    example: "Mark matched invoices as paid; set an order to shipped with its tracking number; update a lead's stage; confirm an appointment.",
    where: "Preview -> Human Approval -> Apply. Feed it rows from Match & reconcile, Check rules, Read document or an agent.",
  },
  fhir: {
    short: "Read health records from any EHR that speaks FHIR - read only.",
    what: "Connects to an electronic health record system through FHIR R4, the standard most EHRs support (Epic, Oracle Health/Cerner, eClinicalWorks, athenahealth, HAPI ...). Search records (lab results, conditions, medications, appointments, orders), read one record, or get everything about one patient. Results come back as plain rows - name, date_of_birth, test_name, value, unit, flag - so Check rules, Create task and Draft messages work on them directly. It can never change the EHR. Save the server as a key (type custom): base_url, auth (smart_backend, bearer, basic or none) and, optionally, masking. Every read is written to the audit log, and only AI keys marked with a data agreement can be used in the same workflow.",
    example: "Every morning: search Observations with category=laboratory from yesterday, keep the ones flagged HH/LL, create one task per result for the ordering clinician.",
    where: "At the start of a health workflow (after a schedule trigger), or as a tool for an AI agent. Use 'What this server offers' first to test the connection.",
  },
  read_document: {
    short: "Read a PDF, Word file, scan, photo or fax - and pull out the fields you need.",
    what: "Gets the text of a document. Normal PDFs and Word files are read directly (no AI). Scanned pages, photos and faxes are read by an AI model that can see images. 'Pull out fields' then fills the fields you list - each value must quote the document, and values that don't are flagged for a person to check. Missing fields stay empty; nothing is guessed. Tick 'contains sensitive data' for personal, health or financial documents.",
    example: "A supplier invoice PDF arrives: pull out invoice number, supplier, date and total, then match it to the purchase order. The same works for KYC forms, insurance claims, contracts or referral letters.",
    where: "After an email/upload trigger or a block that downloads a file. Then Check rules, Create task or Approval before anything is filed.",
  },
  create_task: {
    short: "Add follow-ups to your team's Tasks inbox - one, or one per row.",
    what: "Creates tasks for a person or role (e.g. 'Accounts team', 'Ravi') with a priority and due date. Give it a list and it makes one task per row; write {column} in the texts to fill in each row's values. A dedupe key like lab_result:{id} means the same open problem is never added twice, so a daily workflow stays tidy. Agents can use it as a tool too.",
    example: "Every morning: one task per overdue invoice for its account owner, one per failed quality check, or one per unreviewed lab result.",
    where: "After Check rules, Company database or an agent that finds things a person must act on. People work the tasks on the Tasks page.",
  },
  draft_message: {
    short: "Write English emails, WhatsApp or SMS drafts for a person to approve.",
    what: "The AI writes a draft from your data - one message or one per row of a list. It never sends anything. Each draft is checked: amounts and references must come from your data, no leftover placeholders, and not too long for the channel. Drafts with problems are marked so a person looks first.",
    example: "Polite payment reminders to every customer with an overdue invoice, signed 'Accounts team'.",
    where: "After the block that gives the facts (e.g. Company database). Put an Approval block after it, then the block that sends.",
  },
  classify: {
    short: "Sort messages into your categories and send them to the right team.",
    what: "The AI reads each item (a ticket, email, lead or complaint) and puts it into ONE of your categories, with the team that owns it, how sure it is and why. It can only use your categories (or 'other' when unsure). Works on one message or a whole list, about 25 items per AI call.",
    example: "Customer messages -> billing (Accounts team), delivery delay (Operations), damage (Claims team).",
    where: "After the block that receives or fetches the messages. Add a Switch on {{ $json.category }} to send each category down its own path.",
  },
  clean_table: {
    short: "Sort, filter, remove duplicates, fix formats.",
    what: "Tidies a list of rows: keep only some rows, sort them, remove duplicates or rows you list, keep the columns you need, and fix formats (dates, Indian mobile numbers, GSTIN with its check digit, PAN, email). It works on a copy - your database is never changed.",
    example: "Take this month's leads, remove duplicates by phone number, fix the numbers to +91 format and sort by city.",
    where: "Right after the block that fetches the rows (e.g. Company database).",
  },
  reconcile: {
    short: "Compare two lists and show what doesn't match.",
    what: "Matches two lists on a reference (and amount): what matches, what has a different amount, what is only in one list, and duplicates. References typed by people are matched loosely, so INV-7O1O still matches INV7010.",
    example: "Payments received vs invoices; bank statement vs books; stock counted vs stock in the system.",
    where: "After two blocks that each fetch one of the lists.",
  },
  check_rules: {
    short: "Flag rows that break a rule or limit.",
    what: "Checks every row against your rules (limits, policies, deadlines) and lists each violation with how serious it is. With a Schedule trigger and an IF block it becomes an automatic alert.",
    example: "Refunds above ₹5,000 without CFO approval; invoices overdue more than 30 days; customers with no GSTIN.",
    where: "After the block that fetches the rows; follow it with IF (violation_count > 0) to alert someone.",
  },
} satisfies Record<string, NodeHelp>);

// ---- integrations (connect them first on the Integrations page) ----
const CONNECT_FIRST = " Connect it once on the Integrations page, then pick an action and the saved key here.";
Object.assign(NODE_HELP, {
  slack: { short: "Send Slack messages.", what: "Posts a message to a Slack channel, or lists channels." + CONNECT_FIRST,
           example: "Tell #sales when a new lead arrives.", where: "Usually near the end, to tell people something happened." },
  github: { short: "Create and read GitHub issues.", what: "Opens issues, adds comments and reads repositories." + CONNECT_FIRST,
            example: "Open a bug issue when a customer reports a problem.", where: "Anywhere you need to file or read work items." },
  notion: { short: "Add rows to Notion.", what: "Adds pages to a Notion database, searches it, or reads a page." + CONNECT_FIRST,
            example: "Save every meeting summary as a row in the Notes database.", where: "Near the end, to keep a record." },
  airtable: { short: "Read and write Airtable.", what: "Lists, adds and updates records in an Airtable table." + CONNECT_FIRST,
              example: "Add each new signup to the Leads table.", where: "Wherever you read or store rows of data." },
  resend: { short: "Send an email.", what: "Sends one email through Resend from your own domain." + CONNECT_FIRST,
            example: "Email the customer a summary of their order.", where: "Near the end, to notify someone." },
  stripe: { short: "Look up Stripe data (read-only).", what: "Finds customers, payments and your balance. It cannot charge or refund." + CONNECT_FIRST,
            example: "Check whether a customer has paid before replying.", where: "Before a decision that depends on payments." },
} satisfies Record<string, NodeHelp>);

export const FALLBACK_HELP: NodeHelp = {
  short: "A building block for your workflow.",
  what: "This block does one job in your workflow.",
  example: "-",
  where: "Connect it between the blocks that come before and after it.",
};

export function nodeHelp(type: string): NodeHelp {
  return NODE_HELP[type] ?? FALLBACK_HELP;
}

/** Plain explanations for the most common settings (shown under the box). */
export const FIELD_HELP: Record<string, string> = {
  url: "The web address to contact, e.g. https://api.example.com/orders",
  method: "GET = fetch information. POST = send new information. Most of the time GET or POST is right.",
  headers: "Extra details some websites ask for, written as JSON. Usually you can leave this empty.",
  body: "The information to send (for POST). Can include blanks like {{ $json.email }}.",
  body_file: "Send a saved file instead of text, e.g. {{ $json.file }} from an earlier step.",
  response_format: "Choose \"file\" when the answer is a file (a PDF, a picture) so it is saved instead of shown as text.",
  credential_id: "The saved password or key this block should use. Add new ones on the credentials page.",
  auth_type: "How the key is sent. If unsure, keep the default.",
  auth_header_name: "Only if the website asks for its key under a special name, e.g. X-API-Key.",
  response_mode: "immediately = reply \"got it\" right away · last_node = wait and reply with the workflow's final answer.",
  prompt: "What you want the AI to do. You can use blanks like {{ $json.question }} to put in information from earlier steps.",
  system: "Background instructions for the AI, e.g. \"You are a friendly support agent. Keep answers short.\"",
  model: "Which AI model to use. Pick the saved key first - its models then appear as a list to choose from.",
  base_url: "Your AI provider's address. Leave empty to use the one saved with your credential.",
  temperature: "How creative the AI is: 0 = careful and predictable, 1 = more creative.",
  max_tokens: "The longest answer allowed (about 4 letters per token).",
  json_output: "Tick this if you need the AI's answer as structured data instead of plain text.",
  max_steps: "How many think-and-use-a-tool rounds the AI helper may take before it must answer.",
  max_total_tokens: "A spending limit: the helper stops when it has used this much AI text.",
  tools: "The tools this AI helper may use: an integration (Wikipedia, Slack, Notion …), a web call, a template or another AI helper. Use “Add integration tool” below: you choose the action and the key, the AI only fills in the details.",
  allow_writes: "Let this AI helper use tools that send or change things (post to Slack, create a GitHub issue …). Leave it off if the helper should only look things up.",
  memory: "Lets the AI remember earlier messages in the same chat.",
  type: "none = no memory · window = last few messages · buffer = the whole chat · summary = a short summary of older messages.",
  session_id: "Which conversation this belongs to. The chat block fills this in for you.",
  window: "How many recent messages to remember (for \"window\").",
  keep_recent: "How many of the newest messages to keep word for word (for \"summary\").",
  redact_pii: "Hide emails, phone numbers and card numbers before anything is saved.",
  condition: "The yes/no question, e.g. {{ $json.total > 100 }} means \"is the total more than 100?\"",
  cases: "The choices to check, in order. Each needs a name (id) and a question (condition).",
  mode: "How to join the paths: append = put all results in one list (most common).",
  key: "For \"combine by key\": the field that matches records, e.g. email.",
  seconds: "How long to wait, in seconds (3600 = 1 hour, 86400 = 1 day).",
  message: "The note the person sees when asked to approve, e.g. \"Send this reply to the customer?\"",
  timeout_seconds: "If nobody answers in this time, it counts as \"rejected\".",
  template: "Your text with blanks, e.g. Hello {{ input.name }}!",
  fields: "The values to set, as JSON, e.g. {\"status\": \"new\"}",
  keep_input: "Keep the information that came in and add these values to it.",
  cron: "A timetable in cron format, e.g. 0 8 * * * means every day at 8:00.",
  interval_seconds: "Run again every this many seconds (at least 60).",
  retries: "How many times to try again if this step fails.",
  continue_on_fail: "Keep going even if this step fails (the error is passed on instead).",
};

/** Explanations for buttons, shown as a small line or a tooltip. */
export const BUTTON_HELP = {
  save: "Saves your changes. Each save is kept as a version, so you can go back later.",
  run: "Saves, then tries the workflow once with information you type in. You'll see each step happen live.",
  triggers: "Make the workflow live so it starts by itself - from another app, on a timetable, or from a chat.",
  history: "See every time this workflow ran - when, whether it worked, and what it cost.",
  newGraph: "Start a new workflow from a simple 3-block starter.",
  approve: "Say yes - the workflow continues down the \"approved\" path.",
  reject: "Say no - the workflow takes the \"rejected\" path instead.",
  cancel: "Stop this run now. Steps that already finished stay finished.",
  retry: "Run it again, starting from the step that failed. Steps that already worked are not repeated.",
  deleteNode: "Remove this block and its connections from the workflow.",
  workspace: "Switch between your own space and team spaces. Each one has its own workflows and members.",
  formTab: "Fill in this block's settings with simple boxes.",
  jsonTab: "For experts: edit the same settings as raw JSON text.",
};
