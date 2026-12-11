// Keep profile and enrichment-refresh state together for each chat page.
class ChatbotState {
  constructor() {
    this.profile = {
      visitorId: "",
      displayName: "friend",
      email: "",
      profileId: "",
      touchpointId: "",
      touchpointLocked: false,
      touchpointName: "Web visitor",
      touchpointDescription: "",
      touchpointType: "web",
      touchpointFullUrl: "",
      touchpointKeywords: [],
      latitude: null,
      longitude: null,
    };
    this.latestUserQuestion = "";
    this.latestUserQuestionVersion = 0;
    this.lastEnrichmentRefreshVersion = 0;
  }

  rememberQuestion(question, isRefresh) {
    if (isRefresh) return;
    this.latestUserQuestion = question;
    this.latestUserQuestionVersion += 1;
  }

  getQuestionToRefresh() {
    if (
      !this.latestUserQuestion ||
      this.lastEnrichmentRefreshVersion === this.latestUserQuestionVersion
    ) {
      return null;
    }
    return this.latestUserQuestion;
  }

  markQuestionRefreshed() {
    this.lastEnrichmentRefreshVersion = this.latestUserQuestionVersion;
  }
}

var chatbotState = new ChatbotState();
var currentUserProfile = chatbotState.profile;

// Retain one BotUI instance while keeping initialization behind a small facade.
class ChatbotUI {
  get() {
    if (window.leoBotUI === false) {
      window.leoBotUI = new BotUI("LEO_ChatBot_Container");
    }
    return window.leoBotUI;
  }

  initialize() {
    window.leoBotUI = new BotUI("LEO_ChatBot_Container");
    return window.leoBotUI;
  }
}

var chatbotUI = new ChatbotUI();

class RecentChatSessionStore {
  constructor(limit) {
    this.limit = limit || 20;
    this.visitorId = "";
    this.activeSessionId = "";
  }

  setVisitor(visitorId) {
    this.visitorId = typeof visitorId === "string" ? visitorId : "";
    this.activeSessionId = "";
    $(document).trigger("leo:recent-chats");
    this.syncFromServer();
  }

  storageKey() {
    return "leobot_recent_chats_" + (this.visitorId || "anonymous");
  }

  ensureActiveSession() {
    if (!this.activeSessionId) {
      this.activeSessionId = "chat_" + getRandomStrWithTime();
    }
    return this.activeSessionId;
  }

  read() {
    try {
      var raw = window.localStorage.getItem(this.storageKey());
      var sessions = raw ? JSON.parse(raw) : [];
      return Array.isArray(sessions) ? sessions.slice(0, this.limit) : [];
    } catch (error) {
      console.warn("Unable to read recent LEO chats.", error);
      return [];
    }
  }

  write(sessions) {
    try {
      window.localStorage.setItem(
        this.storageKey(),
        JSON.stringify(sessions.slice(0, this.limit))
      );
    } catch (error) {
      console.warn("Unable to save recent LEO chats.", error);
    }
    $(document).trigger("leo:recent-chats");
  }

  captureMessages() {
    return $(
      "#LEO_ChatBot_Container .botui-message"
    ).map(function () {
      var $message = $(this);
      var $content = $message.find(".botui-message-content").first();
      if (!$content.length || $content.hasClass("loading")) return null;

      var text = $content.text().replace(/\s+/g, " ").trim();
      if (!text) return null;
      return {
        human: $content.hasClass("human"),
        text: text,
        html: $content.html(),
        cssClass: Array.from(this.classList)
          .filter(function (className) {
            return className !== "botui-message";
          })
          .join(" "),
      };
    }).get();
  }

  saveCurrent() {
    var messages = this.captureMessages();
    var titleMessage = messages.find(function (message) {
      return message.human;
    });
    if (!titleMessage) return null;

    var sessions = this.read();
    var now = Date.now();
    var session = sessions.find(function (item) {
      return item.id === this.activeSessionId;
    }, this);
    if (!session) {
      session = {
        id: this.ensureActiveSession(),
        createdAt: now,
      };
      sessions.unshift(session);
      this.activeSessionId = session.id;
    }

    if (!session.titleCustomized) {
      session.title = titleMessage.text.length > 64
        ? titleMessage.text.slice(0, 61) + "…"
        : titleMessage.text;
    }
    session.updatedAt = now;
    session.messages = messages;
    sessions.sort(function (left, right) {
      return right.updatedAt - left.updatedAt;
    });
    this.write(sessions);
    return session;
  }

  beginNewSession() {
    this.saveCurrent();
    this.activeSessionId = "";
    $(document).trigger("leo:recent-chats");
  }

  find(sessionId) {
    return this.read().find(function (session) {
      return session.id === sessionId;
    }) || null;
  }

  select(sessionId) {
    this.activeSessionId = sessionId;
    $(document).trigger("leo:recent-chats");
  }

  update(sessionId, changes) {
    var sessions = this.read();
    var session = sessions.find(function (item) {
      return item.id === sessionId;
    });
    if (!session) return Promise.resolve(null);

    if (typeof changes.title === "string" && changes.title.trim()) {
      session.title = changes.title.trim().slice(0, 128);
      session.titleCustomized = true;
    }
    if (typeof changes.pinned === "boolean") {
      session.pinned = changes.pinned;
    }
    if (Object.prototype.hasOwnProperty.call(changes, "group")) {
      var group = typeof changes.group === "string"
        ? changes.group.trim().slice(0, 80)
        : "";
      if (group) {
        session.group = group;
      } else {
        delete session.group;
      }
    }
    this.write(sessions);

    if (!this.visitorId ||
        typeof BASE_URL_CHAT_SESSIONS === "undefined") {
      return Promise.resolve(session);
    }
    var payload = Object.assign({ visitor_id: this.visitorId }, changes);
    return Promise.resolve($.ajax({
      type: "PATCH",
      url: BASE_URL_CHAT_SESSIONS + "/" + encodeURIComponent(sessionId),
      contentType: "application/json",
      dataType: "json",
      data: JSON.stringify(payload),
    })).then(function (data) {
      return data.session;
    }).catch(function (error) {
      console.warn("Unable to update recent LEO chat on the server.", error);
      throw error;
    });
  }

  archive(sessionId) {
    var sessions = this.read().filter(function (session) {
      return session.id !== sessionId;
    });
    this.write(sessions);
    if (this.activeSessionId === sessionId) this.activeSessionId = "";

    if (!this.visitorId ||
        typeof BASE_URL_CHAT_SESSIONS === "undefined") {
      return Promise.resolve(true);
    }
    return Promise.resolve($.ajax({
      type: "DELETE",
      url: BASE_URL_CHAT_SESSIONS + "/" + encodeURIComponent(sessionId),
      data: { visitor_id: this.visitorId },
    })).then(function () {
      return true;
    }).catch(function (error) {
      console.warn("Unable to archive recent LEO chat on the server.", error);
      return false;
    });
  }

