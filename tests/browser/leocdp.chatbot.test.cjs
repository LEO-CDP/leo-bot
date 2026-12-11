const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const source = fs.readFileSync(
  path.join(__dirname, "../../resources/js/leocdp.chatbot.js"),
  "utf8"
);

function setupChat() {
  const requests = [];
  const answers = [];
  const errors = [];
  const removedLoaders = [];
  const statusMessages = [];
  const eventSources = [];
  const cache = new Map();
  let promptCount = 0;

  class FakeEventSource {
    constructor(url) {
      this.url = url;
      this.listeners = {};
      this.closed = false;
      eventSources.push(this);
    }

    addEventListener(name, callback) {
      this.listeners[name] = callback;
    }

    close() {
      this.closed = true;
    }
  }

  function jquery() {
    return {
      find() { return this; },
      first() { return this; },
      on() { return this; },
      trigger() { return this; },
      slice() { return this; },
      map() { return this; },
      get() { return ["Previous conversation"]; },
    };
  }
  jquery.ajax = options => {
    const request = { options };
    requests.push(request);
    return {
      done(callback) {
        request.success = callback;
        return this;
      },
    };
  };

  const context = vm.createContext({
    window: { addEventListener() {} },
    document: {},
    console: { log() {}, info() {}, warn() {}, error() {} },
    $: jquery,
    BASE_URL_LEOBOT: "https://leobot.test/_leoai/ask",
    EventSource: FakeEventSource,
    URL,
    CDP_TRACKING: false,
    lscache: { set(key, value) { cache.set(key, value); } },
  });
  vm.runInContext(source, context);
  context.currentUserProfile.visitorId = "visitor";
  context.currentUserProfile.touchpointId = "tp";
  context.currentUserProfile.latitude = 10.747904;
  context.currentUserProfile.longitude = 106.6467328;
  context.showChatBotLoader = () => Promise.resolve(7);
  context.getBotUI = () => ({
    message: {
      remove(index) { removedLoaders.push(index); },
      add(message) { statusMessages.push(message); },
    },
  });
  context.leoBotShowAnswer = answer => answers.push(answer);
  context.leoBotPromptQuestion = () => { promptCount += 1; };
  context.leoBotShowError = (message, nextAction) => {
    errors.push(message);
    nextAction();
  };
  return {
    context, requests, answers, errors, removedLoaders, statusMessages,
    eventSources, cache,
    promptCount: () => promptCount,
  };
}

test("loads the greeting without waiting for optional geolocation", async () => {
  const chat = setupChat();
  let greetedName;
  chat.context.window.currentUserProfile = chat.context.currentUserProfile;
  chat.context.navigator = {
    geolocation: {
      getCurrentPosition() {},
    },
  };
  chat.context.BASE_URL_TOUCHPOINT = "https://leobot.test/touchpoint";
  chat.context.BASE_URL_GET_VISITOR_INFO = "https://leobot.test/visitor-info";
  chat.context.lscache.get = () => null;
  chat.context.$.getJSON = () =>
    Promise.resolve({ error_code: 0, name: "Ada" });
  chat.context.chatbotUI.initialize = () => {};
  chat.context.loadChatSessionWithProfile = () => {};
  chat.context.showLeoChatBot = name => { greetedName = name; };

  chat.context.initLeoChatBot("leobot_website", "visitor");
  await Promise.resolve();
  await Promise.resolve();

  assert.equal(greetedName, "Ada");
});

for (const [language, expected] of [
  ["vi", "Gửi"],
  ["en", "Send"],
]) {
  test(`uses the ${expected} send label in ${language}`, () => {
    const chat = setupChat();
    chat.context.window.LEO_UI_LANGUAGE = language;
    const action = chat.context.getChatInputAction();

    assert.equal(action.button.label, expected);
    assert.equal(action.button.icon, "paper-plane");
  });
}

