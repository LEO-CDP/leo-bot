(function ($, window, document) {
  "use strict";

  window.LEO_UI_TEXTS = {
    vi: {
      help: "Trợ giúp",
      mainMenu: "Menu chính",
      navigationSummary: "Trò chuyện và khám phá",
      openNavigation: "Mở menu chính",
      pinNavigation: "Ghim menu",
      unpinNavigation: "Bỏ ghim menu",
      closeNavigation: "Đóng menu",
      navNewChat: "Bắt đầu trò chuyện mới",
      navExplore: "Khám phá địa điểm gần bạn",
      navScanTouchpoint: "Quét mã QR điểm chạm",
      newChat: "Cuộc trò chuyện mới",
      exploreWithContext: "Khám phá theo ngữ cảnh",
      heroTitle: "Khám phá địa điểm và kiến thức cùng LEO",
      heroDescription: "Hỏi về các địa điểm gần bạn, nhận gợi ý địa phương hoặc tiếp tục trò chuyện về địa điểm bạn đã chọn.",
      heroDescriptionMobile: "Khám phá địa điểm gần bạn cùng LEO.",
      locationHelps: "Vị trí giúp LEO hữu ích hơn",
      locationPrivacy: "Trình duyệt sẽ hỏi quyền truy cập. Chúng tôi chỉ dùng vị trí để tìm địa điểm gần bạn, không dùng để theo dõi.",
      chatWithLeo: "Trò chuyện với LEO",
      online: "Đang trực tuyến",
      chatHint: "Thử “quán cà phê gần tôi” hoặc chọn một gợi ý.",
      locationOff: "Đã tắt vị trí",
      preparingAssistant: "Đang chuẩn bị trợ lý địa phương…",
      currentLocation: "Vị trí hiện tại",
      checkingLocation: "Đang kiểm tra khả năng truy cập vị trí…",
      coordinates: "Tọa độ",
      notAvailable: "Chưa có dữ liệu",
      accuracy: "Độ chính xác",
      available: "Có dữ liệu",
      language: "Ngôn ngữ",
      useMyLocation: "Dùng vị trí của tôi",
      refreshLocation: "Làm mới vị trí",
      gettingLocation: "Đang lấy vị trí…",
      permissionHint: "Bạn có thể thay đổi quyền này trong cài đặt trình duyệt.",
      startExploring: "Bắt đầu khám phá",
      whatLookingFor: "Bạn đang tìm gì?",
      loadingRecommendations: "Đang tải gợi ý gần bạn…",
      locationSuggestionsUnavailable: "Cho phép vị trí để tải gợi ý gần bạn.",
      nearbyHint: "LEO sẽ dùng vị trí của bạn khi tìm kiếm địa điểm gần đó.",
      madeBy: "Phát triển bởi",
      privateByDesign: "· Riêng tư theo thiết kế",
      locationOptional: "Dịch vụ vị trí là tùy chọn.",
      helpTitle: "Sử dụng LEO hiệu quả hơn",
      helpDescription: "Hãy hỏi tự nhiên. Để khám phá địa điểm, hãy thêm “gần tôi” và cho phép truy cập vị trí khi được hỏi.",
      helpExampleOne: "“Tìm nhà thờ gần nhất”",
      helpExampleTwo: "“Gần đây có gì thú vị?”",
      helpExampleThree: "Chọn số của một địa điểm để đặt làm chủ đề cho câu hỏi tiếp theo.",
      locationRequesting: "Đang chờ quyền truy cập từ trình duyệt…",
      locationReady: "Đã sẵn sàng sử dụng vị trí. Câu trả lời gần bạn sẽ phù hợp hơn.",
      locationDenied: "Bạn chưa cấp quyền vị trí. Bạn vẫn có thể trò chuyện hoặc thử lại.",
      locationUnavailable: "Trình duyệt này không cung cấp được vị trí.",
      locationError: "Không thể chuẩn bị vị trí. Vui lòng thử lại.",
      locationPendingShort: "Đang kiểm tra vị trí",
      locationRequestingShort: "Đang chờ quyền vị trí",
      locationReadyShort: "Đã bật vị trí",
      locationDeniedShort: "Vị trí đã từ chối",
      locationUnavailableShort: "Vị trí không khả dụng",
      locationErrorShort: "Không thể lấy vị trí",
      locationReadyBadge: "Đã bật vị trí",
      chatPlaceholder: "Bạn muốn tìm gì?",
      emptyQuestion: "Vui lòng nhập câu hỏi hoặc số của địa điểm.",
      networkError: "Không thể gửi tin nhắn. Vui lòng thử lại.",
      assistantLoadError: "Không thể tải LEO. Vui lòng tải lại trang và thử lại.",
      googleSignIn: "Đăng nhập với Google",
      googleSignOut: "Đăng xuất",
      scanTouchpoint: "Quét điểm chạm",
      scanTouchpointTitle: "Bắt đầu từ mã QR",
      scanTouchpointDescription: "Quét mã QR của điểm chạm để LEO dùng đúng ngữ cảnh và nội dung liên quan khi trò chuyện.",
      scanTouchpointHint: "Cho phép camera để quét mã QR.",
      scanTouchpointButton: "Quét mã QR",
      stopScanning: "Dừng quét",
      touchpointReady: "Đã chọn điểm chạm",
      startTouchpointChat: "Bắt đầu trò chuyện",
      qrScannerUnavailable: "Không thể tải trình quét QR trên trình duyệt này.",
      qrScannerStarting: "Đang mở camera…",
      qrScannerScanning: "Đưa mã QR vào khung hình.",
      qrScannerInvalid: "Mã QR không chứa điểm chạm hợp lệ.",
      qrScannerError: "Không thể mở camera. Vui lòng kiểm tra quyền truy cập và thử lại.",
      qrScannerFetching: "Đang tải nội dung từ liên kết QR…",
      qrScannerFetchError: "Không thể tải nội dung liên kết QR. Vui lòng thử lại.",
      qrScannerSelected: "Đã chọn điểm chạm. Bạn có thể bắt đầu trò chuyện.",
      qrScannerNoVisitor: "Chưa tạo được phiên khách truy cập. Vui lòng thử lại.",
      resetTouchpoint: "Đặt lại điểm chạm",
      touchpointReset: "Đã đặt lại điểm chạm.",
      recentChats: "Trò chuyện gần đây",
      noRecentChats: "Các cuộc trò chuyện gần đây sẽ xuất hiện tại đây.",
      untitledChat: "Cuộc trò chuyện mới",
      chatJustNow: "Vừa xong",
      chatsAndTasks: "Trò chuyện và nhiệm vụ",
      pinnedChats: "Đã ghim",
      pinChat: "Ghim cuộc trò chuyện",
      unpinChat: "Bỏ ghim",
      renameChat: "Đổi tên",
      moveToGroup: "Chuyển vào nhóm",
      removeFromGroup: "Xóa khỏi nhóm",
      deleteChat: "Xóa cuộc trò chuyện",
      chatActions: "Tùy chọn cuộc trò chuyện",
      chatTitle: "Tên cuộc trò chuyện",
      groupName: "Tên nhóm",
      renameChatDescription: "Đặt tên ngắn, dễ nhận biết cho cuộc trò chuyện.",
      groupChatDescription: "Nhóm các cuộc trò chuyện liên quan lại với nhau.",
      deleteChatDescription: "Cuộc trò chuyện này sẽ bị ẩn khỏi lịch sử. Bạn không thể hoàn tác từ menu này.",
      cancel: "Hủy",
      save: "Lưu",
      delete: "Xóa",
      chatUpdateError: "Không thể cập nhật cuộc trò chuyện. Vui lòng thử lại."
    },
    en: {
      help: "Help",
      mainMenu: "Main menu",
      navigationSummary: "Chats and discovery",
      openNavigation: "Open main menu",
      pinNavigation: "Pin menu",
      unpinNavigation: "Unpin menu",
      closeNavigation: "Close menu",
      navNewChat: "Start a new chat",
      navExplore: "Explore nearby places",
      navScanTouchpoint: "Scan a QR touchpoint",
      newChat: "New chat",
      exploreWithContext: "Explore with context",
      heroTitle: "Explore Places and Knowledge with LEO",
      heroDescription: "Ask about nearby places, get local ideas, or continue a conversation about a place you selected.",
      heroDescriptionMobile: "Discover nearby places with a little help from LEO.",
      locationHelps: "Location helps LEO be useful",
      locationPrivacy: "Your browser asks for permission. We use your location to find nearby places, not to track you.",
      chatWithLeo: "Chat with LEO",
      online: "Online",
      chatHint: "Try “coffee near me” or choose a suggestion.",
      locationOff: "Location off",
      preparingAssistant: "Preparing your local assistant…",
      currentLocation: "Current location",
      checkingLocation: "Checking whether location is available…",
      coordinates: "Coordinates",
      notAvailable: "Not available",
      accuracy: "Accuracy",
      available: "Available",
      language: "Language",
      useMyLocation: "Use my location",
      refreshLocation: "Refresh location",
      gettingLocation: "Getting location…",
      permissionHint: "You can change this permission in your browser settings.",
      startExploring: "Start exploring",
      whatLookingFor: "What are you looking for?",
      loadingRecommendations: "Loading nearby suggestions…",
      locationSuggestionsUnavailable: "Allow location access to load nearby suggestions.",
      nearbyHint: "LEO will use your location when a nearby search needs it.",
      madeBy: "Made by",
      privateByDesign: "· Private by design",
      locationOptional: "Location services are optional.",
      helpTitle: "Get more from LEO",
      helpDescription: "Ask naturally. For local discovery, include “near me” and allow location access when prompted.",
      helpExampleOne: "“Find the nearest church”",
      helpExampleTwo: "“What can I do around here?”",
      helpExampleThree: "Choose a place number to make it the focus of your next questions.",
      locationRequesting: "Waiting for browser permission…",
      locationReady: "Location ready. Nearby answers will be more relevant.",
      locationDenied: "Location access was not granted. You can still chat, or try again.",
      locationUnavailable: "Location is unavailable in this browser.",
      locationError: "We could not prepare location. Please try again.",
      locationPendingShort: "Checking location",
      locationRequestingShort: "Waiting for location",
      locationReadyShort: "Location ready",
      locationDeniedShort: "Location denied",
      locationUnavailableShort: "Location unavailable",
      locationErrorShort: "Location error",
      locationReadyBadge: "Location ready",
      chatPlaceholder: "What would you like to find?",
      emptyQuestion: "Please enter a question or a place number.",
      networkError: "Unable to send your message. Please try again.",
      assistantLoadError: "LEO could not load. Please refresh the page and try again.",
      googleSignIn: "Sign in with Google",
      googleSignOut: "Sign out",
      scanTouchpoint: "Scan a touchpoint",
      scanTouchpointTitle: "Start from a QR code",
      scanTouchpointDescription: "Scan a touchpoint QR code so LEO can use the right context and related knowledge while chatting.",
      scanTouchpointHint: "Allow camera access to scan a QR code.",
      scanTouchpointButton: "Scan QR code",
      stopScanning: "Stop scanning",
      touchpointReady: "Touchpoint selected",
      startTouchpointChat: "Start chatting",
      qrScannerUnavailable: "The QR scanner is not available in this browser.",
      qrScannerStarting: "Opening camera…",
      qrScannerScanning: "Place the QR code inside the frame.",
      qrScannerInvalid: "This QR code does not contain a valid touchpoint.",
      qrScannerError: "Unable to open the camera. Check permission and try again.",
      qrScannerFetching: "Loading content from the QR link…",
      qrScannerFetchError: "Unable to load the QR link content. Please try again.",
      qrScannerSelected: "Touchpoint selected. You can start chatting.",
      qrScannerNoVisitor: "A visitor session is not ready yet. Please try again.",
      resetTouchpoint: "Reset touchpoint",
      touchpointReset: "Touchpoint has been reset.",
      recentChats: "Recent chats",
      noRecentChats: "Your recent chats will appear here.",
      untitledChat: "New chat",
      chatJustNow: "Just now",
      chatsAndTasks: "Chats and tasks",
      pinnedChats: "Pinned",
      pinChat: "Pin chat",
      unpinChat: "Unpin chat",
      renameChat: "Rename",
      moveToGroup: "Move to group",
      removeFromGroup: "Remove from group",
      deleteChat: "Delete chat",
      chatActions: "Chat options",
      chatTitle: "Chat title",
      groupName: "Group name",
      renameChatDescription: "Use a short title that is easy to recognize.",
      groupChatDescription: "Keep related conversations together in one group.",
      deleteChatDescription: "This chat will be removed from your recent history. It cannot be restored from this menu.",
      cancel: "Cancel",
      save: "Save",
      delete: "Delete",
      chatUpdateError: "Unable to update this chat. Please try again."
    }
  };

  window.leoUiText = function (key) {
    var language = window.LEO_UI_LANGUAGE === "en" ? "en" : "vi";
    return (window.LEO_UI_TEXTS[language] && window.LEO_UI_TEXTS[language][key])
      || window.LEO_UI_TEXTS.vi[key]
      || key;
  };

  var latestLocationDetail = { state: "pending" };
  var recommendedActions = null;
  var qrScanner = null;
  var qrScannerRunning = false;
  var qrTouchpointLoading = false;
  var pendingQrTouchpoint = null;
  var pendingChatAction = null;

  function setQrStatus(key, className) {
    var $status = $("#leobot_qr_status");
    if (!$status.length) return;
    $status.attr("class", "small mb-3 " + (className || "text-secondary"))
      .empty()
      .append($("<i>", {
        class: "fa " + (className === "text-danger" ? "fa-exclamation-circle" : "fa-info-circle") + " me-1",
        "aria-hidden": "true"
      }))
      .append($("<span>").text(window.leoUiText(key)));
  }

  function normalizeQrTouchpoint(rawValue) {
    var raw = typeof rawValue === "string" ? rawValue.trim() : "";
    if (!raw) return null;

    var parsed = null;
    try {
      parsed = JSON.parse(raw);
    } catch (error) {
      parsed = null;
    }

    var source = parsed && typeof parsed === "object" ? parsed : {};
    var nestedTouchpoint =
      source.touchpoint && typeof source.touchpoint === "object"
        ? source.touchpoint
        : {};
    var nestedData =
      source.data && typeof source.data === "object" ? source.data : {};
    var sourceUrl =
      source.full_url ||
      source.url ||
      source.uri ||
      source.href ||
      nestedData.full_url ||
      nestedData.url ||
      nestedData.uri;
    if (!sourceUrl && /^https?:\/\//i.test(raw)) {
      sourceUrl = raw;
    }
    var normalizedUrl = null;
    if (typeof sourceUrl === "string" && sourceUrl.trim()) {
      try {
        var parsedUrl = new URL(sourceUrl.trim(), window.location.origin);
        if (parsedUrl.protocol === "http:" || parsedUrl.protocol === "https:") {
          normalizedUrl = parsedUrl.toString();
        }
      } catch (error) {
        normalizedUrl = null;
      }
    }
    var touchpointId =
      source.touchpoint_id ||
      source.touchpointId ||
      (typeof source.touchpoint === "string" ? source.touchpoint : null) ||
      source.id ||
      source.code ||
      nestedTouchpoint.touchpoint_id ||
      nestedTouchpoint.touchpointId ||
      nestedTouchpoint.id ||
      nestedData.touchpoint_id ||
      nestedData.touchpointId ||
      null;
    if (!touchpointId && typeof parsed === "string") {
      touchpointId = parsed;
    }
    if (!touchpointId) {
      try {
        var url = new URL(raw, window.location.origin);
        var hashParams = new URLSearchParams(url.hash.replace(/^#\/?/, ""));
        touchpointId =
          url.searchParams.get("touchpoint_id") ||
          url.searchParams.get("touchpointId") ||
          url.searchParams.get("touchpoint") ||
          url.searchParams.get("tp") ||
          url.searchParams.get("id") ||
          hashParams.get("touchpoint_id") ||
          hashParams.get("touchpointId") ||
          hashParams.get("touchpoint") ||
          hashParams.get("tp") ||
          hashParams.get("id");

        if (!touchpointId) {
          var pathParts = url.pathname.split("/").filter(function (part) {
            return part.trim();
          });
          var touchpointPathIndex = pathParts.findIndex(function (part) {
            return /^(?:touchpoint|touchpoints|tp|web_qr)$/i.test(part);
          });
          if (touchpointPathIndex >= 0) {
            touchpointId = pathParts[touchpointPathIndex + 1] || null;
          }
        }
      } catch (error) {
        touchpointId = null;
      }
    }
    if (!touchpointId) {
      var prefixedId = raw.match(
        /^(?:touchpoint|touchpoints|tp|web_qr)[:/]+(.+)$/i
      );
      touchpointId = prefixedId ? prefixedId[1] : null;
    }
    if (!touchpointId && /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.test(raw)) {
      touchpointId = raw;
    }
    if (typeof touchpointId !== "string" && touchpointId !== null) return null;
    if (touchpointId) {
      try {
        touchpointId = decodeURIComponent(touchpointId.trim());
      } catch (error) {
        return null;
      }
      touchpointId = touchpointId.trim();
      if (!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.test(touchpointId)) return null;
    }
    if (!touchpointId && !normalizedUrl) return null;

    var latitude = Number(source.latitude);
    var longitude = Number(source.longitude);
    return {
      touchpointId: touchpointId,
      fullUrl: normalizedUrl,
      url: normalizedUrl,
      name: typeof source.name === "string" ? source.name.trim() : "",
      description: typeof source.description === "string" ? source.description.trim() : "",
      type: typeof source.type === "string" ? source.type.trim() : "web_qr",
      keywords: Array.isArray(source.keywords)
        ? source.keywords.filter(function (keyword) {
            return typeof keyword === "string" && keyword.trim();
          }).map(function (keyword) {
            return keyword.trim();
          })
        : [],
      latitude: Number.isFinite(latitude) && latitude >= -90 && latitude <= 90
        ? latitude
        : null,
      longitude: Number.isFinite(longitude) && longitude >= -180 && longitude <= 180
        ? longitude
        : null
    };
  }

  function stopQrScanner() {
    if (!qrScanner || !qrScannerRunning) return Promise.resolve();
    qrScannerRunning = false;
    return qrScanner.stop().then(function () {
      return qrScanner.clear();
    }).catch(function (error) {
      console.warn("Unable to stop QR scanner cleanly.", error);
    }).then(function () {
      $("#leobot_qr_reader").addClass("d-none").empty();
      $("#leobot_qr_start_button").removeClass("d-none");
      $("#leobot_qr_stop_button").addClass("d-none");
    });
  }

  function persistQrTouchpoint(touchpoint) {
    var visitorId = window.currentUserProfile && window.currentUserProfile.visitorId;
    if (!visitorId) {
      setQrStatus("qrScannerNoVisitor", "text-danger");
      return;
    }
    lscache.set(touchpointCacheKey(visitorId), touchpoint.touchpointId);
    $.getJSON(BASE_URL_GET_VISITOR_INFO, {
      visitor_id: visitorId,
      touchpoint_id: touchpoint.touchpointId,
      touchpoint_name: touchpoint.name || "QR touchpoint",
      touchpoint_description: touchpoint.description || "",
      touchpoint_type: touchpoint.type || "web_qr",
      touchpoint_full_url:
        touchpoint.fullUrl || touchpoint.full_url || touchpoint.url || "",
      _: Date.now()
    }).fail(function () {
      console.warn("Unable to persist scanned touchpoint.");
      setQrStatus("qrScannerError", "text-danger");
    });
  }

  function activateQrTouchpoint(touchpoint) {
    pendingQrTouchpoint = touchpoint;
    pendingQrTouchpoint.isLoaded = true;
    currentUserProfile.touchpointId = touchpoint.touchpointId;
    currentUserProfile.touchpointLocked = true;
    currentUserProfile.touchpointName = touchpoint.name || "QR touchpoint";
    currentUserProfile.touchpointDescription = touchpoint.description;
    currentUserProfile.touchpointType = touchpoint.type;
    currentUserProfile.touchpointFullUrl =
      touchpoint.fullUrl || touchpoint.full_url || touchpoint.url || "";
    currentUserProfile.touchpointKeywords = touchpoint.keywords;
    var touchpointLatitude = touchpoint.latitude !== null &&
      typeof touchpoint.latitude !== "undefined"
      ? Number(touchpoint.latitude)
      : NaN;
    var touchpointLongitude = touchpoint.longitude !== null &&
      typeof touchpoint.longitude !== "undefined"
      ? Number(touchpoint.longitude)
      : NaN;
    if (Number.isFinite(touchpointLatitude) &&
        Number.isFinite(touchpointLongitude)) {
      currentUserProfile.latitude = touchpointLatitude;
      currentUserProfile.longitude = touchpointLongitude;
    }
    if (touchpoint.fullUrl || touchpoint.full_url || touchpoint.url) {
      lscache.set(touchpointCacheKey(currentUserProfile.visitorId), touchpoint.touchpointId);
    } else {
      persistQrTouchpoint(touchpoint);
    }

    var label = touchpoint.name
      ? touchpoint.name
      : touchpoint.touchpointId;
    $("#leobot_qr_result_name").text(label);
    $("#leobot_qr_result_url").text(
      touchpoint.fullUrl || touchpoint.full_url || touchpoint.url || ""
    );
    $("#leobot_qr_result").removeClass("d-none");
    setQrStatus("qrScannerSelected", "text-success");
  }

  function queueQrTouchpoint(touchpoint) {
    pendingQrTouchpoint = touchpoint;
    var label = touchpoint.name
      || touchpoint.fullUrl
      || touchpoint.url
      || touchpoint.touchpointId;
    $("#leobot_qr_result_name").text(label);
    $("#leobot_qr_result_url").text(
      touchpoint.fullUrl || touchpoint.full_url || touchpoint.url || ""
    );
    $("#leobot_qr_result").removeClass("d-none");
    setQrStatus("qrScannerSelected", "text-success");
    stopQrScanner();
  }

  function applyQrTouchpoint(touchpoint, onReady) {
    var visitorId = window.currentUserProfile && window.currentUserProfile.visitorId;
    if (!visitorId) {
      setQrStatus("qrScannerNoVisitor", "text-danger");
      return false;
    }
    stopQrScanner();
    if (!touchpoint.fullUrl && !touchpoint.full_url && !touchpoint.url) {
      if (!touchpoint.touchpointId) {
        setQrStatus("qrScannerInvalid", "text-danger");
        return false;
      }
      activateQrTouchpoint(touchpoint);
      if (typeof onReady === "function") onReady(touchpoint);
      return true;
    }

    qrTouchpointLoading = true;
    $("#leobot_qr_chat_button").prop("disabled", true);
    setQrStatus("qrScannerFetching");
    $.ajax({
      url: BASE_URL_QR_TOUCHPOINT,
      type: "POST",
      contentType: "application/json",
      data: JSON.stringify({
        visitor_id: visitorId,
        full_url: touchpoint.fullUrl || touchpoint.full_url || touchpoint.url,
        touchpoint_id: touchpoint.touchpointId || null
      })
    }).done(function (data) {
      if (!data || typeof data.touchpoint_id !== "string") {
        qrTouchpointLoading = false;
        $("#leobot_qr_chat_button").prop("disabled", false);
        setQrStatus("qrScannerFetchError", "text-danger");
        return;
      }
      touchpoint.touchpointId = data.touchpoint_id;
      touchpoint.name = data.name || touchpoint.name;
      touchpoint.description = data.description || touchpoint.description;
      touchpoint.type = data.type || "web_qr";
      touchpoint.fullUrl =
        data.full_url || data.url || touchpoint.fullUrl || touchpoint.url;
      touchpoint.keywords = Array.isArray(data.keywords)
        ? data.keywords
        : touchpoint.keywords;
      activateQrTouchpoint(touchpoint);
      qrTouchpointLoading = false;
      $("#leobot_qr_chat_button").prop("disabled", false);
      if (typeof onReady === "function") onReady(touchpoint);
    }).fail(function (jqXHR) {
      console.warn("Unable to crawl QR URL.", jqXHR.status, jqXHR.responseText);
      qrTouchpointLoading = false;
      $("#leobot_qr_chat_button").prop("disabled", false);
      setQrStatus("qrScannerFetchError", "text-danger");
    });
    return true;
  }

  function startQrScanner() {
    if (qrScannerRunning) return;
    if (typeof window.Html5Qrcode !== "function") {
      setQrStatus("qrScannerUnavailable", "text-danger");
      return;
    }

    $("#leobot_qr_reader").removeClass("d-none");
    $("#leobot_qr_start_button").addClass("d-none");
    $("#leobot_qr_stop_button").removeClass("d-none");
    $("#leobot_qr_result").addClass("d-none");
    pendingQrTouchpoint = null;
    setQrStatus("qrScannerStarting");
    qrScanner = new window.Html5Qrcode("leobot_qr_reader");
    qrScannerRunning = true;
    qrScanner.start(
      { facingMode: "environment" },
      { fps: 10, qrbox: { width: 220, height: 220 } },
      function (decodedText) {
        if (!qrScannerRunning || qrTouchpointLoading) return;
        var touchpoint = normalizeQrTouchpoint(decodedText);
        if (!touchpoint) {
          setQrStatus("qrScannerInvalid", "text-danger");
          return;
        }
        queueQrTouchpoint(touchpoint);
      },
      function () {}
    ).then(function () {
      setQrStatus("qrScannerScanning");
    }).catch(function (error) {
      console.warn("Unable to start QR scanner.", error);
      qrScannerRunning = false;
      $("#leobot_qr_reader").addClass("d-none").empty();
      $("#leobot_qr_start_button").removeClass("d-none");
      $("#leobot_qr_stop_button").addClass("d-none");
      setQrStatus("qrScannerError", "text-danger");
    });
  }

  function renderRecommendedActions(actions) {
    recommendedActions = Array.isArray(actions) ? actions : null;
    var $container = $("#leobot_quick_actions").empty();
    if (recommendedActions === null || recommendedActions.length === 0) {
      var messageKey = recommendedActions === null
        ? "loadingRecommendations"
        : "locationSuggestionsUnavailable";
      $("<p>", { class: "small text-secondary mb-0" })
        .text(window.leoUiText(messageKey))
        .appendTo($container);
      return;
    }

    recommendedActions.forEach(function (action) {
      if (!action || !action.label || !action.question) return;
      var label = action.label[window.LEO_UI_LANGUAGE];
      var question = action.question[window.LEO_UI_LANGUAGE];
      if (typeof label !== "string" || typeof question !== "string") return;

      var icon = typeof action.icon === "string" &&
        /^fa-[a-z0-9-]+$/.test(action.icon)
        ? action.icon
        : "fa-compass";
      var $button = $("<button>", {
        type: "button",
        class: "btn btn-light text-start rounded-3 leobot-quick-action"
      }).attr("data-question", question);
      $("<i>", {
        class: "fa " + icon + " text-primary me-2",
        "aria-hidden": "true"
      }).appendTo($button);
      $("<span>").text(label).appendTo($button);
      $button.appendTo($container);
    });

    if (!$container.find(".leobot-quick-action").length) {
      $("<p>", { class: "small text-secondary mb-0" })
        .text(window.leoUiText("locationSuggestionsUnavailable"))
        .appendTo($container);
    }
  }

  function applyLanguage(language) {
    window.LEO_UI_LANGUAGE = language === "en" ? "en" : "vi";
    try {
      window.localStorage.setItem("leobot_ui_language", window.LEO_UI_LANGUAGE);
    } catch (error) {
      console.warn("Unable to save LEO language preference.", error);
    }

    $("html").attr("lang", window.LEO_UI_LANGUAGE);
    $("#leobot_language").val(window.LEO_UI_LANGUAGE);
    $("#leobot_language").attr("aria-label", window.leoUiText("language"));
    $(".leobot-mobile-brand-toggle")
      .attr("aria-label", window.leoUiText("openNavigation"));
    $("#leobot_navigation_close")
      .attr("aria-label", window.leoUiText("closeNavigation"));
    $("#leobot_navigation_pin")
      .attr(
        "aria-label",
        window.leoUiText(
          $("body").hasClass("leobot-navigation-pinned")
            ? "unpinNavigation"
            : "pinNavigation"
        )
      )
      .attr(
        "title",
        window.leoUiText(
          $("body").hasClass("leobot-navigation-pinned")
            ? "unpinNavigation"
            : "pinNavigation"
        )
      );
    $("#leobot_help_button")
      .attr("aria-label", window.leoUiText("help"))
      .attr("title", window.leoUiText("help"));
    $(".leobot-google-signin-button")
      .attr("aria-label", window.leoUiText("googleSignIn"))
      .attr("title", window.leoUiText("googleSignIn"));
    $("#leobot_google_signout_button")
      .attr("aria-label", window.leoUiText("googleSignOut"))
      .attr("title", window.leoUiText("googleSignOut"));
    $("[data-i18n]").each(function () {
      if (!$(this).closest("#leobot_location_status").length) {
        $(this).text(window.leoUiText($(this).data("i18n")));
      }
    });
    renderRecommendedActions(recommendedActions);
    $("#LEO_ChatBot_Container .botui-actions-text-input")
      .attr("placeholder", window.leoUiText("chatPlaceholder"))
      .attr("aria-label", window.leoUiText("chatPlaceholder"));
    var submitLabel = window.LEO_UI_LANGUAGE === "en" ? "Send" : "Gửi";
    $("#LEO_ChatBot_Container .botui-actions-buttons-button")
      .attr("aria-label", submitLabel)
      .find("span")
      .text(submitLabel);

    var $greeting = $("#LEO_ChatBot_Container .leobot-answer .botui-message-content").first();
    if ($greeting.length && typeof getGreetingMessage === "function") {
      var profile = window.currentUserProfile;
      var touchpoint = profile && profile.touchpointLocked
        ? { name: profile.touchpointName }
        : null;
      $greeting.text(getGreetingMessage(
        profile ? profile.displayName : "",
        window.LEO_UI_LANGUAGE,
        touchpoint
      ));
    }
    updateLocationPanel(latestLocationDetail);
  }

  function updateLocationPanel(detail) {
    latestLocationDetail = detail || { state: "pending" };
    var $status = $("#leobot_location_status");
    var $button = $("#leobot_location_button");
    var $chatButton = $("#leobot_chat_location_button");
    var $icon = $("#leobot_location_icon");
    var $coordinates = $("#leobot_location_coordinates");
    var $accuracy = $("#leobot_location_accuracy");
    var $headerState = $("#leobot_header_location_state");
    if (!$status.length || !$button.length || !$icon.length) return;

    var state = latestLocationDetail.state || "pending";
    var messages = {
      pending: ["bi-arrow-repeat leobot-spin", "locationPendingShort"],
      requesting: ["bi-crosshair", "locationRequestingShort"],
      ready: ["bi-check-circle", "locationReadyShort"],
      denied: ["bi-info-circle", "locationDeniedShort"],
      unavailable: ["bi-exclamation-triangle", "locationUnavailableShort"],
      error: ["bi-exclamation-circle", "locationErrorShort"]
    };
    var statusState = Object.prototype.hasOwnProperty.call(messages, state)
      ? state
      : "error";
    var message = messages[statusState];
    var statusClass =
      state === "ready"
        ? "ready"
        : ["denied", "unavailable", "error"].indexOf(state) !== -1
          ? "warning"
          : "pending";
    var directStatusKey =
      state === "ready"
        ? "locationReadyShort"
        : state === "denied"
          ? "locationDeniedShort"
          : state === "unavailable"
            ? "locationUnavailableShort"
            : state === "error"
              ? "locationErrorShort"
              : state === "requesting"
                ? "locationRequestingShort"
                : "locationPendingShort";
    $status.attr("class", "leobot-chat-location-status is-" + statusClass)
      .attr("data-location-status-key", directStatusKey);
    var $online = $status.find(".leobot-status-online");
    if (!$online.length) {
      $online = $("<span>", { class: "leobot-status-online" })
        .append($("<span>", {
          class: "leobot-live-dot",
          "aria-hidden": "true",
        }))
        .append($("<span>").text(window.leoUiText("online")));
    } else {
      $online.find("> span:last-child").text(window.leoUiText("online"));
    }
    var statusText = window.LEO_UI_LANGUAGE === "vi"
      ? {
          pending: "Đang kiểm tra vị trí",
          requesting: "Đang chờ quyền vị trí",
          ready: "Đã bật vị trí",
          denied: "Vị trí đã từ chối",
          unavailable: "Vị trí không khả dụng",
          error: "Không thể lấy vị trí",
        }[statusState]
      : {
          pending: "Checking location",
          requesting: "Waiting for location",
          ready: "Location ready",
          denied: "Location denied",
          unavailable: "Location unavailable",
          error: "Location error",
        }[statusState];
    var $location = $("<span>", { class: "leobot-status-location" })
      .append($("<i>", {
        class: "bi " + (
          state === "ready"
            ? "bi-geo-alt-fill"
            : "bi-geo-alt"
        ),
        "aria-hidden": "true",
      }))
      .append($("<span>").text(statusText));
    $status.empty()
      .append($online)
      .append($("<span>", {
        class: "leobot-status-divider",
        "aria-hidden": "true",
      }))
      .append($location);

    if ($headerState.length) {
      $headerState
        .attr("class", "leobot-header-location-state is-" + statusClass)
        .text(statusText);
    }

    $icon.attr("class", "leobot-location-icon is-" + state);
    var locationAction = window.leoUiText(
      state === "ready" ? "refreshLocation" : "useMyLocation"
    );
    $button.add($chatButton)
      .prop("disabled", state === "requesting")
      .attr({ "aria-label": locationAction, title: locationAction });

    if (state === "ready" && latestLocationDetail.data) {
      var data = latestLocationDetail.data;
      var latitude = Number(data.latitude);
      var longitude = Number(data.longitude);
      if (Number.isFinite(latitude) && Number.isFinite(longitude)) {
        $coordinates.text(latitude.toFixed(5) + ", " + longitude.toFixed(5));
      }
      $accuracy.text(data.accuracy
        ? "±" + Math.round(data.accuracy) + " m"
        : window.leoUiText("available"));
      renderRecommendedActions(
        Array.isArray(data.recommended_actions) ? data.recommended_actions : []
      );
    } else if (state !== "ready") {
      if (["denied", "unavailable", "error"].indexOf(state) !== -1) {
        renderRecommendedActions([]);
      }
    }
  }

  function scrollToChatOnMobile() {
    var isMobile =
      typeof window.matchMedia === "function"
        ? window.matchMedia("(max-width: 991.98px)").matches
        : window.innerWidth <= 991;
    if (!isMobile) return;

    var chat = document.getElementById("LEO_ChatBot_Container");
    if (!chat || chat.getClientRects().length === 0) {
      chat = document.getElementById("leobot_chat_container");
    }
    if (!chat) return;

    var prefersReducedMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    chat.scrollIntoView({
      behavior: prefersReducedMotion ? "auto" : "smooth",
      block: "start",
    });
  }

  function isMobileViewport() {
    return typeof window.matchMedia === "function"
      ? window.matchMedia("(max-width: 991.98px)").matches
      : window.innerWidth <= 991;
  }

  function activateNavigationPanel(panelName) {
    $("[data-mobile-panel]").removeClass("is-mobile-active");
    $("[data-mobile-panel='" + panelName + "']").addClass("is-mobile-active");
    $("#leobot_sidebar").toggleClass("is-mobile-active", panelName !== "chat");
    $("[data-mobile-nav-target]").removeClass("is-active").removeAttr("aria-current");
    $("[data-mobile-nav-target='" + panelName + "']")
      .addClass("is-active")
      .attr("aria-current", "page");

    var target = $("[data-mobile-panel='" + panelName + "']");
    if (target.length) {
      window.setTimeout(function () {
        var reduceMotion =
          typeof window.matchMedia === "function" &&
          window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        target[0].scrollIntoView({
          behavior: reduceMotion ? "auto" : "smooth",
          block: "start"
        });
      }, 100);
    }
  }

  function formatRecentChatTime(timestamp) {
    var date = new Date(timestamp);
    if (!Number.isFinite(date.getTime())) return "";
    var elapsed = Date.now() - date.getTime();
    if (elapsed >= 0 && elapsed < 60000) {
      return window.leoUiText("chatJustNow");
    }
    try {
      return new Intl.DateTimeFormat(window.LEO_UI_LANGUAGE === "en" ? "en" : "vi", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(date);
    } catch (error) {
      return date.toLocaleString();
    }
  }

  function renderRecentChats() {
    var $container = $("#leobot_recent_chats");
    if (!$container.length ||
        typeof window.getLeoRecentChats !== "function") return;

    var sessions = window.getLeoRecentChats();
    var activeId = typeof window.getActiveLeoChatSessionId === "function"
      ? window.getActiveLeoChatSessionId()
      : "";
    $container.empty();
    $(".leobot-recent-chats-count").text(sessions.length + "/20");

    if (!sessions.length) {
      $("<p>", {
        class: "leobot-recent-chats-empty mb-0",
        text: window.leoUiText("noRecentChats")
      }).appendTo($container);
      return;
    }

    function createChatItem(session) {
      var $text = $("<span>", { class: "leobot-recent-chat-text flex-grow-1" })
        .append($("<span>", {
          class: "leobot-recent-chat-title",
          text: session.title || window.leoUiText("untitledChat"),
          title: session.title || window.leoUiText("untitledChat"),
        }))
        .append($("<span>", {
          class: "leobot-recent-chat-time",
          text: formatRecentChatTime(session.updatedAt),
        }));

      var $openButton = $("<button>", {
        type: "button",
        class: "leobot-recent-chat-item flex-grow-1" +
          (session.id === activeId ? " is-active" : ""),
        "data-chat-session-id": session.id,
        "aria-current": session.id === activeId ? "page" : null,
      })
        .append($("<i>", {
          class: "bi bi-chat-left-text",
          "aria-hidden": "true",
        }))
        .append($text);

      function menuItem(action, labelKey, iconClass, danger) {
        return $("<li>").append($("<button>", {
          type: "button",
          class: "dropdown-item d-flex align-items-center gap-2" +
            (danger ? " text-danger" : ""),
          "data-chat-action": action,
          "data-chat-session-id": session.id,
        })
          .append($("<i>", {
            class: "bi " + iconClass,
            "aria-hidden": "true",
          }))
          .append($("<span>", { text: window.leoUiText(labelKey) })));
      }

      var $menu = $("<ul>", {
        class: "dropdown-menu dropdown-menu-end shadow-sm leobot-recent-chat-menu",
      })
        .append(menuItem("rename", "renameChat", "bi-pencil-square"))
        .append(menuItem(
          "pin",
          session.pinned ? "unpinChat" : "pinChat",
          session.pinned ? "bi-pin-angle-fill" : "bi-pin-angle"
        ))
        .append(menuItem("group", "moveToGroup", "bi-folder-symlink"))
        .append(session.group
          ? menuItem("ungroup", "removeFromGroup", "bi-folder-minus")
          : null)
        .append($("<li>").append($("<hr>", { class: "dropdown-divider" })))
        .append(menuItem("delete", "deleteChat", "bi-trash3", true));

      return $("<div>", {
        class: "leobot-recent-chat-row d-flex align-items-center gap-1",
      })
        .append($openButton)
        .append($("<div>", { class: "dropdown" })
          .append($("<button>", {
            type: "button",
            class: "btn leobot-recent-chat-menu-button",
            "data-bs-toggle": "dropdown",
            "aria-expanded": "false",
            "aria-label": window.leoUiText("chatActions"),
          }).append($("<i>", {
            class: "bi bi-three-dots",
            "aria-hidden": "true",
          })))
          .append($menu));
    }

    function appendGroup(key, title, groupSessions, iconClass) {
      if (!groupSessions.length) return;
      var $group = $("<section>", {
        class: "leobot-recent-chat-group",
        "data-chat-group": key,
      });
      var $heading = $("<div>", {
        class: "leobot-recent-chat-group-heading",
      });
      if (iconClass) {
        $heading.append($("<i>", {
          class: "bi " + iconClass,
          "aria-hidden": "true",
        }));
      }
      $heading.append($("<span>", { text: title }));
      $group.append($heading);
      groupSessions.forEach(function (session) {
        $group.append(createChatItem(session));
      });
      $container.append($group);
    }

    var pinned = sessions.filter(function (session) {
      return session.pinned === true;
    });
    var unpinned = sessions.filter(function (session) {
      return session.pinned !== true;
    });
    var grouped = {};
    var ungrouped = [];
    unpinned.forEach(function (session) {
      var group = typeof session.group === "string" ? session.group.trim() : "";
      if (group) {
        if (!grouped[group]) grouped[group] = [];
        grouped[group].push(session);
      } else {
        ungrouped.push(session);
      }
    });

    appendGroup("pinned", window.leoUiText("pinnedChats"), pinned, "bi-pin-angle-fill");
    Object.keys(grouped).sort(function (left, right) {
      return left.localeCompare(right);
    }).forEach(function (groupName) {
      appendGroup("group-" + groupName, groupName, grouped[groupName], "bi-folder");
    });
    appendGroup("recent", window.leoUiText("recentChats"), ungrouped, "bi-clock-history");
  }

  function openChatActionModal(action, sessionId) {
    var sessions = typeof window.getLeoRecentChats === "function"
      ? window.getLeoRecentChats()
      : [];
    var session = sessions.find(function (item) {
      return item.id === sessionId;
    });
    if (!session) return;

    pendingChatAction = { action: action, sessionId: sessionId };
    var isDelete = action === "delete";
    var isGroup = action === "group";
    var titleKey = isDelete
      ? "deleteChat"
      : (isGroup ? "moveToGroup" : "renameChat");
    var descriptionKey = isDelete
      ? "deleteChatDescription"
      : (isGroup ? "groupChatDescription" : "renameChatDescription");

    $("#leobotChatActionTitle").text(window.leoUiText(titleKey));
    $("#leobot_chat_action_description").text(window.leoUiText(descriptionKey));
    $("#leobot_chat_action_input_wrap").toggleClass("d-none", isDelete);
    $("#leobot_chat_action_label").text(
      window.leoUiText(isGroup ? "groupName" : "chatTitle")
    );
    $("#leobot_chat_action_input")
      .attr("maxlength", isGroup ? "80" : "128")
      .attr("required", isDelete ? null : "required")
      .val(isGroup ? (session.group || "") : (session.title || ""));
    $("#leobot_chat_action_submit")
      .removeClass("btn-primary btn-danger")
      .addClass(isDelete ? "btn-danger" : "btn-primary")
      .text(window.leoUiText(isDelete ? "delete" : "save"))
      .prop("disabled", false);

    if (window.bootstrap && window.bootstrap.Modal) {
      var modal = window.bootstrap.Modal.getOrCreateInstance(
        document.getElementById("leobot_chat_action_modal")
      );
      modal.show();
      window.setTimeout(function () {
        if (!isDelete) $("#leobot_chat_action_input").trigger("focus").trigger("select");
      }, 150);
    }
  }

  function reportChatActionError(error) {
    console.warn("LEO chat action failed.", error);
    window.alert(window.leoUiText("chatUpdateError"));
  }

  function updateMobileChatViewport() {
    if (!isMobileViewport()) return;
    var viewport = window.visualViewport;
    var visibleHeight = viewport && Number.isFinite(viewport.height)
      ? viewport.height
      : window.innerHeight;
    if (!Number.isFinite(visibleHeight) || visibleHeight <= 0) return;

    var keyboardOpen =
      Number.isFinite(window.innerHeight) &&
      visibleHeight < window.innerHeight * 0.78;
    var chatHeight = keyboardOpen
      ? Math.max(300, visibleHeight - 24)
      : Math.min(720, Math.max(360, visibleHeight - 260));
    document.documentElement.style.setProperty(
      "--leobot-chat-height",
      Math.round(chatHeight) + "px"
    );

    if (keyboardOpen) {
      window.setTimeout(function () {
        var input = document.querySelector
          ? document.querySelector(
              "#LEO_ChatBot_Container .botui-actions-text-input"
            )
          : null;
        if (input && input.scrollIntoView) {
          input.scrollIntoView({ block: "nearest" });
        }
      }, 50);
    }
  }

  function startChatbot() {
    var $loader = $("#LEO_ChatBot_Container_Loader");
    var $chat = $("#LEO_ChatBot_Container");
    var startupComplete = false;

    function startChat(visitorId) {
      if (startupComplete) return;
      startupComplete = true;
      window.clearTimeout(startupFallback);
      if (typeof window.startLeoChatBot === "function") {
        window.startLeoChatBot(visitorId);
        return;
      }

      $loader.removeClass("d-flex").addClass("d-none").hide();
      var $error = $("<div>", {
        class: "alert alert-danger m-3",
        role: "alert"
      }).append(
        $("<i>", {
          class: "fa fa-exclamation-circle me-2",
          "aria-hidden": "true"
        }),
        document.createTextNode(window.leoUiText("assistantLoadError"))
      );
      $chat.stop(true, true).show().css("opacity", "1").empty().append($error);
    }

    var startupFallback = window.setTimeout(function () {
      startChat();
    }, 8000);
    var observerScript = window.location.protocol + "//" + HOSTNAME
      + "/resources/js/leocdp.observer.js";
    var allowedHost = ["leobot.leocdp.com", "leobot.example.com"]
      .indexOf(window.location.hostname) !== -1;

    if (CDP_TRACKING && allowedHost) {
      $.getScript(observerScript)
        .done(function () {
          startChat();
        })
        .fail(function () {
          console.warn("LEO observer failed to load; starting chatbot without tracking.");
          startChat();
        });
    } else {
      startChat();
    }
  }

  $(function () {
    $(document).on("leo:location", function (event, detail) {
      updateLocationPanel(detail || {});
    });
    $(document).on("leo:touchpoint", function (event, detail) {
      detail = detail || {};
      if (detail.state === "reset") {
        pendingQrTouchpoint = null;
        $("#leobot_qr_result").addClass("d-none");
        return;
      }
      var touchpoint = detail.touchpoint;
      if (!touchpoint || touchpoint.type !== "web_qr") return;
      pendingQrTouchpoint = {
        touchpointId: touchpoint.touchpoint_id || touchpoint.touchpointId,
        name: touchpoint.name,
        description: touchpoint.description,
        type: "web_qr",
        fullUrl: touchpoint.full_url || touchpoint.url || "",
        full_url: touchpoint.full_url || touchpoint.url || "",
        url: touchpoint.full_url || touchpoint.url || "",
        keywords: Array.isArray(touchpoint.keywords) ? touchpoint.keywords : [],
        latitude: touchpoint.latitude,
        longitude: touchpoint.longitude,
        isLoaded: true,
      };
      $("#leobot_qr_result_name").text(pendingQrTouchpoint.name
        ? pendingQrTouchpoint.name
        : pendingQrTouchpoint.touchpointId);
      $("#leobot_qr_result_url").text(pendingQrTouchpoint.fullUrl);
      $("#leobot_qr_result").removeClass("d-none");
    });
    $("#leobot_location_button, #leobot_chat_location_button").on("click", function () {
      if (
        typeof window.requestUserGeolocation === "function"
        && window.currentUserProfile
      ) {
        window.requestUserGeolocation(window.currentUserProfile.visitorId, true);
      }
    });
    $("[data-mobile-nav-target]").on("click", function () {
      var panelName = $(this).attr("data-mobile-nav-target");
      var action = $(this).attr("data-mobile-nav-action");
      activateNavigationPanel(panelName);
      if (action === "new-chat" &&
          typeof window.startNewLeoChat === "function") {
        window.startNewLeoChat();
      }
      var offcanvasElement = document.getElementById("mobileNavigation");
      if (offcanvasElement && window.bootstrap &&
          window.bootstrap.Offcanvas) {
        window.bootstrap.Offcanvas.getOrCreateInstance(offcanvasElement).hide();
      }
      window.setTimeout(renderRecentChats, 100);
    });
    $("#leobot_recent_chats").on(
      "click",
      ".leobot-recent-chat-item[data-chat-session-id]",
      function () {
      var sessionId = $(this).attr("data-chat-session-id");
      if (typeof window.loadLeoChatSession === "function") {
        window.loadLeoChatSession(sessionId);
      }
      activateNavigationPanel("chat");
      renderRecentChats();
      var offcanvasElement = document.getElementById("mobileNavigation");
      if (offcanvasElement && window.bootstrap &&
          window.bootstrap.Offcanvas) {
        window.bootstrap.Offcanvas.getOrCreateInstance(offcanvasElement).hide();
      }
    });
    $("#leobot_recent_chats").on(
      "click",
      "[data-chat-action][data-chat-session-id]",
      function (event) {
        event.preventDefault();
        event.stopPropagation();
        var action = $(this).attr("data-chat-action");
        var sessionId = $(this).attr("data-chat-session-id");
        var dropdownToggle = $(this)
          .closest(".dropdown")
          .find("[data-bs-toggle='dropdown']")[0];
        if (dropdownToggle && window.bootstrap &&
            window.bootstrap.Dropdown) {
          window.bootstrap.Dropdown.getOrCreateInstance(dropdownToggle).hide();
        }
        var session = (window.getLeoRecentChats ? window.getLeoRecentChats() : [])
          .find(function (item) { return item.id === sessionId; });
        if (action === "pin" && session &&
            typeof window.updateLeoChatSession === "function") {
          Promise.resolve(window.updateLeoChatSession(sessionId, {
            pinned: session.pinned !== true,
          })).catch(reportChatActionError);
          return;
        }
        if (action === "ungroup" &&
            typeof window.updateLeoChatSession === "function") {
          Promise.resolve(window.updateLeoChatSession(sessionId, { group: "" }))
            .catch(reportChatActionError);
          return;
        }
        openChatActionModal(action, sessionId);
      }
    );
    $("#leobot_chat_action_form").on("submit", function (event) {
      event.preventDefault();
      if (!pendingChatAction) return;
      var action = pendingChatAction.action;
      var sessionId = pendingChatAction.sessionId;
      var wasActive = action === "delete" &&
        typeof window.getActiveLeoChatSessionId === "function" &&
        window.getActiveLeoChatSessionId() === sessionId;
      var input = $("#leobot_chat_action_input");
      var value = input.val().trim();
      if (action !== "delete" && !value) {
        input[0].setCustomValidity(window.leoUiText(
          action === "group" ? "groupName" : "chatTitle"
        ));
        input[0].reportValidity();
        return;
      }

      $("#leobot_chat_action_submit").prop("disabled", true);
      var operation;
      if (action === "delete" &&
          typeof window.archiveLeoChatSession === "function") {
        operation = window.archiveLeoChatSession(sessionId);
      } else if (typeof window.updateLeoChatSession === "function") {
        operation = window.updateLeoChatSession(
          sessionId,
          action === "group" ? { group: value } : { title: value }
        );
      }

      Promise.resolve(operation).then(function (result) {
        if (result === false) throw new Error("Chat session was not archived.");
        if (wasActive && typeof window.startNewLeoChat === "function") {
          window.startNewLeoChat();
        }
        var modalElement = document.getElementById("leobot_chat_action_modal");
        if (window.bootstrap && window.bootstrap.Modal && modalElement) {
          window.bootstrap.Modal.getOrCreateInstance(modalElement).hide();
        }
        pendingChatAction = null;
      }).catch(function (error) {
        $("#leobot_chat_action_submit").prop("disabled", false);
        reportChatActionError(error);
      });
    });
    $("#leobot_chat_action_input").on("input", function () {
      this.setCustomValidity("");
    });
    $("#leobot_chat_action_modal").on("hidden.bs.modal", function () {
      pendingChatAction = null;
      $("#leobot_chat_action_submit").prop("disabled", false);
    });
    $(document).on("click", "#leobot_google_signout_button", function (event) {
      event.preventDefault();
      event.stopPropagation();
      if (typeof window.signOutGoogle === "function") {
        window.signOutGoogle();
      }
    });
    $(document).on("click", ".leobot-google-signin-button", function (event) {
      event.preventDefault();
      if (typeof window.signInGoogle === "function") {
        window.signInGoogle();
      }
    });
    $("#leobot_qr_start_button").on("click", startQrScanner);
    $("#leobot_qr_stop_button").on("click", function () {
      stopQrScanner();
    });
    $("#leobot_qr_reset_button").on("click", function () {
      var visitorId = window.currentUserProfile &&
        window.currentUserProfile.visitorId;
      stopQrScanner();
      pendingQrTouchpoint = null;
      $("#leobot_qr_result").addClass("d-none");
      if (typeof window.resetLeoChatBotTouchpoint === "function") {
        window.resetLeoChatBotTouchpoint(visitorId);
      } else if (visitorId && typeof lscache !== "undefined") {
        lscache.remove(touchpointCacheKey(visitorId));
      }
      setQrStatus("touchpointReset", "text-success");
    });
    $("#leobot_qr_chat_button").on("click", function () {
      if (!pendingQrTouchpoint || qrTouchpointLoading) return;
      var visitorId = window.currentUserProfile &&
        window.currentUserProfile.visitorId;
      var startTouchpointChat = function (touchpoint) {
        if (!window.leoBotStarted &&
            typeof window.startLeoChatBot === "function") {
          window.startLeoChatBot(visitorId);
        }
        if (typeof window.reloadLeoChatBotSession === "function") {
          window.reloadLeoChatBotSession(touchpoint);
        }
        activateNavigationPanel("chat");
        scrollToChatOnMobile();
        if (!isMobileViewport()) {
          window.setTimeout(function () {
            $("#LEO_ChatBot_Container .botui-actions-text-input")
              .last()
              .trigger("focus");
          }, 400);
        }
      };
      if (pendingQrTouchpoint.isLoaded) {
        startTouchpointChat(pendingQrTouchpoint);
        return;
      }
      if (!applyQrTouchpoint(pendingQrTouchpoint, startTouchpointChat)) {
        return;
      }
    });
    $("#leobot_language").on("change", function () {
      applyLanguage($(this).val());
    });
    $("#leobot_quick_actions").on("click", ".leobot-quick-action", function () {
      activateNavigationPanel("chat");
      scrollToChatOnMobile();
      var question = $(this).attr("data-question");
      if (question && typeof window.sendQuestionToLeoAI === "function") {
        window.sendQuestionToLeoAI("ask", question);
        window.getBotUI().message.human({ content: question });
      }
    });

    applyLanguage(window.LEO_UI_LANGUAGE);
    updateLocationPanel(latestLocationDetail);
    renderRecentChats();
    $(document).on("leo:recent-chats", renderRecentChats);
    updateMobileChatViewport();
    if (typeof window.addEventListener === "function") {
      window.addEventListener("resize", updateMobileChatViewport);
      window.addEventListener("orientationchange", updateMobileChatViewport);
    }
    if (
      window.visualViewport &&
      typeof window.visualViewport.addEventListener === "function"
    ) {
      window.visualViewport.addEventListener(
        "resize",
        updateMobileChatViewport
      );
    }
    startChatbot();
    if (typeof window.startGoogleOneTapPrompt === "function") {
      window.startGoogleOneTapPrompt();
    }
  });
})(jQuery, window, document);