  syncFromServer() {
    if (!this.visitorId ||
        typeof BASE_URL_CHAT_SESSIONS === "undefined") {
      return Promise.resolve([]);
    }
    return $.getJSON(BASE_URL_CHAT_SESSIONS, {
      visitor_id: this.visitorId,
      limit: this.limit,
    }).then(function (data) {
      var local = recentChatSessionStore.read();
      var localById = {};
      local.forEach(function (session) {
        localById[session.id] = session;
      });
      var merged = (data.sessions || []).map(function (session) {
        var existing = localById[session.id] || {};
        return {
          id: session.id,
          title: session.title,
          createdAt: Date.parse(session.created_at),
          updatedAt: Date.parse(session.updated_at),
          touchpointId: session.touchpoint_id,
          pinned: session.pinned === true,
          group: session.group || undefined,
          titleCustomized: session.renamed === true,
          messages: existing.messages || [],
        };
      });
      local.forEach(function (session) {
        if (!merged.some(function (item) { return item.id === session.id; })) {
          merged.push(session);
        }
      });
      merged.sort(function (left, right) {
        return right.updatedAt - left.updatedAt;
      });
      recentChatSessionStore.write(merged);
      return merged.slice(0, recentChatSessionStore.limit);
    }).catch(function (error) {
      console.warn("Unable to load recent LEO chats from the server.", error);
      return [];
    });
  }

  loadFromServer(sessionId) {
    return $.getJSON(
      BASE_URL_CHAT_SESSIONS + "/" + encodeURIComponent(sessionId),
      { visitor_id: this.visitorId }
    ).then(function (data) {
      var sessions = recentChatSessionStore.read();
      var existing = sessions.find(function (session) {
        return session.id === sessionId;
      });
      var session = existing || {
        id: sessionId,
        createdAt: Date.now(),
      };
      session.messages = (data.messages || []).map(function (message) {
        return {
          human: message.role === "user",
          text: message.message,
          html: message.role === "user"
            ? $("<div>").text(message.message).html()
            : processMessageNode(message.message).html,
          cssClass: message.role === "user"
            ? "leobot-question"
            : "leobot-answer",
        };
      });
      session.updatedAt = Date.now();
      var titleMessage = session.messages.find(function (message) {
        return message.human;
      });
      session.title = titleMessage
        ? titleMessage.text.slice(0, 128)
        : "New chat";
      sessions = sessions.filter(function (item) {
        return item.id !== sessionId;
      });
      sessions.unshift(session);
      recentChatSessionStore.write(sessions);
      return session;
    });
  }
}

var recentChatSessionStore = new RecentChatSessionStore(20);

function restoreRecentChatMessages(session) {
  if (!session || !Array.isArray(session.messages)) return Promise.resolve(false);
  getBotUI().message.removeAll();
  var chain = Promise.resolve();
  session.messages.forEach(function (message) {
    chain = chain.then(function () {
      return getBotUI().message.add({
        human: message.human === true,
        cssClass: message.cssClass || (
          message.human ? "leobot-question" : "leobot-answer"
        ),
        content: message.html || message.text || "",
        type: "html",
        delay: 0,
      });
    });
  });
  return chain.then(function () {
    leoBotPromptQuestion(0);
    return true;
  });
}

window.getLeoRecentChats = function () {
  return recentChatSessionStore.read();
};
window.getActiveLeoChatSessionId = function () {
  return recentChatSessionStore.activeSessionId;
};
window.loadLeoChatSession = function (sessionId) {
  recentChatSessionStore.saveCurrent();
  var session = recentChatSessionStore.find(sessionId);
  var loadSession = session && session.messages && session.messages.length
    ? Promise.resolve(session)
    : recentChatSessionStore.loadFromServer(sessionId);
  return loadSession.then(function (loadedSession) {
    if (!loadedSession) {
      console.warn("Requested LEO chat session was not found.", sessionId);
      return false;
    }
    recentChatSessionStore.select(loadedSession.id);
    return restoreRecentChatMessages(loadedSession);
  }).catch(function (error) {
    console.error("Unable to restore LEO chat session.", error);
    return false;
  });
};
window.updateLeoChatSession = function (sessionId, changes) {
  return recentChatSessionStore.update(sessionId, changes);
};
window.archiveLeoChatSession = function (sessionId) {
  return recentChatSessionStore.archive(sessionId);
};

// Track a successful Google sign-in only after the server verifies its token.
function trackGoogleLogin(profile) {
  if (typeof CDP_TRACKING === "undefined" || CDP_TRACKING !== true) return;

  var eventData = {
    name: profile.name,
    email: profile.email,
  };
  if (typeof window.trackEventLogin === "function") {
    window.trackEventLogin(eventData);
    return;
  }

  window.leoPendingLoginEvents = window.leoPendingLoginEvents || [];
  window.leoPendingLoginEvents.push(eventData);
}

// Apply the verified Google profile without clearing an active conversation.
function applyGoogleProfile(profile) {
  if (!profile || typeof profile.name !== "string") return;

  updateGoogleProfileUI(profile);

  var $greeting = $("#LEO_ChatBot_Container .leobot-answer .botui-message-content").first();
  if ($greeting.length) {
    $greeting.text(getGreetingMessage(currentUserProfile.displayName, getLeoUiLanguage()));
  }

  trackGoogleLogin({
    name: currentUserProfile.displayName,
    email: currentUserProfile.email,
  });

  if (
    typeof window.location !== "undefined" &&
    typeof window.location.reload === "function"
  ) {
    reloadAfterGoogleAuth();
  }
}

function updateGoogleProfileUI(profile) {
  if (!profile || typeof profile.name !== "string") return;

  currentUserProfile.displayName = profile.name || "friend";
  currentUserProfile.email = typeof profile.email === "string" ? profile.email : "";
  currentUserProfile.profileId =
    typeof profile.profile_id === "string" ? profile.profile_id : "";

  var $status = $("#leobot_google_signin_status");
  if ($status.length) {
    $status
      .text(currentUserProfile.displayName)
      .attr("title", currentUserProfile.displayName);
  }

  var $button = $(".leobot-google-signin-button");
  if ($button.length && typeof $button.addClass === "function") {
    $button.addClass("d-none");
  }

  var $account = $("#leobot_google_account");
  if ($account.length && typeof $account.removeClass === "function") {
    $account.removeClass("d-none");
  }
}

function clearGoogleProfileUI() {
  currentUserProfile.displayName = "friend";
  currentUserProfile.email = "";
  currentUserProfile.profileId = "";

  var $status = $("#leobot_google_signin_status");
  if ($status.length) {
    $status.text("").removeAttr("title");
  }
  var $account = $("#leobot_google_account");
  if ($account.length) {
    $account.addClass("d-none");
  }
  var $button = $(".leobot-google-signin-button");
  if ($button.length) {
    $button.removeClass("d-none");
  }
}

var googleOneTapInitialized = false;
var googleOneTapRequestInFlight = false;
var googleOneTapAttempts = 0;
var GOOGLE_ONE_TAP_MAX_ATTEMPTS = 40;
var googleSignOutInFlight = false;
var googleSignInPopup = null;
var googleAuthReloadTimer = null;
var googleAuthCountdownTimer = null;