test("recent chat updates persist pin, group, and custom title locally", async () => {
  const chat = setupChat();
  const storage = new Map();
  const requestPayloads = [];
  chat.context.window.localStorage = {
    getItem(key) {
      return storage.has(key) ? storage.get(key) : null;
    },
    setItem(key, value) {
      storage.set(key, value);
    },
  };
  chat.context.$.ajax = options => {
    requestPayloads.push(JSON.parse(options.data));
    return Promise.resolve({ session: requestPayloads.at(-1) });
  };
  chat.context.BASE_URL_CHAT_SESSIONS =
    "https://leobot.test/_leoai/chat-sessions";
  chat.context.recentChatSessionStore.visitorId = "visitor";
  chat.context.recentChatSessionStore.write([{
    id: "chat_test",
    title: "Original title",
    createdAt: 1,
    updatedAt: 1,
    messages: [],
  }]);

  await chat.context.recentChatSessionStore.update("chat_test", {
    title: "A useful title",
    pinned: true,
    group: "AI campaign",
  });

  const saved = JSON.parse(storage.get("leobot_recent_chats_visitor"))[0];
  assert.equal(saved.title, "A useful title");
  assert.equal(saved.pinned, true);
  assert.equal(saved.group, "AI campaign");
  assert.equal(saved.titleCustomized, true);
  assert.deepEqual(requestPayloads, [{
    visitor_id: "visitor",
    title: "A useful title",
    pinned: true,
    group: "AI campaign",
  }]);

  chat.context.recentChatSessionStore.captureMessages = () => [{
    human: true,
    text: "A different automatic title",
  }];
  chat.context.recentChatSessionStore.activeSessionId = "chat_test";
  chat.context.recentChatSessionStore.saveCurrent();
  assert.equal(
    JSON.parse(storage.get("leobot_recent_chats_visitor"))[0].title,
    "A useful title"
  );
});

test("QR greeting includes the touchpoint name and full_url", () => {
  const chat = setupChat();
  const greeting = chat.context.getGreetingMessage(
    "Ada",
    "vi",
    {
      name: "Temple Guide",
      full_url: "https://example.com/temple-guide",
    }
  );

  assert.equal(
    greeting,
    "Đã tải nội dung từ touchpoint “Temple Guide”, " +
      "https://example.com/temple-guide. " +
      "Bạn có thể hỏi tôi bất cứ điều gì về nội dung này."
  );
});

test("restores a persisted QR touchpoint and skips geolocation refresh", async () => {
  const chat = setupChat();
  let geolocationRequests = 0;
  let greetingTouchpoint;
  chat.context.window.currentUserProfile = chat.context.currentUserProfile;
  chat.context.navigator = {
    geolocation: {
      getCurrentPosition() {
        geolocationRequests += 1;
      },
    },
  };
  chat.context.BASE_URL_TOUCHPOINT = "https://leobot.test/touchpoint";
  chat.context.BASE_URL_GET_VISITOR_INFO = "https://leobot.test/visitor-info";
  chat.context.lscache.get = () => "qr-touchpoint";
  chat.context.$.getJSON = () => Promise.resolve({
    error_code: 0,
    name: "Ada",
    init_touchpoint_id: "qr-touchpoint",
    touchpoint: {
      touchpoint_id: "qr-touchpoint",
      name: "Temple Guide",
      description: "A scanned guide",
      type: "web_qr",
      full_url: "https://example.com/temple-guide",
    },
  });
  chat.context.chatbotUI.initialize = () => {};
  chat.context.loadChatSessionWithProfile = () => {};
  chat.context.showLeoChatBot = (name, touchpoint) => {
    greetingTouchpoint = touchpoint;
  };

  chat.context.initLeoChatBot("leobot_website", "visitor");
  await Promise.resolve();
  await Promise.resolve();

  assert.equal(chat.context.currentUserProfile.touchpointId, "qr-touchpoint");
  assert.equal(chat.context.currentUserProfile.touchpointLocked, true);
  assert.equal(
    chat.context.currentUserProfile.touchpointFullUrl,
    "https://example.com/temple-guide"
  );
  assert.equal(chat.context.currentUserProfile.latitude, null);
  assert.equal(greetingTouchpoint.name, "Temple Guide");
  assert.equal(geolocationRequests, 0);
});

test("signs out the verified Google profile and reloads", async () => {
  const chat = setupChat();
  let reloadCount = 0;
  let disableAutoSelectCount = 0;
  let reloadDelay;
  chat.context.BASE_URL_GOOGLE_SIGNOUT =
    "https://leobot.test/auth/google/signout";
  chat.context.lscache.get = () => "visitor";
  chat.context.window.location = {
    reload() {
      reloadCount += 1;
    },
  };
  chat.context.window.setTimeout = (callback, delay) => {
    reloadDelay = delay;
    callback();
    return 1;
  };
  chat.context.window.google = {
    accounts: {
      id: {
        disableAutoSelect() {
          disableAutoSelectCount += 1;
        },
      },
    },
  };
  chat.context.document = {
    getElementById() {
      return null;
    },
  };

  chat.context.signOutGoogle();
  await Promise.resolve();
  await Promise.resolve();

  assert.equal(chat.requests.length, 1);
  assert.equal(
    chat.requests[0].options.url,
    "https://leobot.test/auth/google/signout"
  );
  assert.deepEqual(JSON.parse(chat.requests[0].options.data), {
    visitor_id: "visitor",
  });

  chat.requests[0].success({
    ok: true,
    provider: "google",
    signed_out: true,
  });
  assert.equal(disableAutoSelectCount, 1);
  assert.equal(chat.context.currentUserProfile.profileId, "");
  assert.equal(reloadDelay, 5000);
  assert.equal(reloadCount, 1);
});

