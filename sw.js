// Shows the training reminders sent by the training-reminders function, and opens the
// Training page when one is tapped. No fetch handler: the app is never served from a cache,
// so every update still arrives as soon as it is deployed.
self.addEventListener("install", function() { self.skipWaiting(); });
self.addEventListener("activate", function(e) { e.waitUntil(self.clients.claim()); });

self.addEventListener("push", function(e) {
  var m = {};
  try { m = e.data ? e.data.json() : {}; } catch (x) { m = { body: e.data ? e.data.text() : "" }; }
  e.waitUntil(self.registration.showNotification(m.title || "Rock Solid Analytics", {
    body: m.body || "",
    tag: m.tag || undefined,
    icon: "icon-192.png",
    badge: "icon-192.png",
    data: { url: "./?go=training" }
  }));
});

self.addEventListener("notificationclick", function(e) {
  e.notification.close();
  var url = new URL((e.notification.data && e.notification.data.url) || "./", self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function(cs) {
    if (cs.length) {
      var c = cs[0];
      return c.focus().then(function() { return c.navigate(url); }).catch(function() { return self.clients.openWindow(url); });
    }
    return self.clients.openWindow(url);
  }));
});