function cancelGoogleAuthReload() {
  if (
    googleAuthReloadTimer !== null &&
    typeof window.clearTimeout === "function"
  ) {
    window.clearTimeout(googleAuthReloadTimer);
    googleAuthReloadTimer = null;
  }
  if (
    googleAuthCountdownTimer !== null &&
    typeof window.clearInterval === "function"
  ) {
    window.clearInterval(googleAuthCountdownTimer);
    googleAuthCountdownTimer = null;
  }
}

function startGoogleAuthCountdown(seconds) {
  var countdown = document.getElementById("leobot_google_auth_countdown");
  if (!countdown) return;

  var remaining = seconds;
  countdown.textContent = "Reloading in " + remaining + " seconds";
  if (googleAuthCountdownTimer !== null) {
    window.clearInterval(googleAuthCountdownTimer);
  }
  googleAuthCountdownTimer = window.setInterval(function () {
    remaining -= 1;
    if (remaining <= 0) {
      countdown.textContent = "Reloading now";
      window.clearInterval(googleAuthCountdownTimer);
      googleAuthCountdownTimer = null;
      return;
    }
    countdown.textContent = "Reloading in " + remaining + " seconds";
  }, 1000);
}

function reloadAfterGoogleAuth() {
  var delay = arguments.length > 0 && arguments[0] !== undefined
    ? arguments[0]
    : 3000;
  if (
    googleAuthReloadTimer !== null ||
    typeof window.setTimeout !== "function" ||
    typeof window.location === "undefined" ||
    typeof window.location.reload !== "function"
  ) {
    return;
  }
  googleAuthReloadTimer = window.setTimeout(function () {
    window.location.reload();
  }, delay);
  if (delay === 5000) {
    startGoogleAuthCountdown(5);
  }
}

function showGoogleAuthModal(message, state) {
  if (
    typeof document === "undefined" ||
    typeof document.getElementById !== "function"
  ) {
    return;
  }
  var modalElement = document.getElementById("leobot_google_auth_modal");
  if (!modalElement) return;

  var messageElement = document.getElementById("leobot_google_auth_message");
  var spinner = document.getElementById("leobot_google_auth_spinner");
  var successIcon = document.getElementById("leobot_google_auth_success");
  var errorIcon = document.getElementById("leobot_google_auth_error");
  var icon = document.getElementById("leobot_google_auth_icon");
  var closeButton = document.getElementById("leobot_google_auth_close");
  var countdown = document.getElementById("leobot_google_auth_countdown");
  if (messageElement) {
    messageElement.textContent = message;
    messageElement.className = state === "error"
      ? "small text-danger mb-0"
      : state === "success"
        ? "small text-success mb-0"
        : "small text-secondary mb-0";
  }
  if (spinner) {
    spinner.classList.toggle("d-none", state !== "pending");
  }
  if (successIcon) {
    successIcon.classList.toggle("d-none", state !== "success");
  }
  if (errorIcon) {
    errorIcon.classList.toggle("d-none", state !== "error");
  }
  if (icon) {
    icon.classList.toggle("is-success", state === "success");
    icon.classList.toggle("is-error", state === "error");
  }
  if (closeButton) {
    closeButton.classList.toggle("d-none", state !== "error");
  }
  if (countdown) {
    countdown.classList.toggle("d-none", state !== "success");
  }

  if (
    window.bootstrap &&
    window.bootstrap.Modal &&
    typeof window.bootstrap.Modal.getOrCreateInstance === "function"
  ) {
    window.bootstrap.Modal.getOrCreateInstance(modalElement).show();
  }
}

function handleGoogleOneTapCredential(response) {
  if (
    googleOneTapRequestInFlight ||
    !response ||
    typeof response.credential !== "string" ||
    !response.credential
  ) {
    return;
  }

  googleOneTapRequestInFlight = true;
  getVisitorId()
    .then(function (visitorId) {
      callPostApi(
        BASE_URL_GOOGLE_ONE_TAP,
        { credential: response.credential, visitor_id: visitorId },
        function (data) {
          if (data && data.ok) {
            applyGoogleProfile(data);
          } else {
            console.warn("Google One Tap sign-in was rejected.");
          }
          googleOneTapRequestInFlight = false;
        },
        function () {
          console.warn("Unable to complete Google One Tap sign-in.");
          googleOneTapRequestInFlight = false;
        }
      );
    })
    .catch(function (error) {
      console.warn("Unable to resolve the visitor ID for Google One Tap.", error);
      googleOneTapRequestInFlight = false;
    });
}

window.handleGoogleOneTapCredential = handleGoogleOneTapCredential;

function signOutGoogle() {
  if (googleSignOutInFlight) return;
  cancelGoogleAuthReload();
  if (googleSignInPopup && !googleSignInPopup.closed) {
    googleSignInPopup.close();
    googleSignInPopup = null;
  }
  googleSignOutInFlight = true;
  showGoogleAuthModal("Signing out...", "pending");
  var $button = $("#leobot_google_signout_button");
  if (typeof $button.prop === "function") {
    $button.prop("disabled", true).attr("aria-busy", "true");
  }
  getVisitorId()
    .then(function (visitorId) {
      callPostApi(
        BASE_URL_GOOGLE_SIGNOUT,
        { visitor_id: visitorId },
        function (data) {
          if (data && data.ok) {
            if (
              window.google &&
              window.google.accounts &&
              window.google.accounts.id &&
              typeof window.google.accounts.id.disableAutoSelect === "function"
            ) {
              window.google.accounts.id.disableAutoSelect();
            }
            clearGoogleProfileUI();
            showGoogleAuthModal("Signed out. Reloading LEO in 5 seconds...", "success");
            reloadAfterGoogleAuth(5000);
          } else {
            console.warn("Google sign-out was rejected.");
            showGoogleAuthModal("Unable to sign out. Please try again.", "error");
            googleSignOutInFlight = false;
            if (typeof $button.prop === "function") {
              $button.prop("disabled", false).removeAttr("aria-busy");
            }
          }
        },
        function () {
          console.warn("Unable to complete Google sign-out.");
          showGoogleAuthModal("Unable to sign out. Please try again.", "error");
          googleSignOutInFlight = false;
          if (typeof $button.prop === "function") {
            $button.prop("disabled", false).removeAttr("aria-busy");
          }
        }
      );
    })
    .catch(function (error) {
      console.warn("Unable to resolve the visitor ID for Google sign-out.", error);
      showGoogleAuthModal("Unable to sign out. Please try again.", "error");
      googleSignOutInFlight = false;
      if (typeof $button.prop === "function") {
        $button.prop("disabled", false).removeAttr("aria-busy");
      }
    });
}
window.signOutGoogle = signOutGoogle;