test("sends a verified Google One Tap credential for the current visitor", async () => {
  const chat = setupChat();
  let initializeOptions;
  let popupUrl;
  let loginEvent;
  let reloadCount = 0;
  let reloadDelay;
  chat.context.CDP_TRACKING = true;
  chat.context.window.trackEventLogin = eventData => {
    loginEvent = eventData;
  };
  chat.context.GOOGLE_ONE_TAP_CLIENT_ID = "web-client-id";
  chat.context.BASE_URL_GOOGLE_ONE_TAP = "https://leobot.test/auth/google";
  chat.context.lscache.get = () => "visitor";
  chat.context.window.location = {
    reload() {
      reloadCount += 1;
    },
  };
  chat.context.window.setTimeout = (callback, delay) => {
    reloadDelay = delay;
    callback();
    return 1;
  };
  chat.context.window.google = {
    accounts: {
      id: {
        initialize(options) {
          initializeOptions = options;
        },
        prompt() {},
      },
    },
  };

  chat.context.startGoogleOneTapPrompt();
  assert.equal(initializeOptions.client_id, "web-client-id");
  assert.equal(initializeOptions.auto_select, false);
  chat.context.BASE_URL_GOOGLE_POPUP =
    "https://leobot.test/auth/google/popup";
  chat.context.window.open = () => ({
    location: {
      replace(url) {
        popupUrl = url;
      },
    },
    close() {},
  });
  chat.context.signInGoogle();
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(
    popupUrl.startsWith(
      "https://leobot.test/auth/google/popup?visitor_id=visitor&_auth="
    ),
    true
  );

  chat.context.handleGoogleOneTapCredential({ credential: "signed-token" });
  await Promise.resolve();
  await Promise.resolve();

  assert.equal(chat.requests.length, 1);
  assert.equal(
    chat.requests[0].options.url,
    "https://leobot.test/auth/google"
  );
  assert.deepEqual(JSON.parse(chat.requests[0].options.data), {
    credential: "signed-token",
    visitor_id: "visitor",
  });

  chat.requests[0].success({
    ok: true,
    name: "Ada Lovelace",
    email: "ada@example.com",
    profile_id: "google:subject",
  });
  assert.equal(chat.context.currentUserProfile.displayName, "Ada Lovelace");
  assert.equal(chat.context.currentUserProfile.profileId, "google:subject");
  assert.equal(loginEvent.name, "Ada Lovelace");
  assert.equal(loginEvent.email, "ada@example.com");
  assert.equal(reloadDelay, 3000);
  assert.equal(reloadCount, 1);
});

for (const choice of ["1", "2", "3", "4", "5", " 4 "]) {
  test(`sends single-digit place selection ${JSON.stringify(choice)}`, async () => {
    const chat = setupChat();
    chat.context.sendQuestionToLeoAI("ask", choice);
    await Promise.resolve();

    assert.equal(chat.requests.length, 1);
    const request = chat.requests[0];
    assert.equal(request.options.url, "https://leobot.test/_leoai/ask");
    const payload = JSON.parse(request.options.data);
    assert.equal(payload.question, choice.trim());
    assert.equal(payload.visitor_id, "visitor");
    assert.equal(payload.touchpoint_id, "tp");
    assert.equal(payload.latitude, 10.747904);
    assert.equal(payload.longitude, 106.6467328);
    assert.equal(payload.answer_in_format, "html");

    const confirmation = "<p>Bạn đã chọn <strong>Cha Tam Church</strong>.</p>";
    request.success({ error_code: 0, answer: confirmation, touchpoint_id: "tp" });
    assert.deepEqual(chat.answers, [confirmation]);
    assert.deepEqual(chat.removedLoaders, [7]);
  });
}

test("continues sending normal questions", async () => {
  const chat = setupChat();
  chat.context.sendQuestionToLeoAI("ask", "  Tell me about this church  ");
  await Promise.resolve();
  assert.equal(
    JSON.parse(chat.requests[0].options.data).question,
    "Tell me about this church"
  );
});

