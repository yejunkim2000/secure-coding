/* Chat client for both the global room and 1:1 DMs.
 *
 * Security note: every value received from the server is inserted with
 * textContent (never innerHTML), so a message body can never be interpreted
 * as HTML/JS in another user's browser (stored-XSS defence on the client).
 */
(function () {
  "use strict";
  var root = document.getElementById("chat-root");
  if (!root) return;

  var mode = root.getAttribute("data-mode");
  var recipient = root.getAttribute("data-recipient");
  var messages = document.getElementById("messages");
  var form = document.getElementById("chat-form");
  var input = document.getElementById("chat-input");
  var errorBox = document.getElementById("chat-error");

  var socket = io();

  function appendMessage(sender, body, ts) {
    var wrap = document.createElement("div");
    wrap.className = "msg";

    var s = document.createElement("span");
    s.className = "msg-sender";
    s.textContent = sender;

    var b = document.createElement("span");
    b.className = "msg-body";
    b.textContent = body;

    var t = document.createElement("span");
    t.className = "msg-ts";
    t.textContent = ts || "";

    wrap.appendChild(s);
    wrap.appendChild(b);
    wrap.appendChild(t);
    messages.appendChild(wrap);
    messages.scrollTop = messages.scrollHeight;
  }

  socket.on("global_message", function (data) {
    appendMessage(data.sender, data.content, data.ts);
  });

  socket.on("private_message", function (data) {
    appendMessage(data.sender, data.content, data.ts);
  });

  socket.on("error_message", function (data) {
    errorBox.textContent = data.error || "오류가 발생했습니다.";
    setTimeout(function () { errorBox.textContent = ""; }, 3000);
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text) return;
    if (mode === "dm") {
      socket.emit("private_message", { to: recipient, content: text });
    } else {
      socket.emit("global_message", { content: text });
    }
    input.value = "";
  });

  // Scroll to the newest message on load.
  messages.scrollTop = messages.scrollHeight;
})();