function signInGoogle() {
  cancelGoogleAuthReload();
  if (googleSignInPopup && !googleSignInPopup.closed) {
    googleSignInPopup.close();
  }

  var popup;
  try {
    popup = window.open(
      "about:blank",
      "leobot-google-signin-" + Date.now(),
      "popup=yes,width=520,height=640"
    );
  } catch (error) {
    console.warn("Google sign-in popup could not be opened.", error);
    return;
  }
  if (!popup) {
    console.warn("Google sign-in popup was blocked.");
    return;
  }
  googleSignInPopup = popup;

  getVisitorId()
    .then(function (visitorId) {
      var url = BASE_URL_GOOGLE_POPUP
        + "?visitor_id=" + encodeURIComponent(visitorId)
        + "&_auth=" + Date.now();
      popup.location.replace(url);
    })
    .catch(function (error) {
      popup.close();
      googleSignInPopup = null;
      console.warn("Unable to resolve the visitor ID for Google sign-in.", error);
    });
}
window.signInGoogle = signInGoogle;

// Wait for Google's async library, then initialize the FedCM sign-in flow.
var startGoogleOneTapPrompt = function () {
  if (
    googleOneTapInitialized ||
    typeof GOOGLE_ONE_TAP_CLIENT_ID !== "string" ||
    !GOOGLE_ONE_TAP_CLIENT_ID ||
    typeof window.google === "undefined" ||
    !window.google.accounts ||
    !window.google.accounts.id
  ) {
    if (
      !googleOneTapInitialized &&
      typeof GOOGLE_ONE_TAP_CLIENT_ID === "string" &&
      GOOGLE_ONE_TAP_CLIENT_ID &&
      googleOneTapAttempts < GOOGLE_ONE_TAP_MAX_ATTEMPTS
    ) {
      googleOneTapAttempts += 1;
      window.setTimeout(startGoogleOneTapPrompt, 200);
    } else if (
      !googleOneTapInitialized &&
      typeof GOOGLE_ONE_TAP_CLIENT_ID === "string" &&
      GOOGLE_ONE_TAP_CLIENT_ID
    ) {
      console.warn("Google Identity Services did not load; skipping One Tap.");
    }
    return;
  }

  googleOneTapInitialized = true;
  window.google.accounts.id.initialize({
    client_id: GOOGLE_ONE_TAP_CLIENT_ID,
    callback: window.handleGoogleOneTapCredential,
    auto_select: false,
    context: "signin",
  });
};
window.startGoogleOneTapPrompt = startGoogleOneTapPrompt;

// --- Localization and host-page events ---
function getLeoUiText(key, fallback) {
  if (typeof window.leoUiText === "function") {
    return window.leoUiText(key);
  }
  return fallback;
}

function getLeoUiLanguage() {
  return window.LEO_UI_LANGUAGE === "en" ? "en" : "vi";
}


function loadChatSessionWithProfile() {
  let userProfile = {};
  const hashData = location.hash.substring(1);
  try {
    userProfile = hashData ? JSON.parse(decodeURIComponent(hashData)) : {};
    console.log("Loaded user profile from hash:", userProfile);
  } catch (e) {
    console.warn("Invalid profile data in hash:", e);
    userProfile = {};
  }

  // === You can now use `userProfile` to personalize the chatbot ===
  // Example:
  // if (userProfile.name) greetUser(userProfile.name);
}

// Refresh optional chat profile data when the host page changes its hash.
$(window).on("hashchange", loadChatSessionWithProfile);

window.leoBotUI = false;
window.leoBotContext = false;

// Return the lazily initialized BotUI view.
function getBotUI() {
  return chatbotUI.get();
}

// --- Visitor location and touchpoint ---
// Build the browser-cache key for one visitor's touchpoint.
function touchpointCacheKey(visitorId) {
  return "touchpoint_id_" + visitorId;
}

// Publish geolocation transitions to other UI components.
function emitLocationState(state, data) {
  $(document).trigger("leo:location", [
    { state: state, data: data || null },
  ]);
}

// Resolve browser location and persist it as a chat touchpoint.
function requestUserGeolocation(visitorId, forceRefresh) {
  if (!navigator.geolocation || typeof BASE_URL_TOUCHPOINT === "undefined") {
    emitLocationState("unavailable");
    return Promise.resolve(null);
  }

  emitLocationState("requesting");
  return new Promise(function (resolve) {
    navigator.geolocation.getCurrentPosition(
      function (position) {
        if (currentUserProfile.touchpointLocked) {
          currentUserProfile.latitude = position.coords.latitude;
          currentUserProfile.longitude = position.coords.longitude;
          var locationOnlyData = {
            touchpoint_id: currentUserProfile.touchpointId || "",
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy: position.coords.accuracy,
            recommended_actions: [],
          };
          console.info("Browser location ready for QR touchpoint.");
          emitLocationState("ready", locationOnlyData);
          resolve(locationOnlyData);
          return;
        }
        var payload = {
          visitor_id: visitorId,
          name: document.title || "Web visitor",
          description: "Browser geolocation touchpoint",
          type: "web",
          keywords: [window.location.hostname],
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          touchpoint_id:
            currentUserProfile.touchpointId ||
            lscache.get(touchpointCacheKey(visitorId)) ||
            null,
        };
        $.ajax({
          url: BASE_URL_TOUCHPOINT,
          type: "POST",
          contentType: "application/json",
          data: JSON.stringify(payload),
        })
          .done(function (data) {
            data.accuracy = position.coords.accuracy;
            currentUserProfile.touchpointId = data.touchpoint_id || "";
            currentUserProfile.latitude = data.latitude;
            currentUserProfile.longitude = data.longitude;
            if (currentUserProfile.touchpointId) {
              lscache.set(
                touchpointCacheKey(visitorId),
                currentUserProfile.touchpointId
              );
            }
            console.info("Location-aware touchpoint ready", data.touchpoint_id);
            emitLocationState("ready", data);
            resolve(data);
          })
          .fail(function () {
            console.warn("Unable to create location touchpoint.");
            emitLocationState("error");
            resolve(null);
          });
      },
      function (error) {
        console.info("Geolocation unavailable or denied:", error.message);
        emitLocationState(
          error.code === error.PERMISSION_DENIED
            ? "denied"
            : error.code === error.POSITION_UNAVAILABLE
              ? "unavailable"
              : "error"
        );
        resolve(null);
      },
      {
        enableHighAccuracy: Boolean(forceRefresh),
        maximumAge: forceRefresh ? 0 : 300000,
        timeout: 10000,
      }
    );
  });
}