test("shows similar recommendations as a separate labelled answer", async () => {
  const chat = setupChat();
  chat.context.sendQuestionToLeoAI("ask", "5 quán miến ngon");
  await Promise.resolve();
  const answer = "<p>No matching miến names yet.</p>";
  const recommendations = "<p>Similar suggestions, not name matches.</p><ol><li>Phở</li></ol>";
  chat.requests[0].success({
    error_code: 0,
    answer,
    places: [],
    similar_places: [{ name: "Phở" }],
    similar_places_answer: recommendations,
  });
  assert.deepEqual(chat.answers, [answer, recommendations]);
  assert.equal(chat.answers[0].includes("Phở"), false);
});

test("blank input shows feedback and restores the question prompt", async () => {
  const chat = setupChat();
  chat.context.sendQuestionToLeoAI("ask", "   ");
  await Promise.resolve();
  assert.equal(chat.requests.length, 0);
  assert.equal(chat.errors.length, 1);
  assert.equal(chat.promptCount(), 1);
});

test("exit remains local and is not sent to the API", async () => {
  const chat = setupChat();
  chat.context.sendQuestionToLeoAI("ask", "exit");
  await Promise.resolve();
  assert.equal(chat.requests.length, 0);
});

test("failed selection request clears its loader and restores the prompt", async () => {
  const chat = setupChat();
  chat.context.sendQuestionToLeoAI("ask", "4");
  await Promise.resolve();
  chat.requests[0].options.error({}, "network error");
  assert.deepEqual(chat.removedLoaders, [7]);
  assert.equal(chat.errors.length, 1);
  assert.equal(chat.promptCount(), 1);
});

test("refreshes the latest user question after enrichment succeeds", async () => {
  const chat = setupChat();
  chat.context.window.LEO_UI_LANGUAGE = "en";
  chat.context.sendQuestionToLeoAI("ask", "coffee near me");
  await Promise.resolve();

  chat.requests[0].success({
    error_code: 0,
    answer: "I queued a place search.",
    enrichment_status_url: "/_leoai/geo-places/enrichment/run-id/events",
  });

  assert.equal(chat.eventSources.length, 1);
  const source = chat.eventSources[0];
  assert.equal(
    source.url,
    "https://leobot.test/_leoai/geo-places/enrichment/run-id/events"
  );

  source.onmessage({ data: JSON.stringify({ run_id: "run-id", status: "STARTED" }) });
  assert.match(chat.statusMessages[0].content, /Searching nearby places/);
  assert.match(chat.statusMessages[0].content, /alert-primary/);
  assert.match(chat.statusMessages[0].content, /spinner-border/);
  assert.equal(chat.statusMessages[0].type, "html");
  assert.equal(source.closed, false);

  chat.context.sendQuestionToLeoAI("ask", "latest user question");
  await Promise.resolve();
  chat.requests[1].success({ error_code: 0, answer: "latest response" });

  source.onmessage({ data: JSON.stringify({ run_id: "run-id", status: "SUCCESS" }) });
  await Promise.resolve();
  assert.match(chat.statusMessages[1].content, /checking your latest question/i);
  assert.match(chat.statusMessages[1].content, /alert-success/);
  assert.match(chat.statusMessages[1].content, /bi-check-circle-fill/);
  assert.equal(source.closed, true);
  assert.equal(chat.requests.length, 3);
  assert.equal(
    JSON.parse(chat.requests[2].options.data).question,
    "latest user question"
  );

  chat.requests[2].success({
    error_code: 0,
    answer: "The refreshed request queued another search.",
    enrichment_status_url: "/_leoai/geo-places/enrichment/second-run/events",
  });
  const secondSource = chat.eventSources[1];
  secondSource.onmessage({
    data: JSON.stringify({ run_id: "second-run", status: "SUCCESS" }),
  });
  assert.equal(secondSource.closed, true);
  assert.equal(chat.requests.length, 3);
});

test("refreshes once when discovery saves places before enrichment succeeds", async () => {
  const chat = setupChat();
  chat.context.sendQuestionToLeoAI("ask", "4 quán phở gần tui trong 5 km");
  await Promise.resolve();
  chat.requests[0].success({
    error_code: 0,
    answer: "Discovery queued",
    enrichment_status_url: "/_leoai/geo-places/enrichment/run-id/events",
  });
  const source = chat.eventSources[0];
  source.onmessage({
    data: JSON.stringify({
      run_id: "run-id", status: "PLACES_READY", saved_places: 4,
    }),
  });
  await Promise.resolve();
  assert.equal(source.closed, true);
  assert.equal(chat.requests.length, 2);
  assert.equal(
    JSON.parse(chat.requests[1].options.data).question,
    "4 quán phở gần tui trong 5 km"
  );
  source.onmessage({
    data: JSON.stringify({ run_id: "run-id", status: "SUCCESS" }),
  });
  await Promise.resolve();
  assert.equal(chat.requests.length, 2);
});