// Initialize visitor state, resolve location, and load the greeting profile.
function applyTouchpointProfile(touchpoint) {
  if (!touchpoint || !touchpoint.touchpoint_id) return;
  currentUserProfile.touchpointId = touchpoint.touchpoint_id;
  currentUserProfile.touchpointName =
    touchpoint.name || currentUserProfile.touchpointName || "Web visitor";
  currentUserProfile.touchpointDescription = touchpoint.description || "";
  currentUserProfile.touchpointType = touchpoint.type || "web";
  currentUserProfile.touchpointFullUrl =
    touchpoint.full_url || touchpoint.url || "";
  currentUserProfile.touchpointLocked =
    currentUserProfile.touchpointType === "web_qr";
  currentUserProfile.touchpointKeywords = Array.isArray(touchpoint.keywords)
    ? touchpoint.keywords
    : [];
  if (currentUserProfile.touchpointLocked) {
    var touchpointLatitude = touchpoint.latitude !== null &&
      typeof touchpoint.latitude !== "undefined"
      ? Number(touchpoint.latitude)
      : NaN;
    var touchpointLongitude = touchpoint.longitude !== null &&
      typeof touchpoint.longitude !== "undefined"
      ? Number(touchpoint.longitude)
      : NaN;
    if (Number.isFinite(touchpointLatitude) && Number.isFinite(touchpointLongitude)) {
      currentUserProfile.latitude = touchpointLatitude;
      currentUserProfile.longitude = touchpointLongitude;
    } else {
      currentUserProfile.latitude = null;
      currentUserProfile.longitude = null;
    }
  }
  $(document).trigger("leo:touchpoint", [
    { state: "ready", touchpoint: touchpoint },
  ]);
}

function initLeoChatBot(context, visitorId, okCallback) {
  window.leoBotContext = context;
  window.currentUserProfile.visitorId = visitorId;
  recentChatSessionStore.setVisitor(visitorId);
  currentUserProfile.touchpointId =
    lscache.get(touchpointCacheKey(visitorId)) || "";
  chatbotUI.initialize();

  loadChatSessionWithProfile();
  $.getJSON(BASE_URL_GET_VISITOR_INFO, {
      visitor_id: visitorId,
      touchpoint_id: currentUserProfile.touchpointId || undefined,
      _: Date.now(),
    })
    .then(null, function () {
      return { error_code: 500 };
    })
    .then(function (data) {
    console.log(data);

    if (
      data.auth_provider === "google" &&
      data.profile_id &&
      typeof data.name === "string" &&
      data.name
    ) {
      updateGoogleProfileUI(data);
    } else {
      clearGoogleProfileUI();
    }

    if (data.error_code === 0 && typeof data.name === "string") {
      currentUserProfile.displayName = data.name;
      applyTouchpointProfile(data.touchpoint);
      showLeoChatBot(
        currentUserProfile.displayName,
        data.touchpoint && data.touchpoint.type === "web_qr"
          ? data.touchpoint
          : null
      );
    } else if (data.error_code === 404) {
      currentUserProfile.displayName = "";
      showLeoChatBot(currentUserProfile.displayName);
    } else {
      leoBotShowError(data, leoBotPromptQuestion);
    }
    if (!currentUserProfile.touchpointLocked) {
      requestUserGeolocation(visitorId).catch(function (error) {
        console.warn("Unable to resolve visitor geolocation:", error);
        emitLocationState("error");
      });
    }
  });

  if (typeof okCallback === "function") {
    okCallback();
  }
}

// Build the localized greeting shown when a chat session starts.
function getGreetingMessage(displayName, language, touchpoint) {
  var greetingName =
    typeof displayName === "string" ? displayName.trim() : "";
  var touchpointName =
    touchpoint && typeof touchpoint.name === "string"
      ? touchpoint.name.trim()
      : "";
  var touchpointFullUrl =
    touchpoint &&
    typeof (touchpoint.full_url || touchpoint.url) === "string"
      ? (touchpoint.full_url || touchpoint.url).trim()
      : "";
  if (touchpointName) {
    switch (language) {
      case "vi":
        return "Đã tải nội dung từ touchpoint “" + touchpointName + "”" +
          (touchpointFullUrl ? ", " + touchpointFullUrl : "") +
          ". Bạn có thể hỏi tôi bất cứ điều gì về nội dung này.";
      case "en":
      default:
        return "Loaded content from touchpoint “" + touchpointName + "”" +
          (touchpointFullUrl ? ", " + touchpointFullUrl : "") +
          ". You can ask me anything about it.";
    }
  }
  switch (language) {
    case "vi":
      return greetingName
        ? "Chào " + greetingName + "! Hôm nay bạn muốn khám phá điều gì?"
        : "Chào bạn! Hôm nay bạn muốn khám phá điều gì?";
    case "en":
    default:
      return greetingName
        ? "Hi " + greetingName + "! What would you like to explore today?"
        : "Hi! What would you like to explore today?";
  }
}

function getChatSubmitLabel() {
  return getLeoUiLanguage() === "en" ? "Send" : "Gửi";
}

function getChatInputAction() {
  return {
    cssClass: "leobot-question-input",
    value: "",
    placeholder: getLeoUiText("chatPlaceholder", "What would you like to find?"),
    button: {
      icon: "paper-plane",
      label: getChatSubmitLabel(),
    },
  };
}

// Show the greeting and then prompt the visitor for their first question.
var showLeoChatBot = function (displayName, touchpoint) {
  var msg = getGreetingMessage(displayName, getLeoUiLanguage(), touchpoint);
  var msgObj = { content: msg, cssClass: "leobot-answer" };
  getBotUI().message.removeAll();
  getBotUI().message.bot(msgObj).then(leoBotPromptQuestion);
};

var startNewLeoChat = function () {
  recentChatSessionStore.beginNewSession();
  var touchpoint = currentUserProfile.touchpointLocked
    ? {
        name: currentUserProfile.touchpointName,
        description: currentUserProfile.touchpointDescription,
        type: currentUserProfile.touchpointType,
        full_url: currentUserProfile.touchpointFullUrl,
      }
    : null;
  showLeoChatBot(currentUserProfile.displayName, touchpoint);
};
window.startNewLeoChat = startNewLeoChat;

// Reset the visible conversation around a newly selected QR touchpoint.
var reloadLeoChatBotSession = function (touchpoint) {
  if (!touchpoint || !touchpoint.touchpointId) return;
  var storedTouchpoint = {
    touchpoint_id: touchpoint.touchpointId,
    name: touchpoint.name,
    description: touchpoint.description,
    type: touchpoint.type || "web_qr",
    full_url: touchpoint.fullUrl || touchpoint.full_url || touchpoint.url || "",
    keywords: touchpoint.keywords,
    latitude: touchpoint.latitude,
    longitude: touchpoint.longitude,
  };
  applyTouchpointProfile(storedTouchpoint);
  showLeoChatBot(currentUserProfile.displayName, storedTouchpoint);
  requestUserGeolocation(currentUserProfile.visitorId, true).catch(function (error) {
    console.warn("Unable to resolve visitor geolocation:", error);
    emitLocationState("error");
  });
};
window.reloadLeoChatBotSession = reloadLeoChatBotSession;

// Clear QR touchpoint context locally and on the server.
var resetLeoChatBotTouchpoint = function (visitorId) {
  if (!visitorId) return Promise.resolve(null);

  if (typeof lscache !== "undefined") {
    lscache.remove(touchpointCacheKey(visitorId));
  }

  currentUserProfile.touchpointId = "";
  currentUserProfile.touchpointLocked = false;
  currentUserProfile.touchpointName = "Web visitor";
  currentUserProfile.touchpointDescription = "";
  currentUserProfile.touchpointType = "web";
  currentUserProfile.touchpointFullUrl = "";
  currentUserProfile.touchpointKeywords = [];
  currentUserProfile.latitude = null;
  currentUserProfile.longitude = null;

  showLeoChatBot(currentUserProfile.displayName);
  $(document).trigger("leo:touchpoint", [
    { state: "reset", touchpoint: null },
  ]);

  var resetRequest = Promise.resolve({ error_code: 0 });
  if (typeof BASE_URL_RESET_TOUCHPOINT !== "undefined") {
    resetRequest = $.ajax({
      url: BASE_URL_RESET_TOUCHPOINT,
      type: "POST",
      contentType: "application/json",
      data: JSON.stringify({ visitor_id: visitorId }),
    }).fail(function (jqXHR) {
      console.warn(
        "Unable to reset touchpoint on the server.",
        jqXHR.status,
        jqXHR.responseText
      );
    });
  }

  requestUserGeolocation(visitorId, true).catch(function (error) {
    console.warn("Unable to resolve visitor geolocation after touchpoint reset:", error);
    emitLocationState("error");
  });
  return resetRequest;
};
window.resetLeoChatBotTouchpoint = resetLeoChatBotTouchpoint;

// --- Message rendering ---
// Add the next text prompt and route its answer to the chat API.
var leoBotPromptQuestion = function (delay) {
  getBotUI()
    .action.text({
      delay: typeof delay === "number" ? delay : 800,
      action: getChatInputAction(),
    })
    .then(function (res) {
      sendQuestionToLeoAI("ask", res.value);
    });
};

// Turn nearby-place list items into safe, searchable Google links.
function linkNearbyPlaceNames(container, rawAnswer) {
  var $chatContainer = $("#LEO_ChatBot_Container");
  if (
    !$chatContainer.length ||
    $chatContainer.attr("data-place-search-links") !== "true" ||
    !/^(?:Nearby\b.+:|Các\s+.+\s+gần bạn:)/i.test(rawAnswer.trim())
  ) {
    return;
  }

  $(container).find("ol > li").each(function () {
    var item = this;
    var $item = $(item);
    if ($item.find("a").length) return;

    var text = $item.text().replace(/\s+/g, " ").trim();
    var match = text.match(
      /^(.+?)\s+\((?:\d+(?:\.\d+)?\s*m|distance unavailable)\)(?:\s+-\s+(.+))?$/i
    );
    if (!match) return;

    var placeName = match[1].trim();
    var address = match[2]
      ? match[2].split(/\s+-\s+/)[0].trim()
      : "";
    var query = address ? placeName + " " + address : placeName;
    var $link = $("<a>")
      .addClass("leobot-place-search-link")
      .attr({
        href: "https://www.google.com/search?q=" + encodeURIComponent(query),
        target: "_blank",
        rel: "noopener noreferrer",
      })
      .text(placeName);

    var walker = document.createTreeWalker(item, NodeFilter.SHOW_TEXT);
    var textNode;
    while ((textNode = walker.nextNode())) {
      var nameStart = textNode.textContent.indexOf(placeName);
      if (nameStart < 0) continue;

      var replacement = document.createDocumentFragment();
      replacement.appendChild(
        document.createTextNode(textNode.textContent.slice(0, nameStart))
      );
      replacement.appendChild($link[0]);
      replacement.appendChild(
        document.createTextNode(
          textNode.textContent.slice(nameStart + placeName.length)
        )
      );
      textNode.parentNode.replaceChild(replacement, textNode);
      break;
    }
  });
}

// Render an API response as a BotUI-ready node.
var processMessageNode = function (rawAnswer) {
  var nodeId = "m_" + getRandomStrWithTime();
  if (rawAnswer.indexOf("<html>") >= 0) {
    var $iframe = $("<iframe>")
      .attr("id", nodeId)
      .css({
        width: "100%",
        height: "400px",
        border: "1px solid #ddd",
        borderRadius: "6px",
      });

    return { html: $iframe.prop("outerHTML"), type: "iframe", id: nodeId };
  }

  var $container = $("<div>")
    .attr("id", nodeId)
    .html(marked.parse(rawAnswer));
  linkNearbyPlaceNames($container[0], rawAnswer);
  return { html: $container.prop("outerHTML"), type: "div", id: nodeId };
};

// Generate a unique DOM id for each rendered answer.
function getRandomStrWithTime(length = 10) {
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  const randomPart = Array.from({ length }, function () {
    return chars.charAt(Math.floor(Math.random() * chars.length));
  }).join("");
  const timestamp = Date.now().toString(36);
  return randomPart + "_" + timestamp;
}

// Render the answer and schedule the next chat prompt.
var leoBotShowAnswer = function (rawAnswer, providedDelay) {
  var node = processMessageNode(rawAnswer);
  getBotUI()
    .message.add({
      human: false,
      cssClass: "leobot-answer",
      content: node.html,
      type: "html",
    })
    .then(function () {
      if (node.type === "iframe") {
        var iframe = document.getElementById(node.id);
        var iframeDocument =
          iframe.contentDocument || iframe.contentWindow.document;
        iframeDocument.open();
        iframeDocument.write(rawAnswer);
        iframeDocument.close();

        $(iframe)
          .parent()
          .parent()
          .removeClass("botui-message-content")
          .addClass("botui-message-report");
      }

      $("div.botui-message")
        .find("a")
        .each(function () {
          $(this).attr("target", "_blank");
          $(this).attr("rel", "noopener noreferrer");
          var href = $(this).attr("href") || "";
          if (href.indexOf("google.com") < 0) {
            href =
              "https://www.google.com/search?q=" +
              encodeURIComponent($(this).text());
          }
          $(this).attr("href", href);
        });

      let delay;
      if (typeof providedDelay === "number") {
        delay = providedDelay;
      } else if (rawAnswer.length > 200) {
        delay = 3000;
      } else {
        delay = 1500;
      }
      leoBotPromptQuestion(delay);
      recentChatSessionStore.saveCurrent();
    });
};

// Render an error and resume the prompt flow when requested.
var leoBotShowError = function (error, nextAction) {
  getBotUI()
    .message.add({
      human: false,
      cssClass: "leobot-error",
      content: error,
      type: "html",
    })
    .then(function () {
      recentChatSessionStore.saveCurrent();
      return (nextAction || function () {})();
    });
};

// --- Optional profile collection ---
// Validate an email address before starting profile registration.
function isEmailValid(email) {
  const regex =
    /^(([^<>()[\]\\.,;:\s@\"]+(\.[^<>()[\]\\.,;:\s@\"]+)*)|(\".+\"))@((\[[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\])|(([a-zA-Z\-0-9]+\.)+[a-zA-Z]{2,}))$/;
  return regex.test(email);
}

var askTheEmailOfUser = function (name) {
  getBotUI()
    .action.text({
      delay: 0,
      action: {
        icon: "envelope-o",
        cssClass: "leobot-question-input",
        value: "",
        placeholder: "Email của bạn",
      },
    })
    .then(function (res) {
      var email = res.value;
      if (isEmailValid(email)) {
        console.log(name, email);
        var profileData = {
          loginProvider: "leochatbot",
          firstName: name,
          email: email,
        };
        if (window.CDP_TRACKING === true) {
          LeoObserverProxy.updateProfileBySession(profileData);
        }

        setTimeout(function () {
          location.reload(true);
        }, 3000);

        var message =
          "Chào " + name + ", hệ thống đang đăng ký thông tin cho bạn ...";
        leoBotShowAnswer(message, 6000);
      } else {
        leoBotShowError(email + " không là email hợp lệ", function () {
          askTheEmailOfUser(name);
        });
      }
    });
};

var askTheNameOfUser = function () {
  getBotUI()
    .action.text({
      delay: 0,
      action: {
        icon: "user-circle-o",
        cssClass: "leobot-question-input",
        value: "",
        placeholder: "Tên bạn",
      },
    })
    .then(function (res) {
      askTheEmailOfUser(res.value);
    });
};

var askTheContactOfUser = function () {
  var msg = "Chào bạn, vui lòng nhập tên và email để  cần hỗ trỡ";
  getBotUI()
    .message.add({
      human: false,
      cssClass: "leobot-question",
      content: msg,
      type: "html",
    })
    .then(askTheNameOfUser);
};

// --- Chat requests and enrichment status ---
// Coordinate question state, API requests, and enrichment subscriptions.
class ChatbotController {
  constructor(state) {
    this.state = state;
  }

  sendQuestion(context, question, isEnrichmentRefresh) {
    question = typeof question === "string" ? question.trim() : "";
    if (!question) {
      leoBotShowError(
        getLeoUiText(
          "emptyQuestion",
          "Please enter a question or a place number."
        ),
        leoBotPromptQuestion
      );
      return;
    }
    if (question === "exit") return;

    this.state.rememberQuestion(question, isEnrichmentRefresh);

    var processAnswer = function (answer) {
      if (context === "ask") {
        leoBotShowAnswer(answer);
      }
      if (typeof LeoObserver === "object" && CDP_TRACKING === true) {
        var eventData = { question: question, answer: answer.slice(0, 1000) };
        LeoObserver.recordEventAskQuestion(eventData);
      } else {
        console.log("SKIP LeoObserver.recordEventAskQuestion");
      }
    };

    var callServer = function (index) {
      var serverCallback = function (data) {
        getBotUI().message.remove(index);
        var errorCode = data.error_code;
        var answer = data.answer;
        if (errorCode === 0) {
          currentUserProfile.displayName =
            data.name || currentUserProfile.displayName;
          if (data.touchpoint_id) {
            currentUserProfile.touchpointId = data.touchpoint_id;
            lscache.set(
              touchpointCacheKey(currentUserProfile.visitorId),
              data.touchpoint_id
            );
          }
          processAnswer(answer);
          if (Array.isArray(data.similar_places) &&
              data.similar_places.length > 0 &&
              data.similar_places_answer &&
              !data.enrichment_run_id) {
            processAnswer(data.similar_places_answer);
          }
          if (data.enrichment_status_url) {
            watchGeoPlacesEnrichment(data.enrichment_status_url);
          }
        } else if (errorCode === 404) {
          currentUserProfile.displayName = "";
          processAnswer(answer);
        } else {
          leoBotShowError(answer, leoBotPromptQuestion);
        }
      };

      var conversationContext = $(
        "#LEO_ChatBot_Container .botui-message-content"
      )
        .slice(-3)
        .map(function (index, message) {
          return message.textContent;
        })
        .get()
        .join(" ; ");

      var payload = {
        context: conversationContext,
        question: question,
        visitor_id: currentUserProfile.visitorId,
        chat_session_id: recentChatSessionStore.ensureActiveSession(),
        touchpoint_id: currentUserProfile.touchpointId || null,
        latitude: currentUserProfile.latitude,
        longitude: currentUserProfile.longitude,
        touchpoint_name: currentUserProfile.touchpointName || "Web visitor",
        touchpoint_description: currentUserProfile.touchpointDescription || "",
        touchpoint_type: currentUserProfile.touchpointType || "web",
        touchpoint_full_url: currentUserProfile.touchpointFullUrl || "",
        touchpoint_keywords: currentUserProfile.touchpointKeywords || [],
        answer_in_language:
          getLeoUiLanguage() === "en" ? "English" : "Vietnamese",
        answer_in_format: "html",
      };

      callPostApi(BASE_URL_LEOBOT, payload, serverCallback, function () {
        getBotUI().message.remove(index);
        leoBotShowError(
          getLeoUiText(
            "networkError",
            "Unable to send your message. Please try again."
          ),
          leoBotPromptQuestion
        );
      });
    };

    showChatBotLoader().then(callServer);
  }
}

var chatbotController = new ChatbotController(chatbotState);

// Keep the global function used by BotUI prompts and external page scripts.
var sendQuestionToLeoAI = function (context, question, isEnrichmentRefresh) {
  chatbotController.sendQuestion(context, question, isEnrichmentRefresh);
};

var showChatBotLoader = function () {
  return getBotUI().message.add({ loading: true, content: "" });
};


// Own the SSE lifecycle and translate Dagster states into chat messages.
class GeoPlacesEnrichmentWatcher {
  constructor(state, uiProvider, questionSender) {
    this.state = state;
    this.uiProvider = uiProvider;
    this.questionSender = questionSender;

    this.terminalStatuses = ["SUCCESS", "FAILURE", "CANCELED"];

    this.messages = {
      QUEUED: {
        text: [
          "Place search added to queue.",
          "Yêu cầu tìm địa điểm đã được đưa vào hàng đợi.",
        ],
        icon: "bi-hourglass-split",
        color: "info",
      },
      NOT_STARTED: {
        text: [
          "Place search hasn't started.",
          "Tìm kiếm địa điểm chưa bắt đầu.",
        ],
        icon: "bi-hourglass-split",
        color: "info",
      },
      MANAGED: {
        text: [
          "Waiting for a worker.",
          "Đang chờ worker xử lý.",
        ],
        icon: "bi-hourglass-split",
        color: "info",
      },
      STARTING: {
        text: [
          "Starting place search…",
          "Đang khởi tạo tìm kiếm địa điểm…",
        ],
        icon: "bi-arrow-repeat",
        color: "info",
        loading: true,
      },
      STARTED: {
        text: [
          "Searching nearby places…",
          "Đang tìm địa điểm gần bạn…",
        ],
        icon: "bi-geo-alt-fill",
        color: "primary",
        loading: true,
      },
      CANCELING: {
        text: [
          "Canceling place search…",
          "Đang hủy tìm kiếm địa điểm…",
        ],
        icon: "bi-x-circle",
        color: "warning",
      },
      SUCCESS: {
        text: [
          "Places updated. Ask again for results.",
          "Địa điểm đã được cập nhật. Hãy hỏi lại để xem kết quả.",
        ],
        icon: "bi-check-circle-fill",
        color: "success",
      },
      PLACES_READY: {
        text: [
          "Place discovery finished. Checking saved results.",
          "Đã hoàn tất tìm kiếm địa điểm. Đang kiểm tra kết quả đã lưu.",
        ],
        icon: "bi-check-circle-fill",
        color: "success",
      },
      FAILURE: {
        text: [
          "Place search failed. Try again later.",
          "Tìm kiếm địa điểm thất bại. Vui lòng thử lại sau.",
        ],
        icon: "bi-exclamation-triangle-fill",
        color: "danger",
      },
      CANCELED: {
        text: [
          "Place search canceled.",
          "Đã hủy tìm kiếm địa điểm.",
        ],
        icon: "bi-x-circle",
        color: "warning",
      },
      STATUS_UNAVAILABLE: {
        text: [
          "Search status unavailable. Try again later.",
          "Không thể kiểm tra trạng thái tìm kiếm. Vui lòng thử lại sau.",
        ],
        icon: "bi-exclamation-circle-fill",
        color: "warning",
      },
    };

    this.refreshSuccessMessages = [
      "Places updated; checking your latest question…",
      "Địa điểm đã cập nhật; đang xử lý câu hỏi mới nhất…",
    ];
  }

  // Add a localized chat message for one Dagster status.
  showStatus(status, willRefreshResults) {
    let statusMessage = this.messages[status];

    if (!statusMessage) {
      console.warn("Unknown geo-place enrichment status:", status);
      statusMessage = this.messages.STATUS_UNAVAILABLE;
    }

    const language = getLeoUiLanguage();
    const languageIndex = language === "en" ? 0 : 1;

    const localizedMessage =
      (status === "SUCCESS" || status === "PLACES_READY") && willRefreshResults
        ? this.refreshSuccessMessages[languageIndex]
        : statusMessage.text[languageIndex];

    // Use Bootstrap's animated spinner for active processing states.
    const statusIcon = statusMessage.loading
      ? '<span class="spinner-border spinner-border-sm flex-shrink-0" ' +
        'aria-hidden="true"></span>'
      : '<i class="bi ' +
        statusMessage.icon +
        ' fs-5 flex-shrink-0" aria-hidden="true"></i>';

    this.uiProvider().message.add({
      human: false,
      cssClass: "leobot-answer geo-enrichment-status",
      content:
        '<div class="alert alert-' +
        statusMessage.color +
        ' d-flex align-items-center gap-2 py-2 px-3 mb-0" role="status">' +
        statusIcon +
        "<span>" +
        localizedMessage +
        "</span>" +
        "</div>",
      type: "html",
    });
  }

  // Subscribe to status updates for one enrichment run.
  watch(statusUrl) {
    if (!statusUrl) return;
    if (typeof EventSource !== "function") {
      this.showStatus("STATUS_UNAVAILABLE");
      return;
    }

    var eventSource = new EventSource(
      new URL(statusUrl, BASE_URL_LEOBOT).toString()
    );
    eventSource.onmessage = (event) => this.handleMessage(eventSource, event);
    eventSource.addEventListener("status_error", () => {
      eventSource.close();
      this.showStatus("STATUS_UNAVAILABLE");
    });
  }

  // Handle a status event and refresh the latest question once on success.
  handleMessage(eventSource, event) {
    var update;
    try {
      update = JSON.parse(event.data);
    } catch (error) {
      console.error("Invalid geo-place enrichment status event", error);
      eventSource.close();
      this.showStatus("STATUS_UNAVAILABLE");
      return;
    }

    if (!update || typeof update.status !== "string") {
      eventSource.close();
      this.showStatus("STATUS_UNAVAILABLE");
      return;
    }

    var placesReady =
      update.status === "SUCCESS" || update.status === "PLACES_READY";
    var refreshQuestion =
      placesReady ? this.state.getQuestionToRefresh() : null;
    this.showStatus(update.status, Boolean(refreshQuestion));
    if (placesReady || this.terminalStatuses.indexOf(update.status) >= 0) {
      eventSource.close();
    }
    if (refreshQuestion) {
      this.state.markQuestionRefreshed();
      this.questionSender("ask", refreshQuestion, true);
    }
  }
}

// Share the state and UI adapters with the enrichment monitor.
var enrichmentWatcher = new GeoPlacesEnrichmentWatcher(
  chatbotState,
  function () {
    return getBotUI();
  },
  function (context, question, isRefresh) {
    sendQuestionToLeoAI(context, question, isRefresh);
  }
);

// Preserve the existing global helpers used by pages and tests.
function showGeoEnrichmentStatus(status, willRefreshResults) {
  enrichmentWatcher.showStatus(status, willRefreshResults);
}

function watchGeoPlacesEnrichment(statusUrl) {
  enrichmentWatcher.watch(statusUrl);
}

// Send a JSON request and dispatch its success or failure callback.
var callPostApi = function (urlStr, data, okCallback, errorCallback) {
  $.ajax({
    url: urlStr,
    crossDomain: true,
    data: JSON.stringify(data),
    contentType: "application/json",
    type: "POST",
    error: function (jqXHR, exception) {
      console.error("WE GET AN ERROR AT URL:" + urlStr);
      console.error(exception);
      if (typeof errorCallback === "function") {
        errorCallback();
      }
    },
  }).done(function (json) {
    okCallback(json);
    console.log("callPostApi", urlStr, data, json);
  });
};

// Generate an RFC 4122 version 4 visitor identifier.
function generateUUID() {
  return ([1e7]+-1e3+-4e3+-8e3+-1e11).replace(/[018]/g, c =>
    (c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> c / 4).toString(16)
  );
}

// Reuse a visitor ID from local storage, creating one when needed.
async function getVisitorId(ttlDays = 365) {
  let id = lscache.get("visitor_id");

  if (!id) {
    id = generateUUID();

    // Store with TTL (days)
    lscache.set("visitor_id", id);

    // Keep a cookie fallback for hosts without local-storage persistence.
    document.cookie = `visitor_id=${id}; path=/; max-age=${ttlDays * 24 * 60 * 60}`;
  }

  return id;
}


// Reveal the chatbot, create its visitor session, and initialize its UI.
var startLeoChatBot = function (visitorId) {
  if (window.leoBotStarted === true) return;
  window.leoBotStarted = true;
  lscache.setBucket("leobot");

  var setupChatBot = function (id) {
    currentUserProfile.visitorId = id;
    $("#LEO_ChatBot_Container_Loader")
      .stop(true, true)
      .removeClass("d-flex")
      .addClass("d-none")
      .hide();
    $("#LEO_ChatBot_Container")
      .stop(true, true)
      .show()
      .css("opacity", "1");
    initLeoChatBot("leobot_website", id);
  };

  if (visitorId === undefined) {
    getVisitorId().then(function (id) {
      console.log("startLeoChatBot with Visitor ID:", id);
      setupChatBot(id);
    });
    return;
  }

  console.log("startLeoChatBot with Visitor ID:", visitorId);
  setupChatBot(visitorId);
};
